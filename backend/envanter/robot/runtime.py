"""Robot çalışma zamanı: bütün aygıtları 20 Hz'lik tek bir denetim döngüsünde birleştirir.

Her döngüde sırayla:
  1. Aygıtları oku (sürüş kartı, LiDAR, derinlik kamerası, oyun kolu).
  2. Kimin sürdüğüne karar ver: acil duruş > elle sürüş (kol, sonra arayüz) > görev > bekleme.
  3. Engel korumasını uygula, ivmeyi sınırla.
  4. (v, ω) isteğini sol/sağ görev oranına çevirip sürüş kartına yolla.
  5. Konumu güncelle; durumu ve LiDAR/derinlik noktalarını dijital ikize yayınla.

Kipler:
  idle     komut yok, robot duruyor
  manual   operatör sürüyor (ölü adam anahtarı basılı)
  auto     görev sürüyor
  estop    yazılımsal acil duruş kilitli; elle kaldırılana kadar hareket yok
  offline  sürüş kartı bağlı değil

Konum (pose) kaynağı:
  sim      simülasyon dünyasının gerçek konumu
  enkoder  teker enkoderleri (takılınca; Ayarlar → Robot → enkoder sayımı)
  komut    enkoder yokken: karta uygulanan görev oranından açık çevrim tahmin. Kayar.

Konumlama (Ayarlar → Konumlama): "enkoder" ve "komut" tahminleri kayar; LiDAR ile sürekli
düzeltilmeleri gerekir. Bunu ROS 2 yapar (K-013): köprü düğümü LiDAR turunu ve odometriyi
ROS'a taşır, AMCL'nin map→odom dönüşümünü geri getirir (`ros.py`); tam turda yolu Nav2
planlar ve hız komutu buraya görev isteği olarak gelir. ROS'suz yedek: `localization.py`.
Konum "güvenilir" olduğu sürece konuma dayalı görev (tam tur) çalışabilir; değilse görev
durur ve operatör "Konumu ayarla" ile düzeltir. Simülasyonda varsayılan olarak gerçek konum
kullanılır; "gerçekçi konum" ayarı açılırsa sanal robot da gerçek robotun yolundan geçer
(kayan tahmin + konumlama).

`odom`: hiç düzeltilmeyen, bu yüzden hiç sıçramayan odometri konumu (ROS'un odom ekseni).

Döngü `step(dt)` ile elle de ilerletilebilir: testler iş parçacığı başlatmadan, sanal saatle
görevleri saniyeler içinde uçtan uca çalıştırır.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import json
import logging
import math
import threading
import time

import numpy as np
from sqlalchemy import select

from ..config import get_settings
from ..db import SessionLocal
from ..models import Warehouse
from ..services.audit import audit
from ..services.capture import capture_and_read
from ..services.live import broker
from ..services.settings_store import store
from ..services.telemetry import ingest_telemetry
from .depth import DepthCamera, RealSenseDepth, SimDepth
from .drive import Drive, DriveState, SerialDrive, SimDrive
from .drivelog import DriveLog
from .encoder import PicoEncoder, wrap_delta
from .gamepad import GamepadReader, PadCommand
from .gezgin import Gezgin
from .haritaci import Haritaci
from .hizalama import parse as parse_depo
from .hizalama import pose_to_depo
from .kinematics import Chassis, body_velocity, clamp, integrate, mix, shape_axis, slew, wrap_angle
from .lidar import Lidar, open_lidar
from .lidar.sim import SimLidar
from .localization import LayoutMap, Localizer, shift_points
from .mast import SerialMast, SimMast
from .missions import MissionRunner
from .ros import RosLink
from .safety import REAR_VISIBLE_SPAN_DEG, SafetyState, evaluate
from .world import SimWorld

log = logging.getLogger("depogoz.robot")

# Hız kademeleri (elle sürüş hızının oranı): Hassas, Normal, Hızlı. Arayüzdeki SPEED_MODES ile
# aynı olmalı (web/src/pages/drive/prefs.ts); koldaki △/✕ bunlar arasında geçer.
SPEED_STEPS = (0.12, 0.45, 1.0)
# R2 ile acil durduktan sonra bu süre geçmeden R1+R2 kaldırmaz: panikle iki tetiğe birden
# basınca robot durup hemen serbest kalmasın.
PAD_RESET_GUARD_S = 1.0
# R2 analog tetiği [-1 bırakılmış, 1 sonuna kadar]: acil dur için en az ~%80 basılmış olmalı.
R2_STOP_AXIS = 0.6
# Kol tuşlarının ekrandaki adları (acil duruş nedeninde yazılır).
PAD_LABEL = {"cross": "✕", "circle": "○", "square": "□", "triangle": "△"}


def manual_turn(f: float, t: float, tv: float, rc) -> tuple[float, float]:
    """Elle sürüşte dönüş hedefi (rad/s) ve yay eğriliği payı.

    f, t: ileri ve dönüş isteği ([−1, 1], hız kipiyle ölçekli); tv: ileri hız hedefi (m/s).
    Yalnız dönüş (ileri yok): yerinde tam dönüş. İleri ile birlikte: robot yay çizer; yarıçap
    `manual_arc_radius_m` / yan payı (tam ileri + tam yan = en dar yay, tam ileri + biraz yan =
    geniş yay). Arada yumuşak geçiş. Dönüş hızı ileri hızla orantılı olduğu için ikisi birlikte
    başlar; önceki "ileri hızdan bağımsız tam dönüş" yarıçapı ~20 cm'ye indirip robotu yerinde
    döner gibi yapıyordu (22 Kasım).
    """
    if t == 0.0:
        return 0.0, 0.0
    m = max(abs(f), abs(t))
    fwd, side = abs(f) / m, abs(t) / m  # isteğin yönü (hız kipinden bağımsız)
    g = min(1.0, fwd / 0.25)  # ileri payı küçükse yerinde dönüşe yakın
    k = math.copysign(side / rc.manual_arc_radius_m, t)  # eğrilik (1/m), sola +
    spin = t * rc.manual_turn_rps
    arc_k = g * k
    return (1.0 - g) * spin + arc_k * abs(tv), arc_k


RATE_HZ = 20.0
PUBLISH_PERIOD_S = 0.2
SENSOR_STALE_S = 0.7
HOLD_S = 1.0  # arayüzden sürüşte denetim bu kadar süre komut gelmezse bırakılır
POSE_SAVE_PERIOD_S = 5.0
MAP_DEPTH_POINTS = 700
REBUILD_SECTIONS = {"robot", "lidar", "depth", "gamepad", "general", "localization"}
POSE_GAIN = 0.5  # konumlama tahminine her güncellemede yaklaşma oranı (yumuşak düzeltme)
POSE_SNAP_M = 0.5  # tahmin bundan uzaktaysa (ilk oturma) konum doğrudan alınır
SCAN_LAG_MAX_S = 0.3
GEAR_IDLE_S = 60.0  # bu kadar süre sürülmezse yön seçici N'e döner
# Motor gücü kesik sayılır: bir tarafta görev oranı ≥ POWER_CUT_DUTY iken iki motorun akım
# tepesi POWER_CUT_S boyunca POWER_CUT_A'nın altında. Robotta yürürken 1,8–3,7 A görüldü;
# röle düştüğünde %45'te 0 A. Gezginin "Dönerken takıldı" (2 sn) kararından önce gelmeli.
POWER_CUT_DUTY = 0.25
POWER_CUT_A = 0.2
POWER_CUT_S = 0.6
POWER_CUT_MSG = (
    "Motor gücü kesildi (röle düşmüş olabilir): motorlar akım çekmiyor. "
    "Röleyi ve motor beslemesini kontrol edin, sonra görevi sürdürün"
)


POST_MASK_MARGIN_M = 0.03  # profilin çevresinde atılan pay (ölçüm gürültüsü)


def mask_posts(pts: np.ndarray) -> np.ndarray:
    """Gövdedeki profillere ve LiDAR hizasındaki bataryalara düşen LiDAR noktalarını atar.

    Yalnız gövdenin içindeki (tamponlar arası, tekerler dahil genişlik) ve bir profilin ya da
    bataryanın hemen çevresindeki noktalar atılır: engel koruması gövde dışına baktığı için
    etkilenmez.
    """
    rc = store.robot
    posts = rc.posts
    above = store.lidar.z_m - rc.deck_height_m  # tarama düzleminin üst plakadan yüksekliği
    batteries = [
        b
        for b in rc.batteries
        if b.z_m - POST_MASK_MARGIN_M <= above <= b.z_m + b.height_m + POST_MASK_MARGIN_M
    ]
    # Kule, gövde profillerinin üstündeki platformdan yukarı çıkar.
    mast_base = max((p.height_m for p in posts), default=0.0)
    mast = [rc.mast_x_m, rc.mast_x_m - rc.mast_gap_m] if above >= mast_base else []
    if not (posts or batteries or mast) or not len(pts):
        return pts
    sc = store.safety
    body = (np.abs(pts[:, 0]) <= sc.robot_length_m / 2) & (np.abs(pts[:, 1]) <= sc.robot_width_m / 2)
    if not body.any():
        return pts
    hit = np.zeros(len(pts), dtype=bool)
    for p in posts:
        half = p.size_m / 2 + POST_MASK_MARGIN_M
        hit |= (np.abs(pts[:, 0] - p.x_m) <= half) & (np.abs(pts[:, 1] - p.y_m) <= half)
    half = rc.mast_size_m / 2 + POST_MASK_MARGIN_M
    for x in mast:
        hit |= (np.abs(pts[:, 0] - x) <= half) & (np.abs(pts[:, 1]) <= half)
    for b in batteries:
        dx, dy = (b.width_m, b.length_m) if b.across else (b.length_m, b.width_m)
        hit |= (np.abs(pts[:, 0] - b.x_m) <= dx / 2 + POST_MASK_MARGIN_M) & (
            np.abs(pts[:, 1] - b.y_m) <= dy / 2 + POST_MASK_MARGIN_M
        )
    keep = ~(hit & body)
    return pts if keep.all() else pts[keep]


class RobotError(RuntimeError):
    """İstek şu an yerine getirilemiyor (API 409 döner)."""


class RobotRuntime:
    def __init__(self, hub, loop: asyncio.AbstractEventLoop | None = None) -> None:
        self.hub = hub
        self.loop = loop
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._dirty = False
        self._pool: concurrent.futures.ThreadPoolExecutor | None = None

        self.world: SimWorld | None = None
        self.drive: Drive | None = None
        self.encoder: PicoEncoder | None = None
        self.mast: SerialMast | SimMast | None = None  # direk motoru (deneme düğmeleri)
        self._encoder_ok = False  # son adımda taze enkoder verisi vardı
        self.lidar: Lidar | None = None
        self.depth: DepthCamera | None = None
        self.gamepad: GamepadReader | None = None
        self.localizer: Localizer | None = None
        self.ros = RosLink()
        self.chassis = Chassis(0.4, 0.6, 0.65)
        self.warehouse_id: int | None = None
        self.missions = MissionRunner(self)

        # durum
        self.t = 0.0  # sanal saat (sn)
        self.x = self.y = self.yaw = 0.0
        self.odom: tuple[float, float, float] = (0.0, 0.0, 0.0)
        self.odom_twist = (0.0, 0.0)  # odometrinin ölçtüğü gövde hızı (v, ω)
        self.scan_seq = 0  # işlenen LiDAR turlarının sayacı (ROS köprüsü bununla bekler)
        self.v = self.w = 0.0  # ivme sınırından geçmiş, uygulanan istek
        self.mode = "offline"
        self.state = "offline"
        self.source: str | None = None  # elle sürüşün kaynağı: "kol" | "web"
        self.pose_source = "yok"
        self.pose_ref: str | None = None  # "harita": konum kayıtlı haritadan (depoya oturtulmuş)
        self.estop = False
        self.estop_reason: str | None = None
        # Sürücü arızası kilidi: arıza görülünce iki taraf durur; arıza kalkıp elle sürüşün
        # ölü adam anahtarı bırakılana kadar yeniden sürülmez.
        self.drive_fault = False
        # Motor gücü kesik (S-012): kart güç uyguladığı hâlde motorlar akım çekmiyor; röle
        # modülü düşmüş olabilir. Görev duraklatılır; akım yeniden görülünce kalkar.
        self.motor_power_cut = False
        self._power_cut_since: float | None = None
        self.safety = SafetyState()
        self.sim_speed = 1
        self.battery_v: float | None = None
        self._battery_warned = False
        self._web: dict | None = None
        # Robottaki kolun hız oranı: arayüzdeki hız kademesinden gelir (son seçen arayüz geçerli).
        # Sunucu yeniden başlayınca 1'e döner, yani kol yine en çok "Elle sürüş hızı" ile gider.
        self.pad_scale = SPEED_STEPS[1]
        # Kabin ile robottaki kolun paylaştığı seçimler (ikisi de değiştirebilir, ikisi de görür):
        self.gear = 0  # yön seçici: -1 GERİ, 0 N (kol sürmez), 1 İLERİ
        self._gear_idle_from = 0.0  # son hareketin ya da yön seçiminin zamanı (self.t)
        self.front_view = "color"  # ön görüntü: "color" | "depth"
        self._estop_wall = 0.0
        self._r1_seen = -10.0  # R1'in en son basılı görüldüğü an (R2 titremesine karşı)
        self._combo_lock = False  # R1+R2 görüldü; iki tetik bırakılana kadar R2 acil dur değil
        self.haritaci = Haritaci(get_settings().data_dir / "haritalar")
        dims = lambda: (store.safety.robot_length_m / 2, store.safety.robot_width_m / 2)  # noqa: E731
        self.haritaci.shelves = self._rack_keepout
        self.haritaci.dims = dims
        self.gezgin = Gezgin(self.haritaci, dims, self._rack_keepout)
        self._drive_log = DriveLog(get_settings().data_dir / "surus_kaydi.csv")
        self._holder: tuple[str, str, float] | None = None  # (istemci, kullanıcı, son komut)
        self._enc: tuple[int, int, int] | None = None
        self._sim_truth = True  # simülasyonda konum sanal dünyadan mı alınıyor
        self._loc_scan: object = None  # konumlamanın işlediği son LiDAR turu
        self._loc_was_tracking = False
        self._scan_cache: tuple[object, np.ndarray | None] = (None, None)
        self._rear_visible = False  # son LiDAR turu arkayı da kapsıyor mu
        self._drive_state = DriveState()
        self._collisions = 0
        self._last_publish = 0.0
        self._last_pose_save = 0.0
        self._drive_was_ok = False

    # --- yaşam döngüsü -------------------------------------------------------------------

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        store.subscribe(self._on_settings)
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="robot", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        store.unsubscribe(self._on_settings)
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=6)
        self.missions.stop("sistem")
        self.gezgin.stop("Sunucu kapanıyor")
        self.haritaci.close()
        self._teardown()
        if self._pool:
            self._pool.shutdown(wait=False)

    def _on_settings(self, section: str) -> None:
        if section in REBUILD_SECTIONS:
            self._dirty = True
        elif section == "cameras":
            self._reload_cameras()

    def restart(self) -> None:
        """Aygıtları yeniden kurar (arayüzdeki "yeniden bağlan")."""
        self._dirty = True

    def _reload_cameras(self) -> None:
        if self.hub is None:
            return
        if self.loop is not None and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self.hub.reload(), self.loop)
        else:
            asyncio.run(self.hub.reload())

    def _resolve_warehouse(self) -> int | None:
        wanted = store.general.warehouse_id
        with SessionLocal() as session:
            if wanted is not None and session.get(Warehouse, wanted) is not None:
                return wanted
            return session.scalar(select(Warehouse.id).order_by(Warehouse.id).limit(1))

    def build(self) -> None:
        """Ayarlara göre aygıtları kurar ve başlatır."""
        rc = store.robot
        self.chassis = Chassis(
            rc.track_width_m, rc.max_speed_mps, rc.turn_efficiency, rc.max_duty, rc.spin_min_duty
        )
        self.warehouse_id = self._resolve_warehouse()
        simulate = store.simulation
        lc = store.localization
        self.world = None
        self.localizer = None
        self._sim_truth = True
        if simulate and self.warehouse_id is not None:
            self.world = SimWorld(self.warehouse_id, self.chassis, store.lidar.z_m)
            self._sim_truth = not lc.sim_realistic
            self.world.set_motion_error(lc.sim_realistic)
            self.drive = SimDrive(self.world, rc)
            self.mast = SimMast()
            self.lidar = SimLidar(self.world, store.lidar) if store.lidar.driver != "off" else None
            self.depth = SimDepth(self.world, store.depth) if store.depth.enabled else None
            self.x, self.y, self.yaw = self.world.pose()
        elif not simulate:
            self.drive = SerialDrive(rc)
            self.mast = SerialMast(rc)
            if rc.encoder_ticks_per_rev and rc.encoder_source == "pico":
                self.encoder = PicoEncoder(rc)
            self.lidar = open_lidar(store.lidar)
            self.depth = RealSenseDepth(store.depth) if store.depth.enabled else None
            self._load_pose()
        pose = (self.x, self.y, self.yaw)
        self.odom = pose if self._sim_truth and self.world is not None else (0.0, 0.0, 0.0)
        self.odom_twist = (0.0, 0.0)
        self.ros.limits = (
            lc.max_sigma_xy_m,
            math.radians(lc.max_sigma_yaw_deg),
            lc.lost_after_s,
        )
        if lc.mode == "ros":
            # Bilinen son konum, köprü bağlanınca AMCL'ye başlangıç konumu olarak gider.
            self.ros.set_initial_pose(pose, self.odom)
        self.gamepad = GamepadReader(store.gamepad) if store.gamepad.enabled else None
        self._build_localizer()
        self._encoder_ok = False
        for dev in (self.drive, self.mast, self.encoder, self.lidar, self.depth, self.gamepad):
            if dev is not None:
                dev.start()
        self._enc = None
        self._scan_cache = (None, None)
        self._collisions = 0
        self.v = self.w = 0.0
        self._reload_cameras()
        log.info(
            "Robot çalışma zamanı kuruldu: %s, depo=%s",
            "simülasyon" if self.world else "gerçek donanım",
            self.warehouse_id,
        )

    def _build_localizer(self) -> None:
        """Konumlamayı kurar: depo düzeninden harita + başlangıç konumunun çevresinde arama."""
        lc = store.localization
        self._loc_scan, self._loc_was_tracking = None, False
        if (
            lc.mode != "builtin"
            or self.lidar is None
            or self.warehouse_id is None
            or (self.world is not None and self._sim_truth)
        ):
            return
        try:
            self.localizer = Localizer(LayoutMap.from_db(self.warehouse_id, lc.use_walls), lc)
            self.localizer.reset(self.x, self.y, self.yaw)
        except (LookupError, ValueError) as e:
            log.warning("Konumlama kurulamadı: %s", e)

    def _teardown(self) -> None:
        for dev in (self.mast, self.gamepad, self.depth, self.lidar, self.encoder, self.drive):
            if dev is not None:
                try:
                    dev.stop()
                except Exception:
                    log.exception("Aygıt kapatılamadı: %s", type(dev).__name__)
        self.drive = self.encoder = self.lidar = self.depth = self.gamepad = None
        self.mast = None
        self._save_pose(force=True)

    def _run(self) -> None:
        period = 1.0 / RATE_HZ
        try:
            self.build()
        except Exception:
            log.exception("Robot çalışma zamanı kurulamadı")
        next_t = time.monotonic()
        last = next_t
        while not self._stop.is_set():
            try:
                if self._dirty:
                    self._dirty = False
                    self.missions.stop("ayar değişikliği")
                    self._teardown()
                    self.build()
                if self.world is not None:
                    for _ in range(self.sim_speed):
                        self.step(period)
                else:
                    now = time.monotonic()
                    self.step(clamp(now - last, 0.005, 0.25))
                    last = now
                self.publish()
            except Exception:
                log.exception("Denetim döngüsü hatası")
                if self.drive is not None:
                    self.drive.halt()
                self._stop.wait(0.5)
            next_t += period
            delay = next_t - time.monotonic()
            if delay > 0:
                self._stop.wait(delay)
            else:
                next_t = time.monotonic()

    # --- sensör yardımcıları ---------------------------------------------------------------

    def now(self) -> float:
        """Sanal saat: görevlerin beklemeleri buna göredir (simülasyon hızıyla ölçeklenir)."""
        return self.t

    @property
    def simulated(self) -> bool:
        return self.world is not None

    @property
    def rear_visible(self) -> bool:
        return self._rear_visible

    def map_depo(self) -> tuple[dict, tuple[float, float, float]] | None:
        """Robot kayıtlı bir haritada konumunu biliyor ve o harita bu depoya oturtulmuşsa
        (haritanın anlık görüntüsü, depo → harita dönüşümü). Tam tur bu yolla gezgine gider."""
        snap = self.haritaci.snapshot()
        if snap is None or snap["lost"] or snap["age"] > 1.0:
            return None
        t = parse_depo({"depo": snap.get("depo")}, self.warehouse_id)
        return None if t is None else (snap, t)

    @property
    def pose_reliable(self) -> bool:
        """Dünya konumuna dayalı görevler (tam tur) için yeterli mi?"""
        if self.pose_source == "sim" or self.map_depo() is not None:
            return True
        lc = store.localization
        if lc.mode == "ros":
            return self.ros.localized()
        return self.localizer is not None and self.localizer.reliable

    def pose_problem(self) -> str:
        """Konum neden güvenilir değil (operatöre gösterilen açıklama)."""
        # Önce kayıtlı haritada konum (sahada kullanılan yol); ROS / eski konumlama sonra.
        h = self.haritaci.status()
        if h.get("state") == "izliyor":
            if not h.get("located"):
                return f"Haritada konum aranıyor: {h.get('message') or 'robotun yerini gösterin'}"
            if h.get("lost"):
                return "Haritada konum kayboldu; Haritalama'da robotun yerini gösterin"
            snap = self.haritaci.snapshot()
            if snap is not None and snap["age"] > 1.0:
                return "Haritada konum bir saniyedir güncellenmiyor (LiDAR verisi geliyor mu?)"
            if parse_depo({"depo": (h.get("map") or {}).get("depo")}, self.warehouse_id) is None:
                return "Açık harita bu depoya yerleştirilmemiş (Haritalama → Raflar)"
        lc = store.localization
        if h.get("state") == "bos" and lc.mode == "ros" and not self.ros.localized():
            return (
                "Robot bir haritada konumlu değil: Haritalama'da kayıtlı haritayı açın "
                f"(ROS 2 ile çalışılıyorsa: {self.ros.problem()})"
            )
        if lc.mode == "ros":
            return self.ros.problem()
        loc = self.localizer
        if loc is None:
            return (
                "Konumlama kapalı ya da kurulamadı (Ayarlar → Konumlama; LiDAR ve depo düzeni "
                "gerekir)"
            )
        st = loc.status()
        return f"{st['label']}: {st['reason'] or 'tarama haritayla henüz eşleşmedi'}"

    def nav_ready(self) -> bool:
        """Tam turda yolu ROS 2 / Nav2 mi sürecek? (kip "ros" ve köprü + Nav2 hazır)"""
        return store.localization.mode == "ros" and self.ros.nav_ready()

    def latest_scan(self):
        """Son LiDAR turu, sensörün kendi ekseninde (ROS köprüsü için). Eskiyse None."""
        self.lidar_xy()
        scan = self._scan_cache[0]
        if scan is None or time.monotonic() - scan.stamp > SENSOR_STALE_S:
            return None
        return scan

    def drive_ready(self) -> bool:
        return self._drive_state.connected

    def lidar_xy(self) -> np.ndarray | None:
        """Son LiDAR turunun robot eksenindeki noktaları (N, 2). Veri yok/eskiyse None."""
        lidar = self.lidar
        if lidar is None:
            return None
        scan = lidar.latest()
        if scan is None or time.monotonic() - scan.stamp > SENSOR_STALE_S:
            return None
        if self._scan_cache[0] is scan:
            return self._scan_cache[1]
        lc = store.lidar
        in_fov = np.abs(scan.angles) <= math.radians(lc.fov_deg) / 2 + 1e-6
        # Kullanılan açı aralığı arkayı da kapsıyor mu? (Ölçüm gelmese de bakılan yön sayılır.)
        used = scan.angles[in_fov]
        self._rear_visible = bool(
            used.size and float(used.max() - used.min()) >= math.radians(REAR_VISIBLE_SPAN_DEG)
        )
        ok = in_fov & np.isfinite(scan.ranges)
        a, r = scan.angles[ok], scan.ranges[ok]
        if lc.upside_down:
            a = -a
        a = a + math.radians(lc.yaw_deg)
        pts = mask_posts(np.column_stack([r * np.cos(a) + lc.x_m, r * np.sin(a) + lc.y_m]))
        self._scan_cache = (scan, pts)
        self.scan_seq += 1
        return pts

    def depth_xyz(self) -> np.ndarray | None:
        depth = self.depth
        if depth is None:
            return None
        frame = depth.latest()
        if frame is None or time.monotonic() - frame.stamp > SENSOR_STALE_S + 0.3:
            return None
        return frame.points

    def camera_sides(self) -> dict[str, int]:
        """Etkin kameralardan sola ve sağa bakanların sayısı."""
        sides = [d.node.side for d in self.hub.devices.values()] if self.hub else []
        return {"left": sides.count("left"), "right": sides.count("right")}

    def camera_side(self) -> str:
        """Kameraların çoğunun baktığı yan (taramada raf o yanda tutulur; eşitlikte sol)."""
        n = self.camera_sides()
        return "right" if n["right"] > n["left"] else "left"

    def side_warning(self) -> str | None:
        """Kameralar iki yana bölünmüşse operatöre uyarı (robot yalnız çoğunluğun yanını döner)."""
        n = self.camera_sides()
        if not (n["left"] and n["right"]):
            return None
        side = "sağ" if self.camera_side() == "right" else "sol"
        return (
            f"Etkin kameralar iki yana bölünmüş (sol {n['left']}, sağ {n['right']}): robot rafa "
            f"{side} yanını dönecek. Bağlı olmayan kameraları Ayarlar → Kameralar'da devre dışı "
            "bırakın."
        )

    def _rack_keepout(self, snap: dict) -> list[tuple[float, float, float, float, float]]:
        """Haritaya yerleştirilmiş rafların harita eksenindeki kutuları (gezgin için yasak alan)."""
        t = parse_depo({"depo": snap.get("depo")}, self.warehouse_id)
        if t is None or self.warehouse_id is None:
            return []
        from ..models import Rack
        from .hizalama import to_map

        with SessionLocal() as session:
            racks = session.scalars(select(Rack).where(Rack.warehouse_id == self.warehouse_id)).all()
            boxes = []
            for r in racks:
                ox, oy = to_map(t, r.x, r.y)
                boxes.append(
                    (ox, oy, math.radians(r.yaw_deg) + t[2], r.positions * r.bay_width_m, r.depth_m)
                )
        return boxes

    def sim_box_counts(self) -> dict[str, int] | None:
        """Simülasyonda her kameranın baktığı gözdeki gerçek koli sayısı (ileride koli tespit
        modelinin vereceği değer)."""
        if self.world is None or not store.scan.sim_box_count or self.hub is None:
            return None
        out = {}
        for dev in self.hub.devices.values():
            target = self.world.camera_target(dev.node.side, dev.node.height_mm)
            if target.location is not None:
                out[dev.id] = len(self.world.boxes_at(target.location))
        return out

    def submit_capture(
        self, scan_id: str | None, hints: dict[str, str] | None = None, on_stage=None
    ) -> concurrent.futures.Future:
        """Bütün kameralardan çek-ve-oku işini arka planda başlatır. `on_stage`: okuma aşaması
        değişince (çekim, çözme, ...) kameraların iş parçacığından çağrılır."""
        # Çekim anındaki yer (depo ekseni): güvenilirse kodlar görüntüdeki yerlerine göre gözlere
        # dağıtılır ve aynı koli iki kez sayılmaz (services/izdusum.py). Güvenilmezse görevin
        # bildirdiği göz kullanılır.
        pose = (self.x, self.y, self.yaw) if self.pose_reliable else None
        coro = capture_and_read(
            self.hub,
            warehouse_id=self.warehouse_id,
            scan_id=scan_id,
            hints=hints,
            box_counts=self.sim_box_counts(),
            note="Robot kameralarıyla okuma",
            on_stage=on_stage,
            pose=pose,
        )
        if self.loop is not None and self.loop.is_running():
            return asyncio.run_coroutine_threadsafe(coro, self.loop)
        if self._pool is None:  # olay döngüsü yok (testler): kendi iş parçacığında çalıştır
            self._pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        return self._pool.submit(asyncio.run, coro)

    def submit_detect(self) -> concurrent.futures.Future:
        """Kameraların önizleme karelerinde kod arar (hızlı, düşük çözünürlük). Sonuç: görülen
        kod metinleri. Hedefli koridor taraması bununla nerede durup çekeceğine karar verir."""
        coro = self._detect_codes()
        if self.loop is not None and self.loop.is_running():
            return asyncio.run_coroutine_threadsafe(coro, self.loop)
        if self._pool is None:
            self._pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        return self._pool.submit(asyncio.run, coro)

    async def _detect_codes(self) -> set[str]:
        from ..services.decoder import quick_texts

        if self.hub is None:
            return set()
        frames = await self.hub.capture_all(full=False)
        texts: set[str] = set()
        for data in frames.values():
            if isinstance(data, Exception):
                continue
            texts |= await asyncio.to_thread(quick_texts, data, store.scan.barcode_formats)
        return texts

    # --- dış komutlar --------------------------------------------------------------------

    def teleop(self, client: str, actor: str, v: float, w: float, deadman: bool) -> dict:
        """Arayüzden sürüş isteği. v, w ∈ [−1, 1]. Denetim, ölü adam anahtarını basılı tutan
        ilk istemcidedir; bırakınca ya da bağlantı kopunca serbest kalır."""
        wall = time.monotonic()
        with self._lock:
            holder = self._holder
            if holder is not None and wall - holder[2] > HOLD_S:
                holder = self._holder = None
            if holder is not None and holder[0] != client:
                return {"control": False, "holder": holder[1]}
            if deadman:
                self._holder = (client, actor, wall)
            self._web = {
                "client": client,
                "actor": actor,
                "v": clamp(float(v), -1.0, 1.0),
                "w": clamp(float(w), -1.0, 1.0),
                "dm": bool(deadman),
                "at": wall,
            }
            return {"control": self._holder is not None, "holder": actor if self._holder else None}

    def set_pad_scale(self, value: float) -> float:
        """Robottaki kolun hız oranını ayarlar (0,1–1); elle sürüş hızının üstüne çıkamaz."""
        with self._lock:
            if not math.isfinite(value):  # bozuk mesaj sürüş bağlantısını düşürmesin
                return self.pad_scale
            self.pad_scale = clamp(float(value), 0.1, 1.0)
            return self.pad_scale

    def set_gear(self, gear: int) -> int:
        """Yön seçici (-1, 0, 1). Sürerken de değişir (kullanıcı isteği, 23 Kasım): robot bir
        anda ters yöne atılmaz, ivme sınırıyla yavaşlayıp döner. Acil duruşta yalnız N."""
        g = max(-1, min(1, int(gear)))
        with self._lock:
            if self.estop and g != 0:
                return self.gear
            self.gear = g
            self._gear_idle_from = self.t
            return g

    def step_speed(self, step: int) -> float:
        """Hız kademesini bir üst / alt kademeye alır (Hassas · Normal · Hızlı)."""
        i = min(range(len(SPEED_STEPS)), key=lambda k: abs(SPEED_STEPS[k] - self.pad_scale))
        return self.set_pad_scale(SPEED_STEPS[max(0, min(len(SPEED_STEPS) - 1, i + step))])

    def _pad_stick(self) -> list[float] | None:
        """Robottaki kolun sol çubuğu [sağ +, yukarı +], ölü bölgeyle; kabindeki joystick izler."""
        if self.gamepad is None:
            return None
        snap = self.gamepad.snapshot()
        if not snap.connected:
            return None
        cfg = store.gamepad
        ax = snap.axes
        sx, sy = ("rx", "ry") if cfg.drive_stick == "right" else ("lx", "ly")
        return [
            round(shape_axis(ax.get(sx, 0.0), cfg.deadzone, 0.0), 2),
            round(shape_axis(-ax.get(sy, 0.0), cfg.deadzone, 0.0), 2),
        ]

    def set_front_view(self, view: str) -> str:
        if view in ("color", "depth"):
            self.front_view = view
        return self.front_view

    def _pad_buttons(self, names: list[str]) -> None:
        """Robottaki kolun tuşları (basılma anları); hangi tuşun ne yaptığı Ayarlar → Oyun kolu'nda.

        Varsayılan: R2 acil dur · R1+R2 acil duruşu kaldır (OPTIONS da kaldırır) · ○ / □ yön
        ileri / geri (GERİ · N · İLERİ) · △ / ✕ hız kademesi · L2 ön görüntü renkli ↔ derinlik.
        """
        snap = self.gamepad.snapshot() if self.gamepad is not None else None
        held = snap.buttons if snap is not None else {}
        axes = getattr(snap, "axes", {}) or {}
        binds = store.gamepad.bindings
        stop_btn = binds.get("estop") or "r2"
        mod = binds.get("reset_modifier") or None
        action_of = {button: action for action, button in binds.items() if button}
        now = time.monotonic()
        if mod and held.get(mod):
            self._r1_seen = now
        if mod and held.get(mod) and held.get(stop_btn):
            self._combo_lock = True
        elif not (mod and held.get(mod)) and not held.get(stop_btn):
            self._combo_lock = False
        for name in names:
            combo = bool(mod) and (
                (name == stop_btn and held.get(mod)) or (name == mod and held.get(stop_btn))
            )
            if combo:
                self._combo_lock = True
            if name == stop_btn and not combo and (self._combo_lock or now - self._r1_seen < 0.5):
                # Analog tetik bırakılırken "basıldı" sinyalini titretebilir. Kaldırma
                # birleşiminden sonra iki tuş bırakılana kadar (ve değiştirici bırakıldıktan
                # sonraki 0,5 sn) acil dur sayılmaz; yoksa kaldırılır kaldırılmaz yeniden düşerdi.
                continue
            if (
                name == stop_btn
                and not combo
                and stop_btn in ("l2", "r2")
                and axes.get(stop_btn, 1.0) < R2_STOP_AXIS
            ):
                # Analog tetik hafif basılınca da "basıldı" der: acil dur için sonuna yakın.
                log.info(
                    "Kol %s hafif basıldı (%.2f): acil dur sayılmadı",
                    stop_btn,
                    axes.get(stop_btn, 0.0),
                )
                continue
            if combo or name == binds.get("estop_reset"):
                reset_btn = name == binds.get("estop_reset")
                if self.estop and (
                    reset_btn or time.monotonic() - self._estop_wall >= PAD_RESET_GUARD_S
                ):
                    try:
                        self.reset_estop("oyun kolu")
                    except RobotError:
                        pass
            elif name == stop_btn:
                log.info(
                    "Kol %s: acil dur (basılı: %s)",
                    stop_btn,
                    sorted(k for k, v in held.items() if v),
                )
                self.emergency_stop(
                    "oyun kolu", f"Koldan acil dur ({PAD_LABEL.get(stop_btn, stop_btn.upper())})"
                )
            else:
                action = action_of.get(name)
                if action == "gear_up":
                    self.set_gear(self.gear + 1)
                elif action == "gear_down":
                    self.set_gear(self.gear - 1)
                elif action == "speed_up":
                    self.step_speed(1)
                elif action == "speed_down":
                    self.step_speed(-1)
                elif action == "view_toggle":
                    self.set_front_view("depth" if self.front_view == "color" else "color")

    def release(self, client: str) -> None:
        with self._lock:
            if self._holder is not None and self._holder[0] == client:
                self._holder = None
            if self._web is not None and self._web["client"] == client:
                self._web = None

    def emergency_stop(self, actor: str, reason: str = "Operatör") -> None:
        with self._lock:
            if self.estop:
                return
            self.estop, self.estop_reason = True, reason
            self.v = self.w = 0.0
            self.gear = 0  # acil duruşta yön boşa alınır
            self._estop_wall = time.monotonic()
            if self.mast is not None:
                self.mast.halt("Acil duruş")
        if self.drive is not None:
            self.drive.halt()
        self.missions.on_estop()
        log.warning("ACİL DURUŞ: %s (%s)", reason, actor)
        if self.warehouse_id is not None:
            broker.event(self.warehouse_id, f"ACİL DURUŞ: {reason} ({actor})", "error")
        audit(actor, "robot.estop", detail={"reason": reason})

    def move_mast(self, direction: int, actor: str) -> None:
        """Direği yukarı (1) ya da aşağı (-1) çekmeye başlar; 0 durdurur. Limit anahtarı yok."""
        with self._lock:  # acil duruşla aynı kilit: arada kalan komut motoru başlatmasın
            if self.mast is None:
                raise RobotError("Direk motoru hazır değil")
            if direction == 0:
                self.mast.halt()
            elif self.estop:
                raise RobotError("Acil duruş etkin: önce kaldırın")
            elif not self.mast.state().connected:
                raise RobotError("Direk kartı bağlı değil")
            else:
                self.mast.move(direction)
        log.info("Direk: %s (%s)", {1: "yukarı", -1: "aşağı", 0: "dur"}[direction], actor)

    def reset_estop(self, actor: str) -> None:
        if not self.estop:
            return
        if self._drive_state.estop_input:
            raise RobotError("Donanım acil stop girişi hâlâ etkin")
        if self._manual_input(time.monotonic(), self._pad()) is not None:
            raise RobotError("Önce sürüş kumandasını bırakın")
        with self._lock:
            self.estop, self.estop_reason = False, None
        if self.warehouse_id is not None:
            broker.event(self.warehouse_id, f"Acil duruş kaldırıldı ({actor})", "ok")
        audit(actor, "robot.estop_reset")

    def set_pose(self, x: float, y: float, yaw: float, actor: str) -> None:
        """Robotun haritadaki konumunu elle düzeltir (açık çevrim tahmin kaydığında)."""
        with self._lock:
            self.x, self.y, self.yaw = float(x), float(y), wrap_angle(float(yaw))
            # Gerçekçi konum kipinde bu, gerçek robottaki gibi yalnız *tahmini* düzeltir;
            # sanal robotu yerinden oynatmaz.
            if self.world is not None and self._sim_truth:
                self.world.set_pose(self.x, self.y, self.yaw)
                self.odom = (self.x, self.y, self.yaw)
            if store.localization.mode == "ros":
                self.ros.set_initial_pose((self.x, self.y, self.yaw), self.odom)
            if self.localizer is not None:
                self.localizer.reset(self.x, self.y, self.yaw)
                self._loc_was_tracking = False
        self._save_pose(force=True)
        audit(
            actor,
            "robot.pose_set",
            detail={"x": round(x, 2), "y": round(y, 2), "yaw": round(yaw, 3)},
        )

    def set_sim_speed(self, speed: int) -> int:
        self.sim_speed = int(clamp(speed, 1, 8))
        return self.sim_speed

    def capture_now(self, actor: str) -> bool:
        """Görev dışında tek seferlik çekim (koldaki ✕). Elle tarama açıksa ona işlenir."""
        if self.missions.request_capture():
            return True
        if self.hub is None or not self.hub.devices or self.warehouse_id is None:
            return False
        self.submit_capture(None)
        return True

    # --- denetim döngüsü -------------------------------------------------------------------

    def _pad(self) -> PadCommand:
        return self.gamepad.command() if self.gamepad is not None else PadCommand()

    def _manual_input(self, wall: float, pad: PadCommand) -> tuple[float, float, str] | None:
        if pad.connected and pad.deadman:
            # Kol kabin gibi yön seçiciye uyar: N'de yürümez; çubuk yukarı seçili yöne, aşağı
            # tersine gider.
            g = self.gear
            return pad.v * self.pad_scale * g, (pad.w * self.pad_scale if g else 0.0), "kol"
        web = self._web
        if web and web["dm"] and wall - web["at"] < store.robot.command_timeout_ms / 1000:
            return web["v"], web["w"], "web"
        return None

    def step(self, dt: float) -> None:
        """Denetim döngüsünün bir adımı."""
        rc, sc = store.robot, store.safety
        wall = time.monotonic()
        self.t += dt
        if self.world is not None:
            self.world.step(dt)
        ds = self.drive.state() if self.drive is not None else DriveState()
        self._drive_state = ds
        lidar_xy = self.lidar_xy()
        depth_xyz = self.depth_xyz() if store.depth.use_for_safety else None

        pad = self._pad()
        if self.gamepad is not None:
            self._pad_buttons(self.gamepad.take_events())
        # Bir süre sürülmezse yön boşa (N) alınır: unutulan İLERİ/GERİ'de kolun bir anda
        # robotu yürütmesin. Görev sürerken dokunulmaz.
        if abs(self.v) > 0.02 or abs(self.w) > 0.05 or self.missions.current() is not None:
            self._gear_idle_from = self.t
        elif self.gear != 0 and self.t - self._gear_idle_from >= GEAR_IDLE_S:
            self.gear = 0
        if ds.estop_input and not self.estop:
            self.emergency_stop("sürüş kartı", "Donanım acil stop girişi")
        if self._drive_was_ok and not ds.connected:
            self.missions.pause("Sürüş kartı bağlantısı koptu")
        self._drive_was_ok = ds.connected

        manual = self._manual_input(wall, pad)
        if ds.connected and ds.fault and not self.drive_fault:
            self.drive_fault = True
            log.warning("Motor sürücü arızası: iki taraf durduruldu")
            self.missions.pause("Motor sürücü arıza bildirdi (aşırı akım / ısı / gerilim)")
        elif self.drive_fault and not ds.fault and manual is None:
            self.drive_fault = False  # arıza kalktı ve kol / tuş bırakıldı
        self._watch_motor_power(ds)
        auto = None if self.estop else self.missions.tick(manual is not None)
        goto = None
        if self.gezgin.active and not self.gezgin.for_mission:  # görevinkini görev yürütür
            if self.estop:
                self.gezgin.stop("Acil duruş")
            elif manual is not None:
                self.gezgin.stop("Operatör sürüşü devraldı")
            elif not ds.connected or self.drive_fault:
                self.gezgin.stop("Sürüş kartı bağlı değil ya da arıza bildirdi")
            elif self.missions.current() is not None:
                self.gezgin.stop("Görev başladı")
            else:
                goto = self.gezgin.tick(
                    lidar_xy,
                    depth_xyz,
                    store.depth.enabled,
                    rc.auto_speed_mps,
                    rc.auto_turn_rps,
                    self.safety.level,
                    self._rear_visible,
                )

        tv = tw = 0.0
        arc_k = 0.0  # yay kipinde hedef eğrilik payı (rad/m); dönüş o anki ileri hızı izler
        self.source = None
        if self.estop:
            mode = "estop"
        elif not ds.connected:
            mode = "offline"
        elif manual is not None:
            mode = "manual"
            self.source = manual[2]
            tv = manual[0] * rc.manual_speed_mps
            tw, arc_k = manual_turn(manual[0], manual[1], tv, rc)
        elif auto is not None:
            mode = "auto"
            tv = clamp(auto.v, -rc.auto_speed_mps, rc.auto_speed_mps)
            tw = clamp(auto.w, -rc.auto_turn_rps, rc.auto_turn_rps)
        elif goto is not None:
            mode = "auto"
            self.source = "harita"
            tv = clamp(goto[0], -rc.auto_speed_mps, rc.auto_speed_mps)
            tw = clamp(goto[1], -rc.auto_turn_rps, rc.auto_turn_rps)
        else:
            mode = "idle"

        safety = evaluate(tv, lidar_xy, depth_xyz, sc, self._rear_visible)
        if sc.enabled and (mode == "auto" or (mode == "manual" and sc.protect_manual)):
            if safety.level in ("slow", "stop"):
                if mode == "manual" and safety.level == "slow" and abs(tv) > 1e-3:
                    # İleri + dönüş birlikteyse dönüşü de aynı oranda yavaşlat: yay korunur.
                    # Yoksa ileri hız kısılıp dönüş kalınca robot yerinde döner gibi olurdu
                    # (20 Kasım: önde hep ~0,5 m engel görülürken ileri+sağ = iç teker duruyor).
                    tw *= safety.scale
                elif mode == "auto" and abs(tv) > 1e-3:
                    # Otonomda dur düzeyinde de: ileri hız kesilip dönüş payı kalırsa en az dönüş
                    # gücü (`spin_min_duty`) onu tam güçte yerinde dönüşe çeviriyor, robot engelin
                    # önünde sağa sola salınıyordu (10 Aralık). Bilerek istenen yerinde dönüş
                    # (tv = 0) kısılmaz.
                    tw *= safety.scale
                tv *= safety.scale
            elif safety.level == "blind":  # sensörlerin görmediği yöne yalnız yavaşça
                tv = clamp(tv, -sc.blind_speed_mps, sc.blind_speed_mps)
            elif safety.level == "unknown" and mode == "auto" and sc.lidar_required_for_auto:
                tv = tw = 0.0
                self.missions.pause("LiDAR verisi kesildi")
                self.gezgin.stop("LiDAR verisi kesildi")
        self.safety = safety

        if mode in ("estop", "offline") or self.drive_fault:
            self.v = self.w = 0.0
            if self.drive is not None and (mode == "estop" or self.drive_fault):
                self.drive.halt()
        else:
            # Yavaşlarken (özellikle engel önünde) ivme sınırı üç kat gevşer: çabuk durur.
            braking = abs(tv) < abs(self.v)
            released = (mode == "manual" and tv == 0.0) or (manual is None and mode == "idle")
            engel = safety.level in ("slow", "stop")
            if braking and released and not engel:
                # Bırakınca yumuşak duruş (23 Kasım, kullanıcı isteği; önce 6× frenle şak diye
                # duruyordu). Önde engel varsa bu dala girilmez: fren sert kalır.
                rate = rc.release_decel_mps2
            elif braking:
                rate = rc.accel_mps2 * 3.0  # fren elle sürüşün kalkış ayarından etkilenmez
            else:
                rate = rc.manual_accel_mps2 if mode == "manual" else rc.accel_mps2
            self.v = slew(self.v, tv, rate * dt)
            if arc_k:
                # Yay: dönüş hedefi istenen hızdan değil, robotun o anki hızından: ileri ile dönüş
                # birlikte başlar (önce ileri gidip sonra dönmesin), yay yarıçapı sabit kalır.
                tw += arc_k * (abs(self.v) - abs(tv))
            # Dönüş bırakılınca (hedef 0) dönüş de ileri hız gibi çabuk söner: robot bırakılan
            # dönüşü sürdürmesin (21 Kasım: bırakınca 6–20° daha dönüyordu).
            turn_released = (mode == "manual" and tw == 0.0) or (manual is None and mode == "idle")
            turn_brake = 6.0 if turn_released else 2.0
            self.w = slew(
                self.w, tw, rc.turn_accel_rps2 * (turn_brake if abs(tw) < abs(self.w) else 1.0) * dt
            )
            if self.drive is not None:
                self.drive.set(*mix(self.v, self.w, self.chassis))

        self.mode = mode
        self._odometry(ds, dt)
        scan = self._scan_cache[0]
        if self.haritaci.active and lidar_xy is not None and scan is not None:
            self.haritaci.offer(
                scan.stamp, lidar_xy, self.odom, self.pose_source, self.v, self.w
            )
            if store.depth.enabled:  # harita değişiklik katmanı alçak engeli bundan öğrenir
                self.haritaci.offer_depth(self.depth_xyz())
        self._watch(ds, rc)
        if not self.simulated and ds.connected:  # gerçek robotta teşhis kaydı
            self._drive_log.write(
                mode=mode,
                source=self.source,
                v=self.v,
                w=self.w,
                duty=(ds.left, ds.right),
                current=ds.current,
                peak=ds.current_peak,
                level=safety.level if not safety.source else f"{safety.level}:{safety.source}",
                front_m=safety.front_m,
                fault=ds.fault,
                watchdog=ds.watchdog,
                enabled=ds.enabled,
            )
        mission = self.missions.current()
        if mode in ("estop", "offline"):
            self.state = mode
        elif mission is not None and not mission["status"] == "paused" and mode != "manual":
            self.state = mission["state"]
        elif mode == "manual":
            self.state = "manual"
        elif abs(self.v) > 0.02:
            self.state = "moving"
        elif abs(self.w) > 0.05:
            self.state = "turning"
        else:
            self.state = "idle"

    def _encoder_reading(self, ds: DriveState) -> tuple[int, int, int] | None:
        """(sol, sağ, oturum) sayımları; taze enkoder verisi yoksa None (komut tahminine dönülür).

        Sayımlar aynı oturumda (Pico yeniden başlamadıkça) karşılaştırılır.
        """
        rc = store.robot
        if not rc.encoder_ticks_per_rev:
            return None
        if self.simulated or rc.encoder_source == "drive":
            return (ds.enc_left, ds.enc_right, 0) if ds.connected else None
        if self.encoder is None:
            return None
        st = self.encoder.state()
        if st.fresh:
            self._encoder_ok = True
            return (st.left, st.right, st.epoch)
        if self._encoder_ok:  # çalışırken sustu
            self._encoder_ok = False
            log.warning("Enkoder verisi kesildi; konum komuttan tahmin ediliyor")
            self.missions.pause("Enkoder verisi kesildi")
        return None

    def _odometry(self, ds: DriveState, dt: float) -> None:
        rc = store.robot
        if self.world is not None and self._sim_truth:
            prev = self.odom
            self.x, self.y, self.yaw = self.world.pose()
            self.odom = (self.x, self.y, self.yaw)
            if dt > 0:
                step = math.hypot(self.x - prev[0], self.y - prev[1])
                ahead = math.cos(self.yaw) * (self.x - prev[0]) + math.sin(self.yaw) * (
                    self.y - prev[1]
                )
                self.odom_twist = (
                    math.copysign(step, ahead) / dt,
                    wrap_angle(self.yaw - prev[2]) / dt,
                )
            self.pose_source = "sim"
            return
        enc = self._encoder_reading(ds)
        if not ds.connected and enc is None:
            self.pose_source = "yok"
            self._enc = None
            self.odom_twist = (0.0, 0.0)
            return
        d = dth = 0.0  # bu adımdaki ileri yol (m) ve dönüş (rad)
        if enc is not None:
            per_tick = math.pi * rc.wheel_diameter_m / rc.encoder_ticks_per_rev
            if self._enc is not None and self._enc[2] == enc[2]:
                dl = wrap_delta(enc[0], self._enc[0]) * per_tick
                dr = wrap_delta(enc[1], self._enc[1]) * per_tick
                if abs(dl) < 1.0 and abs(dr) < 1.0:  # sayaç sıfırlanması: bu adımı atla
                    d, dth = body_velocity(dl, dr, self.chassis)
            self._enc = enc
            self.pose_source = "enkoder"
        else:
            v, w = body_velocity(
                ds.left * rc.max_speed_mps, ds.right * rc.max_speed_mps, self.chassis
            )
            d, dth = v * dt, w * dt
            self._enc = None
            self.pose_source = "komut"
        self.x, self.y, self.yaw = integrate(self.x, self.y, self.yaw, d, dth, 1.0)
        self.odom = integrate(*self.odom, d, dth, 1.0)
        if dt > 0:
            self.odom_twist = (d / dt, dth / dt)
        mode = store.localization.mode
        found = self.map_depo()
        if found is not None:
            # Kayıtlı haritada konum + rafların haritadaki yeri: en güvenilir kaynak.
            snap, t = found
            self.x, self.y, self.yaw = pose_to_depo(t, snap["pose"])
            self.pose_ref = "harita"
            return
        self.pose_ref = None
        if mode == "ros":
            # AMCL'nin map→odom dönüşümü + kendi odometrimiz. Dönüşüm hiç gelmediyse konum
            # yalnız odometriyle ilerler (güvenilmez; `pose_reliable` bunu bildirir).
            pose = self.ros.map_pose(self.odom)
            if pose is not None:
                self.x, self.y, self.yaw = pose
        elif mode == "builtin":
            self._localize(d, dth, dt)

    def _localize(self, d: float, dth: float, dt: float) -> None:
        """Odometri artışını konumlamaya verir; yeni LiDAR turu geldiyse tahmini günceller ve
        konumu ona doğru yumuşakça düzeltir."""
        loc = self.localizer
        if loc is None:
            return
        loc.accumulate(d, dth)
        pts = self.lidar_xy()
        scan = self._scan_cache[0]
        if pts is None or scan is None or scan is self._loc_scan:
            return
        self._loc_scan = scan
        if self.world is None and dt > 0:
            # Gerçek LiDAR'ın turu biraz eskidir: o andan bugüne yapılan hareketi hesaba kat.
            lag = clamp(time.monotonic() - scan.stamp, 0.0, SCAN_LAG_MAX_S)
            pts = shift_points(pts, d / dt * lag, dth / dt * lag)
        loc.update(pts, self.t, self.pose_source)
        if not loc.tracking:
            self._loc_was_tracking = False
            return
        ex, ey, eyaw = loc.estimate
        if not self._loc_was_tracking or math.hypot(ex - self.x, ey - self.y) > POSE_SNAP_M:
            self.x, self.y, self.yaw = ex, ey, eyaw
        else:
            self.x += POSE_GAIN * (ex - self.x)
            self.y += POSE_GAIN * (ey - self.y)
            self.yaw = wrap_angle(self.yaw + POSE_GAIN * wrap_angle(eyaw - self.yaw))
        self._loc_was_tracking = True

    def pose_error(self) -> dict | None:
        """Simülasyonun gerçekçi konum kipinde: tahmin ile sanal robotun gerçek konumu arasındaki
        fark (konumlamanın ne kadar iyi çalıştığını görmek ve sınamak için)."""
        if self.world is None or self._sim_truth:
            return None
        tx, ty, tyaw = self.world.pose()
        return {
            "xy_m": round(math.hypot(self.x - tx, self.y - ty), 3),
            "yaw_deg": round(math.degrees(abs(wrap_angle(self.yaw - tyaw))), 2),
        }

    def _watch_motor_power(self, ds: DriveState) -> None:
        """Kart motorlara güç uyguladığı hâlde iki motor da akım çekmiyorsa güç kesilmiştir.

        30 Kasım'da robotta yerinde dönüş başında akım 5,6 A'ya fırlayıp röle modülü düştü;
        sürüş kaydında görev oranı %45, akım 0 A. Yazılım bunu 2 sn sonra "Dönerken takıldı"
        sanıp görevi bitiriyordu. Artık görev duraklatılır (bitirilmez) ve sebep söylenir;
        röleye basıp "Sürdür" denince kalınan yerden devam edilir. Akım ölçmeyen kartta
        (firmware < 1.1) bu denetim yoktur.
        """
        on = ds.connected and not ds.fault and ds.current_peak is not None
        powered = on and max(abs(ds.left), abs(ds.right)) >= POWER_CUT_DUTY
        dead = powered and max(ds.current_peak) < POWER_CUT_A  # type: ignore[arg-type]
        if on and max(ds.current_peak) >= POWER_CUT_A:  # type: ignore[arg-type]
            if self.motor_power_cut:
                log.info("Motor akımı yeniden görüldü: motor gücü geri geldi")
            self.motor_power_cut = False
        if not dead:
            self._power_cut_since = None
            return
        if self._power_cut_since is None:
            self._power_cut_since = self.t
        if self.t - self._power_cut_since < POWER_CUT_S:
            return
        if not self.motor_power_cut:
            self.motor_power_cut = True
            log.warning(
                "Motor gücü kesildi: görev oranı %.2f / %.2f, akım tepesi %.2f / %.2f A",
                ds.left,
                ds.right,
                *ds.current_peak,  # type: ignore[misc]
            )
            if self.warehouse_id is not None:
                broker.event(self.warehouse_id, POWER_CUT_MSG, "error")
        # Görev sürdürülür de güç hâlâ yoksa yeniden duraklatılır (pause duraklamışta etkisiz).
        self.missions.pause(POWER_CUT_MSG)
        if self.gezgin.active and not self.gezgin.for_mission:
            self.gezgin.stop(POWER_CUT_MSG)
        if self.missions.current() is not None or self.mode == "auto":
            self.v = self.w = 0.0  # röle yeniden kapanınca eski komutla fırlamasın

    def _watch(self, ds: DriveState, rc) -> None:
        """Batarya ve sanal çarpışma uyarıları."""
        self.battery_v = ds.battery_v
        wid = self.warehouse_id
        low = bool(
            rc.battery_low_v and ds.battery_v is not None and ds.battery_v < rc.battery_low_v
        )
        if low and not self._battery_warned and wid is not None:
            broker.event(wid, f"Batarya düşük: {ds.battery_v:.1f} V", "warn")
        self._battery_warned = low
        if self.world is not None and self.world.collisions != self._collisions:
            self._collisions = self.world.collisions
            if wid is not None:
                broker.event(wid, "Sanal robot bir engele dayandı", "warn")

    # --- yayın ---------------------------------------------------------------------------

    def public_state(self) -> dict:
        rc = store.robot
        holder = self._holder
        wall = time.monotonic()
        ds = self._drive_state
        return {
            "mode": self.mode,
            "v": round(self.v, 3),
            "w": round(self.w, 3),
            "source": self.source,
            "holder": holder[1] if holder and wall - holder[2] <= HOLD_S else None,
            "estop": self.estop,
            "estop_reason": self.estop_reason,
            "drive_fault": self.drive_fault,
            "motor_power_cut": self.motor_power_cut,
            "gear": self.gear,
            "front_view": self.front_view,
            "pad_stick": self._pad_stick(),
            "safety": self.safety.as_dict(),
            "battery_v": self.battery_v,
            "battery_low": self._battery_warned,
            "pose_source": self.pose_source,
            "pose_ref": self.pose_ref,
            "map_tour": self.map_depo() is not None,
            "scan_side": self.camera_side(),
            "side_warning": self.side_warning(),
            "pose_reliable": self.pose_reliable,
            "localization_mode": store.localization.mode,
            "localization": self.localizer.status() if self.localizer is not None else None,
            "ros": self.ros.status() if store.localization.mode == "ros" else None,
            "pose_error": self.pose_error(),
            "sim": self.simulated,
            "sim_speed": self.sim_speed,
            "drive": ds.connected,
            "lidar": self.lidar_xy() is not None,
            "depth": self.depth_xyz() is not None,
            "pad": self._pad().connected,
            "duty": [round(ds.left, 3), round(ds.right, 3)],
            "current": [round(a, 2) for a in ds.current] if ds.current else None,
            "current_peak": [round(a, 2) for a in ds.current_peak] if ds.current_peak else None,
            "mission": self.missions.current(),
            "limits": {"speed": rc.manual_speed_mps, "turn": rc.manual_turn_rps},
            "pad_scale": self.pad_scale,
            "warehouse_id": self.warehouse_id,
        }

    def snapshot(self) -> dict:
        return {
            **self.public_state(),
            "x": round(self.x, 3),
            "y": round(self.y, 3),
            "yaw": round(self.yaw, 4),
            "state": self.state,
        }

    def lidar_preview(self, limit: int = 400) -> list[float]:
        """Sürüş ekranındaki 2B görünüm için robot eksenindeki noktalar: [x0, y0, x1, y1, ...]."""
        pts = self.lidar_xy()
        if pts is None or not len(pts):
            return []
        step = max(1, len(pts) // limit)
        return np.round(pts[::step], 2).ravel().tolist()

    def publish(self, force: bool = False) -> None:
        """Durumu ve sensör noktalarını dijital ikize yayınlar (duvar saatiyle ~5 Hz)."""
        wall = time.monotonic()
        if self.warehouse_id is None or (
            not force and wall - self._last_publish < PUBLISH_PERIOD_S
        ):
            return
        self._last_publish = wall
        parts = []
        lidar_xy = self.lidar_xy()
        if lidar_xy is not None and len(lidar_xy):
            parts.append(np.column_stack([lidar_xy, np.full(len(lidar_xy), store.lidar.z_m)]))
        if store.depth.use_for_map:
            depth = self.depth_xyz()
            if depth is not None and len(depth):
                step = max(1, len(depth) // MAP_DEPTH_POINTS)
                parts.append(depth[::step])
        ingest_telemetry(
            self.warehouse_id,
            x=self.x,
            y=self.y,
            yaw=self.yaw,
            state=self.state,
            points=np.vstack(parts) if parts else None,
            # Konum yokken (sürüş kartı bağlı değil) haritaya yazma: noktalar yanlış yere düşer.
            accumulate=store.lidar.build_map and self.pose_source != "yok",
            extra=self.public_state(),
        )
        self._save_pose()

    # --- konumun saklanması (gerçek donanım) -------------------------------------------------

    def _pose_path(self):
        return get_settings().data_dir / "robot_pose.json"

    def _load_pose(self) -> None:
        try:
            data = json.loads(self._pose_path().read_text())
            if data.get("warehouse_id") == self.warehouse_id:
                self.x, self.y, self.yaw = float(data["x"]), float(data["y"]), float(data["yaw"])
                return
        except (OSError, ValueError, KeyError, TypeError):
            pass
        self.x, self.y, self.yaw = 1.0, 1.0, 0.0

    def _save_pose(self, force: bool = False) -> None:
        if self.world is not None or self.warehouse_id is None:
            return
        wall = time.monotonic()
        if not force and wall - self._last_pose_save < POSE_SAVE_PERIOD_S:
            return
        self._last_pose_save = wall
        try:
            self._pose_path().write_text(
                json.dumps(
                    {"warehouse_id": self.warehouse_id, "x": self.x, "y": self.y, "yaw": self.yaw}
                )
            )
        except OSError:
            pass

    # --- aygıt durumu (Cihazlar sayfası) -----------------------------------------------------

    def devices(self) -> list[dict]:
        ds = self._drive_state
        sim = self.simulated

        def entry(
            dev_id: str, name: str, ok: bool, enabled: bool, detail: str | None, info: dict
        ) -> dict:
            state = (
                "disabled" if not enabled else "sim" if sim and ok else "ok" if ok else "offline"
            )
            return {"id": dev_id, "name": name, "state": state, "detail": detail, "info": info}

        out = [
            entry(
                "drive",
                "Sürüş kartı (Arduino)",
                ds.connected,
                self.drive is not None,
                ds.error or (f"{ds.firmware} · {ds.port}" if ds.connected else "Bağlı değil"),
                {
                    "port": ds.port,
                    "firmware": ds.firmware,
                    "enabled": ds.enabled,
                    "battery_v": ds.battery_v,
                    "watchdog": ds.watchdog,
                    "estop_input": ds.estop_input,
                    "fault": ds.fault,
                    "encoders": [ds.enc_left, ds.enc_right],
                    "rx_age_s": ds.rx_age_s,
                },
            )
        ]
        if self.encoder is not None:
            es = self.encoder.state()
            out.append(
                entry(
                    "encoder",
                    "Enkoder sayacı (Pico)",
                    es.fresh,
                    True,
                    es.error or (f"{es.firmware} · {es.port}" if es.connected else "Bağlı değil"),
                    {
                        "port": es.port,
                        "firmware": es.firmware,
                        "encoders": [es.left, es.right],
                        "hz": es.hz,
                        "rx_age_s": es.rx_age_s,
                        "bad_lines": es.bad_lines,
                    },
                )
            )
        if self.lidar is not None:
            st = self.lidar.status()
            detail = st.get("error") or " · ".join(
                str(x) for x in (st.get("model"), st.get("port"), f"{st.get('hz')} Hz") if x
            )
            out.append(entry("lidar", "LiDAR", bool(st["connected"]), True, detail, st))
        else:
            out.append(entry("lidar", "LiDAR", False, False, "Kapalı (Ayarlar → LiDAR)", {}))
        if self.depth is not None:
            st = self.depth.status()
            detail = (
                st.get("error")
                or st.get("warning")
                or " · ".join(str(x) for x in (st.get("model"), f"{st.get('fps')} kare/s") if x)
            )
            out.append(
                entry(
                    "depth",
                    "Derinlik kamerası (RealSense)",
                    bool(st["connected"]),
                    True,
                    detail,
                    st,
                )
            )
        else:
            out.append(entry("depth", "Derinlik kamerası (RealSense)", False, False, "Kapalı", {}))
        if self.gamepad is not None:
            snap = self.gamepad.snapshot()
            info = {
                "name": snap.name,
                "device": snap.device,
                "heartbeat": snap.heartbeat,
                "axes": {k: round(v, 2) for k, v in snap.axes.items()},
                "buttons": sorted(k for k, v in snap.buttons.items() if v),
                "raw_axes": snap.raw_axes,
                "raw_buttons": snap.raw_buttons,
                "available": self.gamepad.available,
            }
            detail = snap.error or (snap.name if snap.connected else "Kol bağlı değil")
            dev = entry("gamepad", "Oyun kolu (PS4)", snap.connected, True, detail, info)
            if not self.gamepad.available:
                # Geliştirme bilgisayarı (macOS/Windows): kol robotta değil, tarayıcıda okunur.
                dev["state"] = "disabled"
                dev["detail"] = "Robota bağlı kol yalnız Jetson'da (Linux) okunur"
            elif not snap.connected:
                dev["state"] = "offline"
            elif sim:
                dev["state"] = "ok"
            out.append(dev)
        else:
            out.append(entry("gamepad", "Oyun kolu (PS4)", False, False, "Kapalı", {}))
        return out


_runtime: RobotRuntime | None = None


def get_runtime() -> RobotRuntime | None:
    return _runtime


def set_runtime(rt: RobotRuntime | None) -> None:
    global _runtime
    _runtime = rt
