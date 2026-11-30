"""LiDAR ile haritalama (2B SLAM): tarama eşleştirme + doluluk ızgarası + döngü kapatma.

Enkoder olmadan da çalışır: robotun ne kadar ilerlediği arka arkaya gelen LiDAR turlarının
haritaya oturtulmasından bulunur. Yalnız numpy kullanır (Jetson'da ek paket gerekmez).

Kaynak (`source`):
  lidar     Yalnız LiDAR. Tahmin sabit hızdan, düzeltme tarama eşleştirmeden. Enkoder gerekmez.
  birlikte  Tahmin odometriden, düzeltme LiDAR'dan. Düz koridorda en sağlamı. Odometri
            gelmiyorsa (enkoder takılı değil) yalnız LiDAR gibi çalışır.

Adımlar (her tur):
  1. Tahmin: odometri farkı ya da sabit hız.
  2. Kaba arama: tahminin çevresinde küçük bir pencerede en iyi oturan konum (korelasyon).
  3. İnce ayar: Gauss-Newton (Hector SLAM'deki gibi harita eğimi üstünde) ve tahmine bağlı
     ön bilgi. LiDAR'ın bir yönde bilgi vermediği yerde (düz koridor) sonucu ön bilgi belirler.
  4. Yeterince ilerlendiyse anahtar kare: ızgara güncellenir (log-odds), kare saklanır.

Bitince (`finish`): birbirine yakın düşen eski ve yeni kareler eşleştirilir (döngü kapatma),
poz grafiği Gauss-Newton ile düzeltilir ve ızgara baştan çizilir.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field

import numpy as np

from .kinematics import wrap_angle

RES = 0.05  # ızgara hücresi (m)
HIT, MISS = 0.85, -0.35  # log-odds artışları
LO_MIN, LO_MAX = -3.0, 4.0
OCC_T = 0.6  # bundan büyük log-odds "dolu" (eşleştirme alanına girer)
FIELD_SIGMA = 0.09  # eşleştirme alanının yumuşaklığı (m)
MAX_RANGE = 25.0
MATCH_RANGE = 22.0  # uzun koridorun ucu da görünsün
VOXEL = 0.06  # tarama noktaları bu aralığa seyreltilir
MAX_POINTS = 400
KEY_DIST, KEY_YAW = 0.15, math.radians(6)
LOST_SCORE = 0.30  # ortalama uyum bundan düşükse tarama haritaya işlenmez
LOST_LIMIT = 12  # art arda bu kadar kötü tarama: "kayıp"
DEGENERATE = 0.045  # yüzey yönlerinin en zayıf / en güçlü oranı bundan küçükse düz koridor
LOOP_RATIO = 0.12  # döngü eşleşmesinde iki yönde de yeterli bilgi olmalı
LOOP_SCORE = 0.6
MIN_LOOP_GAP = 25  # döngü için kareler arası en az sıra farkı
MAX_NODES = 1500


def rot(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s], [s, c]])


def compose(a, b) -> tuple[float, float, float]:
    """a ∘ b: a'nın ekseninde verilen b'yi dünyaya taşır."""
    c, s = math.cos(a[2]), math.sin(a[2])
    return (a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], wrap_angle(a[2] + b[2]))


def between(a, b) -> tuple[float, float, float]:
    """a'dan bakınca b (a⁻¹ ∘ b)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    c, s = math.cos(a[2]), math.sin(a[2])
    return (c * dx + s * dy, -s * dx + c * dy, wrap_angle(b[2] - a[2]))


def thin(pts: np.ndarray, max_range: float = MAX_RANGE) -> np.ndarray:
    """Noktaları eşit aralığa seyreltir (yakın duvarlar ağır basmasın) ve sayısını sınırlar."""
    if not len(pts):
        return pts.reshape(0, 2)
    r = np.hypot(pts[:, 0], pts[:, 1])
    pts = pts[(r > 0.15) & (r < max_range)]
    if not len(pts):
        return pts
    _, keep = np.unique(
        np.floor(pts / VOXEL).astype(np.int64) @ np.array([1, 100003]), return_index=True
    )
    pts = pts[np.sort(keep)]
    if len(pts) > MAX_POINTS:
        pts = pts[np.linspace(0, len(pts) - 1, MAX_POINTS).astype(int)]
    return pts


class Grid:
    """Büyüyen doluluk ızgarası. Hücre (satır=y, sütun=x); `origin` sol alt köşe (m)."""

    def __init__(self, half: float = 10.0) -> None:
        n = int(2 * half / RES)
        self.origin = np.array([-half, -half])
        self.lo = np.zeros((n, n), dtype=np.float32)
        self.seen = np.zeros((n, n), dtype=bool)

    def ensure(self, pts: np.ndarray, margin: float = 2.0) -> None:
        if not len(pts):
            return
        lo = pts.min(axis=0) - margin
        hi = pts.max(axis=0) + margin
        h, w = self.lo.shape
        before = np.maximum(0, np.ceil((self.origin - lo) / RES)).astype(int)
        end = self.origin + np.array([w, h]) * RES
        after = np.maximum(0, np.ceil((hi - end) / RES)).astype(int)
        if not before.any() and not after.any():
            return
        # bir kerede bolca büyüt: her turda yeniden kopyalanmasın
        before = np.where(before > 0, before + 80, 0)
        after = np.where(after > 0, after + 80, 0)
        pad = ((before[1], after[1]), (before[0], after[0]))
        self.lo = np.pad(self.lo, pad)
        self.seen = np.pad(self.seen, pad)
        self.origin = self.origin - before * RES

    def cell(self, pts: np.ndarray) -> np.ndarray:
        return np.floor((pts - self.origin) / RES).astype(np.int64)

    def integrate(self, pose, pts: np.ndarray) -> None:
        """Bir taramayı işler: ışın boyu boş, uç dolu."""
        if not len(pts):
            return
        start = np.array(pose[:2])
        world = pts @ rot(pose[2]).T + start
        self.ensure(np.vstack([world, start[None]]))
        w = self.lo.shape[1]
        d = world - start
        length = np.hypot(d[:, 0], d[:, 1])
        n = int(length.max() / (RES * 0.8)) + 1
        t = (np.arange(n) + 0.5) * RES * 0.8
        inside = t[None, :] < (length - RES * 1.2)[:, None]
        unit = d / np.maximum(length, 1e-6)[:, None]
        ray = start + unit[:, None, :] * t[None, :, None]
        free = self.cell(ray[inside])
        fi = np.unique(free[:, 1] * w + free[:, 0])
        hit = self.cell(world)
        hi = np.unique(hit[:, 1] * w + hit[:, 0])
        fi = np.setdiff1d(fi, hi, assume_unique=True)
        flat, seen = self.lo.reshape(-1), self.seen.reshape(-1)
        flat[fi] = np.maximum(flat[fi] + MISS, LO_MIN)
        flat[hi] = np.minimum(flat[hi] + HIT, LO_MAX)
        seen[fi] = True
        seen[hi] = True

    def bounds(self) -> tuple[int, int, int, int] | None:
        rows = np.flatnonzero(self.seen.any(axis=1))
        if not rows.size:
            return None
        cols = np.flatnonzero(self.seen.any(axis=0))
        return int(rows[0]), int(rows[-1]) + 1, int(cols[0]), int(cols[-1]) + 1

    def image(self) -> tuple[np.ndarray, tuple[float, float]] | None:
        """(ROS map_server değerleriyle görüntü; üst satır en büyük y), sol alt köşe."""
        b = self.bounds()
        if b is None:
            return None
        r0, r1, c0, c1 = b
        lo, seen = self.lo[r0:r1, c0:c1], self.seen[r0:r1, c0:c1]
        img = np.full(lo.shape, 205, dtype=np.uint8)
        img[seen & (lo < 0)] = 254
        img[seen & (lo >= OCC_T)] = 0
        origin = (float(self.origin[0] + c0 * RES), float(self.origin[1] + r0 * RES))
        return img[::-1], origin


class Field:
    """Eşleştirme alanı: dolu hücrelere yakınlık (0–1), ızgaranın bir penceresinden."""

    def __init__(self, occ: np.ndarray, origin: np.ndarray) -> None:
        self.origin = origin
        k = math.ceil(3 * FIELD_SIGMA / RES)
        f = occ.astype(np.float32)
        for axis in (0, 1):  # Gauss çekirdeğinin en büyüğü ayrıştırılabilir
            out = f.copy()
            for s in range(1, k + 1):
                g = math.exp(-0.5 * (s * RES / FIELD_SIGMA) ** 2)
                if axis == 0:
                    out[s:] = np.maximum(out[s:], f[:-s] * g)
                    out[:-s] = np.maximum(out[:-s], f[s:] * g)
                else:
                    out[:, s:] = np.maximum(out[:, s:], f[:, :-s] * g)
                    out[:, :-s] = np.maximum(out[:, :-s], f[:, s:] * g)
            f = out
        self.f = f
        self.h, self.w = f.shape

    @classmethod
    def around(cls, grid: Grid, center, half: float = MATCH_RANGE + 2) -> Field:
        c = np.floor((np.asarray(center[:2]) - grid.origin) / RES).astype(int)
        n = int(half / RES)
        h, w = grid.lo.shape
        r0, r1 = max(0, c[1] - n), min(h, c[1] + n)
        c0, c1 = max(0, c[0] - n), min(w, c[0] + n)
        occ = grid.lo[r0:r1, c0:c1] >= OCC_T
        return cls(occ, grid.origin + np.array([c0, r0]) * RES)

    def nearest(self, pts: np.ndarray) -> np.ndarray:
        c = np.floor((pts - self.origin) / RES).astype(np.int64)
        ok = (c[..., 0] >= 0) & (c[..., 1] >= 0) & (c[..., 0] < self.w) & (c[..., 1] < self.h)
        out = np.zeros(c.shape[:-1], dtype=np.float32)
        out[ok] = self.f[c[..., 1][ok], c[..., 0][ok]]
        return out

    def sample(self, pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """İki doğrusal ara değer ve eğim (1/m)."""
        g = (pts - self.origin) / RES - 0.5
        i = np.floor(g).astype(np.int64)
        ok = (i[:, 0] >= 0) & (i[:, 1] >= 0) & (i[:, 0] < self.w - 1) & (i[:, 1] < self.h - 1)
        v = np.zeros(len(pts))
        grad = np.zeros((len(pts), 2))
        if ok.any():
            x, y = i[ok, 0], i[ok, 1]
            fx, fy = (g[ok] - i[ok]).T
            a, b = self.f[y, x], self.f[y, x + 1]
            c, d = self.f[y + 1, x], self.f[y + 1, x + 1]
            v[ok] = (1 - fy) * ((1 - fx) * a + fx * b) + fy * ((1 - fx) * c + fx * d)
            grad[ok, 0] = ((1 - fy) * (b - a) + fy * (d - c)) / RES
            grad[ok, 1] = ((1 - fx) * (c - a) + fx * (d - b)) / RES
        return v, grad


def normals(pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Noktaların yüzey dikmeleri (N×2) ve geçerli mi (köşe ve boşluk atlamaları hariç)."""
    n = np.zeros_like(pts)
    ok = np.zeros(len(pts), dtype=bool)
    k = 4
    if len(pts) <= 2 * k:
        return n, ok
    order = np.argsort(np.arctan2(pts[:, 1], pts[:, 0]))
    p = pts[order]
    t = p[2 * k :] - p[: -2 * k]  # iki yandaki komşular: gürültü azalır
    length = np.hypot(t[:, 0], t[:, 1])
    m = p[k:-k] - p[: -2 * k]
    off = np.abs(t[:, 0] * m[:, 1] - t[:, 1] * m[:, 0]) / np.maximum(length, 1e-6)
    good = (length > 0.2) & (length < 3.0) & (off < 0.06)
    mid = order[k:-k]
    n[mid] = np.column_stack([-t[:, 1], t[:, 0]]) / np.maximum(length, 1e-6)[:, None]
    ok[mid] = good
    n[~ok] = 0.0
    return n, ok


def geometry(n: np.ndarray, ok: np.ndarray, yaw: float) -> tuple[float, float]:
    """Yüzeylerin yönleri öteleme için ne kadar bilgi veriyor? (en zayıf / en güçlü oranı,
    zayıf yön). Düz koridorda bütün yüzeyler aynı yöne bakar: koridor boyunca bilgi yoktur."""
    if ok.sum() < 15:
        return 0.0, 0.0
    vals, vecs = np.linalg.eigh(n[ok].T @ n[ok])
    weak = math.atan2(vecs[1, 0], vecs[0, 0]) + yaw
    return float(max(vals[0], 0.0) / max(vals[1], 1e-9)), float(weak)


def balance(n: np.ndarray, ok: np.ndarray) -> np.ndarray:
    """Nokta ağırlıkları: az rastlanan yöndeki yüzeyler (koridorun ucu, kapı girintisi) uzun
    duvarların arasında kaybolmasın."""
    w = np.ones(len(n))
    if ok.sum() < 20:
        return w
    bins = 12
    b = np.floor((np.arctan2(n[:, 1], n[:, 0]) % math.pi) / math.pi * bins).astype(int) % bins
    count = np.bincount(b[ok], minlength=bins)
    used = count > 4
    target = count[used].mean()
    w[ok] = np.clip(target / np.maximum(count[b[ok]], 1), 0.35, 3.0)
    return w / w.mean()


@dataclass
class Match:
    pose: tuple[float, float, float]
    score: float  # ortalama uyum, 0–1
    ratio: float  # öteleme bilgisinin en zayıf / en güçlü yön oranı
    weak_dir: float  # bilginin zayıf olduğu yön (rad, dünya)


def search(
    fieldmap: Field,
    pts: np.ndarray,
    guess,
    xy: float,
    yaw: float,
    step: float,
    yaw_step: float,
    w: np.ndarray | None = None,
    pull: float = 0.03,
) -> tuple[tuple[float, float, float], float]:
    """Kaba arama: pencerede en çok uyan konum. Uzak konumlar hafifçe cezalandırılır."""
    ny, nt = round(xy / step), round(yaw / yaw_step)
    off = np.arange(-ny, ny + 1) * step
    ox, oy = np.meshgrid(off, off)
    shifts = np.column_stack([ox.ravel(), oy.ravel()])
    w = np.full(len(pts), 1.0 / max(len(pts), 1)) if w is None else w / w.sum()
    best, best_s = tuple(guess), -1.0
    for k in range(-nt, nt + 1):
        a = guess[2] + k * yaw_step
        world = pts @ rot(a).T + np.array(guess[:2])
        s = fieldmap.nearest(world[None, :, :] + shifts[:, None, :]) @ w
        s = s - pull * np.hypot(shifts[:, 0], shifts[:, 1]) - 0.5 * pull * abs(k * yaw_step)
        i = int(s.argmax())
        if s[i] > best_s:
            best_s = float(s[i])
            best = (guess[0] + shifts[i, 0], guess[1] + shifts[i, 1], wrap_angle(a))
    return best, best_s


ROBUST_C = 0.35  # Cauchy ölçeği (uyum artığı 1 − alan değeri; 0 tam oturmuş, 1 boşlukta)


def refine(
    fieldmap: Field,
    pts: np.ndarray,
    start,
    prior,
    prior_sigma,
    iters: int = 12,
    robust: bool = False,
) -> Match:
    """Gauss-Newton: uyumu büyütür, `prior`'dan uzaklaşmayı `prior_sigma` ölçüsünde frenler.
    `robust`: her adımda noktalar Cauchy ağırlığıyla tartılır (IRLS); haritada olmayan yeni
    eşyaya yarım oturan noktalar (koli, insan) konumu kendine doğru çekmez."""
    x = np.array(start, dtype=float)
    w_prior = 1.0 / np.asarray(prior_sigma, dtype=float) ** 2
    h_meas = np.zeros((3, 3))
    sigma_meas = 0.35  # bir noktanın uyum artığı
    n, ok = normals(pts)
    w = balance(n, ok)
    for _ in range(iters):
        r = rot(x[2])
        world = pts @ r.T + x[:2]
        v, g = fieldmap.sample(world)
        c, s = math.cos(x[2]), math.sin(x[2])
        dth = np.column_stack([-s * pts[:, 0] - c * pts[:, 1], c * pts[:, 0] - s * pts[:, 1]])
        j = np.column_stack([g, (g * dth).sum(axis=1)])
        jw = j.T * (w / (1.0 + ((1.0 - v) / ROBUST_C) ** 2) if robust else w)
        h_meas = jw @ j / sigma_meas**2
        e = np.array([x[0] - prior[0], x[1] - prior[1], wrap_angle(x[2] - prior[2])])
        h = h_meas + np.diag(w_prior) + np.eye(3) * 1e-6
        b = jw @ (1.0 - v) / sigma_meas**2 - w_prior * e
        d = np.linalg.solve(h, b)
        step = np.hypot(d[0], d[1])
        if step > 0.06:
            d[:2] *= 0.06 / step
        d[2] = np.clip(d[2], -0.06, 0.06)
        x += d
        if step < 2e-4 and abs(d[2]) < 2e-4:
            break
    x[2] = wrap_angle(x[2])

    def quality(q) -> float:
        return float(fieldmap.nearest(pts @ rot(q[2]).T + np.asarray(q[:2])).mean())

    # İnce ayar kaba aramanın sonucunu bozduysa ya da ondan uzaklaştıysa (eğim yanlış yöne
    # çekti) kaba sonuç geçerlidir.
    score, first = quality(x), quality(start)
    away = math.hypot(x[0] - start[0], x[1] - start[1])
    if score < first - 0.01 or away > 0.15 or abs(wrap_angle(x[2] - start[2])) > 0.12:
        x, score = np.array(start, dtype=float), first
    ratio, weak = geometry(n, ok, float(x[2]))
    return Match((float(x[0]), float(x[1]), float(x[2])), score, ratio, weak)


@dataclass
class Keyframe:
    pose: tuple[float, float, float]
    pts: np.ndarray
    t: float = 0.0


@dataclass
class SlamState:
    pose: tuple[float, float, float] = (0.0, 0.0, 0.0)
    score: float = 0.0
    inlier: float = 1.0  # izlemede duvara oturan nokta oranı
    degenerate: bool = False
    weak_dir: float = 0.0
    lost: bool = False
    distance: float = 0.0
    scans: int = 0
    keyframes: int = 0
    loop_error: tuple[float, float] | None = None  # (m, rad): başa dönüş hatası
    loops: int = 0


@dataclass
class ScanSlam:
    source: str = "lidar"
    grid: Grid = field(default_factory=Grid)
    frames: list[Keyframe] = field(default_factory=list)
    state: SlamState = field(default_factory=SlamState)

    def __post_init__(self) -> None:
        self._field: Field | None = None
        self._field_at = (0.0, 0.0)
        self._odom = None
        self._vel = (0.0, 0.0, 0.0)  # son turdaki hareket (robot ekseninde) / sn
        self._t: float | None = None
        self._bad = 0

    # --- her tur -----------------------------------------------------------------------------

    def feed(self, pts: np.ndarray, odom, t: float) -> SlamState:
        """Yeni tarama (robot ekseninde N×2) ve odometri (x, y, yaw; yoksa None)."""
        st = self.state
        pts = thin(np.asarray(pts, dtype=float))
        st.scans += 1
        if self._field is None:
            if len(pts) < 30:
                return st
            self._odom, self._t = odom, t
            self.grid.integrate(st.pose, pts)
            self.grid.integrate(st.pose, pts)  # ilk kare eşik üstünde dolu sayılsın
            self._add_frame(st.pose, pts, t)
            self._refresh_field()
            st.score = 1.0
            return st

        dt = min(max(t - (self._t or t), 1e-3), 1.0)
        has_odom = self.source != "lidar" and odom is not None and self._odom is not None
        if has_odom:
            delta = between(self._odom, odom)
        else:
            delta = tuple(v * dt for v in self._vel)
        guess = compose(st.pose, delta)

        near = pts[np.hypot(pts[:, 0], pts[:, 1]) < MATCH_RANGE]
        m = self._match(near, guess, delta, has_odom, dt)
        st.degenerate, st.weak_dir = m.ratio < DEGENERATE, m.weak_dir
        pose, score = m.pose, m.score
        if score < LOST_SCORE or len(near) < 30:
            self._bad += 1
            st.lost = self._bad >= LOST_LIMIT
            st.score = score
            st.pose = guess if has_odom else st.pose
            self._vel = (0.0, 0.0, 0.0)
            self._odom, self._t = odom, t
            return st
        self._bad = 0
        st.lost = False

        move = between(st.pose, pose)
        self._vel = tuple(0.5 * a + 0.5 * (b / dt) for a, b in zip(self._vel, move, strict=True))
        st.distance += math.hypot(move[0], move[1])
        st.pose, st.score = pose, score
        self._odom, self._t = odom, t

        last = self.frames[-1].pose
        rel = between(last, pose)
        if math.hypot(rel[0], rel[1]) > KEY_DIST or abs(rel[2]) > KEY_YAW:
            self.grid.integrate(pose, pts)
            self._add_frame(pose, pts, t)
            self._refresh_field()
        return st

    def _match(self, pts, guess, delta, has_odom: bool, dt: float) -> Match:
        moved, turned = math.hypot(delta[0], delta[1]), abs(delta[2])
        if has_odom:
            win_xy, win_yaw = 0.05 + 0.3 * moved, math.radians(1.5) + 0.3 * turned
            sigma = (0.02 + 0.10 * moved, 0.02 + 0.10 * moved, math.radians(0.8) + 0.3 * turned)
        else:
            win_xy = min(0.10 + 0.6 * dt, 0.35)
            win_yaw = min(math.radians(3.0) + 1.2 * dt, math.radians(20))
            sigma = (0.4, 0.4, math.radians(10))
        assert self._field is not None
        coarse = pts if len(pts) <= 220 else pts[:: len(pts) // 220 + 1]
        w = balance(*normals(coarse))
        start, _ = search(
            self._field,
            coarse,
            guess,
            win_xy,
            win_yaw,
            RES,
            math.radians(1.5),
            w,
            0.15 if has_odom else 0.03,
        )
        m = refine(self._field, pts, start, guess, sigma)
        if m.ratio < DEGENERATE and has_odom:
            # Düz koridor: LiDAR koridor boyunca ilerlemeyi ayırt edemez. O yöndeki düzeltme
            # gürültüdür; yerine odometri kullanılır. (Odometri yoksa yapılacak bir şey yok:
            # sabit hıza güvenmek duruştan kalkışı hiç görmemek demektir; yalnız uyarılır.)
            u = np.array([math.cos(m.weak_dir), math.sin(m.weak_dir)])
            xy = np.array(m.pose[:2])
            xy = xy + u * float((np.array(guess[:2]) - xy) @ u)
            m.pose = (float(xy[0]), float(xy[1]), m.pose[2])
        return m

    def _add_frame(self, pose, pts, t) -> None:
        self.frames.append(Keyframe(pose, pts, t))
        self.state.keyframes = len(self.frames)

    def _refresh_field(self) -> None:
        self._field = Field.around(self.grid, self.state.pose)

    # --- başa dönüş ve döngü kapatma -----------------------------------------------------------

    def _submap(self, idx: list[int]) -> Field:
        g = Grid(half=6.0)
        for i in idx:
            f = self.frames[i]
            g.integrate(f.pose, f.pts)
            g.integrate(f.pose, f.pts)
        center = np.mean([self.frames[i].pose[:2] for i in idx], axis=0)
        return Field.around(g, center, half=MATCH_RANGE + 4)

    def closure(self, a: int, b: int, window: float = 1.2, yaw: float = math.radians(16)):
        """Kare b, a'nın çevresindeki eski haritaya oturtulur. (a'dan b'ye ölçülen, uyum)."""
        idx = [i for i in range(max(0, a - 4), min(len(self.frames), a + 5)) if abs(i - b) > 8]
        if not idx:
            return None
        sub = self._submap(idx)
        pts = self.frames[b].pts
        pts = pts[np.hypot(pts[:, 0], pts[:, 1]) < MATCH_RANGE]
        if len(pts) < 40:
            return None
        small = pts[:: max(1, len(pts) // 150)]
        guess = self.frames[b].pose
        p, _ = search(sub, small, guess, window, yaw, 0.15, math.radians(2))
        p, _ = search(sub, small, p, 0.15, math.radians(2), RES, math.radians(1))
        m = refine(sub, pts, p, p, (0.3, 0.3, 0.3))
        # Bilgi az, uyum kötü ya da pencerenin kenarına dayandıysa güvenilmez.
        e = between(guess, m.pose)
        if (
            m.score < LOOP_SCORE
            or m.ratio < LOOP_RATIO
            or math.hypot(e[0], e[1]) > 1.2 * window
            or abs(e[2]) > 0.95 * yaw
        ):
            return None
        return between(self.frames[a].pose, m.pose), m.score

    def return_error(self) -> tuple[float, float] | None:
        """Başlangıca dönüldüyse: tahmin ile başlangıç haritası arasındaki fark (m, rad)."""
        if len(self.frames) < MIN_LOOP_GAP + 5 or self.state.distance < 4.0:
            return None
        b = len(self.frames) - 1
        near = [
            i
            for i in range(0, b - MIN_LOOP_GAP)
            if math.hypot(
                self.frames[i].pose[0] - self.frames[b].pose[0],
                self.frames[i].pose[1] - self.frames[b].pose[1],
            )
            < 1.5
            and i < 15
        ]
        if not near:
            return None
        a = min(
            near,
            key=lambda i: math.hypot(
                self.frames[i].pose[0] - self.frames[b].pose[0],
                self.frames[i].pose[1] - self.frames[b].pose[1],
            ),
        )
        c = self.closure(a, b)
        if c is None:
            return None
        e = between(self.frames[b].pose, compose(self.frames[a].pose, c[0]))
        return math.hypot(e[0], e[1]), abs(e[2])

    def finish(self, progress=None) -> SlamState:
        """Döngüleri kapatır, pozları düzeltir, ızgarayı baştan çizer."""
        st = self.state
        n = len(self.frames)
        if n < 3:
            return st
        st.loop_error = self.return_error() or st.loop_error
        tail = between(self.frames[-1].pose, st.pose)  # son kareden sonra alınan yol
        loops = []
        travelled = np.concatenate(
            [
                [0.0],
                np.cumsum(
                    [
                        math.hypot(b.pose[0] - a.pose[0], b.pose[1] - a.pose[1])
                        for a, b in zip(self.frames, self.frames[1:], strict=False)
                    ]
                ),
            ]
        )
        pos = np.array([f.pose[:2] for f in self.frames])
        stride = max(2, n // 60)
        candidates = list(range(MIN_LOOP_GAP, n, stride))
        if n - 1 not in candidates:
            candidates.append(n - 1)
        for k, b in enumerate(candidates):
            if progress:
                progress(0.6 * k / max(1, len(candidates)))
            old = np.arange(0, b - MIN_LOOP_GAP)
            # Tur uzadıkça kayma büyür: arama yarıçapı yolla artar (en çok 2 m).
            reach = np.minimum(0.8 + 0.03 * (travelled[b] - travelled[old]), 2.0)
            d = np.hypot(pos[old, 0] - pos[b, 0], pos[old, 1] - pos[b, 1])
            near = old[(d < reach) & (travelled[b] - travelled[old] > 3.0)]
            if not near.size:
                continue
            a = int(near[np.argmin(d[near])])
            gap = travelled[b] - travelled[a]
            c = self.closure(a, b, window=float(min(0.3 + 0.02 * gap, 1.0)))
            if c is not None:
                loops.append((a, b, c[0]))
        st.loops = len(loops)
        if loops:
            before = [f.pose for f in self.frames]
            poses = optimize(before, loops)
            # Ötekilerle çelişen döngü (benzer koridor) yanlıştır: at ve yeniden çöz.
            good = []
            for a, b, z in loops:
                e = between(z, between(poses[a], poses[b]))
                if math.hypot(e[0], e[1]) < 0.15 and abs(e[2]) < math.radians(3):
                    good.append((a, b, z))
            if len(good) < len(loops):
                poses = optimize(before, good) if good else before
            st.loops = len(good)
            for f, p in zip(self.frames, poses, strict=True):
                f.pose = p
        if progress:
            progress(0.8)
        self.grid = Grid()
        for f in self.frames:
            self.grid.integrate(f.pose, f.pts)
        st.pose = compose(self.frames[-1].pose, tail)
        self._refresh_field()
        if progress:
            progress(1.0)
        return st


def optimize(poses, loops, iters: int = 8) -> list[tuple[float, float, float]]:
    """Poz grafiği (2B): ardışık kareler + döngü ölçümleri. İlk kare sabittir."""
    n = len(poses)
    step = max(1, math.ceil(n / MAX_NODES))
    keep = sorted(set(range(0, n, step)) | {i for a, b, _ in loops for i in (a, b)} | {n - 1})
    at = {k: i for i, k in enumerate(keep)}
    x = np.array([poses[k] for k in keep], dtype=float)
    edges = [
        (i, i + 1, between(poses[keep[i]], poses[keep[i + 1]]), np.array([400.0, 400.0, 1500.0]), 0)
        for i in range(len(keep) - 1)
    ]
    edges += [(at[a], at[b], z, np.array([250.0, 250.0, 800.0]), 1) for a, b, z in loops]
    m = len(keep)
    for _ in range(iters):
        h = np.zeros((3 * m, 3 * m))
        g = np.zeros(3 * m)
        for i, j, z, info, loop in edges:
            pi, pj = x[i], x[j]
            c, s = math.cos(pi[2]), math.sin(pi[2])
            dx, dy = pj[0] - pi[0], pj[1] - pi[1]
            ex = c * dx + s * dy - z[0]
            ey = -s * dx + c * dy - z[1]
            et = wrap_angle(pj[2] - pi[2] - z[2])
            e = np.array([ex, ey, et])
            w = info
            if loop:  # yanlış döngü haritayı bozmasın (Huber)
                q = math.sqrt(float((e * e * info).sum()))
                w = info * min(1.0, 3.0 / max(q, 1e-9))
            ji = np.array([[-c, -s, -s * dx + c * dy], [s, -c, -c * dx - s * dy], [0, 0, -1]])
            jj = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
            wj_i, wj_j = ji.T * w, jj.T * w
            si, sj = slice(3 * i, 3 * i + 3), slice(3 * j, 3 * j + 3)
            h[si, si] += wj_i @ ji
            h[si, sj] += wj_i @ jj
            h[sj, si] += wj_j @ ji
            h[sj, sj] += wj_j @ jj
            g[si] += wj_i @ e
            g[sj] += wj_j @ e
        h[:3, :3] += np.eye(3) * 1e9
        h += np.eye(3 * m) * 1e-6
        d = np.linalg.solve(h, -g).reshape(m, 3)
        x += d
        if np.abs(d).max() < 1e-4:
            break
    # ayıklanan kareler: en yakın önceki düğümle birlikte taşınır
    out = []
    for k in range(n):
        i = int(np.searchsorted(keep, k, side="right") - 1)
        base = tuple(x[i])
        out.append(compose(base, between(poses[keep[i]], poses[k])))
    return [(float(a), float(b), float(wrap_angle(c))) for a, b, c in out]


# --- bütün haritada hızlı arama (dal-ve-sınır) ve görünürlüğe duyarlı kabul --------------------

BNB_LEVELS = 6  # en üst düzey kare: 2^6 hücre = 3,2 m
BNB_YAW_STEP = math.radians(1.5)
BNB_RANGE = 8.0  # bütün haritada aramada bu uzaklığa kadarki noktalar (açı adımı küçük kalsın)
BNB_POINTS = 140
BNB_MARGIN = 0.10  # en iyiden bu kadar düşük adaylar da toplanır (benzer yer var mı?)
BNB_MAX_NODES = 60_000
INLIER_FIELD = math.exp(-0.5 * (0.10 / FIELD_SIGMA) ** 2)  # duvara 10 cm'den yakın
CMD_SIGMA = 0.08  # enkodersiz izlemede sürüş hızından tahminin güveni (m)
TRACK_INLIER = 0.35  # izlemede noktaların bu kadarı duvara oturuyorsa tarama kötü sayılmaz


class Pyramid:
    """Eşleştirme alanının en büyük-havuz piramidi (Cartographer, Hess vd. 2016). Düzey h'de bir
    hücre, sağ-üstündeki 2^h × 2^h pencerenin en büyük değerini tutar: o karenin içindeki hiçbir
    konum bu değerden iyi uyamaz (üst sınır). Kenar dışı sıfır; robotun durabileceği yer (boş
    hücre) aynı biçimde "pencerede boş hücre var mı" olarak tutulur."""

    def __init__(self, field: np.ndarray, free: np.ndarray, pad: int) -> None:
        self.pad = pad
        f = np.pad(field.astype(np.float32), pad)
        g = np.pad(free, pad)
        self.f, self.free = [f], [g]
        for h in range(1, BNB_LEVELS + 1):
            s = 2 ** (h - 1)
            f2, g2 = f.copy(), g.copy()
            f2[:, :-s] = np.maximum(f[:, :-s], f[:, s:])
            g2[:, :-s] = g[:, :-s] | g[:, s:]
            f, g = f2.copy(), g2.copy()
            f[:-s] = np.maximum(f2[:-s], f2[s:])
            g[:-s] = g2[:-s] | g2[s:]
            self.f.append(f)
            self.free.append(g)


def visibility(occ: np.ndarray, origin: np.ndarray, field: Field, pts: np.ndarray, pose) -> dict:
    """Bir konumun taramayla tutarlılığı, ışın ışın (olasılıksal ışın modelinin sade hâli):
    `inlier` haritadaki bir yüzeye 10 cm'den yakın biten, `short` haritadaki yüzeyden önce biten
    (yeni eşya, insan: hoş görülür), `through` haritadaki bir duvarın içinden geçip öteye uzanan
    ışınların oranı. Yanlış yerde ışınlar duvarlardan geçer; değişmiş odada yalnız kısa kalır.
    `vis`: kısa kalanlar dışarıda tutulunca uyum; `spread`: oturan ışınların açısal yayılımı."""
    n = len(pts)
    if n == 0:
        return {"inlier": 0.0, "short": 0.0, "through": 1.0, "vis": 0.0, "spread": 0.0, "mix": 0.0}
    r = rot(pose[2])
    world = pts @ r.T + np.asarray(pose[:2])
    dist = np.hypot(pts[:, 0], pts[:, 1])
    inl = field.nearest(world) >= INLIER_FIELD
    dirs = (world - np.asarray(pose[:2])) / np.maximum(dist, 1e-6)[:, None]
    ts = np.arange(0.15, float(dist.max()) + 1.0, RES)
    ray = np.asarray(pose[:2])[None, None, :] + ts[None, :, None] * dirs[:, None, :]
    c = np.floor((ray - origin) / RES).astype(np.int64)
    h, w = occ.shape
    ok = (c[..., 0] >= 0) & (c[..., 1] >= 0) & (c[..., 0] < w) & (c[..., 1] < h)
    hit = np.zeros(ok.shape, dtype=bool)
    hit[ok] = occ[c[..., 1][ok], c[..., 0][ok]]
    hit &= ts[None, :] <= (dist + 1.0)[:, None]
    first = np.where(hit.any(axis=1), ts[np.argmax(hit, axis=1)], np.inf)
    through = ~inl & (first < dist - 0.25)
    short = ~inl & ~through & (dist < first - 0.20)
    k = float(n)
    seen = inl.sum() + through.sum() + (n - inl.sum() - through.sum() - short.sum())
    spread = 0.0
    if inl.sum() >= 3:
        b = np.sort(np.arctan2(dirs[inl, 1], dirs[inl, 0]))
        gaps = np.diff(np.concatenate([b, b[:1] + 2 * math.pi]))
        spread = float(2 * math.pi - gaps.max())
    return {
        "inlier": inl.sum() / k,
        "short": short.sum() / k,
        "through": through.sum() / k,
        "vis": float(inl.sum() / max(seen, 1)),
        "spread": spread,
        # kısa kalanlara düşük taban puan: değişmiş odada doğru yer, boş yerden öne geçsin
        "mix": float((inl.sum() + 0.3 * short.sum()) / k),
    }


class Tracker:
    """Kayıtlı haritada konum: harita değişmez, yalnız robotun yeri izlenir.

    `occ`: dolu hücreler (satır 0 en küçük y), `free`: boş hücreler, `origin`: sol alt köşe (m).
    """

    def __init__(self, occ: np.ndarray, free: np.ndarray, origin) -> None:
        self.occ, self.free = occ, free
        self.origin = np.asarray(origin, dtype=float)
        self.field = Field(occ, self.origin)
        self.state = SlamState()
        self._odom = None
        self._vel = (0.0, 0.0, 0.0)
        self._t: float | None = None
        self._bad = 0
        # İzlerken noktalar Cauchy ağırlığıyla tartılır (K-021): haritada olmayan yeni koli ya da
        # insan konumu kendine çekmez. Simülasyonda en kötü hata 5–6 cm → ~4 cm.
        self.robust = True

    def locate(
        self, pts: np.ndarray, guess=None, reach: float = 1.0, strict: bool = False
    ) -> tuple[bool, str]:
        """Robotun yerini bulur. `guess` verilirse çevresinde, yoksa bütün haritada arar
        (dal-ve-sınır). (bulundu mu, açıklama). Kabul ham uyum yüzdesine değil ışın ışın
        tutarlılığa dayanır (`visibility`): değişmiş odada kısa kalan ışınlar hoş görülür, duvarın
        içinden geçen ışın yanlış yer sayılır. Birbirine benzeyen iki yer ayırt edilemiyorsa
        bulunmadı sayılır. `strict`: robotun bu haritada olduğu bilinmiyor ("hangi haritada?")."""
        pts = thin(np.asarray(pts, dtype=float))
        near = pts[np.hypot(pts[:, 0], pts[:, 1]) < MATCH_RANGE]
        if len(near) < 40:
            return False, "LiDAR yeterince nokta görmüyor"
        small = near[:: max(1, len(near) // 120)]
        w = balance(*normals(small))
        w = w / w.sum()
        if guess is None:
            cands = self._bnb(near)
            if not cands:
                return False, "Tarama haritanın hiçbir yerine uymuyor"
        else:
            cands = self._around(small, w, guess, reach)
        found: list[tuple[Match, dict]] = []
        for _, x, y, a in cands:
            p, _ = search(
                self.field, small, (x, y, a), 0.15, math.radians(5), RES, math.radians(2.5), w
            )
            m = refine(self.field, near, p, p, (0.3, 0.3, 0.2))
            if any(math.hypot(*between(f[0].pose, m.pose)[:2]) < 0.4 for f in found):
                continue
            found.append((m, visibility(self.occ, self.origin, self.field, near, m.pose)))
            if len(found) >= 6:
                break
        found.sort(key=lambda f: -f[1]["mix"])
        top, vis = found[0]
        self.best_score = top.score  # bulunamasa da operatöre söylenir
        self.last_check = vis
        uyum = f"uyum %{vis['vis'] * 100:.0f}, duvardan geçen ışın %{vis['through'] * 100:.0f}"
        if guess is not None:
            # gösterilen yer: ortalama yakınlık ya da ışın ışın tutarlılık yeterliyse
            ok = vis["through"] <= 0.20 and (
                top.score >= 0.50 or (vis["vis"] >= 0.65 and vis["inlier"] >= 0.35)
            )
        elif strict:
            ok = top.score >= 0.75 and vis["through"] <= 0.10 and vis["vis"] >= 0.80
        else:
            ok = (
                vis["vis"] >= 0.72
                and vis["inlier"] >= 0.35
                and vis["through"] <= 0.15
                and vis["spread"] >= math.radians(120)
            )
        if not ok:
            return False, f"Tarama haritaya uymuyor ({uyum}): ortam çok değişmiş olabilir"
        if guess is None and len(found) > 1:
            second = found[1][1]["mix"]
            if second > vis["mix"] - (0.06 if strict else 0.08):
                return False, "Haritada birbirine benzeyen yerler var; robotun yerini gösterin"
        self.state = SlamState(pose=top.pose, score=top.score)
        self._odom = self._t = None
        self._vel = (0.0, 0.0, 0.0)
        self._bad = 0
        return True, f"Konum bulundu ({uyum})"

    def _around(self, small, w, guess, reach) -> list[tuple[float, float, float, float]]:
        """Gösterilen yerin çevresinde kaba arama: (puan, x, y, yaw) adayları, iyiden kötüye."""
        off = np.arange(-reach, reach + 1e-6, 0.2)
        ox, oy = np.meshgrid(off, off)
        places = np.array(guess[:2]) + np.column_stack([ox.ravel(), oy.ravel()])
        turn = 40 if reach <= 1.0 else 90  # gösterilen yön de kaba olabilir
        yaws = guess[2] + np.radians(np.arange(-turn, turn + 1, 5))
        scored = []
        for a in yaws:
            world = small @ rot(float(a)).T
            v = self.field.nearest(world[None] + places[:, None, :]) @ w
            for j in np.argsort(v)[-3:]:
                scored.append((float(v[j]), float(places[j, 0]), float(places[j, 1]), float(a)))
        scored.sort(reverse=True)
        return scored[:40]

    def _bnb(self, pts: np.ndarray) -> list[tuple[float, float, float, float]]:
        """Bütün haritada dal-ve-sınır araması (Cartographer). En iyi aday ve ondan en çok
        BNB_MARGIN düşük adaylar: (puan, x, y, yaw), iyiden kötüye. Üst sınırı bunların altında
        kalan karelerin içine hiç bakılmaz; kaba ızgara taramasından onlarca kat az iş."""
        pyr = getattr(self, "_pyr", None)
        if pyr is None:
            pad = math.ceil(BNB_RANGE / RES) + 2**BNB_LEVELS + 2
            pyr = self._pyr = Pyramid(self.field.f, self.free, pad)
        pad = pyr.pad
        p = pts[np.hypot(pts[:, 0], pts[:, 1]) < BNB_RANGE]
        if len(p) < 30:
            p = pts[np.argsort(np.hypot(pts[:, 0], pts[:, 1]))[:200]]
        p = p[:: max(1, len(p) // BNB_POINTS)]
        w = balance(*normals(p))
        w = (w / w.sum()).astype(np.float32)
        yaws = np.arange(0.0, 2 * math.pi, BNB_YAW_STEP)
        c, s = np.cos(yaws)[:, None], np.sin(yaws)[:, None]
        bx = np.floor((c * p[:, 0] - s * p[:, 1]) / RES).astype(np.int64) + pad
        by = np.floor((s * p[:, 0] + c * p[:, 1]) / RES).astype(np.int64) + pad
        h, wd = self.free.shape
        top = 2**BNB_LEVELS
        gx, gy = np.meshgrid(np.arange(0, wd, top), np.arange(0, h, top))
        gx, gy = gx.ravel(), gy.ravel()
        keep = pyr.free[BNB_LEVELS][gy + pad, gx + pad]
        gx, gy = gx[keep], gy[keep]
        floor = 0.30  # bundan kötü uyan yere bakılmaz bile
        heap: list = []
        f = pyr.f[BNB_LEVELS]
        for ai in range(len(yaws)):
            sc = f[by[ai][None, :] + gy[:, None], bx[ai][None, :] + gx[:, None]] @ w
            heap += [
                (-float(sc[j]), BNB_LEVELS, ai, int(gx[j]), int(gy[j]))
                for j in np.flatnonzero(sc > floor)
            ]
        heapq.heapify(heap)
        best, leaves, nodes = 0.0, [], 0
        while heap and nodes < BNB_MAX_NODES and len(leaves) < 400:
            nb, lv, ai, cx, cy = heapq.heappop(heap)
            if -nb < max(floor, best - BNB_MARGIN):
                break  # kalanların hepsi daha kötü (en iyi önce çıkar)
            if lv == 0:
                leaves.append((-nb, cx, cy, ai))
                best = max(best, -nb)
                continue
            lv -= 1
            d = 2**lv
            ch = np.array([(cx, cy), (cx + d, cy), (cx, cy + d), (cx + d, cy + d)])
            ch = ch[pyr.free[lv][ch[:, 1] + pad, ch[:, 0] + pad]]
            if not len(ch):
                continue
            sc = pyr.f[lv][by[ai][None, :] + ch[:, 1, None], bx[ai][None, :] + ch[:, 0, None]] @ w
            nodes += len(ch)
            limit = max(floor, best - BNB_MARGIN)
            for k in np.flatnonzero(sc >= limit):
                heapq.heappush(heap, (-float(sc[k]), lv, ai, int(ch[k, 0]), int(ch[k, 1])))
        self.bnb_nodes = nodes
        ox, oy = self.origin
        return sorted(
            ((sc, ox + cx * RES, oy + cy * RES, float(yaws[ai])) for sc, cx, cy, ai in leaves),
            reverse=True,
        )

    def feed(self, pts: np.ndarray, odom, t: float, cmd=None) -> SlamState:
        """`cmd`: enkoder yokken sürüş katmanının o anki hızı (v m/sn, w rad/sn). İleri hareket
        bundan tahmin edilir: uzun düz koridorda LiDAR koridor boyunca ne kadar gidildiğini
        ayırt edemez, yalnız önceki eşleşmelerden tahmin edilen hız orada sıfıra iner ve konum
        geride kalır. Dönüş hızı kullanılmaz (kızaklı teker istenenden çok yavaş döner)."""
        st = self.state
        pts = thin(np.asarray(pts, dtype=float), MATCH_RANGE)
        st.scans += 1
        dt = 0.1 if self._t is None else min(max(t - self._t, 1e-3), 1.0)
        has_odom = odom is not None and self._odom is not None
        if has_odom:
            delta = between(self._odom, odom)
        elif cmd is not None:
            delta = (float(cmd[0]) * dt, 0.0, self._vel[2] * dt)
        else:
            delta = tuple(v * dt for v in self._vel)
        guess = compose(st.pose, delta)
        self._odom, self._t = odom, t
        if len(pts) < 30:
            self._bad += 1
            st.lost = self._bad >= LOST_LIMIT
            st.pose = guess  # robot durmadı: son hızla ilerlet
            self._vel = tuple(0.8 * v for v in self._vel)
            return st
        moved, turned = math.hypot(delta[0], delta[1]), abs(delta[2])
        if has_odom:
            win = (0.05 + 0.3 * moved, math.radians(2) + 0.3 * turned)
            sigma = (0.03 + 0.1 * moved, 0.03 + 0.1 * moved, math.radians(1) + 0.3 * turned)
        else:
            win = (min(0.10 + 0.6 * dt, 0.35), min(math.radians(3) + 1.2 * dt, math.radians(20)))
            # Sürüş hızı biliniyorsa tahmine daha çok güvenilir: düz koridorda LiDAR'ın
            # göremediği yönü o tutar; köşeli yerde taramanın bilgisi yine baskındır.
            sigma = (
                (CMD_SIGMA, CMD_SIGMA, math.radians(10))
                if cmd is not None
                else (0.4, 0.4, math.radians(10))
            )
        coarse = pts if len(pts) <= 200 else pts[:: len(pts) // 200 + 1]
        w = balance(*normals(coarse))
        start, _ = search(self.field, coarse, guess, *win, RES, math.radians(1.5), w, 0.05)
        m = refine(self.field, pts, start, guess, sigma, robust=self.robust)
        st.degenerate, st.weak_dir = m.ratio < DEGENERATE, m.weak_dir
        # Kötü tarama: ortalama yakınlık düşük VE noktaların çoğu hiçbir duvara oturmuyor.
        # Duvarları kalın / birkaç cm kaymış çizilmiş haritada ya da değişmiş odada ortalama
        # düşer ama noktalar yine duvarlara oturur; o eşleşme doğrudur (30 Kasım, robotta
        # sürerken sık "konum kayboldu").
        inl = float(
            (
                self.field.nearest(pts @ rot(m.pose[2]).T + np.asarray(m.pose[:2])) >= INLIER_FIELD
            ).mean()
        )
        st.inlier = inl
        if m.score < LOST_SCORE and inl < TRACK_INLIER:
            self._bad += 1
            st.lost = self._bad >= LOST_LIMIT
            st.score = m.score
            # Robot durmadı: yer son hızla ilerletilir (sıfırlanırsa sonraki taramalar eski
            # yerde aranır ve tek kötü tarama zincirleme kayba döner). Hız yavaşça söner.
            st.pose = guess
            self._vel = tuple(0.8 * v for v in self._vel)
            return st
        self._bad = 0
        st.lost = False
        move = between(st.pose, m.pose)
        self._vel = tuple(0.5 * a + 0.5 * (b / dt) for a, b in zip(self._vel, move, strict=True))
        st.distance += math.hypot(move[0], move[1])
        st.pose, st.score = m.pose, m.score
        return st
