"""Konumlama: LiDAR taramasını bilinen depo düzeniyle eşleştirip konum tahminini düzeltir.

Neden var: enkodersiz (ya da kayan tekerli) bir robotta konum yalnız "şu kadar güç verdim"
tahminidir ve birkaç metrede kayar. Depo düzeni (rafların yeri, dış duvarlar) arayüzden
girildiği için elimizde hazır bir harita vardır; LiDAR'ın gördüğünü bu haritaya oturtarak
kaymayı sürekli düzeltebiliriz. Tam tur görevi buna dayanır.

Yöntem: Monte Carlo konumlama (parçacık süzgeci; Fox ve ark. 1999, ROS'taki AMCL ile aynı
aile) ve olabilirlik alanı ölçüm modeli.
  1. Harita: düzenden çıkan doğru parçaları bir ızgaraya işlenir; her hücre en yakın yüzeye
     uzaklığı tutar (`LayoutMap`).
  2. Hareket: her parçacık, odometrinin bildirdiği artış kadar ve odometrinin güvenilmezliği
     ölçüsünde gürültüyle ilerletilir.
  3. Ölçüm: tarama noktaları parçacığın konumundan haritaya taşınır; noktalar yüzeylere ne
     kadar yakın düşüyorsa parçacığın ağırlığı o kadar artar. Haritada olmayan şeyler
     (insan, palet, açık kapı) sabit bir "rastgele ölçüm" payıyla hoş görülür. Ayrıca ışın,
     haritadaki dolu bir gövdenin (raf) içinden ya da duvarın dışından geçiyorsa parçacık
     cezalandırılır: böyle bir ölçüm o konumdan alınamaz. Bu denetim olmadan, rafın önünde
     duran haritasız bir palet rafın yüzü sanılıp konumu sessizce kaydırabiliyor.
  4. Tahmin: ağırlıklı ortalama. Parçacıkların dağılımı tahminin ne kadar belirsiz olduğunu,
     noktaların haritaya uyma oranı da tahminin ne kadar tutarlı olduğunu söyler.

Bilinçli sınırlar:
- Yalnız *izleme* yapar: başlangıç konumunu kabaca (yaklaşık ±0,5 m, ±15°) bilmek gerekir.
  Bu konum son kayıtlı konumdan ya da operatörün "Konumu ayarla"sından gelir. Deponun
  neresinde olduğunu sıfırdan bulmaz; raf sıraları birbirine benzediği için yanlış yere
  oturma riski vardır ve bu güvenli değildir.
- Harita yalnız girilen düzendir. Düzen yanlış ölçüyle girildiyse konum da yanlış olur.
- Gerçek LiDAR ile sahada doğrulanmadı (yalnız simülasyon). Gerçek raf açık çerçevedir;
  LiDAR hizasında koli ya da palet yoksa rafın yüzü yerine dikmeleri görülür ve ışınlar
  rafın içinden geçer. O durumda uyum oranı düşer; "içinden geçme" cezası da yanlış yere
  işler (bütün yakın konumları benzer cezalandırdığı için yön vermez, ama fayda da etmez).
- Haritada olmayan büyük bir cisim, haritadaki bir yüzeye paralel ve yakınsa (ör. koridorun
  sonundaki duvarın yarım metre önünde duran biri) o yöndeki konumu yanıltabilir.

Durumlar (`Localizer.state`):
  init   başlangıç konumunun çevresinde aranıyor; henüz güvenilmez
  ok     tarama haritayla tutarlı, belirsizlik küçük: konum güvenilir
  weak   kısa süreli tutarsızlık ya da referanssız ilerleme: konum hâlâ kullanılıyor
  lost   konum güvenilmez: konuma dayalı görev durur, operatör konumu düzeltir
"""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass

import numpy as np
from sqlalchemy import select

from ..db import SessionLocal
from ..models import Rack, Warehouse
from ..services.layout import rack_footprint
from ..services.settings_store import LocalizationSettings
from .kinematics import integrate, wrap_angle

MAX_FIELD_DIST_M = 1.0  # uzaklık alanı bu değerde doyar (daha uzağı "haritada yok" sayılır)
MAX_CELLS = 2_000_000  # çok büyük depoda ızgara çözünürlüğü buna göre kabalaşır
Z_HIT, Z_RAND = 0.85, 0.15  # ölçümün haritadan / haritada olmayan bir şeyden gelme payı
Z_THROUGH = 0.1  # dolu gövdenin içinden geçen ışının olabilirlik çarpanı
SOLID_CORE_M = 0.10  # gövdenin yüzeyine bundan yakın hücreler "dolu" sayılmaz (konum payı)
RAY_FRACTIONS = np.linspace(0.15, 0.9, 8)  # ışın boyunca denetlenen noktalar (menzil oranı)
INDEPENDENT_BEAMS = 20.0  # komşu ışınlar bağımsız değildir: olabilirlik buna göre yumuşatılır
INIT_FACTOR = 3  # başlangıç aramasında parçacık sayısı çarpanı
INIT_MAX_UPDATES = 80  # bu kadar güncellemede oturmazsa "lost"
CONVERGE_UPDATES = 5  # art arda bu kadar iyi güncelleme → "ok"
RECOVER_UPDATES = 10  # "lost" iken art arda bu kadar iyi tarama → yeniden "ok"
MOVED_M, MOVED_RAD = 0.01, math.radians(0.5)  # bundan az hareket "duruyor" sayılır

STATE_TR = {
    "init": "Konum aranıyor",
    "ok": "Konum güvenilir",
    "weak": "Konum zayıf",
    "lost": "Konum kayıp",
}


@dataclass(frozen=True)
class OdomNoise:
    """Odometrinin güvenilmezliği: katedilen yol ve dönülen açı başına standart sapma."""

    trans_per_m: float
    trans_per_rad: float
    rot_per_rad: float
    rot_per_m: float


# "komut": enkoder yok, konum karta uygulanan güçten tahmin ediliyor (çok kaba).
# "enkoder": teker enkoderi var; skid-steer dönüşte yine de kayar.
ODOM_NOISE = {
    "komut": OdomNoise(0.20, 0.04, 0.30, 0.10),
    "enkoder": OdomNoise(0.08, 0.02, 0.20, 0.05),
}


def _quad_segments(quad) -> list[tuple[float, float, float, float]]:
    return [(*quad[i], *quad[(i + 1) % 4]) for i in range(4)]


def layout_shapes(
    warehouse_id: int, use_walls: bool = True
) -> tuple[list[list[tuple[float, float]]], tuple[float, float] | None]:
    """Depo düzeni: raf taban dörtgenleri ve (duvarlar kullanılıyorsa) deponun ölçüleri."""
    with SessionLocal() as session:
        wh = session.get(Warehouse, warehouse_id)
        if wh is None:
            raise LookupError(f"Depo bulunamadı: {warehouse_id}")
        racks = session.scalars(select(Rack).where(Rack.warehouse_id == warehouse_id)).all()
        quads = [rack_footprint(r) for r in racks]
        bounds = (wh.width_m, wh.length_m) if use_walls else None
    return quads, bounds


class LayoutMap:
    """Düzenin ızgarası: her hücrede en yakın yüzeye uzaklık (m) ve hücrenin dolu bir gövdenin
    içinde olup olmadığı.

    `solids`: dolu sayılan dışbükey dörtgenler (raf tabanları); kenarları yüzey olarak da
    eklenir. `bounds`: (genişlik, uzunluk) verilirse (0, 0)–(genişlik, uzunluk) dikdörtgeni dış
    duvardır ve dışı dolu sayılır. `segments`: bunlara ek yüzeyler.
    """

    def __init__(
        self,
        segments: np.ndarray | None = None,
        *,
        solids: list | None = None,
        bounds: tuple[float, float] | None = None,
        resolution: float = 0.05,
        margin: float = 1.5,
    ):
        raw = [] if segments is None else segments
        segs = [tuple(s) for s in np.asarray(raw, dtype=np.float64).reshape(-1, 4)]
        solids = [np.asarray(q, dtype=np.float64).reshape(4, 2) for q in (solids or [])]
        for q in solids:
            segs += _quad_segments([tuple(c) for c in q])
        if bounds is not None:
            w, length = bounds
            segs += [(0, 0, w, 0), (w, 0, w, length), (w, length, 0, length), (0, length, 0, 0)]
        segments = np.array(segs, dtype=np.float64).reshape(-1, 4)
        if not len(segments):
            raise ValueError("Haritada yüzey yok: depo düzeni boş")
        self.segments = segments
        xs, ys = segments[:, [0, 2]], segments[:, [1, 3]]
        self.x0, self.y0 = float(xs.min() - margin), float(ys.min() - margin)
        width, height = float(xs.max() + margin - self.x0), float(ys.max() + margin - self.y0)
        self.res = max(resolution, math.sqrt(width * height / MAX_CELLS))
        self.nx = math.ceil(width / self.res) + 1
        self.ny = math.ceil(height / self.res) + 1
        gx = self.x0 + np.arange(self.nx) * self.res
        gy = self.y0 + np.arange(self.ny) * self.res
        dist = np.full((self.ny, self.nx), MAX_FIELD_DIST_M, dtype=np.float32)
        pad = MAX_FIELD_DIST_M
        for px, py, qx, qy in segments:
            # Yalnız parçanın çevresindeki hücreler etkilenir: büyük depoda da hızlı kalır.
            i0 = max(0, int((min(px, qx) - pad - self.x0) / self.res))
            i1 = min(self.nx, int((max(px, qx) + pad - self.x0) / self.res) + 2)
            j0 = max(0, int((min(py, qy) - pad - self.y0) / self.res))
            j1 = min(self.ny, int((max(py, qy) + pad - self.y0) / self.res) + 2)
            if i0 >= i1 or j0 >= j1:
                continue
            x, y = np.meshgrid(gx[i0:i1], gy[j0:j1])
            ex, ey = qx - px, qy - py
            t = np.clip(((x - px) * ex + (y - py) * ey) / max(ex * ex + ey * ey, 1e-12), 0, 1)
            d = np.hypot(px + t * ex - x, py + t * ey - y).astype(np.float32)
            np.minimum(dist[j0:j1, i0:i1], d, out=dist[j0:j1, i0:i1])
        self.dist = dist

        inside = np.zeros((self.ny, self.nx), dtype=bool)
        for q in solids:
            i0 = max(0, int((q[:, 0].min() - self.x0) / self.res))
            i1 = min(self.nx, int((q[:, 0].max() - self.x0) / self.res) + 2)
            j0 = max(0, int((q[:, 1].min() - self.y0) / self.res))
            j1 = min(self.ny, int((q[:, 1].max() - self.y0) / self.res) + 2)
            if i0 >= i1 or j0 >= j1:
                continue
            x, y = np.meshgrid(gx[i0:i1], gy[j0:j1])
            # Dışbükey dörtgenin içi: bütün kenarların aynı yanında kalan noktalar.
            cross = [
                (q[(k + 1) % 4, 0] - q[k, 0]) * (y - q[k, 1])
                - (q[(k + 1) % 4, 1] - q[k, 1]) * (x - q[k, 0])
                for k in range(4)
            ]
            inside[j0:j1, i0:i1] |= np.all([c >= 0 for c in cross], axis=0) | np.all(
                [c <= 0 for c in cross], axis=0
            )
        if bounds is not None:
            x, y = np.meshgrid(gx, gy)
            inside |= (x < 0) | (x > bounds[0]) | (y < 0) | (y > bounds[1])
        self.inside = inside  # gövdelerin içi ve (duvar varsa) deponun dışı
        # Yüzeye yakın hücreler dolu sayılmaz: küçük konum hatası ceza doğurmasın.
        self.solid = inside & (dist > SOLID_CORE_M)

    @classmethod
    def from_db(cls, warehouse_id: int, use_walls: bool = True) -> LayoutMap:
        quads, bounds = layout_shapes(warehouse_id, use_walls)
        return cls(solids=quads, bounds=bounds)

    def in_solid(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        """Dünya noktaları dolu bir gövdenin içinde mi? (en yakın hücre; ızgaranın dışı: hayır)"""
        ix = np.rint((np.asarray(x, dtype=np.float64) - self.x0) / self.res).astype(np.int64)
        iy = np.rint((np.asarray(y, dtype=np.float64) - self.y0) / self.res).astype(np.int64)
        ok = (ix >= 0) & (ix < self.nx) & (iy >= 0) & (iy < self.ny)
        return ok & self.solid[np.clip(iy, 0, self.ny - 1), np.clip(ix, 0, self.nx - 1)]

    def distance(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        """Dünya noktalarının en yakın yüzeye uzaklığı (çift doğrusal ara değer). Izgaranın
        dışı `MAX_FIELD_DIST_M` sayılır."""
        fx = (np.asarray(x, dtype=np.float64) - self.x0) / self.res
        fy = (np.asarray(y, dtype=np.float64) - self.y0) / self.res
        inside = (fx >= 0) & (fx <= self.nx - 1) & (fy >= 0) & (fy <= self.ny - 1)
        ix = np.clip(np.floor(fx).astype(np.int64), 0, self.nx - 2)
        iy = np.clip(np.floor(fy).astype(np.int64), 0, self.ny - 2)
        tx = np.clip(fx - ix, 0.0, 1.0)
        ty = np.clip(fy - iy, 0.0, 1.0)
        d = self.dist
        out = (
            d[iy, ix] * (1 - tx) * (1 - ty)
            + d[iy, ix + 1] * tx * (1 - ty)
            + d[iy + 1, ix] * (1 - tx) * ty
            + d[iy + 1, ix + 1] * tx * ty
        )
        return np.where(inside, out, MAX_FIELD_DIST_M)


def shift_points(pts: np.ndarray, dx: float, dyaw: float) -> np.ndarray:
    """Robot (dx ileri, dyaw dönüş) kadar ilerledikten sonra, eski eksende ölçülmüş
    noktaların yeni eksendeki yeri. Taramanın gecikmesini telafi etmek için kullanılır."""
    c, s = math.cos(dyaw), math.sin(dyaw)
    x, y = pts[:, 0] - dx, pts[:, 1]
    return np.column_stack([c * x + s * y, -s * x + c * y])


class Localizer:
    def __init__(self, layout: LayoutMap, cfg: LocalizationSettings, seed: int = 11) -> None:
        self.map = layout
        self.cfg = cfg
        self.rng = np.random.default_rng(seed)
        self._lock = threading.RLock()
        self.p = np.zeros((cfg.particles, 3))
        self.w = np.full(cfg.particles, 1.0 / cfg.particles)
        self.state = "init"
        self.reason: str | None = None
        self.estimate = (0.0, 0.0, 0.0)
        self.match: float | None = None  # tarama noktalarının haritaya uyan oranı
        self.beams = 0
        self.sigma_xy = 0.0
        self.sigma_yaw = 0.0
        self.blind_m = 0.0  # son iyi güncellemeden beri referanssız katedilen yol
        self.updates = 0
        self._acc = (0.0, 0.0, 0.0)  # son güncellemeden beri biriken odometri (eski eksende)
        self._moved_d = self._moved_a = 0.0
        self._good = 0
        self._init_updates = 0
        self._mismatch_since: float | None = None
        self.reset(0.0, 0.0, 0.0)

    # --- dış arayüz ----------------------------------------------------------------------

    def reset(
        self,
        x: float,
        y: float,
        yaw: float,
        sigma_xy: float | None = None,
        sigma_yaw: float | None = None,
    ) -> None:
        """Aramayı verilen konumun çevresinde yeniden başlatır (açılış, "Konumu ayarla")."""
        cfg = self.cfg
        sxy = cfg.init_sigma_xy_m if sigma_xy is None else sigma_xy
        syaw = math.radians(cfg.init_sigma_yaw_deg) if sigma_yaw is None else sigma_yaw
        n = cfg.particles * INIT_FACTOR
        with self._lock:
            p = np.empty((n, 3))
            p[:, 0] = x + self.rng.normal(0, sxy, n)
            p[:, 1] = y + self.rng.normal(0, sxy, n)
            p[:, 2] = yaw + self.rng.normal(0, syaw, n)
            p[0] = (x, y, yaw)  # verilen konum doğruysa tam üstünde bir parçacık olsun
            self.p, self.w = p, np.full(n, 1.0 / n)
            self.state, self.reason = "init", None
            self.estimate = (float(x), float(y), wrap_angle(float(yaw)))
            self.match, self.beams = None, 0
            self.sigma_xy, self.sigma_yaw = sxy * math.sqrt(2), syaw
            self.blind_m = 0.0
            self._acc = (0.0, 0.0, 0.0)
            self._moved_d = self._moved_a = 0.0
            self._good = self._init_updates = 0
            self._mismatch_since = None

    def accumulate(self, d: float, dth: float) -> None:
        """Odometri artışı (gövde ekseninde ileri yol ve dönüş); her denetim adımında."""
        with self._lock:
            self._acc = integrate(*self._acc, d, dth, 1.0)
            self._moved_d += abs(d)
            self._moved_a += abs(dth)
            self.blind_m += abs(d)
            if self.state in ("ok", "weak") and self.blind_m >= self.cfg.max_blind_m:
                self._lose("Uzun süredir haritayla eşleşen tarama yok")

    @property
    def reliable(self) -> bool:
        return self.state in ("ok", "weak")

    @property
    def tracking(self) -> bool:
        """Tahmin, çalışma zamanının konumunu düzeltmek için kullanılabilir mi?"""
        return self.state == "ok"

    def status(self) -> dict:
        with self._lock:
            return {
                "state": self.state,
                "label": STATE_TR[self.state],
                "reason": self.reason,
                "reliable": self.reliable,
                "match": None if self.match is None else round(self.match, 3),
                "beams": self.beams,
                "sigma_xy": round(self.sigma_xy, 3),
                "sigma_yaw_deg": round(math.degrees(self.sigma_yaw), 2),
                "blind_m": round(self.blind_m, 2),
            }

    def update(self, pts: np.ndarray | None, now: float, source: str = "komut") -> None:
        """Yeni bir LiDAR turuyla güncelleme. `pts`: robot eksenindeki (N, 2) noktalar,
        `now`: saniye (görev saatiyle aynı taban), `source`: odometrinin kaynağı."""
        cfg = self.cfg
        with self._lock:
            sub = self._subsample(pts)
            enough = len(sub) >= max(8, cfg.beams // 6)
            moved = self._moved_d > MOVED_M or self._moved_a > MOVED_RAD
            if moved:
                self._motion(ODOM_NOISE.get(source, ODOM_NOISE["komut"]))
            if enough and (moved or self.state == "init"):
                if self.state == "init":
                    self._roughen()
                    self._init_updates += 1
                self._weigh(sub)
                self._estimate()
                self._resample()
            elif moved:
                self._estimate()
            if enough:
                x, y, yaw = self.estimate
                c, s = math.cos(yaw), math.sin(yaw)
                wx = c * sub[:, 0] - s * sub[:, 1]
                wy = s * sub[:, 0] + c * sub[:, 1]
                d = self.map.distance(x + wx, y + wy)
                f = RAY_FRACTIONS[:, None]
                through = self.map.in_solid(x + f * wx[None], y + f * wy[None]).any(axis=0)
                self.match = float(((d < cfg.match_distance_m) & ~through).mean())
            else:
                self.match = None
            self.beams = len(sub)
            self.updates += 1
            self._judge(now, enough)

    # --- süzgeç adımları -------------------------------------------------------------------

    def _subsample(self, pts: np.ndarray | None) -> np.ndarray:
        if pts is None or not len(pts):
            return np.empty((0, 2))
        k = self.cfg.beams
        if len(pts) <= k:
            return np.asarray(pts, dtype=np.float64)
        idx = np.linspace(0, len(pts) - 1, k).round().astype(np.int64)
        return np.asarray(pts, dtype=np.float64)[idx]

    def _motion(self, noise: OdomNoise) -> None:
        ax, ay, ayaw = self._acc
        self._acc = (0.0, 0.0, 0.0)
        self._moved_d = self._moved_a = 0.0
        dist, heading = math.hypot(ax, ay), math.atan2(ay, ax)
        turn = abs(ayaw)
        n = len(self.p)
        d = dist + self.rng.normal(0, noise.trans_per_m * dist + noise.trans_per_rad * turn, n)
        rot = ayaw + self.rng.normal(0, noise.rot_per_rad * turn + noise.rot_per_m * dist, n)
        # Yolun yönü de dönüş hatasından pay alır (yay boyunca ortalama: yarısı).
        a = self.p[:, 2] + heading + (rot - ayaw) / 2
        self.p[:, 0] += d * np.cos(a)
        self.p[:, 1] += d * np.sin(a)
        self.p[:, 2] += rot

    def _roughen(self) -> None:
        """Başlangıç aramasında parçacıkları hafifçe dağıtır: az sayıda parçacıkla da doğru
        konuma tırmanabilsin. Arama ilerledikçe dağıtma küçülür."""
        k = max(0.25, 1.0 - self._init_updates / 20)
        n = len(self.p)
        self.p[:, :2] += self.rng.normal(0, 0.03 * k, (n, 2))
        self.p[:, 2] += self.rng.normal(0, math.radians(1.0) * k, n)

    def _weigh(self, sub: np.ndarray) -> None:
        c, s = np.cos(self.p[:, 2])[:, None], np.sin(self.p[:, 2])[:, None]
        rx = c * sub[None, :, 0] - s * sub[None, :, 1]  # ışının dünya eksenindeki bileşenleri
        ry = s * sub[None, :, 0] + c * sub[None, :, 1]
        px, py = self.p[:, 0][:, None], self.p[:, 1][:, None]
        d = self.map.distance(px + rx, py + ry)
        like = Z_HIT * np.exp(-0.5 * (d / self.cfg.hit_sigma_m) ** 2) + Z_RAND
        through = np.zeros(d.shape, dtype=bool)
        for f in RAY_FRACTIONS:
            through |= self.map.in_solid(px + f * rx, py + f * ry)
        like = np.where(through, like * Z_THROUGH, like)
        ll = np.log(like).sum(axis=1) * min(1.0, INDEPENDENT_BEAMS / len(sub))
        w = self.w * np.exp(ll - ll.max())
        total = w.sum()
        self.w = w / total if total > 0 else np.full(len(w), 1.0 / len(w))

    def _estimate(self) -> None:
        w, p = self.w, self.p
        mx, my = float(w @ p[:, 0]), float(w @ p[:, 1])
        sn, cs = float(w @ np.sin(p[:, 2])), float(w @ np.cos(p[:, 2]))
        self.estimate = (mx, my, math.atan2(sn, cs))
        self.sigma_xy = math.sqrt(float(w @ ((p[:, 0] - mx) ** 2 + (p[:, 1] - my) ** 2)))
        r = min(1.0, math.hypot(sn, cs))
        self.sigma_yaw = math.sqrt(max(0.0, -2.0 * math.log(max(r, 1e-12))))

    def _resample(self, n_out: int | None = None) -> None:
        n = len(self.w)
        if n_out is None:
            if 1.0 / float(self.w @ self.w) >= n / 2:
                return
            n_out = n
        positions = (self.rng.random() + np.arange(n_out)) / n_out
        idx = np.minimum(np.searchsorted(np.cumsum(self.w), positions), n - 1)
        self.p = self.p[idx].copy()
        self.w = np.full(n_out, 1.0 / n_out)

    def _lose(self, reason: str) -> None:
        self.state, self.reason = "lost", reason
        self._good = 0

    def _judge(self, now: float, enough: bool) -> None:
        cfg = self.cfg
        fits = enough and self.match is not None and self.match >= cfg.min_match
        tight = self.sigma_xy <= cfg.max_sigma_xy_m and self.sigma_yaw <= math.radians(
            cfg.max_sigma_yaw_deg
        )
        good = fits and tight
        if good:
            self._good += 1
            self.blind_m = 0.0
            self._mismatch_since = None
        else:
            self._good = 0
            # Veri var ama oturmuyor: süre işler. Veri yok (açık alan): yalnız yol işler.
            if not enough:
                self._mismatch_since = None
            elif self._mismatch_since is None:
                self._mismatch_since = now

        if self.state == "init":
            if self._good >= CONVERGE_UPDATES:
                self.state, self.reason = "ok", None
                self._resample(cfg.particles)
            elif self._init_updates >= INIT_MAX_UPDATES:
                self._lose("Verilen konum LiDAR taramasıyla eşleşmedi")
        elif self.state in ("ok", "weak"):
            if good:
                self.state, self.reason = "ok", None
                return
            self.state = "weak"
            self.reason = (
                "Yakında haritadaki yüzeylerden yeterli ölçüm yok"
                if not enough
                else "Tarama haritayla tutmuyor"
                if not fits
                else "Konum belirsizliği büyüdü"
            )
            if self._mismatch_since is not None and now - self._mismatch_since >= cfg.lost_after_s:
                self._lose(self.reason)
        elif self.state == "lost" and self._good >= RECOVER_UPDATES:
            self.state, self.reason = "ok", None
