"""Simülasyon dünyası: sanal depo, sanal robot fiziği ve sanal sensörler.

Araç yanımızda değilken de bütün yazılım yığını (sürüş, engel koruması, görevler, kameralar,
kod çözme, mutabakat) gerçek donanımdakiyle aynı koddan geçsin diye vardır. Sürücülerin sanal
karşılıkları (SimDrive, SimLidar, SimDepth, SimCamera) bu dünyayı okur ve yazar.

Dünya veritabanındaki depo düzeninden kurulur: yani gerçek test deposunun raf yerleşimi
arayüzden girilirse aynı görev önce burada prova edilebilir.

Modelin kapsamı (bilinçli sadeleştirmeler):
- Robot bir daire (yarıçap `ROBOT_RADIUS`) kabul edilir; engele değerse ilerlemez.
- Motor: görev oranı → teker hızı, birinci dereceden gecikmeyle. Zemin düz, yük sabit.
  `set_motion_error(True)` ile tekerler kayar: robot, komutun ve enkoderin söylediğinden az
  ilerler ve az döner (konumlamayı denemek için; varsayılan kapalı).
- 2B LiDAR raf gövdelerini dolu dikdörtgen görür (gerçek raf açık çerçevedir).
- Kamera, baktığı tek raf gözünü görür (gerçek kamera komşu gözleri de görebilir).
"""

from __future__ import annotations

import io
import math
import random
import threading
import zlib
from collections import OrderedDict
from dataclasses import dataclass

import numpy as np
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ..db import SessionLocal
from ..models import Location, Rack, Warehouse
from ..services.demo import (
    DEMO_CODE,
    DOCK,
    OBSTACLES,
    WALL_H,
    BoxTruth,
    build_scenario,
    render_location_image,
)
from ..services.izdusum import Gorus
from ..services.layout import location_code, rack_footprint
from .kinematics import Chassis, body_velocity, integrate

ROBOT_RADIUS = 0.34
MOTOR_TAU_S = 0.12  # teker hızının komutu izleme zaman sabiti
RAMP_PER_S = 2.5  # görev oranı rampası (firmware ile aynı: 2500 ‰/sn)
SIM_IDLE_A, SIM_A_PER_DUTY = 0.8, 4.0  # sanal motor akımı (robotta 1,8–3,7 A görüldü)
BATTERY_FULL_V = 12.4
# "Gerçekçi konum" kipinde tekerlerin kayması: gerçek hız / tekerin gösterdiği hız, ve
# adımdan adıma değişen gürültü (oran). Skid-steer dönüşte ilerlemeye göre çok daha fazla kayar.
SLIP_LINEAR, SLIP_TURN, SLIP_NOISE = 0.94, 0.85, 0.05

# Derinlik kamerası (D435 benzeri) sanal ızgarası.
DEPTH_W, DEPTH_H = 64, 36
DEPTH_HFOV = math.radians(87)
DEPTH_VFOV = math.radians(58)

# Simülasyonda bir göze çizilecek aynı üründen en çok koli (görüntüye sığsın).
MAX_SIM_QTY = 6


@dataclass
class SimRack:
    code: str
    x: float
    y: float
    yaw: float  # rad
    positions: int
    levels: int
    bay_w: float
    depth: float
    level_h: float
    base: float = 0.0  # alt katın yerden yüksekliği (üst üste konan raflar)


@dataclass
class CameraTarget:
    """Bir kameranın o an baktığı raf gözü (yoksa `location` None)."""

    location: str | None
    rack: str | None = None
    distance_m: float | None = None


def _aabb_edges(b: np.ndarray) -> list[tuple[float, float, float, float]]:
    x0, y0, _, x1, y1, _ = b
    return [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]


def _walls(width: float, length: float) -> np.ndarray:
    t = 0.2
    return np.array(
        [
            (-t, -t, 0, width + t, 0.0, WALL_H),
            (-t, length, 0, width + t, length + t, WALL_H),
            (-t, 0, 0, 0.0, length, WALL_H),
            (width, 0, 0, width + t, length, WALL_H),
        ],
        dtype=np.float64,
    )


class SimWorld:
    def __init__(self, warehouse_id: int, chassis: Chassis, lidar_z: float = 0.25) -> None:
        self._lock = threading.RLock()
        self.chassis = chassis
        self.lidar_z = lidar_z
        self.warehouse_id = warehouse_id
        self.rng = np.random.default_rng(7)
        self.rng_motion = np.random.default_rng(11)  # ayrı: LiDAR gürültü dizisi değişmesin
        self.slip: tuple[float, float, float] | None = None  # (ilerleme, dönüş, gürültü)

        # Sanal saat (sn). Fizik adımıyla ilerler; simülasyon hızlandırılınca duvar saatinden
        # hızlı akar. Dünyadaki bütün süreler (bekçi, sensör periyotları) buna göredir.
        self.t = 0.0

        # robot durumu
        self.x, self.y, self.yaw = 1.0, 1.0, 0.0
        self.target = (0.0, 0.0)  # istenen görev oranı (sol, sağ)
        self.duty = [0.0, 0.0]  # rampadan geçmiş görev oranı
        self.wheel = [0.0, 0.0]  # teker hızı (m/s)
        self.enabled = False
        self.estop_input = False  # sanal "donanım acil stop" (testler için)
        self.driver_fault = False  # sanal motor sürücü arızası (testler için)
        # Sanal motor gücü kesik (röle düştü, S-012): kart görev oranını uygular ama motorlar
        # dönmez ve akım çekmez (testler için).
        self.power_cut = False
        self.last_cmd = 0.0
        self.timeout_s = 0.4
        self.watchdog = False
        self.odo = [0.0, 0.0]  # tekerlerin katettiği yol (m), enkoder için
        self.battery_v = BATTERY_FULL_V
        self.collisions = 0
        self.bumped_at = -10.0

        # dünya
        self.width, self.length = 20.0, 12.0
        self.racks: list[SimRack] = []
        self.boxes3d = np.empty((0, 6))
        self.segments = np.empty((0, 4))
        self.expected: dict[str, list[tuple[str, str]]] = {}
        self.truth: dict[str, list[BoxTruth]] = {}
        self.anomalies: dict[str, str] = {}
        self.scenario: list[str] = []
        self.version = 0
        self._images: OrderedDict[tuple, bytes] = OrderedDict()
        self.load(warehouse_id)

    # --- kurulum -------------------------------------------------------------------------

    def load(self, warehouse_id: int) -> None:
        """Depo düzenini ve stok kaydını veritabanından okur; robotu başlangıca koyar."""
        with SessionLocal() as session:
            wh = session.get(Warehouse, warehouse_id)
            if wh is None:
                raise LookupError(f"Depo bulunamadı: {warehouse_id}")
            racks = session.scalars(
                select(Rack)
                .where(Rack.warehouse_id == warehouse_id)
                .options(selectinload(Rack.locations).selectinload(Location.expected_items))
            ).all()
            is_demo = wh.code == DEMO_CODE
            sim_racks, boxes, segs, expected = [], [], [], {}
            for r in racks:
                sim_racks.append(
                    SimRack(
                        code=r.code,
                        x=r.x,
                        y=r.y,
                        yaw=math.radians(r.yaw_deg),
                        positions=r.positions,
                        levels=r.levels,
                        bay_w=r.bay_width_m,
                        depth=r.depth_m,
                        level_h=r.level_height_m,
                        base=r.base_height_m or 0.0,
                    )
                )
                fp = rack_footprint(r)
                xs, ys = [p[0] for p in fp], [p[1] for p in fp]
                height = (r.base_height_m or 0.0) + r.levels * r.level_height_m + 0.05
                boxes.append((min(xs), min(ys), 0.0, max(xs), max(ys), height))
                segs += [(*fp[i], *fp[(i + 1) % 4]) for i in range(4)]
                for loc in r.locations:
                    # Stoktaki adet kadar koli: aynı KL numarası aynı ürünün kolileri (K-026)
                    expected[loc.code] = [
                        (e.code, e.description or "")
                        for e in sorted(loc.expected_items, key=lambda e: e.code)
                        for _ in range(max(1, min(e.quantity or 1, MAX_SIM_QTY)))
                    ]
            width, length = wh.width_m, wh.length_m

        fixed = OBSTACLES if is_demo else _walls(width, length)
        for b in fixed:
            if b[2] <= self.lidar_z <= b[5]:
                segs += _aabb_edges(b)
        with self._lock:
            self.warehouse_id = warehouse_id
            self.width, self.length = width, length
            self.racks = sim_racks
            self.boxes3d = np.vstack([fixed, np.array(boxes).reshape(-1, 6)])
            self.segments = np.array(segs, dtype=np.float64).reshape(-1, 4)
            self.expected = expected
            self._home = (
                (DOCK[0], DOCK[1], 0.0) if is_demo else (min(2.0, width / 4), length / 2, 0.0)
            )
            self.x, self.y, self.yaw = self._home
            self.duty, self.wheel, self.target = [0.0, 0.0], [0.0, 0.0], (0.0, 0.0)
            self.reset_truth(None)

    @property
    def home(self) -> tuple[float, float, float]:
        return self._home

    def reset_truth(self, seed: int | None) -> None:
        """Rafların gerçek içeriğini stok kaydına eşitler; `seed` verilirse anomali ekler."""
        with self._lock:
            self.truth = {
                loc: [BoxTruth(c, p) for c, p in items] for loc, items in self.expected.items()
            }
            self.anomalies, self.scenario = {}, []
            if seed is not None:
                try:
                    sc = build_scenario(self.expected, seed)
                    self.truth, self.anomalies, self.scenario = sc.truth, sc.anomalies, sc.summary
                except (IndexError, ValueError):
                    pass  # depo senaryo için çok küçük: anomalisiz devam
            self.version += 1
            self._images.clear()

    # --- sürüş (SimDrive bunları çağırır) --------------------------------------------------

    def command(self, left: float, right: float) -> None:
        with self._lock:
            self.target = (max(-1.0, min(1.0, left)), max(-1.0, min(1.0, right)))
            self.last_cmd = self.t
            self.watchdog = False

    def halt(self) -> None:
        with self._lock:
            self.target = (0.0, 0.0)
            self.duty = [0.0, 0.0]

    def set_pose(self, x: float, y: float, yaw: float) -> None:
        with self._lock:
            self.x, self.y, self.yaw = x, y, yaw
            self.wheel = [0.0, 0.0]

    def set_motion_error(self, realistic: bool) -> None:
        """Tekerlerin kaymasını açar/kapatır. Açıkken robotun gerçek hareketi odometrinin
        (komut ya da enkoder) bildirdiğinden sapar; konum tahmini gerçek robottaki gibi kayar."""
        with self._lock:
            self.slip = (SLIP_LINEAR, SLIP_TURN, SLIP_NOISE) if realistic else None

    def pose(self) -> tuple[float, float, float]:
        with self._lock:
            return self.x, self.y, self.yaw

    def motor_current(self) -> tuple[float, float]:
        """Sanal motor akımı (A): görev oranıyla artar; güç kesikse 0."""
        with self._lock:
            if self.power_cut:
                return (0.0, 0.0)
            return tuple(  # type: ignore[return-value]
                round(SIM_IDLE_A + SIM_A_PER_DUTY * abs(d), 2) if abs(d) > 0.01 else 0.0
                for d in self.duty
            )

    def step(self, dt: float) -> None:
        """Fiziği `dt` kadar ilerletir (çalışma zamanı her döngüde çağırır)."""
        with self._lock:
            self.t += dt
            if self.t - self.last_cmd > self.timeout_s and any(self.target):
                self.target = (0.0, 0.0)  # kartın bekçisi: komut kesildi → dur
                self.watchdog = True
            want = self.target if self.enabled and not self.estop_input else (0.0, 0.0)
            alpha = 1 - math.exp(-dt / MOTOR_TAU_S)
            for i in (0, 1):
                step = RAMP_PER_S * dt
                self.duty[i] += max(-step, min(step, want[i] - self.duty[i]))
                goal = 0.0 if self.power_cut else self.duty[i] * self.chassis.max_speed_mps
                self.wheel[i] += (goal - self.wheel[i]) * alpha
                self.odo[i] += self.wheel[i] * dt
            v, w = body_velocity(self.wheel[0], self.wheel[1], self.chassis)
            if self.slip is not None:
                kv, kw, noise = self.slip
                v *= kv * (1 + self.rng_motion.normal(0, noise))
                w *= kw * (1 + self.rng_motion.normal(0, noise))
            nx, ny, nyaw = integrate(self.x, self.y, self.yaw, v, w, dt)
            if self._blocked(nx, ny):
                if not self._blocked(self.x, self.y) or self._clearance(nx, ny) < self._clearance(
                    self.x, self.y
                ):
                    nx, ny = self.x, self.y  # çarptı: yerinde kalır (dönebilir)
                    self.wheel = [0.0, 0.0]
                    if self.t - self.bumped_at > 1.0:
                        self.collisions += 1
                    self.bumped_at = self.t
            self.x, self.y, self.yaw = nx, ny, nyaw
            load = abs(self.duty[0]) + abs(self.duty[1])
            self.battery_v = max(10.5, self.battery_v - (0.00002 + 0.00006 * load) * dt)

    def _clearance(self, x: float, y: float) -> float:
        s = self.segments
        if not len(s):
            return math.inf
        px, py, qx, qy = s[:, 0], s[:, 1], s[:, 2], s[:, 3]
        ex, ey = qx - px, qy - py
        t = np.clip(((x - px) * ex + (y - py) * ey) / np.maximum(ex * ex + ey * ey, 1e-12), 0, 1)
        return float(np.hypot(px + t * ex - x, py + t * ey - y).min())

    def _blocked(self, x: float, y: float) -> bool:
        return self._clearance(x, y) < ROBOT_RADIUS

    # --- LiDAR (SimLidar) ----------------------------------------------------------------

    def lidar_scan(
        self,
        mount: tuple[float, float, float],
        fov: float,
        count: int,
        min_range: float,
        max_range: float,
        noise: float = 0.008,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Sensör eksenindeki (açılar, menziller). Vuruş yoksa menzil NaN."""
        with self._lock:
            x, y, yaw = self.x, self.y, self.yaw
            segs = self.segments
        mx, my, myaw = mount
        c, s = math.cos(yaw), math.sin(yaw)
        ox, oy = x + c * mx - s * my, y + s * mx + c * my
        angles = np.linspace(-fov / 2, fov / 2, count)
        a = angles + yaw + myaw
        dx, dy = np.cos(a)[:, None], np.sin(a)[:, None]
        px, py = segs[:, 0][None], segs[:, 1][None]
        ex, ey = (segs[:, 2] - segs[:, 0])[None], (segs[:, 3] - segs[:, 1])[None]
        denom = dx * ey - dy * ex
        denom = np.where(np.abs(denom) < 1e-12, np.nan, denom)
        t = ((px - ox) * ey - (py - oy) * ex) / denom
        u = ((px - ox) * dy - (py - oy) * dx) / denom
        hit = (t > 0) & (u >= 0) & (u <= 1)
        ranges = np.where(hit, t, np.inf).min(axis=1) if segs.size else np.full(count, np.inf)
        ranges = ranges + self.rng.normal(0, noise, count)
        ranges[(ranges < min_range) | (ranges > max_range)] = np.nan
        return angles, ranges

    # --- derinlik kamerası (SimDepth) --------------------------------------------------------

    def depth_image(
        self, mount: tuple[float, float, float], pitch: float, max_range: float
    ) -> np.ndarray:
        """Öne bakan derinlik kamerasının (DEPTH_H × DEPTH_W) görüntüsü: optik eksen boyunca
        metre. Vuruş yoksa 0 (RealSense'in "geçersiz" değeri)."""
        with self._lock:
            x, y, yaw = self.x, self.y, self.yaw
            boxes = self.boxes3d
        mx, my, mz = mount
        c, s = math.cos(yaw), math.sin(yaw)
        origin = np.array([x + c * mx - s * my, y + s * mx + c * my, mz])
        fx = (DEPTH_W / 2) / math.tan(DEPTH_HFOV / 2)
        fy = (DEPTH_H / 2) / math.tan(DEPTH_VFOV / 2)
        u = (np.arange(DEPTH_W) + 0.5 - DEPTH_W / 2) / fx
        v = (np.arange(DEPTH_H) + 0.5 - DEPTH_H / 2) / fy
        uu, vv = np.meshgrid(u, v)
        # Piksel ışını kamera ekseninde (uu, vv, 1): x sağ, y aşağı, z ileri. Robot eksenine
        # (ileri, sol, yukarı) çevrilir; pitch > 0 kameranın aşağı baktığı açıdır.
        cp, sp = math.cos(pitch), math.sin(pitch)
        fwd = cp - sp * vv
        up = -sp - cp * vv
        left = -uu
        dirs = np.stack([c * fwd - s * left, s * fwd + c * left, up], axis=-1).reshape(-1, 3)
        dirs[np.abs(dirs) < 1e-9] = 1e-9
        inv = 1.0 / dirs
        t1 = (boxes[:, :3][None] - origin) * inv[:, None]
        t2 = (boxes[:, 3:][None] - origin) * inv[:, None]
        tmin = np.minimum(t1, t2).max(axis=2)
        tmax = np.maximum(t1, t2).min(axis=2)
        hit = (tmax >= tmin) & (tmin > 0.05)
        t = np.where(hit, tmin, np.inf).min(axis=1)
        floor = np.where(dirs[:, 2] < 0, -origin[2] / dirs[:, 2], np.inf)
        # Işın yönünün kamera eksenindeki z bileşeni 1 olduğundan t doğrudan optik derinliktir.
        depth = np.minimum(t, floor)
        depth = np.where((depth > 0.1) & (depth < max_range), depth, 0.0)
        depth = depth * (1 + self.rng.normal(0, 0.004, depth.shape))
        return depth.reshape(DEPTH_H, DEPTH_W).astype(np.float32)

    @staticmethod
    def depth_intrinsics() -> tuple[float, float, float, float]:
        fx = (DEPTH_W / 2) / math.tan(DEPTH_HFOV / 2)
        fy = (DEPTH_H / 2) / math.tan(DEPTH_VFOV / 2)
        return fx, fy, DEPTH_W / 2, DEPTH_H / 2

    # --- kameralar (SimCamera) ---------------------------------------------------------------

    def camera_target(self, side: str, height_mm: float) -> CameraTarget:
        """Robotun `side` yanındaki, `height_mm` yüksekliğindeki kameranın gördüğü raf gözü."""
        with self._lock:
            x, y, yaw = self.x, self.y, self.yaw
            racks = list(self.racks)
        look = yaw + {"left": math.pi / 2, "right": -math.pi / 2}.get(side, 0.0)
        best: CameraTarget = CameraTarget(None)
        for r in racks:
            c, s = math.cos(r.yaw), math.sin(r.yaw)
            dx, dy = x - r.x, y - r.y
            lx, ly = c * dx + s * dy, -s * dx + c * dy  # rafın yerel ekseninde kamera
            dist = -ly  # ön yüz yerel y=0; koridor y<0 tarafında
            if not 0.25 <= dist <= 2.6 or not 0 <= lx <= r.positions * r.bay_w:
                continue
            # Kamera rafın içine doğru (yerel +y) bakıyor olmalı.
            facing = math.cos(look - (r.yaw + math.pi / 2))
            if facing < math.cos(math.radians(35)):
                continue
            rel = height_mm / 1000 - r.base
            level = int(rel // r.level_h) + 1 if rel >= 0 else 0
            pos = min(r.positions, int(lx // r.bay_w) + 1)
            loc = location_code(r.code, level, pos) if 1 <= level <= r.levels else None
            # Üst üste raflarda (aynı uzaklık) kameranın yüksekliğine denk gelen raf seçilir.
            if best.distance_m is not None and (
                dist > best.distance_m + 0.02
                or (dist >= best.distance_m - 0.02 and (loc is None or best.location))
            ):
                continue
            best = CameraTarget(loc, r.code, dist)
        return best

    def view_geometry(self, side: str, height_mm: float, depth_m: float = 0.0) -> Gorus | None:
        """Sanal kameranın çizdiği karenin geometrisi. Kare, kameranın baktığı gözü tam karşıdan
        ve kenardan kenara gösterir (`render_location_image`): yatay görüş gözün genişliğini,
        dikey görüş katın yüksekliğini etiket derinliğinde tam kaplar. Görüntüdeki kodun yeri bu
        geometriyle izdüşürülünce (services/izdusum.py) çizildiği göze düşer."""
        target = self.camera_target(side, height_mm)
        if target.location is None or target.distance_m is None:
            return None
        with self._lock:
            r = next((q for q in self.racks if q.code == target.rack), None)
        if r is None:
            return None
        _, level, pos = target.location.rsplit("-", 2)
        level, pos = int(level), int(pos)
        along = (pos - 0.5) * r.bay_w
        c, s = math.cos(r.yaw), math.sin(r.yaw)
        d = target.distance_m
        x, y = r.x + c * along + s * d, r.y + s * along - c * d  # yerel (along, −d)
        z = r.base + (level - 0.5) * r.level_h
        reach = d + depth_m
        return Gorus(
            x,
            y,
            z,
            r.yaw + math.pi / 2,
            2 * math.atan(r.bay_w / 2 / reach),
            2 * math.atan(r.level_h / 2 / reach),
            1280,
            800,
        )

    def boxes_at(self, location: str | None) -> list[BoxTruth]:
        with self._lock:
            return list(self.truth.get(location or "", ()))

    def camera_jpeg(
        self, side: str, height_mm: float, max_w: int | None = None
    ) -> tuple[bytes, CameraTarget]:
        target = self.camera_target(side, height_mm)
        key = (target.location, target.rack is not None, self.version, max_w)
        with self._lock:
            hit = self._images.get(key)
            if hit is not None:
                self._images.move_to_end(key)
                return hit, target
        if target.location is None:
            data = _blank_view(target.rack is not None)
        else:
            seed = zlib.crc32(f"{target.location}/{self.version}".encode())
            data = render_location_image(
                self.boxes_at(target.location), random.Random(seed), location_label=target.location
            )
        if max_w:
            img = Image.open(io.BytesIO(data))
            if img.width > max_w:
                img = img.resize((max_w, round(img.height * max_w / img.width)))
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=78)
                data = buf.getvalue()
        with self._lock:
            self._images[key] = data
            while len(self._images) > 160:
                self._images.popitem(last=False)
        return data, target


def _blank_view(rack_ahead: bool) -> bytes:
    """Kamera bir raf gözüne bakmıyorken gördüğü: rafın üstündeki boşluk ya da uzak duvar."""
    w, h = 1280, 800
    base = (58, 62, 70) if rack_ahead else (40, 44, 50)
    rng = np.random.default_rng(3 if rack_ahead else 4)
    grad = np.linspace(1.08, 0.86, h)[:, None, None]
    a = np.clip(np.array(base)[None, None, :] * grad + rng.normal(0, 3.0, (h, w, 3)), 0, 255)
    buf = io.BytesIO()
    Image.fromarray(a.astype(np.uint8)).save(buf, format="JPEG", quality=80)
    return buf.getvalue()
