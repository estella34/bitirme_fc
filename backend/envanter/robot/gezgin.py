"""Haritada otonom gidiş: seçilen noktaya yol bulur, izler, engelin çevresinden dolanır.

Konum `Haritaci`nın izlediği kayıtlı haritadan gelir. Yol, 10 cm'lik ızgarada A* ile bulunur;
duvarlara yaklaşmak pahalıdır. Yol saniyede bir yeniden hesaplanır: haritada olmayan ve bir
süredir aynı yerde duran engel (kutu, duran insan) yola katılır. Yeni beliren engelde (yürüyen
insan) robot önce yavaşlar ve bekler; engel koruması (`safety`) bundan bağımsız çalışır ve bu
modülün verdiği hızı her zaman kısabilir.

Yerinde dönüş: gövdenin dönerken gerçekten süpüreceği alana bakılır (yalnız gereken açı kadar),
kısa yön kapalıysa uzun yön denenir. İkisi de kapalıysa robot 10–20 cm ileri ya da geri kıpırdayıp
oradan döner ("kıpırdama"); geri yalnız LiDAR arkayı görüyorsa ve arka boşsa gidilir.

Hassas yaklaşma (varışta yön istenen hedeflerde, ör. başlangıca dönüş): robot önce hedefin
50 cm gerisine (hedef yönünde) gider ve yönünü oturtur, son yarım metreyi yavaş ve düz, yan
sapmayı düzelterek gider, yönü 1,5° içine getirir, durup farkı ölçer. Fark 2 cm'den büyükse bir
kez yeniden yaklaşır. Gerisi kapalıysa (duvar) daha kısa yaklaşma denenir ya da doğrudan gidilir.

Raflar: depo düzenindeki raflar haritaya yerleştirilmişse rafın gövdesi (+ `RACK_MARGIN`) haritada
duvar gibi sayılır. LiDAR yalnız tek yükseklikte görür; rafın üst katlarından taşan koli ya da
kiriş görülmese de robot rafa bu paydan fazla yaklaşmaz.

Harita değişiklikleri (`degisim`): yol, kayıtlı harita ile robotun dolaşırken öğrendiklerinin
birleşiminde aranır (kaldırılmış sandalyenin yerinden geçilir, sonradan konan koli dolanılır). Bu
katman değiştikçe yol ızgarası yenilenir.

Ulaşılamayan hedef (operatörün seçtiği, `near`): hedefe yol yoksa robot ulaşabildiği en uygun
bakış noktasına gider. Bu nokta hedefe 0,55–1,8 m uzaklıktadır (en iyisi ~0,9 m: RealSense'in
net gördüğü yer). Hedefle arasından kilitli duvar ya da raf geçen nokta seçilmez: rafın öbür
koridoruna gidip bakmasın. Orada hedefe döner ve 6 sn bakar. Bu sürede değişiklik katmanı o
şeritte daha kolay boşaltır (3 sn temiz görülmesi yeter). Yol açılırsa asıl hedefe devam edilir.
Önünde hareketli engel varsa 20 sn beklenir. Aksi hâlde nedeni söylenerek durulur (`code`).
Hedef duvarın ya da rafın içindeyse beklenmez, hedefe dönülüp hemen söylenir. Yolda giderken
asıl hedefe yol 3 sn açık kalırsa beklemeden ona geçilir.

Durur ve bırakır: operatör sürüşü devralınca, acil duruşta, konum kaybolunca, LiDAR ya da derinlik
kamerası verisi kesilince, yol uzun süre kapalı kalınca.
"""

from __future__ import annotations

import heapq
import logging
import math
import threading
import time
from dataclasses import dataclass, field
from itertools import pairwise

import numpy as np

from .hizalama import box_mask
from .kinematics import wrap_angle
from .slam import RES, rot

log = logging.getLogger("depogoz.gezgin")

CELL = 0.10  # yol ızgarası (m)
PAD = 0.07  # gövdenin yarı genişliğine eklenen pay
SOFT = 0.35  # bu kadar daha açıkta kalmak tercih edilir
V_MAX = 0.30  # ayar daha büyük olsa da haritada en çok bu hız (ISO 3691-4 kısıtlı hız)
LOOKAHEAD = 0.5
GOAL_TOL = 0.12
YAW_TOL = math.radians(4)
TURN_IN_PLACE = math.radians(38)
REPLAN_S = 1.0
SETTLE_S = 2.0  # engel bu kadar aynı yerde durursa yola katılır
LIDAR_KEEP_S, DEPTH_KEEP_S = 2.5, 8.0
LOW_Z, LOW_KEEP_S = (
    0.50,
    60.0,
)  # LiDAR düzleminin altındaki engel: yalnız kamera görür, uzun hatırla
# Yerinde dönmesi bu kadar süre istenip neredeyse hiç dönmediyse takılmış (görülmeyen engele
# değmiş) sayılır. İstenen hıza göre değil mutlak açıya göre: sürüş katmanı dönüşü ayardaki
# en yüksek hıza kısar ve yavaş artırır, kızaklı teker de istenenden yavaş döner (30 Kasım: açık
# alanda "takıldı" yanlış alarmı).
STALL_S = 2.0
STALL_MIN = math.radians(6)
WAIT_S = 30.0  # yol kapalıysa bu kadar beklenir
CLEAR_AFTER_S = 3.0  # yol bu kadar kapalı kalınca geçici engeller silinip yeniden denenir
CLEAR_MAX = 2  # bir hedefte en çok bu kadar (gerçek engel sensörlerle hemen yeniden görülür)
STUCK_S = 20.0
# Salınım (osilasyon): önü kapalıyken yerinde dönüş bu açıda başlar (TURN_IN_PLACE yerine), hedefe
# bu kadar yakında önü bu süre kapalı kalan robot varmış sayılır (hassas varış dışında).
TURN_BLOCKED = math.radians(25)
BLOCKED_TOL, BLOCKED_TOL_S = 0.30, 2.0
# Son SWING_S içinde SWING_M'den az yer değiştirip en az SWING_N kez yön değiştiren (her biri
# SWING_MIN'den büyük dönüş) robot salınıyordur: hedef bırakılır.
SWING_S, SWING_M, SWING_N, SWING_MIN = 15.0, 0.25, 5, math.radians(8)
LOST_S = 8.0
POSE_STALE_S = 0.8
NEW_OBSTACLE_M = 0.25  # haritadaki yüzeye bundan uzak nokta "yeni engel"
OWN_M = 0.03  # gövdenin bu kadar yakınındaki nokta robotun kendisi sayılır (direk, tampon)
SWEEP_M = 0.04  # dönerken gövdeyle engel arasında kalması gereken pay
SWEEP_STEP = math.radians(4)
SHUFFLE_STEPS = (0.10, 0.20)  # dönebilmek için denenecek ileri / geri kıpırdama (m)
SHUFFLE_V = 0.08
SHUFFLE_CLEAR = 0.40  # kıpırdanan yönde ayrıca boş kalmalı (engel korumasının durma mesafesi)
SHUFFLE_S = 6.0
SHUFFLE_MAX = 4  # bir hedefte en çok bu kadar kıpırdama (gidip gelmesin)
STAGE_DISTS = (0.50, 0.35, 0.25)  # hassas yaklaşmanın başladığı nokta: hedefin bu kadar gerisi
FINE_TOL = 0.02  # hassas varışta kabul edilen konum farkı (m)
FINE_YAW = math.radians(1.5)
FINE_V, FINE_V_MIN = 0.07, 0.035
FINE_LAT_GAIN = 3.0  # yan sapmada çizgiye dönme açısı: atan(k · sapma)
FINE_SETTLE_S = 0.6  # ölçmeden önce bekleme; konum bu sürede ortalanır
FINE_RETRIES = 1
FINE_PHASE_S = 25.0  # bir hassas adım bundan uzun sürerse bırakılır (ölçülür)
RACK_MARGIN = 0.10  # haritaya yerleştirilen rafın gövdesine eklenen yasak pay (m)
NEAR_MIN, NEAR_MAX, NEAR_BEST = 0.55, 1.80, 0.90  # bakış noktasının hedefe uzaklığı (m)
NEAR_YAW = math.radians(10)
NEAR_LOS_PENALTY = 5.0  # hedefle arasından duvar / raf geçen bakış noktası
# Bakış noktası yalnız bakmak için: engel koruması daha yaklaştırmıyorsa bu kadar yakını yeter
# (30 Kasım sim: raf içindeki hedefte koruma robotu noktanın 30 cm önünde durdurdu).
NEAR_CLOSE = 0.50
# Bakış noktasında hedefe bu kadar bakılır: 3 sn temiz görülen yer değişiklik katmanında boşalır,
# yol ızgarası en geç 1 sn'de yenilenir (rapordaki 4 sn + yolun yeniden hesaplanması).
INSPECT_S = 6.0
OPEN_S = 3.0  # yolda giderken asıl hedefe yol bu kadar açık kalınca ona geçilir
OPEN_INSPECT_S = 1.5  # bakarken: bir sonraki yeniden planda da açıksa
MOVING_WAIT_S = 20.0  # önde hareketli engel varsa en çok bu kadar beklenir


class GezginError(RuntimeError):
    """İstek şu an yerine getirilemiyor (API 409 döner)."""


@dataclass
class Plan:
    path: list[tuple[float, float]]
    length: float
    near: tuple[float, float] | None = None  # hedefe yol yok: gidilecek bakış noktası
    why: str = ""  # neden yol yok


class Costmap:
    """Yol ızgarası: haritadan sabit engeller + algılanan geçici engeller."""

    def __init__(
        self,
        occ: np.ndarray,
        free: np.ndarray,
        origin,
        half_width: float,
        keepout=(),
        locked: np.ndarray | None = None,
    ) -> None:
        self.origin = np.asarray(origin, dtype=float)
        self._k = k = round(CELL / RES)
        self.h, self.w = h, w = (occ.shape[0] + k - 1) // k, (occ.shape[1] + k - 1) // k
        self.racks = self._boxes(keepout)
        self.hard = half_width + PAD
        self.set_map(occ, free, locked)
        self.first = np.full((h, w), -1e9)  # engelin ilk / son görüldüğü an
        self.last = np.full((h, w), -1e9)
        self.keep = np.zeros((h, w))

    def _down(self, a: np.ndarray) -> np.ndarray:
        k, h, w = self._k, self.h, self.w
        pad = ((0, h * k - a.shape[0]), (0, w * k - a.shape[1]))
        return np.pad(a, pad).reshape(h, k, w, k).any(axis=(1, 3))

    def set_map(self, occ: np.ndarray, free: np.ndarray, locked: np.ndarray | None = None) -> None:
        """Sabit katman (5 cm'lik harita → 10 cm). Harita değişiklik katmanı değişince yenilenir;
        algılanan geçici engeller korunur. `locked`: değişmez yapılar (duvar), bakış noktasını
        seçerken arada duvar var mı diye bakılır."""
        o, f = self._down(occ), self._down(free)
        o = o | self.racks  # raf gövdesi duvar sayılır (yanındaki nokta "yeni engel" değil)
        self.near_wall = self._distance(o, 0.6)  # yeni engel ayıklamak için
        self.walls = o
        self.unknown = ~f & ~o
        self.anchor = (self._down(locked) if locked is not None else o) | self.racks
        self.static = o | ~f  # bilinmeyen yere girilmez

    def _boxes(self, keepout) -> np.ndarray:
        return box_mask((self.h, self.w), self.origin, CELL, keepout, RACK_MARGIN)

    def _distance(self, mask: np.ndarray, reach: float) -> np.ndarray:
        n = math.ceil(reach / CELL)
        out = np.full(mask.shape, reach + CELL)
        out[mask] = 0.0
        for dy in range(-n, n + 1):
            for dx in range(-n, n + 1):
                d = math.hypot(dx, dy) * CELL
                if d == 0 or d > reach:
                    continue
                src = mask[
                    max(0, -dy) : mask.shape[0] - max(0, dy),
                    max(0, -dx) : mask.shape[1] - max(0, dx),
                ]
                dst = out[
                    max(0, dy) : mask.shape[0] - max(0, -dy),
                    max(0, dx) : mask.shape[1] - max(0, -dx),
                ]
                np.minimum(dst, np.where(src, d, dst), out=dst)
        return out

    def cell(self, xy) -> tuple[int, int]:
        c = np.floor((np.asarray(xy) - self.origin) / CELL).astype(int)
        return int(c[1]), int(c[0])

    def center(self, r: int, c: int) -> tuple[float, float]:
        return (
            float(self.origin[0] + (c + 0.5) * CELL),
            float(self.origin[1] + (r + 0.5) * CELL),
        )

    def observe(self, world: np.ndarray, now: float, keep: float, min_hits: int = 1) -> None:
        """Dünya eksenindeki noktalardan haritada olmayanları engel olarak işaretler. Bir hücreye
        bu taramada `min_hits`'ten az nokta düşmüş ve yanında başka dolu hücre yoksa sayılmaz
        (tek noktalık yansıma, toz)."""
        if not len(world):
            return
        c = np.floor((world - self.origin) / CELL).astype(int)
        ok = (c[:, 0] >= 0) & (c[:, 1] >= 0) & (c[:, 0] < self.w) & (c[:, 1] < self.h)
        c, hits = np.unique(c[ok], axis=0, return_counts=True)
        if min_hits > 1 and len(c):
            have = {(int(x), int(y)) for x, y in c}
            lone = np.array(
                [
                    not any(
                        (x + i, y + j) in have for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j
                    )
                    for x, y in c
                ],
                dtype=bool,
            )
            c = c[(hits >= min_hits) | ~lone]
        if not len(c):
            return
        r, k = c[:, 1], c[:, 0]
        new = self.near_wall[r, k] > NEW_OBSTACLE_M
        r, k = r[new], k[new]
        again = now - self.last[r, k] < 1.0
        self.first[r, k] = np.where(again, self.first[r, k], now)
        self.last[r, k] = now
        self.keep[r, k] = np.maximum(keep, np.where(again, self.keep[r, k], 0.0))

    def dynamic(self, now: float, settled: bool = True) -> np.ndarray:
        alive = now - self.last < self.keep
        return alive & (self.last - self.first >= SETTLE_S) if settled else alive

    def clear(self, now: float, recent: float = 0.6) -> int:
        """Şu an görülmeyen geçici engelleri unutur (Nav2'nin "maliyet haritasını temizle"
        kurtarmasının güvenli hâli): son `recent` saniyede yeniden görülen engel kalır, haritadaki
        duvarlar kalır. Kaldırılan eşya ya da derinlik kamerasının eski hafızası silinir.
        Silinen hücre sayısı."""
        stale = (now - self.last > recent) & (now - self.last < self.keep)
        self.first[stale] = self.last[stale] = -1e9
        self.keep[stale] = 0.0
        return int(stale.sum())

    def seen(
        self, now: float, center, reach: float = 6.0, limit: int = 400, settled: bool = True
    ) -> list:
        """Yola katılmış geçici engel hücrelerinin ortaları (arayüzde göstermek, dönüş
        kontrolü). `settled` False: yeni görülenler de."""
        r, c = np.nonzero(self.dynamic(now, settled))
        if not len(r):
            return []
        xy = np.column_stack([self.origin[0] + (c + 0.5) * CELL, self.origin[1] + (r + 0.5) * CELL])
        xy = xy[np.hypot(xy[:, 0] - center[0], xy[:, 1] - center[1]) < reach][:limit]
        return np.round(xy, 2).tolist()

    def costs(self, now: float, dynamic: bool = True) -> tuple[np.ndarray, np.ndarray]:
        """(girilemez, ek maliyet). `dynamic` False: yalnız haritadaki duvarlar."""
        block = self.static | self.dynamic(now) if dynamic else self.static
        d = self._distance(block, self.hard + SOFT)
        soft = np.clip((self.hard + SOFT - d) / SOFT, 0.0, 1.0)
        return d < self.hard, soft * soft * 6.0


def astar(blocked: np.ndarray, extra: np.ndarray, start, goal) -> list[tuple[int, int]] | None:
    h, w = blocked.shape
    moves = [(dy, dx, math.hypot(dy, dx)) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]
    g = {start: 0.0}
    parent: dict = {}
    heap = [(0.0, start)]
    done = set()
    while heap:
        _, cur = heapq.heappop(heap)
        if cur in done:
            continue
        if cur == goal:
            out = [cur]
            while cur in parent:
                cur = parent[cur]
                out.append(cur)
            return out[::-1]
        done.add(cur)
        base = g[cur]
        for dy, dx, d in moves:
            r, c = cur[0] + dy, cur[1] + dx
            if r < 0 or c < 0 or r >= h or c >= w or blocked[r, c]:
                continue
            if dy and dx and (blocked[cur[0], c] or blocked[r, cur[1]]):
                continue  # köşeden kesme
            ng = base + d * (1.0 + float(extra[r, c]))
            nxt = (r, c)
            if ng < g.get(nxt, math.inf):
                g[nxt] = ng
                parent[nxt] = cur
                f = ng + math.hypot(r - goal[0], c - goal[1])
                heapq.heappush(heap, (f, nxt))
    return None


def _inside(cm: Costmap, p) -> bool:
    return 0 <= p[0] < cm.h and 0 <= p[1] < cm.w


def _blocked(cm: Costmap, s, now: float, dynamic: bool = True):
    """(girilemez, ek maliyet) robotun `s` hücresinden çıkabileceği biçimde: robot duvara yakın
    duruyorsa çevresinde yalnız gerçek engel sayılır."""
    blocked, extra = cm.costs(now, dynamic)
    n = math.ceil(0.45 / CELL)
    rr, cc = np.ogrid[: cm.h, : cm.w]
    around = (rr - s[0]) ** 2 + (cc - s[1]) ** 2 <= n * n
    real = cm.static | cm.dynamic(now) if dynamic else cm.static
    blocked = np.where(around, real, blocked)
    blocked[s] = False
    return blocked, extra


def make_plan(cm: Costmap, start, goal, now: float, dynamic: bool = True) -> Plan | None:
    s, t = cm.cell(start), cm.cell(goal)
    if not (_inside(cm, s) and _inside(cm, t)):
        return None
    blocked, extra = _blocked(cm, s, now, dynamic)
    if blocked[t]:
        return None
    cells = astar(blocked, extra, s, t)
    if cells is None:
        return None
    # Kısaltma: araları açık olan uzak noktaya düz git (dar ve pahalı yerden geçmeden).
    tight = blocked | (extra > 2.5)

    def clear(a, b) -> bool:
        m = int(max(abs(a[0] - b[0]), abs(a[1] - b[1]), 1) * 2)
        y = np.linspace(a[0], b[0], m + 1).round().astype(int)
        x = np.linspace(a[1], b[1], m + 1).round().astype(int)
        return not tight[y, x].any()

    keep = [cells[0]]
    i = 0
    while i < len(cells) - 1:
        j = min(len(cells) - 1, i + 60)
        while j > i + 1 and not clear(cells[i], cells[j]):
            j -= 1
        keep.append(cells[j])
        i = j
    pts = [tuple(start), *[cm.center(*c) for c in keep[1:-1]], tuple(goal)]
    path: list[tuple[float, float]] = [pts[0]]
    total = 0.0
    for a, b in pairwise(pts):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        total += d
        k = max(1, int(d / 0.1))
        path += [
            (a[0] + (b[0] - a[0]) * q / k, a[1] + (b[1] - a[1]) * q / k) for q in range(1, k + 1)
        ]
    return Plan(path, total)


def blocked_reason(cm: Costmap, start, goal, now: float) -> str:
    """Yol neden kapalı? Operatöre gösterilen açıklama."""
    if make_plan(cm, start, goal, now, dynamic=False) is None:
        return "Haritada bu hedefe yol yok"
    t = cm.cell(goal)
    near = cm.dynamic(now)[max(0, t[0] - 4) : t[0] + 5, max(0, t[1] - 4) : t[1] + 5].any()
    if near:
        return "Hedefin yanında engel görülüyor (kırmızı)"
    return "Haritada olmayan engeller yolu kapatıyor (kırmızı)"


def reachable(blocked: np.ndarray, start) -> np.ndarray:
    """Robotun gidebileceği hücreler (4-komşu dalga): her hücreye adım sayısı, gidilemeyene −1."""
    steps = np.full(blocked.shape, -1, dtype=np.int32)
    if blocked[start]:
        return steps
    steps[start] = 0
    front = np.zeros(blocked.shape, dtype=bool)
    front[start] = True
    free, k = ~blocked, 0
    while front.any():
        k += 1
        nxt = np.zeros_like(front)
        nxt[1:] |= front[:-1]
        nxt[:-1] |= front[1:]
        nxt[:, 1:] |= front[:, :-1]
        nxt[:, :-1] |= front[:, 1:]
        nxt &= free & (steps < 0)
        steps[nxt] = k
        front = nxt
    return steps


def near_point(cm: Costmap, start, goal, now: float) -> tuple[float, float] | None:
    """Hedefe yol yokken gidilecek bakış noktası. Robotun ulaşabildiği hücrelerden hedefe
    0,55–1,8 m uzaktakiler arasında ~0,9 m'ye en yakın ve az yol isteyen. Hedefle arasından
    kilitli duvar ya da raf gövdesi geçen nokta cezalıdır (rafın öbür yüzüne gitmesin). Bu
    uzaklıkta gidilecek yer yoksa hedefe en yakın ulaşılabilir yer (bilinmeyen alanın kıyısı)."""
    s = cm.cell(start)
    if not _inside(cm, s):
        return None
    blocked, _ = _blocked(cm, s, now)
    steps = reachable(blocked, s)
    r, c = np.nonzero(steps >= 0)
    if not len(r):
        return None
    x = cm.origin[0] + (c + 0.5) * CELL
    y = cm.origin[1] + (r + 0.5) * CELL
    d = np.hypot(x - goal[0], y - goal[1])
    travel = steps[r, c] * CELL
    band = (d >= NEAR_MIN) & (d <= NEAR_MAX)
    if band.any():
        x, y, d, travel = x[band], y[band], d[band], travel[band]
        score = np.abs(d - NEAR_BEST) + 0.03 * travel
        t = cm.cell(goal)
        inside_wall = _inside(cm, t) and (cm.anchor[t] or (cm.static[t] and _enclosed(cm, t)))
        if not inside_wall:  # hedef duvarın / rafın içindeyse her yan aynı
            # arada duvar var mı: hedefe 10 cm kalana kadar 24 nokta
            q = np.linspace(0.0, 1.0, 24)[None, :] * np.clip(1 - 0.10 / d, 0, 1)[:, None]
            px = x[:, None] + q * (goal[0] - x[:, None])
            py = y[:, None] + q * (goal[1] - y[:, None])
            cr = np.clip(np.floor((py - cm.origin[1]) / CELL).astype(int), 0, cm.h - 1)
            cc = np.clip(np.floor((px - cm.origin[0]) / CELL).astype(int), 0, cm.w - 1)
            score = score + NEAR_LOS_PENALTY * cm.anchor[cr, cc].any(axis=1)
    else:
        score = d + 0.03 * travel
    i = int(np.argmin(score))
    return float(x[i]), float(y[i])


def _enclosed(cm: Costmap, t, reach: float = 3.0) -> bool:
    """Hedef her yönden değişmez yapıyla çevrili mi (dolabın, rafın içi: haritada "bilinmeyen"
    görünür ama oraya yol hiç açılmaz)? Sekiz yönde boş yerden önce duvara varılıyorsa evet."""
    for a in np.arange(8) * math.pi / 4:
        for d in np.arange(CELL, reach, CELL / 2):
            r = int(t[0] + round(d * math.sin(a) / CELL))
            c = int(t[1] + round(d * math.cos(a) / CELL))
            if not _inside(cm, (r, c)):
                return False
            if cm.anchor[r, c]:
                break
            if not cm.static[r, c]:
                return False
        else:
            return False
    return True


def near_reason(cm: Costmap, start, goal, now: float) -> tuple[str, str]:
    """(kod, açıklama): bakış noktasından bakıldı, asıl hedefe yol neden yok."""
    t = cm.cell(goal)
    if not _inside(cm, t):
        return "HEDEF_HARITA_DISI", "Hedef haritanın dışında"
    if cm.anchor[t] or (cm.static[t] and _enclosed(cm, t)):
        return "HEDEF_DUVARDA", "Hedef duvarın ya da rafın içinde"
    if cm.unknown[t]:
        return "HEDEF_BILINMIYOR", "Hedef haritada bilinmeyen alanda; ilerisi boş görülmedi"
    if cm.walls[t] or cm.dynamic(now)[t]:
        return "HEDEF_DOLU", "Hedefte engel var"
    blocked, _ = cm.costs(now)
    if blocked[t]:
        return "HEDEF_DAR", "Hedef engele çok yakın: robot oraya sığmıyor"
    return "YOL_KAPALI", "Hedefe giden yol kapalı"


@dataclass
class _Run:
    goal: tuple[float, float]
    actor: str
    cm: Costmap
    map_id: str
    plan: Plan | None = None
    yaw: float | None = None  # varınca bakılacak yön (None: önemsiz)
    state: str = "gidiyor"  # gidiyor | bekliyor
    message: str = "Hedefe gidiliyor"
    idx: int = 0
    blocked_since: float | None = None
    lost_since: float | None = None
    moved_at: float = 0.0
    moved_from: tuple[float, float] = (0.0, 0.0)
    next_plan: float = 0.0
    planning: bool = False
    remaining: float = 0.0
    cmd: tuple[float, float] = (0.0, 0.0)
    mission: bool = False  # görev (tam tur) yürütüyor: denetim döngüsü değil görev tick'ler
    extra: dict = field(default_factory=dict)


class Gezgin:
    def __init__(self, haritaci, dims=None, keepout=None) -> None:
        self.h = haritaci
        # (yarı boy, yarı genişlik) metre
        self.dims = dims or (lambda: (0.33, 0.26))
        # snapshot → haritadaki raf kutuları [(x, y, yön, boy, derinlik)] (harita ekseni)
        self.keepout = keepout or (lambda snap: [])
        self._lock = threading.RLock()
        self._run: _Run | None = None
        self._last: dict = {"state": "bos", "message": ""}

    @property
    def active(self) -> bool:
        return self._run is not None

    @property
    def for_mission(self) -> bool:
        run = self._run
        return run is not None and run.mission

    # --- komutlar ------------------------------------------------------------------------------

    def _costmap(self, snap) -> Costmap:
        try:
            boxes = self.keepout(snap)
        except Exception:
            log.exception("Raf yasak alanları alınamadı")
            boxes = []
        return Costmap(
            snap["occ"], snap["free"], snap["origin"], self.dims()[1], boxes, snap.get("locked")
        )

    def _snap(self) -> dict:
        snap = self.h.snapshot()
        if snap is None:
            raise GezginError("Önce bir haritada konumlanın")
        if snap["lost"] or snap["age"] > POSE_STALE_S * 2:
            raise GezginError("Robotun konumu bilinmiyor")
        return snap

    def clearance(self, point, reach: float = 1.5) -> float | None:
        """Noktanın haritadaki en yakın duvara, rafa ya da bilinmeyen alana uzaklığı (m, en çok
        `reach`). Harita yoksa None. Geçici engellere bakılmaz."""
        snap = self.h.snapshot()
        if snap is None:
            return None
        cm = self._costmap(snap)
        r, c = np.nonzero(cm.static)
        if not len(r):
            return reach
        x = cm.origin[0] + (c + 0.5) * CELL - float(point[0])
        y = cm.origin[1] + (r + 0.5) * CELL - float(point[1])
        d = float(np.hypot(x, y).min()) - CELL / 2
        return min(reach, max(0.0, d))

    def preview(self, goal, near: bool = False) -> Plan:
        """Yolu hesaplar, robotu yürütmez. `near`: hedefe yol yoksa bakış noktasına giden yol
        (`Plan.near`, `Plan.why`)."""
        snap = self._snap()
        run = self._run
        cm = run.cm if run is not None else self._costmap(snap)
        return self._plan_for(cm, snap["pose"][:2], (float(goal[0]), float(goal[1])), near)

    def _plan_for(self, cm: Costmap, start, goal, near: bool) -> Plan:
        now = time.monotonic()
        plan = make_plan(cm, start, goal, now)
        if plan is not None:
            return plan
        if not near:
            raise GezginError("Bu noktaya yol yok (duvara çok yakın ya da haritada boş değil)")
        _, why = near_reason(cm, start, goal, now)
        point = near_point(cm, start, goal, now)
        plan = None if point is None else make_plan(cm, start, point, now)
        if plan is None:
            raise GezginError(f"{why}; yakınında gidilebilecek bir yer de yok")
        plan.near, plan.why = point, why
        return plan

    def start(
        self,
        goal,
        actor: str,
        yaw: float | None = None,
        mission: bool = False,
        fine: bool = True,
        near: bool = False,
        tol: float | None = None,
    ) -> Plan:
        """Hedefe gidişi başlatır. `yaw` verilirse varınca o yöne dönülür; `fine` ise (varsayılan)
        hassas yaklaşmayla (2 cm), değilse olağan payla (12 cm, 4°). `near`: hedefe yol yoksa en
        yakın bakış noktasına gidip bakılır (operatörün seçtiği hedef; görevde kullanılmaz).
        `tol`: hassas varışta kabul edilen fark; aşılırsa bir kez yeniden yaklaşılır."""
        self._tol = tol  # None: FINE_TOL
        with self._lock:
            if self._run is not None:
                raise GezginError("Robot zaten bir hedefe gidiyor")
        snap = self._snap()
        goal = (float(goal[0]), float(goal[1]))
        cm = self._costmap(snap)
        pose = snap["pose"]
        plan = self._plan_for(cm, pose[:2], goal, near)
        now = time.monotonic()
        run = _Run(
            goal,
            actor,
            cm,
            snap["map_id"],
            plan,
            moved_at=now,
            moved_from=tuple(pose[:2]),
            next_plan=now + REPLAN_S,
            remaining=plan.length,
        )
        run.mission = mission
        run.extra["cv"] = snap.get("changes_version")
        if plan.near is not None:
            p = plan.near
            run.goal = p
            run.yaw = math.atan2(goal[1] - p[1], goal[0] - p[0])
            run.extra["near"] = {
                "goal": goal,
                "yaw": yaw,
                "fine": fine,
                "point": p,
                "why": plan.why,
                "phase": "yol",
                "open_since": None,
            }
            run.message = f"{plan.why}; en yakın noktaya gidilip bakılacak"
        else:
            self._set_goal(run, goal, yaw, fine, now)
        with self._lock:
            self._run = run
        how = (
            f" (yol yok, bakış noktası {plan.near[0]:.2f}, {plan.near[1]:.2f})"
            if plan.near is not None
            else " (hassas yaklaşma)"
            if "fine" in run.extra
            else ""
        )
        log.info("Hedefe gidiş başladı: (%.2f, %.2f) %s%s", *goal, actor, how)
        return run.plan or plan

    def _set_goal(self, run: _Run, goal, yaw, fine: bool, now: float) -> None:
        """Yolu açık hedefe gidiş: varışta yön istenmişse hassas yaklaşma noktası seçilir."""
        found = None if yaw is None or not fine else self._staging(run.cm, goal, yaw)
        stage, head = found if found else (None, None)
        pose = run.extra.get("pose")
        start = pose[:2] if pose else run.moved_from
        staged = None if stage is None else make_plan(run.cm, start, stage, now)
        if staged is None:
            stage = None  # yaklaşma noktasına yol yok: doğrudan gidilir
        run.goal = stage or goal
        run.yaw = head if stage is not None else yaw
        if staged is not None:
            run.extra["fine"] = {
                "goal": goal,
                "yaw": float(yaw),
                "head": head,
                "stage": stage,
                "phase": "yol",
                "tol": getattr(self, "_tol", None),
            }
            run.plan, run.idx = staged, 0
            run.remaining = staged.length + math.hypot(goal[0] - stage[0], goal[1] - stage[1])

    def _retarget(self, run: _Run, now: float) -> None:
        """Bakış noktasındayken (ya da yolda) asıl hedefe yol açıldı: ona geçilir."""
        near = run.extra.pop("near")
        for k in ("arrived", "turn_at", "turning", "turn_sign", "shuffle"):
            run.extra.pop(k, None)
        run.plan, run.idx, run.next_plan = None, 0, now
        run.blocked_since, run.moved_at = None, now
        self._set_goal(run, near["goal"], near["yaw"], near["fine"], now)
        run.state, run.message = "gidiyor", "Yol açıldı, hedefe gidiliyor"
        log.info("Asıl hedefe yol açıldı: (%.2f, %.2f)", *near["goal"])

    def _staging(self, cm: Costmap, goal, yaw) -> tuple[tuple[float, float], float] | None:
        """(yaklaşma noktası, yaklaşma yönü): oradan hedefe düz yol açık. Önce hedefin gerisi
        (hedef yönünde varılır); kapalıysa yandan ya da önden (hedefte yerinde dönülür)."""
        blocked, _ = cm.costs(time.monotonic())
        for head in (yaw, yaw + math.pi / 2, yaw - math.pi / 2, yaw + math.pi):
            c, s = math.cos(head), math.sin(head)
            for d in STAGE_DISTS:
                ok = True
                for t in np.arange(0.05, d + 1e-9, 0.05):
                    r, k = cm.cell((goal[0] - t * c, goal[1] - t * s))
                    if not (0 <= r < cm.h and 0 <= k < cm.w) or blocked[r, k]:
                        ok = False
                        break
                if ok:
                    return (goal[0] - d * c, goal[1] - d * s), wrap_angle(head)
        return None

    def stop(self, reason: str, state: str = "durdu", code: str | None = None) -> None:
        with self._lock:
            run, self._run = self._run, None
            if run is None:
                return
            self._last = {"state": state, "message": reason, "goal": list(_real_goal(run))}
            if code:
                self._last["code"] = code
            if "arrival" in run.extra:
                self._last["arrival"] = run.extra["arrival"]
        log.info("Hedefe gidiş bitti (%s): %s", state, reason)

    def status(self) -> dict:
        with self._lock:
            run = self._run
            if run is None:
                return dict(self._last)
            fine = run.extra.get("fine")
            near = run.extra.get("near")
            path = [
                [round(x, 2), round(y, 2)]
                for x, y in (run.plan.path[run.idx :: 2] if run.plan else [])
            ]
            if fine:  # yaklaşma noktasından hedefe düz parça
                path.append([round(fine["goal"][0], 2), round(fine["goal"][1], 2)])
            pose = run.extra.get("pose") or run.goal
            out = {
                "state": run.state,
                "message": run.message,
                "goal": [round(v, 3) for v in _real_goal(run)],
                "remaining_m": round(run.remaining, 2),
                "path": path,
                # robotun yola kattığı (haritada olmayan) engeller
                "obstacles": run.cm.seen(time.monotonic(), pose[:2]),
            }
            if near:
                out["near"] = {
                    "point": [round(v, 3) for v in near["point"]],
                    "phase": near["phase"],
                    "why": near["why"],
                }
            return out

    # --- denetim döngüsünden ---------------------------------------------------------------------

    def tick(self, *args, **kwargs) -> tuple[float, float] | None:
        """(v, w) ya da None. Yerinde dönerken dönmediyse (görülmeyen bir şeye değdi) durur."""
        cmd = self._tick(*args, **kwargs)
        run = self._run
        if cmd is not None and run is not None:
            self._watch_turn(run, cmd, time.monotonic())
            self._watch_swing(run, time.monotonic())
            if self._run is None:
                return None
        return cmd

    def _watch_swing(self, run: _Run, now: float) -> None:
        """Robot yerinde sağa sola salınıyorsa hedefi bırakır. Dönmek ilerleme sayıldığı için
        STUCK_S bunu yakalamaz."""
        pose = run.extra.get("pose")
        if pose is None:
            return
        hist = run.extra.setdefault("swing_hist", [])
        hist.append((now, *pose))
        while now - hist[0][0] > SWING_S:
            hist.pop(0)
        if len(hist) < 3 or any(math.dist(h[1:3], pose[:2]) > SWING_M for h in hist[::10]):
            return
        # Uç noktalar: yön, son uçtan SWING_MIN'den çok geri dönünce değişmiş sayılır (gürültü değil).
        turned = end = 0.0
        sign, flips = 0.0, 0
        for a, b in pairwise(hist):
            turned += wrap_angle(b[3] - a[3])
            if sign == 0.0:
                if abs(turned) > SWING_MIN:
                    sign, end = math.copysign(1.0, turned), turned
            elif (turned - end) * sign > 0:
                end = turned
            elif abs(turned - end) > SWING_MIN:
                sign, end, flips = -sign, turned, flips + 1
        if flips >= SWING_N:
            log.warning("Salınım: %.0f sn'de %d yön değiştirme", now - hist[0][0], flips)
            self.stop("Yerinde sağa sola dönüp ilerleyemedi (salınım); hedef bırakıldı")

    def _watch_turn(self, run: _Run, cmd, now: float) -> None:
        pose = run.extra.get("pose")
        hist = run.extra.setdefault("turn_hist", [])
        if pose is None or abs(cmd[0]) > 0.03 or abs(cmd[1]) < 0.2:
            hist.clear()
            return
        hist.append((now, pose[2], cmd[1]))
        while hist and now - hist[0][0] > STALL_S + 0.5:
            hist.pop(0)
        if now - hist[0][0] < STALL_S:
            return
        if len({math.copysign(1, h[2]) for h in hist}) > 1:
            del hist[:-1]  # yön değişti: yeniden say
            return
        turned = sum(wrap_angle(b[1] - a[1]) for a, b in pairwise(hist))
        if turned * math.copysign(1, hist[-1][2]) < STALL_MIN:
            log.warning(
                "Yerinde dönüş takıldı: %.1f sn'de %.1f° döndü",
                now - hist[0][0],
                math.degrees(turned),
            )
            self.stop(
                "Dönerken takıldı: görülmeyen bir engele değmiş olabilir; robotu kontrol edin"
            )

    def _remembered(self, run: _Run, pose, now: float) -> np.ndarray:
        """Robotun çevresinde daha önce görülmüş geçici engeller (robot ekseninde). Dönerken
        sensörün o an görmediği (alçak, yanda, arkada) engel de hesaba katılır. Her hücre üç
        nokta sayılır (dönüş kontrolü en az üç nokta ister)."""
        cells = run.cm.seen(now, pose[:2], reach=1.2, settled=False)
        if not cells:
            return np.zeros((0, 2))
        xy = np.asarray(cells, dtype=float) - np.asarray(pose[:2])
        local = xy @ rot(pose[2])
        hl, hw = self.dims()
        # robotun şu an üstünde durduğu hücreler engel değil (oradan geçildi)
        inside = (np.abs(local[:, 0]) < hl + OWN_M) & (np.abs(local[:, 1]) < hw + OWN_M)
        return np.repeat(local[~inside], 3, axis=0)

    def _tick(
        self,
        lidar_xy: np.ndarray | None,
        depth_xyz: np.ndarray | None,
        depth_required: bool,
        v_limit: float,
        w_limit: float,
        level: str,
        rear_visible: bool = False,
    ) -> tuple[float, float] | None:
        """(v, w) ya da None (etkin hedef yok). Hızlı olmalı: plan ayrı iş parçacığında.
        `rear_visible`: LiDAR arkayı görüyor mu (görmüyorsa robot geri kıpırdamaz)."""
        run = self._run
        if run is None:
            return None
        now = time.monotonic()
        if lidar_xy is None:
            self.stop("LiDAR verisi kesildi")
            return None
        if depth_required and depth_xyz is None:
            # LiDAR yukarıda: alçak engeli yalnız derinlik kamerası görür.
            self.stop("Derinlik kamerası (RealSense) verisi kesildi")
            return None
        snap = self.h.snapshot()
        if snap is None or snap["map_id"] != run.map_id:
            self.stop("Haritada konum izlenmiyor")
            return None
        if snap["lost"] or snap["age"] > POSE_STALE_S:
            run.lost_since = run.lost_since or now
            run.state, run.message = "bekliyor", "Konum kayboldu, bekleniyor"
            if now - run.lost_since > LOST_S:
                self.stop("Konum kayboldu")
                return None
            run.moved_at = now
            return 0.0, 0.0
        run.lost_since = None
        pose = snap["pose"]
        run.extra["pose"] = tuple(pose)
        self._observe(run, pose, lidar_xy, depth_xyz, now)
        obst = self._obstacles(lidar_xy, depth_xyz)
        remembered = self._remembered(run, pose, now)
        if len(remembered):
            obst = np.vstack([obst, remembered])
        fine = run.extra.get("fine")
        if fine is not None and fine["phase"] != "yol":
            return self._fine(run, fine, pose, obst, w_limit, level, now)
        if now >= run.next_plan and not run.planning:
            run.planning = True
            run.next_plan = now + REPLAN_S
            threading.Thread(
                target=self._replan, args=(run, tuple(pose[:2])), name="yol", daemon=True
            ).start()

        gx, gy = run.goal
        dist = math.hypot(gx - pose[0], gy - pose[1])
        near = run.extra.get("near")
        if near is not None:
            opened = near["open_since"]
            need = OPEN_S if near["phase"] == "yol" else OPEN_INSPECT_S
            if opened is not None and now - opened >= need:
                self._retarget(run, now)
                return 0.0, 0.0
            close = dist < NEAR_CLOSE and level == "stop"
            if near["phase"] == "yol" and (dist < GOAL_TOL or close):
                near.update(phase="don", t0=now)
                run.remaining = 0.0
            if near["phase"] != "yol":
                return self._inspect(run, near, pose, obst, w_limit, now)
        if level != "stop":
            run.extra.pop("stopped_at", None)
        elif fine is None and near is None and dist < BLOCKED_TOL:
            # Önü kapalı, hedef burnunun dibinde: yaklaşmaya çalışmak yalnız salınım doğurur.
            if now - run.extra.setdefault("stopped_at", now) > BLOCKED_TOL_S:
                run.extra["arrived"] = True
        if dist < GOAL_TOL or run.extra.get("arrived"):
            # Bir kez varılınca dönüş sırasındaki küçük kaymada yeniden yürümesin.
            turn = None if run.yaw is None else wrap_angle(run.yaw - pose[2])
            if turn is None or abs(turn) < YAW_TOL:
                if fine is not None:  # yaklaşma noktasındayız: son yarım metre
                    for k in ("arrived", "turn_at", "turning", "turn_sign", "shuffle"):
                        run.extra.pop(k, None)
                    fine.update(phase="yaklas", t0=now)
                    run.state, run.message = "gidiyor", "Hassas yaklaşma"
                    return 0.0, 0.0
                err = math.hypot(gx - pose[0], gy - pose[1])
                run.extra["arrival"] = {"pos_cm": round(err * 100, 1)}
                self.stop(f"Hedefe varıldı (fark {_cm(err)})", "vardi")
                return None
            run.extra["arrived"] = True
            run.remaining = 0.0
            t0 = run.extra.setdefault("turn_at", now)
            if now - t0 > STUCK_S:
                self.stop("Hedefe varıldı; yöne dönülemedi", "vardi")
                return None
            # Varış yerinden kıpırdanmaz (konum bozulur); yalnız açık yön seçilir.
            way = self._pick_turn(obst, turn)
            if way is None:
                run.state, run.message = "bekliyor", "Dönüş alanında engel var"
                return 0.0, 0.0
            run.state, run.message = "gidiyor", "Yöne dönülüyor"
            return 0.0, math.copysign(min(w_limit, max(0.3, 1.2 * abs(way))), way)
        turned = abs(wrap_angle(pose[2] - run.extra.get("yaw", pose[2] + 9.0)))
        # Dönebilmek için kıpırdamak ilerleme sayılmaz (yol kapalıysa vazgeçmeyi geciktirmesin).
        if "shuffle" not in run.extra and (
            math.hypot(pose[0] - run.moved_from[0], pose[1] - run.moved_from[1]) > 0.08
            or turned > math.radians(10)
        ):
            run.moved_at, run.moved_from = now, (pose[0], pose[1])
            run.extra["yaw"] = pose[2]
        if run.blocked_since is not None:
            run.state = "bekliyor"
            run.message = f"Yol kapalı: {run.extra.get('why', 'açılması bekleniyor')}"
            run.moved_at = now
            clears = run.extra.get("clears", 0)
            if now - run.blocked_since > CLEAR_AFTER_S * (clears + 1) and clears < CLEAR_MAX:
                # Hayalet engel (eşya kaldırıldı, sensör yansıması) yolu kapatıyor olabilir:
                # geçici engelleri unut, hemen yeniden dene. Gerçek engel yeniden görülür.
                gone = run.cm.clear(now)
                run.extra["clears"] = clears + 1
                run.next_plan = now
                log.info("Yol kapalı: görülmeyen %d engel hücresi silindi, yeniden deneniyor", gone)
            if now - run.blocked_since > WAIT_S:
                self.stop("Yol kapalı kaldı, hedef bırakıldı")
                return None
            return 0.0, 0.0
        if level == "stop":
            run.state, run.message = "bekliyor", "Önde engel var, bekleniyor"
        elif near is not None:
            run.state, run.message = "gidiyor", f"{near['why']}; en yakın noktadan bakılacak"
        else:
            run.state, run.message = "gidiyor", "Hedefe gidiliyor"
        if now - run.moved_at > STUCK_S:
            self.stop("Robot ilerleyemiyor (önünde engel ya da güç yetmiyor)")
            return None
        return self._follow(
            run, pose, obst, dist, min(v_limit, V_MAX), w_limit, rear_visible, level, now
        )

    def _observe(self, run: _Run, pose, lidar_xy, depth_xyz, now: float) -> None:
        if now - run.extra.get("seen", 0.0) < 0.2:
            return
        run.extra["seen"] = now
        r, t = rot(pose[2]).T, np.array(pose[:2])
        hl, hw = self.dims()
        near = lidar_xy[np.hypot(lidar_xy[:, 0], lidar_xy[:, 1]) < 4.0]
        own = (np.abs(near[:, 0]) < hl + 0.05) & (np.abs(near[:, 1]) < hw + 0.05)
        run.cm.observe(near[~own] @ r + t, now, LIDAR_KEEP_S)
        if depth_xyz is not None and len(depth_xyz):
            d = depth_xyz
            ok = (d[:, 2] > 0.08) & (d[:, 2] < 1.2) & (d[:, 0] > hl + 0.05) & (d[:, 0] < 2.5)
            low = ok & (d[:, 2] < LOW_Z)
            run.cm.observe(d[ok & ~low, :2] @ r + t, now, DEPTH_KEEP_S, min_hits=3)
            # LiDAR'ın üstünden geçtiği alçak engel: robot dönünce kameranın dışında kalır, hatırla.
            run.cm.observe(d[low, :2] @ r + t, now, LOW_KEEP_S, min_hits=3)

    def _replan(self, run: _Run, start) -> None:
        try:
            snap = self.h.snapshot()
            cv = None if snap is None else snap.get("changes_version")
            if cv is not None and cv != run.extra.get("cv") and snap["map_id"] == run.map_id:
                # harita değişiklik katmanı değişti (eşya kalktı / kondu): sabit katman yenilenir
                run.cm.set_map(snap["occ"], snap["free"], snap.get("locked"))
                run.extra["cv"] = cv
            near = run.extra.get("near")
            if near is not None:
                now = time.monotonic()
                if make_plan(run.cm, start, near["goal"], now) is None:
                    near["open_since"] = None
                elif near["open_since"] is None:
                    near["open_since"] = now
            plan = make_plan(run.cm, start, run.goal, time.monotonic())
            with self._lock:
                if plan is None:
                    run.blocked_since = run.blocked_since or time.monotonic()
                    run.extra["why"] = blocked_reason(run.cm, start, run.goal, time.monotonic())
                else:
                    run.blocked_since = None
                    run.plan, run.idx = plan, 0
        except Exception:
            log.exception("Yol hesaplanamadı")
        finally:
            run.planning = False

    def _follow(
        self, run: _Run, pose, obst, dist, v_max, w_max, rear_visible, level, now
    ) -> tuple[float, float]:
        plan = run.plan
        if plan is None or not plan.path:
            return 0.0, 0.0
        path = np.array(plan.path)
        tail = path[run.idx : run.idx + 60]
        d = np.hypot(tail[:, 0] - pose[0], tail[:, 1] - pose[1])
        run.idx = min(run.idx + int(np.argmin(d)), len(path) - 1)
        rest = path[run.idx :]
        seg = np.hypot(*np.diff(rest, axis=0).T) if len(rest) > 1 else np.zeros(0)
        run.remaining = float(seg.sum())
        far = np.flatnonzero(np.hypot(rest[:, 0] - pose[0], rest[:, 1] - pose[1]) >= LOOKAHEAD)
        tx, ty = rest[far[0]] if far.size else rest[-1]
        bearing = math.atan2(ty - pose[1], tx - pose[0])
        alpha = wrap_angle(bearing - pose[2])
        reach = max(0.15, math.hypot(tx - pose[0], ty - pose[1]))
        turning = run.extra.get("turning", False)
        # Yerinde dönüş: geniş açıda başlar, hizalanınca biter (sınırda gidip gelmesin).
        # Önü kapalıyken yay çizilemez (engel koruması keser), daha küçük açıda da dönülür.
        begin = TURN_BLOCKED if level == "stop" else TURN_IN_PLACE
        if abs(alpha) > (math.radians(12) if turning else begin):
            run.extra["turning"] = True
            moving = self._shuffling(run, pose, now)
            if moving is not None:
                return moving
            # Dönüş sürerken yön değişmesin (sınırda sağa-sola gidip gelmesin).
            way = self._pick_turn(obst, alpha, run.extra.get("turn_sign"))
            if way is not None:
                run.extra["turn_sign"] = math.copysign(1.0, way)
                return 0.0, math.copysign(min(w_max, max(0.35, 1.4 * abs(way))), way)
            run.extra.pop("turn_sign", None)
            if self._start_shuffle(run, pose, obst, alpha, rear_visible, now):
                run.state, run.message = "gidiyor", "Dönebilmek için kıpırdanıyor"
                return self._shuffling(run, pose, now) or (0.0, 0.0)
            run.state, run.message = "bekliyor", "Dönüş alanında engel var"
            return 0.0, 0.0
        run.extra["turning"] = False
        run.extra.pop("turn_sign", None)
        v = v_max * max(0.35, 1.0 - abs(alpha) / 0.9)
        v = min(v, 0.06 + 0.5 * dist)
        w = 2.0 * v * math.sin(alpha) / reach
        return v, max(-w_max, min(w_max, w))

    # --- ulaşılamayan hedef: bakış noktasında inceleme ------------------------------------------

    def _inspect(self, run: _Run, near: dict, pose, obst, w_limit, now):
        """don → incele. Komut (v, w) ya da None (durdu)."""
        goal = near["goal"]
        if near["phase"] == "don":
            head = math.atan2(goal[1] - pose[1], goal[0] - pose[0])
            turn = wrap_angle(head - pose[2])
            way = None if abs(turn) < NEAR_YAW else self._pick_turn(obst, turn)
            if way is not None and now - near["t0"] < STUCK_S:
                run.state, run.message = "gidiyor", "Hedefe dönülüyor"
                return 0.0, math.copysign(min(w_limit, max(0.3, 1.2 * abs(way))), way)
            # yöne gelindi (ya da dönülemiyor: LiDAR 270° görür, olduğu yerden bakılır)
            code, why = near_reason(run.cm, pose[:2], goal, now)
            if code == "HEDEF_DUVARDA":  # duvarın / rafın içi hiç açılmaz: beklemeye gerek yok
                self.stop(f"{why}; en yakın noktaya gelindi", "durdu", code)
                return None
            near.update(phase="incele", t0=now)
            gone = run.cm.clear(now)  # görülmeyen eski geçici engeller unutulur
            focus = getattr(self.h, "focus", None)
            if focus is not None:
                focus(pose[:2], goal, now + INSPECT_S + MOVING_WAIT_S)
            run.next_plan = now
            log.info("Bakış noktasında hedefe bakılıyor (%d eski engel hücresi unutuldu)", gone)
            return 0.0, 0.0
        if near["phase"] != "incele":
            return 0.0, 0.0
        waited = now - near["t0"]
        run.state, run.message = "bekliyor", "Hedefe bakılıyor: yol açık mı?"
        if waited < INSPECT_S or near["open_since"] is not None:
            return 0.0, 0.0  # açıldıysa bir yeniden planda daha doğrulanıp gidilir
        if waited < MOVING_WAIT_S and self._moving_between(run, pose, goal, now):
            run.message = "Önde hareketli engel var, çekilmesi bekleniyor"
            return 0.0, 0.0
        code, why = near_reason(run.cm, pose[:2], goal, now)
        if waited >= MOVING_WAIT_S and self._moving_between(run, pose, goal, now):
            code, why = "HAREKETLI_ENGEL", "Önündeki hareketli engel çekilmedi"
        self.stop(
            f"{why}; en yakın noktaya gelindi ({_cm(math.dist(pose[:2], goal))} uzakta)",
            "durdu",
            code,
        )
        return None

    def _moving_between(self, run: _Run, pose, goal, now: float) -> bool:
        """Robotla hedef arasında (ve hedefin çevresinde) yeni beliren, henüz oturmamış geçici
        engel var mı (yürüyen insan, açılan kapı)?"""
        fresh = run.cm.dynamic(now, settled=False) & ~run.cm.dynamic(now)
        r, c = np.nonzero(fresh)
        if not len(r):
            return False
        x = run.cm.origin[0] + (c + 0.5) * CELL
        y = run.cm.origin[1] + (r + 0.5) * CELL
        a, b = np.asarray(pose[:2], float), np.asarray(goal, float)
        ab = b - a
        t = np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1]) / max(float(ab @ ab), 1e-9), 0, 1)
        d = np.hypot(x - (a[0] + t * ab[0]), y - (a[1] + t * ab[1]))
        return bool((d < 0.6).any())

    # --- hassas yaklaşma --------------------------------------------------------------------------

    def _fine(self, run: _Run, fine: dict, pose, obst, w_limit, level, now):
        """Son yarım metre: yaklas → yon → olc. Komut (v, w) ya da None (bitti)."""
        gx, gy = fine["goal"]
        yaw, head = fine["yaw"], fine["head"]
        dx, dy = pose[0] - gx, pose[1] - gy
        phase, late = fine["phase"], now - fine["t0"] > FINE_PHASE_S

        if phase == "yaklas":
            c, s = math.cos(head), math.sin(head)
            along, lat = dx * c + dy * s, -dx * s + dy * c  # yaklaşma ekseninde (eksi: geride)
            run.remaining = max(0.0, -along)
            if along >= -0.004 or late:
                fine.update(phase="yon", t0=now)
                return 0.0, 0.0
            if level == "stop":
                run.state, run.message = "bekliyor", "Önde engel var, bekleniyor"
                return 0.0, 0.0
            run.state, run.message = "gidiyor", "Hassas yaklaşma"
            v = min(FINE_V, max(FINE_V_MIN, 0.5 * -along))
            ref = head + max(-0.35, min(0.35, math.atan(-FINE_LAT_GAIN * lat)))
            w = max(-0.5, min(0.5, 2.5 * wrap_angle(ref - pose[2])))
            return v, w

        if phase == "yon":
            turn = wrap_angle(yaw - pose[2])
            if abs(turn) < FINE_YAW or late:
                fine.update(phase="olc", t0=now, samples=[])
                return 0.0, 0.0
            way = self._pick_turn(obst, turn)
            if way is None:
                run.state, run.message = "bekliyor", "Dönüş alanında engel var"
                return 0.0, 0.0
            run.state, run.message = "gidiyor", "Yön düzeltiliyor"
            return 0.0, math.copysign(min(w_limit, 0.5, max(0.15, 1.5 * abs(way))), way)

        # olc: dur, konumu ortala, farkı yaz (hedef yönüne göre ileri / yan)
        c, s = math.cos(yaw), math.sin(yaw)
        fine["samples"].append((dx * c + dy * s, -dx * s + dy * c, wrap_angle(pose[2] - yaw)))
        run.state, run.message = "gidiyor", "Varış ölçülüyor"
        if now - fine["t0"] < FINE_SETTLE_S:
            return 0.0, 0.0
        a, b, e = (float(np.mean(v)) for v in zip(*fine["samples"], strict=True))
        err = math.hypot(a, b)
        run.extra["arrival"] = {
            "pos_cm": round(err * 100, 1),
            "along_cm": round(a * 100, 1),
            "side_cm": round(b * 100, 1),
            "yaw_deg": round(math.degrees(e), 1),
            "tries": fine.get("tries", 0) + 1,
        }
        log.info("Hassas varış: %s", run.extra["arrival"])
        tol = fine.get("tol") or FINE_TOL
        if err > tol and fine.get("tries", 0) < FINE_RETRIES:
            fine.update(phase="yol", tries=fine.get("tries", 0) + 1)
            run.goal, run.yaw, run.plan, run.idx = fine["stage"], head, None, 0
            run.next_plan, run.moved_at = now, now
            run.state, run.message = "gidiyor", f"Fark {_cm(err)}, yeniden yaklaşılıyor"
            return 0.0, 0.0
        self.stop(
            f"Hedefe varıldı (fark {_cm(err)}, {_deg(e)})"
            + ("" if err <= tol else f"; {_cm(tol)}'ye inilemedi"),
            "vardi",
        )
        return None

    # --- yerinde dönüş ve kıpırdama ---------------------------------------------------------------

    def _obstacles(self, lidar_xy: np.ndarray, depth_xyz: np.ndarray | None) -> np.ndarray:
        """Gövdenin çevresindeki engel noktaları (robot ekseninde): LiDAR + gövde yüksekliğinde
        derinlik kamerası. Gövdeye yapışık noktalar robotun kendisidir, atılır."""
        hl, hw = self.dims()
        reach = math.hypot(hl, hw) + max(SHUFFLE_STEPS) + SHUFFLE_CLEAR + SWEEP_M
        parts = [lidar_xy]
        if depth_xyz is not None and len(depth_xyz):
            d = depth_xyz
            parts.append(d[(d[:, 2] > 0.08) & (d[:, 2] < 1.2), :2])
        p = np.vstack(parts) if len(parts) > 1 else lidar_xy
        p = p[np.hypot(p[:, 0], p[:, 1]) < reach]
        own = (np.abs(p[:, 0]) < hl + OWN_M) & (np.abs(p[:, 1]) < hw + OWN_M)
        return p[~own]

    def _sweep_hits(self, obst: np.ndarray, angle: float, shift: float = 0.0) -> bool:
        """Robot `shift` m ilerleyip (eksi: geri) orada `angle` kadar dönerse bir şeye değer mi?
        Gövde dikdörtgeni dönüş boyunca adım adım döndürülür; yalnız süpürülen alana bakılır."""
        hl, hw = self.dims()
        p = obst - (shift, 0.0)
        p = p[np.hypot(p[:, 0], p[:, 1]) < math.hypot(hl, hw) + SWEEP_M]
        if len(p) < 3:
            return False
        phi = np.linspace(0.0, angle, max(2, math.ceil(abs(angle) / SWEEP_STEP) + 1))[:, None]
        c, s = np.cos(phi), np.sin(phi)
        x = c * p[:, 0] + s * p[:, 1]  # noktalar dönmüş gövdenin ekseninde
        y = -s * p[:, 0] + c * p[:, 1]
        inside = (np.abs(x) < hl + SWEEP_M) & (np.abs(y) < hw + SWEEP_M)
        return bool((inside.sum(axis=1) >= 3).any())

    def _pick_turn(
        self, obst: np.ndarray, angle: float, prefer: float | None = None
    ) -> float | None:
        """Dönülecek açı (işaretli) ya da None. Kısa yol kapalıysa öbür yönden uzun yol denenir.
        (Gövde dikdörtgen ve merkezinden döndüğü için iki yön çoğu zaman aynı alanı süpürür.)"""
        long = angle - math.copysign(2 * math.pi, angle)
        ways = [angle, long]
        if prefer is not None:
            ways.sort(key=lambda a: math.copysign(1.0, a) != prefer)
        for a in ways:
            if not self._sweep_hits(obst, a):
                return a
        return None

    def _straight_clear(self, obst: np.ndarray, shift: float) -> bool:
        """`shift` kadar düz gidilecek koridor (ve ardından durma payı) boş mu?"""
        hl, hw = self.dims()
        side = np.abs(obst[:, 1]) < hw + SWEEP_M + 0.04
        x = obst[side, 0]
        ahead = x - hl if shift > 0 else -x - hl
        return not ((ahead > -OWN_M) & (ahead < abs(shift) + SHUFFLE_CLEAR)).sum() >= 3

    def _start_shuffle(self, run: _Run, pose, obst, alpha, rear_visible: bool, now: float) -> bool:
        """Dönülemiyorsa dönmenin mümkün olduğu en yakın ileri / geri noktaya kıpırdamayı başlatır."""
        if run.extra.get("shuffles", 0) >= SHUFFLE_MAX:
            return False
        for d in SHUFFLE_STEPS:
            for shift in (d, -d):
                if shift < 0 and not rear_visible:
                    continue  # arkayı görmeden geri gidilmez
                if not self._straight_clear(obst, shift):
                    continue
                if self._sweep_hits(obst, alpha, shift) and self._sweep_hits(
                    obst, alpha - math.copysign(2 * math.pi, alpha), shift
                ):
                    continue
                run.extra["shuffle"] = (pose[0], pose[1], pose[2], shift, now)
                run.extra["shuffles"] = run.extra.get("shuffles", 0) + 1
                log.info("Dönebilmek için %+.2f m kıpırdanıyor", shift)
                return True
        return False

    def _shuffling(self, run: _Run, pose, now: float) -> tuple[float, float] | None:
        """Süren kıpırdamanın komutu; bittiyse ya da yarıda kaldıysa None. Engel çıkarsa engel
        koruması hızı keser; robot ilerleyemezse süre dolunca bırakılır."""
        sh = run.extra.get("shuffle")
        if sh is None:
            return None
        x0, y0, th0, shift, t0 = sh
        done = (pose[0] - x0) * math.cos(th0) + (pose[1] - y0) * math.sin(th0)
        if abs(done) >= abs(shift) - 0.01 or now - t0 > SHUFFLE_S:
            run.extra.pop("shuffle", None)
            run.moved_from = (pose[0], pose[1])
            return None
        run.state, run.message = "gidiyor", "Dönebilmek için kıpırdanıyor"
        return math.copysign(SHUFFLE_V, shift), 0.0


def _real_goal(run: _Run) -> tuple[float, float]:
    """Operatörün istediği hedef (yaklaşma ya da bakış noktası değil)."""
    for k in ("near", "fine"):
        if k in run.extra:
            return tuple(run.extra[k]["goal"])  # type: ignore[return-value]
    return run.goal


def _cm(m: float) -> str:
    return f"{m * 100:.1f} cm".replace(".", ",")


def _deg(rad: float) -> str:
    return f"{abs(math.degrees(rad)):.1f}°".replace(".", ",")
