"""Harita değişiklik katmanı (K-023): kayıtlı haritanın üstünde, robot dolaştıkça biriken
"burada artık sabit bir şey var" / "bu eşya kalkmış" bilgisi.

Dayanak: "DepoGöz Harita Güncelleme ve Gezinme" araştırması (30 Kasım 2026). Hepsi haritanın
5 cm'lik ızgarasında:

- **L0 çapa**: kayıtlı harita. Burada hiç değişmez. Konumlama yalnız bunu kullanır, böylece
  harita kendi kendini bozamaz (konum kayınca çift duvar). Büyük yapılar (duvar: 1,5 m'den uzun
  bitişik dolu bölge) ve haritaya yerleştirilmiş raf gövdeleri kilitlidir, hiçbir kanıtla
  boşaltılmaz.
- **L1 LiDAR değişikliği**: yarım saniyelik pencerelerde ışın ışın kanıt. Bir pencerede hücreye
  tek vuruş bile düşmüşse o pencere "dolu" sayılır, yalnız içinden geçilmişse "boş".
  - *Ekleme* (tek yönlü CUSUM, +1,253 / −0,981, tavan 8): en az 6 dolu pencere (3 sn) ve dolu
    bir komşu. Haritadaki yüzeye 10 cm'den yakın vuruş yeni engel sayılmaz (konum titreşimi).
  - *Boşaltma*: art arda temiz pencereler. Haritadaki eşya için en az 10 pencere (5 sn) ve en az
    iki farklı 45°'lik bakış yönü. Bu katmanın kendi eklediği engel (aynı sensör, aynı
    yükseklik) için 6 pencere.
  - *Kazıma kalkanları*: ışın uçtan 15 cm önce biter. 7 m'den öteye kazınmaz. 8 m'den uzun
    dönüş kullanılmaz. 60 cm'den uzun eşyanın yüzeyini sıyıran ışın (yüzey normaline > 65°)
    kazımaz. Uzun düz yüzey sığ açıyla gelen ışında konum titreşimiyle aşınır. Sandalye gibi
    küçük eşyada köşeler baskındır, yüzey yönü belirsizdir; orada iki yön + 5 sn kuralı yeter.
- **L2 alçak engel** (RealSense, yerden 6–52 cm): LiDAR'ın üstünden geçtiği koli. Yer düzlemi
  her karede RANSAC ile bulunur, eğim ya da sarsıntı yeri engel sandırmaz. Yalnız kameranın iç
  görüş konisinde (0,55–2,2 m) yer görülür ve engel görülmezse boşaltılır. Haritaya
  işlenmez: LiDAR görmediği için konumlamayı şaşırtırdı.

**Yazma kapısı**: konum güvenilir değilken hiçbir şey yazılmaz. Koşullar:
- pencerenin son taramasında haritaya oturan ışın ≥ %55;
- kilitli yapının içinden geçen ışın ≤ %5;
- düz koridor değil;
- robot dönmüyor (≤ 0,15 rad/sn);
- konum bulunalı ≥ 2 sn.

**Genişleme**: robot haritanın bilinmeyen ya da dışındaki yerlerini de çizer (büyüyen ayrı bir
ızgara, haritalamadaki gibi log-odds). Konum burada da eski haritadan gelir. Bu yüzden ışınların
en az dörtte biri bilinen duvarlara oturmalı ve duvardan geçen ışın %5'i aşmamalı. Tamamen yeni bir
yerde konum tutulamaz, çizim durur. Haritaya işlenince yalnız haritada bilinmeyen ve harita dışı
hücreler eklenir, harita büyür. Bir sonraki sefer yeni kısım da bilinen yer olur.

**Kayıt**: harita klasöründe iki dosya tutulur.
- `harita_delta.npz`: geçici dosyaya yazılır, `fsync` edilir, sonra değiştirilir.
- `harita_delta_meta.json`: `harita.pgm`'nin SHA-256'sı. Başka haritaya eski değişiklik
  yüklenmez.

Ana haritaya yalnız operatör onayıyla işlenir (`Haritaci.apply_changes`).
"""

from __future__ import annotations

import json
import logging
import math
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .hizalama import box_mask
from .kinematics import wrap_angle
from .slam import MATCH_RANGE, RES, Field, Grid, rot, thin, visibility

log = logging.getLogger("depogoz.degisim")

NONE, ADDED, REMOVED = 0, 1, 2  # L1 hücre durumu (REMOVED: haritada dolu/bilinmeyen, artık boş)
WINDOW_S = 0.5  # karar penceresi (2 Hz)
SCAN_GAP_S = 0.15  # bir pencerede en çok ~3 tarama işlenir (işlemci)
ADD_UP, ADD_DOWN, ADD_CAP, ADD_H, ADD_MIN = 1.253, 0.981, 8.0, 5.0, 6
CARVE_MIN, CARVE_OWN, CARVE_SECTORS = 10, 6, 2
MIN_R, MAX_R, CARVE_MAX, TRIM = 0.15, 8.0, 7.0, 0.15
GRAZE_COS = math.cos(math.radians(65))
NEAR_ANCHOR = 0.10
LOCK_EXTENT = 1.5
GRAZE_EXTENT = 0.6  # sıyıran ışın kalkanı bu uzunluktan büyük eşyaların yüzeyinde
GATE_INLIER, GATE_THROUGH, GATE_W, GATE_COOLDOWN = 0.55, 0.05, 0.15, 2.0
LOW_BAND = (0.06, 0.52)  # alçak engel: yer düzleminden yükseklik (m)
LOW_RANGE = (0.45, 2.5)  # D435'in güvenilir menzili (yakında kör, uzakta gürültülü)
CLEAR_RANGE = (0.55, 2.2)
CLEAR_FOV = math.radians(35)
GROUND_TOL = 0.03
EXT_INLIER = 0.25  # genişleme: ışınların bu kadarı bilinen duvarlara oturmalı
EXT_RANGE = 12.0  # genişleme ızgarasına bu uzaklığa kadarki noktalar çizilir
EXT_WALL_GAP = 0.15  # haritadaki duvarın bu kadar yakını yeni alan sayılmaz
EXT_MOVE, EXT_PERIOD_S = 0.05, 2.0  # robot bu kadar yer değiştirince ya da bu sürede bir çizilir
LOW_NEAR = 0.15  # duvar ve bilinen engelin bu kadar yakını alçak engel sayılmaz
RACK_LOCK_MARGIN = 0.05
KEYS = ("state", "add", "hits", "clean", "sectors", "low", "low_add", "low_hits", "low_clean")
POP = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)
NB8 = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))
_rng = np.random.default_rng(7)


def dilate(mask: np.ndarray, n: int) -> np.ndarray:
    """8-komşu büyütme, `n` hücre."""
    out = mask.copy()
    for _ in range(n):
        m = out.copy()
        m[1:] |= out[:-1]
        m[:-1] |= out[1:]
        m[:, 1:] |= out[:, :-1]
        m[:, :-1] |= out[:, 1:]
        m[1:, 1:] |= out[:-1, :-1]
        m[:-1, :-1] |= out[1:, 1:]
        m[1:, :-1] |= out[:-1, 1:]
        m[:-1, 1:] |= out[1:, :-1]
        out = m
    return out


def extents(occ: np.ndarray) -> np.ndarray:
    """Her dolu hücre için içinde bulunduğu bitişik dolu bölgenin en uzun kenarı (m); boşta 0.
    10 cm'lik boşluklar bitişik sayılır (duvardaki ölçüm deliği yapıyı bölmesin)."""
    h, w = occ.shape
    grown = dilate(occ, 1)
    seen = np.zeros((h, w), dtype=bool)
    out = np.zeros((h, w), dtype=np.float32)
    for r0, c0 in zip(*np.nonzero(occ), strict=True):
        if seen[r0, c0]:
            continue
        seen[r0, c0] = True
        stack, cells = [(int(r0), int(c0))], []
        while stack:
            r, c = stack.pop()
            cells.append((r, c))
            for dr, dc in NB8:
                rr, cc = r + dr, c + dc
                if 0 <= rr < h and 0 <= cc < w and grown[rr, cc] and not seen[rr, cc]:
                    seen[rr, cc] = True
                    stack.append((rr, cc))
        a = np.array(cells)
        a = a[occ[a[:, 0], a[:, 1]]]  # büyütme payı uzunluğa katılmaz
        out[a[:, 0], a[:, 1]] = (max(np.ptp(a[:, 0]), np.ptp(a[:, 1])) + 1) * RES
    return np.where(occ, out, 0.0)


def structures(occ: np.ndarray, extent: float = LOCK_EXTENT) -> np.ndarray:
    """Büyük yapılar: bitişik dolu bölgelerden en uzun kenarı `extent`'ten uzun olanlar (duvar,
    uzun raf)."""
    return extents(occ) >= extent - 1e-6


def _normals(occ: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Dolu hücrelerin kenarında yüzey normali (birim; iç ve tek hücrede sıfır)."""
    f = occ.astype(np.float32)
    for _ in range(2):  # 3×3 kutu bulanıklığı, iki kez
        g = f.copy()
        g[1:] += f[:-1]
        g[:-1] += f[1:]
        f2 = g.copy()
        f2[:, 1:] += g[:, :-1]
        f2[:, :-1] += g[:, 1:]
        f = f2 / 9.0
    gy, gx = np.gradient(f)
    n = np.hypot(gx, gy)
    ok = occ & (n > 0.04)
    nx = np.where(ok, gx / np.maximum(n, 1e-9), 0.0).astype(np.float32)
    ny = np.where(ok, gy / np.maximum(n, 1e-9), 0.0).astype(np.float32)
    return nx, ny


def ground_plane(pts: np.ndarray, iters: int = 25, tol: float = 0.02):
    """Derinlik noktalarından yer düzlemi z = a·x + b·y + c (robot ekseni), RANSAC. Yer yeterince
    görünmüyorsa ya da düzlem akla yatkın değilse (eğim > 8°, yükseklik > 8 cm) None."""
    cand = pts[(np.abs(pts[:, 2]) < 0.12) & (pts[:, 0] > 0.4) & (pts[:, 0] < 2.5)]
    if len(cand) < 80:
        return None
    p = cand[_rng.integers(0, len(cand), (iters, 3))]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    good = np.abs(n[:, 2]) > 1e-9
    if not good.any():
        return None
    p, n = p[good], n[good]
    a, b = -n[:, 0] / n[:, 2], -n[:, 1] / n[:, 2]
    c = p[:, 0, 2] - a * p[:, 0, 0] - b * p[:, 0, 1]
    pred = a[:, None] * cand[None, :, 0] + b[:, None] * cand[None, :, 1] + c[:, None]
    count = (np.abs(cand[None, :, 2] - pred) < tol).sum(axis=1)
    i = int(np.argmax(count))
    if count[i] < max(60, 0.4 * len(cand)):
        return None
    inl = cand[np.abs(cand[:, 2] - pred[i]) < tol]
    m = np.column_stack([inl[:, 0], inl[:, 1], np.ones(len(inl))])
    (a, b, c), *_ = np.linalg.lstsq(m, inl[:, 2], rcond=None)
    lim = math.tan(math.radians(8))
    if abs(a) > lim or abs(b) > lim or abs(c) > 0.08:
        return None
    return float(a), float(b), float(c)


def _inc(a: np.ndarray, idx: np.ndarray) -> None:
    a[idx] = np.minimum(255, a[idx].astype(np.int16) + 1).astype(np.uint8)


@dataclass
class _Win:
    start: float
    yaw0: float
    hits: list = field(default_factory=list)
    free: list = field(default_factory=list)  # anahtar: hücre · 8 + bakış dilimi
    low: list = field(default_factory=list)
    ground: list = field(default_factory=list)
    last: tuple | None = None  # (noktalar, konum): kapı bu taramayla denetlenir
    scan_t: float = -1e9
    depth_t: float = -1e9
    why: str = ""  # boş değilse pencere atılır


class Degisim:
    """Bir haritanın değişiklik katmanı. `occ`, `free`: kayıtlı haritanın dolu ve boş hücreleri
    (satır 0 en küçük y), `origin`: sol alt köşe (m). Yalnız konum izleme iş parçacığından
    beslenir; okuyanlar (`effective`) her değişiklikte yeni dizi alır."""

    def __init__(self, occ: np.ndarray, free: np.ndarray, origin) -> None:
        self.occ0 = np.asarray(occ, dtype=bool)
        self.free0 = np.asarray(free, dtype=bool)
        self.origin = np.asarray(origin, dtype=float)
        self.h, self.w = self.occ0.shape
        size = extents(self.occ0)
        self.structural = size >= LOCK_EXTENT - 1e-6
        self.shelf = np.zeros_like(self.occ0)
        self.near0 = dilate(self.occ0, round(NEAR_ANCHOR / RES))
        long = size >= GRAZE_EXTENT
        self._nx, self._ny = (np.where(long, a, 0.0).reshape(-1) for a in _normals(self.occ0))
        self.reset()
        self.gate: tuple[bool, str] = (False, "Gözlem bekleniyor")
        self._win: _Win | None = None
        self._focus: tuple[np.ndarray, float] | None = None
        self._eff: tuple | None = None
        self._near_low: tuple | None = None

    def reset(self, lidar: bool = True, low: bool = True) -> None:
        shape = self.occ0.shape
        if lidar:
            self.state = np.zeros(shape, np.uint8)
            self.add = np.zeros(shape, np.float32)
            self.hits = np.zeros(shape, np.uint8)
            self.clean = np.zeros(shape, np.uint8)
            self.sectors = np.zeros(shape, np.uint8)
        if low:
            self.low = np.zeros(shape, bool)
            self.low_add = np.zeros(shape, np.float32)
            self.low_hits = np.zeros(shape, np.uint8)
            self.low_clean = np.zeros(shape, np.uint8)
        if lidar:
            self.ext = Grid(half=1.0)  # genişleme: haritanın dışı ve bilinmeyen yerler
            self.ext.origin = self.origin.copy()  # aynı ızgara örgüsü (hücreler üst üste)
            self._ext_at: tuple | None = None
            self._ext_n: int | None = None
        self.extending = False
        self.version = getattr(self, "version", 0) + 1
        self.dirty = True

    @property
    def locked(self) -> np.ndarray:
        """Hiç boşaltılmayan hücreler: büyük yapılar ve raf gövdeleri."""
        return self.structural | self.shelf

    def lock_shelves(self, boxes) -> None:
        """Haritaya yerleştirilmiş rafların gövdesi (harita ekseninde kutular) kilitlenir."""
        self.shelf = box_mask((self.h, self.w), self.origin, RES, boxes, RACK_LOCK_MARGIN)
        self._near_low = None
        self._wall = None

    @property
    def wall(self) -> np.ndarray:
        """Işının geçemeyeceği hücreler (düz dizi): kilitli yapılar, 10 cm'lik boşlukları
        kapatılmış. Kesikli çizilmiş duvarın aralığından, camdan ya da konum titremesinden
        duvarın öbür yanı boşaltılmasın."""
        if getattr(self, "_wall", None) is None:
            self._wall = dilate(self.locked, 1).reshape(-1)
        return self._wall

    def _through_wall(self, x: float, y: float, dirs, reach, wall: np.ndarray) -> np.ndarray:
        """Her ışın için duvara çarptığı ilk örneğin uzaklığı (çarpmıyorsa sonsuz)."""
        ts = np.arange(MIN_R, float(reach.max()) + 1e-9, RES / 2)
        ri, ti = np.nonzero(ts[None, :] <= reach[:, None])
        cells = self._flat(np.column_stack([x + ts[ti] * dirs[ri, 0], y + ts[ti] * dirs[ri, 1]]))
        hit = (cells >= 0) & wall[np.maximum(cells, 0)]
        first = np.full(len(dirs), np.inf)
        np.minimum.at(first, ri[hit], ts[ti[hit]])
        return first

    def focus(self, a, b, width: float, until: float) -> None:
        """Etkin inceleme: robot durmuş, `a`'dan `b`'ye bakıyor. Bu şeritte boşaltma tek bakış
        yönünden ve 3 sn'de olur (raporun "aktif inceleme" istisnası); robot kıpırdamadığı için
        sıyıran ışın kalkanı da uygulanmaz."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        rr, cc = np.mgrid[0 : self.h, 0 : self.w]
        p = np.stack([self.origin[0] + (cc + 0.5) * RES, self.origin[1] + (rr + 0.5) * RES], -1)
        ab = b - a
        t = np.clip(((p - a) @ ab) / max(float(ab @ ab), 1e-9), 0.0, 1.0)
        d = np.linalg.norm(p - (a + t[..., None] * ab), axis=-1)
        self._focus = ((d <= width).reshape(-1), until)

    # --- besleme ---------------------------------------------------------------------------

    def _flat(self, xy: np.ndarray) -> np.ndarray:
        c = np.floor((xy - self.origin) / RES).astype(np.int64)
        ok = (c[:, 0] >= 0) & (c[:, 1] >= 0) & (c[:, 0] < self.w) & (c[:, 1] < self.h)
        return np.where(ok, c[:, 1] * self.w + c[:, 0], -1)

    def feed_scan(
        self,
        pts: np.ndarray,
        pose,
        now: float,
        settled: bool,
        degenerate: bool,
        w_cmd: float,
        fieldmap: Field,
        body: tuple[float, float] = (0.33, 0.26),
    ) -> None:
        """LiDAR turu (robot ekseninde) ve izlenen konum. `settled`: konum bulunalı / kayıptan
        dönülelı yeterince süre geçti mi; `w_cmd`: sürüş katmanının dönüş hızı (rad/sn);
        `body`: gövdenin yarı boyu ve yarı genişliği (içine düşen nokta robotun kendisidir)."""
        w = self._win
        if w is not None and now - w.start >= WINDOW_S:
            self._close(fieldmap, now)
            w = None
        if w is None:
            w = self._win = _Win(now, float(pose[2]))
        if not settled:
            w.why = "Konum yeni bulundu, bekleniyor"
        elif degenerate:
            w.why = "Düz koridor: konum bir yönde belirsiz"
        elif abs(w_cmd) > GATE_W or abs(wrap_angle(pose[2] - w.yaw0)) > GATE_W * max(
            now - w.start, 0.25
        ):
            w.why = "Robot dönüyor"
        if w.why or now - w.scan_t < SCAN_GAP_S:
            return
        w.scan_t = now
        pts = np.asarray(pts, dtype=float)
        d = np.hypot(pts[:, 0], pts[:, 1])
        own = (np.abs(pts[:, 0]) < body[0] + 0.05) & (np.abs(pts[:, 1]) < body[1] + 0.05)
        ok = (d >= MIN_R) & (d <= MAX_R) & ~own
        p, d = pts[ok], d[ok]
        if len(p) < 20:
            return
        w.last = (pts, tuple(pose))
        x, y = float(pose[0]), float(pose[1])
        world = p @ rot(pose[2]).T + (x, y)
        h = self._flat(world)
        w.hits.append(np.unique(h[h >= 0]))
        # ışın kazıma (her ikinci ışın; ~0,5°)
        rw, rd = world[::2], d[::2]
        dirs = (rw - (x, y)) / rd[:, None]
        reach = np.minimum(rd - TRIM, CARVE_MAX)
        # duvarı geçen ışın duvarın öbür yanını boşaltmaz (ışın duvardan önce kesilir)
        reach = np.minimum(reach, self._through_wall(x, y, dirs, reach, self.wall) - RES)
        if not (reach > MIN_R).any():
            return
        ts = np.arange(MIN_R, CARVE_MAX + 1e-9, RES / 2)
        ri, ti = np.nonzero(ts[None, :] <= reach[:, None])
        if not len(ri):
            return
        cells = self._flat(np.column_stack([x + ts[ti] * dirs[ri, 0], y + ts[ti] * dirs[ri, 1]]))
        good = cells >= 0
        ri, cells = ri[good], cells[good]
        good = self._interest[cells]
        ri, cells = ri[good], cells[good]
        nx, ny = self._nx[cells], self._ny[cells]
        cosang = np.abs(dirs[ri, 0] * nx + dirs[ri, 1] * ny)
        good = ((nx == 0) & (ny == 0)) | (cosang >= GRAZE_COS)  # sıyıran ışın kazımaz
        f = self._focus
        if f is not None and f[1] >= now:
            # Robot durmuş hedefe bakıyor (konum titremiyor): karşıdan bakılan eşyanın yan
            # kenarları da boşaltılabilsin.
            good |= f[0][cells]
        ri, cells = ri[good], cells[good]
        sector = ((np.arctan2(dirs[:, 1], dirs[:, 0]) + math.pi) // (math.pi / 4)).astype(
            np.int64
        ) % 8
        w.free.append(np.unique(cells * 8 + sector[ri]))

    def feed_depth(self, pts: np.ndarray, pose, now: float) -> None:
        """RealSense noktaları (robot ekseni: ileri, sol, yukarı). Konum kapısı LiDAR'la ortak."""
        w = self._win
        if w is None or w.why or now - w.depth_t < SCAN_GAP_S or pts is None or len(pts) < 80:
            return
        w.depth_t = now
        plane = ground_plane(pts)
        if plane is None:
            return
        a, b, c = plane
        hgt = pts[:, 2] - (a * pts[:, 0] + b * pts[:, 1] + c)
        r = np.hypot(pts[:, 0], pts[:, 1])
        bearing = np.abs(np.arctan2(pts[:, 1], pts[:, 0]))
        low = (hgt > LOW_BAND[0]) & (hgt < LOW_BAND[1]) & (r > LOW_RANGE[0]) & (r < LOW_RANGE[1])
        gr = (
            (np.abs(hgt) < GROUND_TOL)
            & (r > CLEAR_RANGE[0])
            & (r < CLEAR_RANGE[1])
            & (bearing < CLEAR_FOV)
        )
        rt, t = rot(pose[2]).T, np.asarray(pose[:2], dtype=float)
        for mask, out in ((low, w.low), (gr, w.ground)):
            f = self._flat(pts[mask, :2] @ rt + t)
            out.append(np.unique(f[f >= 0]))

    @property
    def _interest(self) -> np.ndarray:
        """Işın kazımasının ilgilendiği hücreler (düz dizi): haritada boş olmayan, kanıt biriken
        ya da durumu değişmiş, kilitli olmayan."""
        i = getattr(self, "_interest_v", None)
        if i is None or i[0] != self.version:
            m = (~self.free0 | (self.state != NONE)) & ~self.locked
            i = self._interest_v = (self.version, m.reshape(-1))
        m = i[1]
        cand = self.add.reshape(-1) > 0  # aday ekleme yapılan hücreler de (boş geçiş azaltır)
        return m | cand

    # --- pencere kararı ----------------------------------------------------------------------

    def _close(self, fieldmap: Field, now: float = 0.0) -> None:
        w, self._win = self._win, None
        self.extending = False
        if w is None:
            return
        if w.why:
            self.gate = (False, w.why)
            return
        if w.last is None:
            return
        pts, pose = w.last
        vis = visibility(self.locked, self.origin, fieldmap, thin(pts, MATCH_RANGE), pose)
        if vis["through"] <= GATE_THROUGH and vis["inlier"] >= EXT_INLIER:
            self.extending = True
            self._extend(pts, pose, now)
        if vis["inlier"] < GATE_INLIER and vis["through"] <= GATE_THROUGH:
            self.gate = (
                False,
                f"Yeni alan çiziliyor (bilinen duvara oturan ışın %{vis['inlier'] * 100:.0f}); "
                "eski kısımdaki değişiklikler bu sırada yazılmaz"
                if self.extending
                else f"Haritaya oturan ışın %{vis['inlier'] * 100:.0f} (en az %25): konum "
                "kaymış ya da bilinen duvarlardan çok uzaklaşılmış olabilir",
            )
            return
        if vis["through"] > GATE_THROUGH:
            self.gate = (
                False,
                f"Işınların %{vis['through'] * 100:.0f}'i duvarın içinden geçiyor: konum "
                "kaymış olabilir",
            )
            return
        self.gate = (True, "Harita güncelleniyor")
        focus = None
        if self._focus is not None:
            if self._focus[1] >= w.start:
                focus = self._focus[0]
            else:
                self._focus = None
        changed = self._apply_lidar(w, focus)
        changed = self._apply_low(w) or changed
        self.dirty = True
        if changed:
            self.version += 1

    def _extend(self, pts: np.ndarray, pose, now: float) -> None:
        """Taramayı genişleme ızgarasına çizer (robot yer değiştirdiyse ya da 2 sn geçtiyse)."""
        last = self._ext_at
        if last is not None:
            moved = math.hypot(pose[0] - last[0][0], pose[1] - last[0][1])
            if moved < EXT_MOVE and now - last[1] < EXT_PERIOD_S:
                return
        d = np.hypot(pts[:, 0], pts[:, 1])
        keep = (d > 0.5) & (d < EXT_RANGE)  # 0,5 m içi gövdenin kendisi olabilir
        p, d = pts[keep][::2], d[keep][::2]
        if len(p) < 20:
            return
        # Haritadaki bir duvarın içinden geçen ışın çizilmez: kesikli duvarın aralığından ya da
        # camdan dışarısı "yeni alan" sanılmasın. Kapı gibi açıklıklar haritada boş: geçilir.
        x, y = float(pose[0]), float(pose[1])
        world = p @ rot(pose[2]).T + (x, y)
        dirs = (world - (x, y)) / d[:, None]
        if getattr(self, "_ext_wall", None) is None:
            self._ext_wall = dilate(self.occ0, 1).reshape(-1)
        first = self._through_wall(x, y, dirs, d - TRIM, self._ext_wall)
        p = p[~np.isfinite(first)]
        if len(p) < 20:
            return
        self.ext.integrate(pose, p)
        self._ext_at = (tuple(pose), now)
        self._ext_n = None
        self.dirty = True

    def _ext_new(self):
        """Genişleme ızgarasının haritada olmayan (bilinmeyen ya da dışında kalan) kısmı:
        (görüntü satır 0 en küçük y, satır ve sütun kayması, yeni hücre maskesi) ya da None."""
        out = self.ext.image()
        if out is None:
            return None
        img, origin = out
        img = img[::-1]
        dr = round((origin[1] - self.origin[1]) / RES)
        dc = round((origin[0] - self.origin[0]) / RES)
        h, w = img.shape
        new = img != 205
        # Haritada bilinen hücreler yeni değil; haritadaki duvarların 15 cm yakını da değil
        # (ölçüm ve konum titreşimi duvarın dış kenarına ince bir şerit çizer: yeni alan
        # sanılmasın, haritaya çift duvar olarak işlenmesin).
        k = round(EXT_WALL_GAP / RES)
        block = np.pad(self.occ0 | self.free0, k) | dilate(np.pad(self.occ0, k), k)
        r0, r1 = max(0, -dr - k), min(h, self.h + k - dr)
        c0, c1 = max(0, -dc - k), min(w, self.w + k - dc)
        if r0 < r1 and c0 < c1:
            new[r0:r1, c0:c1] &= ~block[r0 + dr + k : r1 + dr + k, c0 + dc + k : c1 + dc + k]
        return img, dr, dc, new

    def extended_cells(self) -> int:
        if self._ext_n is None:
            e = self._ext_new()
            self._ext_n = 0 if e is None else int(e[3].sum())
        return self._ext_n

    def merged(self, img: np.ndarray):
        """Haritaya genişlemeyi ekler. `img`: haritanın görüntüsü (satır 0 en küçük y; 0 dolu,
        254 boş, 205 bilinmeyen). Dönüş: (yeni görüntü, yeni sol alt köşe, eski görüntünün yeni
        görüntüdeki satır / sütun kayması)."""
        e = self._ext_new()
        if e is None or not e[3].any():
            return img, (float(self.origin[0]), float(self.origin[1])), (0, 0)
        eimg, dr, dc, new = e
        eh, ew = eimg.shape
        rmin, cmin = min(0, dr), min(0, dc)
        rmax, cmax = max(self.h, dr + eh), max(self.w, dc + ew)
        out = np.full((rmax - rmin, cmax - cmin), 205, dtype=np.uint8)
        out[-rmin : -rmin + self.h, -cmin : -cmin + self.w] = img
        region = out[dr - rmin : dr - rmin + eh, dc - cmin : dc - cmin + ew]
        region[new] = eimg[new]
        origin = (float(self.origin[0] + cmin * RES), float(self.origin[1] + rmin * RES))
        return out, origin, (-rmin, -cmin)

    def _supported(self, cells: np.ndarray, support: np.ndarray) -> np.ndarray:
        """Hücrelerin 8 komşusundan en az biri `support`'ta mı (tek hücrelik yansıma eklenmez)."""
        r, k = cells // self.w, cells % self.w
        n = np.zeros(len(cells), dtype=np.int64)
        for dr, dc in NB8:
            rr, cc = r + dr, k + dc
            ok = (rr >= 0) & (rr < self.h) & (cc >= 0) & (cc < self.w)
            n[ok] += support[rr[ok], cc[ok]]
        return n >= 1

    def _apply_lidar(self, w: _Win, focus: np.ndarray | None) -> bool:
        n = self.h * self.w
        hit = np.unique(np.concatenate(w.hits)) if w.hits else np.zeros(0, np.int64)
        keys = np.unique(np.concatenate(w.free)) if w.free else np.zeros(0, np.int64)
        hitm = np.zeros(n, dtype=bool)
        hitm[hit] = True
        fc, fb = keys // 8, (1 << (keys % 8)).astype(np.uint8)
        keep = ~hitm[fc]  # pencerede vuruş boşa üstündür
        free, inv = np.unique(fc[keep], return_inverse=True)
        bits = np.zeros(len(free), np.uint8)
        np.bitwise_or.at(bits, inv, fb[keep])

        st, add, hits = self.state.reshape(-1), self.add.reshape(-1), self.hits.reshape(-1)
        clean, sec = self.clean.reshape(-1), self.sectors.reshape(-1)
        occ0, near0 = self.occ0.reshape(-1), self.near0.reshape(-1)
        hit = hit[~self.locked.reshape(-1)[hit]]
        clean[hit] = 0
        sec[hit] = 0
        cand = hit[~near0[hit] | (st[hit] == REMOVED)]
        add[cand] = np.minimum(ADD_CAP, add[cand] + ADD_UP)
        _inc(hits, cand)
        add[free] = np.maximum(0.0, add[free] - ADD_DOWN)
        hits[free] = np.where(add[free] <= 0, 0, hits[free])
        _inc(clean, free)
        sec[free] |= bits

        changed = False
        new = cand[
            (add[cand] >= ADD_H)
            & (hits[cand] >= ADD_MIN)
            & (st[cand] != ADDED)
            & (~occ0[cand] | (st[cand] == REMOVED))
        ]
        if len(new):
            new = new[self._supported(new, hitm.reshape(self.h, self.w) | (self.state == ADDED))]
        if len(new):
            # haritadaki eşya geri gelmişse harita yeniden geçerli; değilse yeni engel
            st[new] = np.where(occ0[new], NONE, ADDED)
            clean[new] = 0
            sec[new] = 0
            changed = True
        own = free[(st[free] == ADDED) & (clean[free] >= CARVE_OWN)]
        if len(own):
            st[own] = NONE
            add[own] = 0
            hits[own] = 0
            changed = True
        old = free[(st[free] == NONE) & ~self.free0.reshape(-1)[free]]
        need = np.full(len(old), CARVE_MIN)
        sectors = np.full(len(old), CARVE_SECTORS)
        if focus is not None:
            inf = focus[old]
            need[inf], sectors[inf] = CARVE_OWN, 1
        gone = old[(clean[old] >= need) & (POP[sec[old]] >= sectors)]
        if len(gone):
            st[gone] = REMOVED
            add[gone] = 0
            hits[gone] = 0
            changed = True
        return changed

    def _apply_low(self, w: _Win) -> bool:
        if not w.low and not w.ground:
            return False
        lowh = np.unique(np.concatenate(w.low)) if w.low else np.zeros(0, np.int64)
        seen = np.unique(np.concatenate(w.ground)) if w.ground else np.zeros(0, np.int64)
        nl = self._near_low
        if nl is None or nl[0] != self.version:
            occ, _ = self.effective(low=False)
            m = dilate(occ, round(LOW_NEAR / RES)) | self.shelf
            nl = self._near_low = (self.version, m.reshape(-1))
        lowh = lowh[~nl[1][lowh]]
        hitm = np.zeros(self.h * self.w, dtype=bool)
        hitm[lowh] = True
        seen = seen[~hitm[seen]]
        low, la = self.low.reshape(-1), self.low_add.reshape(-1)
        lh, lc = self.low_hits.reshape(-1), self.low_clean.reshape(-1)
        la[lowh] = np.minimum(ADD_CAP, la[lowh] + ADD_UP)
        _inc(lh, lowh)
        lc[lowh] = 0
        la[seen] = np.maximum(0.0, la[seen] - ADD_DOWN)
        lh[seen] = np.where(la[seen] <= 0, 0, lh[seen])
        _inc(lc, seen)
        changed = False
        new = lowh[(la[lowh] >= ADD_H) & (lh[lowh] >= ADD_MIN) & ~low[lowh]]
        if len(new):
            new = new[self._supported(new, hitm.reshape(self.h, self.w) | self.low)]
        if len(new):
            low[new] = True
            changed = True
        gone = seen[low[seen] & (lc[seen] >= CARVE_OWN)]
        if len(gone):
            low[gone] = False
            la[gone] = 0
            lh[gone] = 0
            changed = True
        return changed

    # --- okuma -------------------------------------------------------------------------------

    def effective(self, low: bool = True) -> tuple[np.ndarray, np.ndarray]:
        """Yol planlama için (dolu, boş): harita + eklenen − kalkan. `low`: alçak engeller de."""
        e = self._eff
        if e is None or e[0] != (self.version, low):
            removed = self.state == REMOVED
            added = (self.state == ADDED) | (self.low if low else False)
            occ = (self.occ0 & ~removed) | added
            free = (self.free0 | removed) & ~added
            e = self._eff = ((self.version, low), occ, free)
        return e[1], e[2]

    def counts(self) -> dict:
        removed = self.state == REMOVED
        return {
            "added": int((self.state == ADDED).sum()),
            "low": int(self.low.sum()),
            "removed": int((removed & self.occ0).sum()),
            "opened": int((removed & ~self.occ0).sum()),
            "extended": self.extended_cells(),
        }

    def status(self) -> dict:
        return {
            "writing": self.gate[0],
            "extending": self.extending,
            "message": self.gate[1],
            "version": self.version,
            **self.counts(),
        }

    def cells(self, limit: int = 4000) -> dict:
        """Arayüz için hücre ortaları [x, y, x, y…]."""

        def pts(mask):
            r, c = np.nonzero(mask)
            xy = np.column_stack(
                [self.origin[0] + (c + 0.5) * RES, self.origin[1] + (r + 0.5) * RES]
            )
            return np.round(xy[:limit], 3).reshape(-1).tolist()

        removed = self.state == REMOVED
        return {
            "version": self.version,
            "res": RES,
            "added": pts(self.state == ADDED),
            "low": pts(self.low),
            "removed": pts(removed & self.occ0),
            "opened": pts(removed & ~self.occ0),
            "extended": self._ext_walls(limit),
        }

    def _ext_walls(self, limit: int) -> list:
        """Genişlemenin yeni duvarları (arayüzde yeni alanın sınırını göstermek için)."""
        e = self._ext_new()
        if e is None:
            return []
        img, dr, dc, new = e
        r, c = np.nonzero(new & (img == 0))
        xy = np.column_stack(
            [self.origin[0] + (c + dc + 0.5) * RES, self.origin[1] + (r + dr + 0.5) * RES]
        )
        return np.round(xy[:limit], 3).reshape(-1).tolist()

    # --- kayıt -------------------------------------------------------------------------------

    def save(self, folder: Path, sha: str) -> None:
        tmp = folder / "harita_delta.npz.tmp"
        with open(tmp, "wb") as f:
            np.savez_compressed(
                f,
                **{k: getattr(self, k) for k in KEYS},
                ext_lo=self.ext.lo,
                ext_seen=self.ext.seen,
                ext_origin=self.ext.origin,
            )
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, folder / "harita_delta.npz")
        meta = {
            "harita_sha256": sha,
            "shape": [self.h, self.w],
            "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            **self.counts(),
        }
        tmp = folder / "harita_delta_meta.json.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(meta, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, folder / "harita_delta_meta.json")
        self.dirty = False

    def load(self, folder: Path, sha: str) -> bool:
        """Kayıtlı değişiklikleri yükler. Başka bir haritanınsa (SHA farklı) yüklenmez."""
        try:
            meta = json.loads((folder / "harita_delta_meta.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        if meta.get("harita_sha256") != sha or list(meta.get("shape", [])) != [self.h, self.w]:
            log.warning("Değişiklik dosyası bu haritanın değil; yüklenmedi (%s)", folder.name)
            return False
        try:
            with np.load(folder / "harita_delta.npz") as z:
                arrays = {k: z[k] for k in KEYS}
                ext = (z["ext_lo"], z["ext_seen"], z["ext_origin"]) if "ext_lo" in z.files else None
        except (OSError, ValueError, KeyError):
            log.warning("Değişiklik dosyası okunamadı (%s)", folder.name, exc_info=True)
            return False
        for k, a in arrays.items():
            ref = getattr(self, k)
            if a.shape != ref.shape:
                return False
            setattr(self, k, a.astype(ref.dtype))
        if ext is not None:
            self.ext.lo, self.ext.seen = ext[0].astype(np.float32), ext[1].astype(bool)
            self.ext.origin = ext[2].astype(float)
            self._ext_n = None
        self.version += 1
        self.dirty = False
        return True

    @staticmethod
    def remove_files(folder: Path) -> None:
        for name in ("harita_delta.npz", "harita_delta_meta.json"):
            (folder / name).unlink(missing_ok=True)
