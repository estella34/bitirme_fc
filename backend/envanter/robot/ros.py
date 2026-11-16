"""ROS 2 bağlantısı (K-013): konumlama ve gezinme ROS 2 tarafındadır, donanım bu sunucuda.

İş bölümü:
  bu sunucu   sürüş kartı, LiDAR, derinlik kamerası, raf kameraları; engel koruması, acil
              duruş, elle sürüş; görevler (neyin ne zaman taranacağı); envanter ve arayüz
  ROS 2       harita (slam_toolbox ya da depo düzeninden üretilen harita), konumlama (AMCL),
              yol planlama ve izleme (Nav2)

İkisini `ros2/depogoz_ros` paketindeki köprü düğümü bağlar; bu dosya köprünün sunucudaki
ucudur. Köprü HTTP ile konuşur (`api/ros.py`):
  sunucu → ROS   LiDAR turu, odometri (hiç sıçramayan "odom" ekseninde), gezinme hedefi,
                 operatörün bildirdiği başlangıç konumu, depo düzeninden harita
  ROS → sunucu   map→odom dönüşümü ve belirsizliği (AMCL), hız komutu (Nav2), hedefin durumu

Güvenlik bu tasarımda ROS'a bağlı değildir: ROS'tan gelen hız komutu bir görevin isteği
olarak işlenir; hız sınırı, engel koruması, bekçi ve acil duruş yine denetim döngüsündedir.
Köprü susarsa komut birkaç yüz milisaniyede geçersiz olur ve robot durur.

Zamanlar duvar saatiyledir (`time.monotonic()`): köprü gerçek zamanlı çalışır.
"""

from __future__ import annotations

import base64
import math
import threading
import time
import zlib

import numpy as np

from ..services.settings_store import LidarSettings
from .kinematics import wrap_angle
from .lidar.base import Scan
from .localization import LayoutMap

SEEN_STALE_S = 2.0  # köprüden bu kadar süre haber gelmezse "bağlı değil"
POSE_STALE_S = 1.0  # map→odom bu kadar eskiyse konum güvenilmez
CMD_STALE_S = 0.5  # hız komutu bu kadar eskiyse yok sayılır (robot durur)
# AMCL'nin bildirdiği belirsizlik dönüşlerde bir an sıçrar: eşik bu kadar süre aşılı kalmadıkça
# konum güvenilir sayılmaya devam eder (Ayarlar → Konumlama'daki süre bunu ezer).
SIGMA_GRACE_S = 2.0
NAV_DONE = ("succeeded", "aborted", "canceled", "rejected")
GRID_RES_M = 0.05

Pose = tuple[float, float, float]


def compose(a: Pose, b: Pose) -> Pose:
    """İki düzlem dönüşümünün bileşkesi: önce `a`, onun ekseninde `b`."""
    c, s = math.cos(a[2]), math.sin(a[2])
    return a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], wrap_angle(a[2] + b[2])


def inverse(a: Pose) -> Pose:
    c, s = math.cos(a[2]), math.sin(a[2])
    return -(c * a[0] + s * a[1]), s * a[0] - c * a[1], wrap_angle(-a[2])


class RosLink:
    """Köprüyle paylaşılan durum. Bütün yöntemler iş parçacığı güvenlidir."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._seen_at = -1e9
        self._node: dict = {}
        # konumlama
        self._map_to_odom: Pose | None = None
        self._pose_at = -1e9
        self._pose_ok = False
        self.sigma_xy: float | None = None
        self.sigma_yaw: float | None = None
        # Belirsizlik eşikleri (çalışma zamanı ayarlardan verir) ve eşiğin altında görülen son an.
        self.limits: tuple[float, float, float] = (0.25, math.radians(8), SIGMA_GRACE_S)
        self._tight_at = -1e9
        # gezinme
        self._goal: dict | None = None
        self._goal_seq = 0
        self._cmd: tuple[float, float, int, float] | None = None  # v, w, hedef, zaman
        self._nav: dict = {}  # hedef kimliği → {"status", "detail"}
        # başlangıç konumu (operatör → AMCL)
        self._initial: dict | None = None
        self._initial_seq = 0
        self._initial_pending: int | None = None

    # --- sunucu → ROS --------------------------------------------------------------------

    def set_goal(self, x: float, y: float, yaw: float) -> int:
        """Gezinme hedefi verir; köprü bunu Nav2'ye iletir. Dönüş: hedefin kimliği."""
        with self._lock:
            self._goal_seq += 1
            self._goal = {
                "id": self._goal_seq,
                "x": round(float(x), 4),
                "y": round(float(y), 4),
                "yaw": round(wrap_angle(float(yaw)), 5),
            }
            self._cmd = None
            return self._goal_seq

    def clear_goal(self) -> None:
        """Hedefi kaldırır: köprü Nav2'deki işi iptal eder, bekleyen hız komutu düşer."""
        with self._lock:
            self._goal = None
            self._cmd = None

    def set_initial_pose(self, pose: Pose, odom: Pose) -> None:
        """Operatör konumu bildirdi ("Konumu ayarla"): AMCL'ye başlangıç konumu olarak gider.
        AMCL onaylayana kadar konum güvenilir sayılmaz; o arada bildirilen konum kullanılır."""
        with self._lock:
            self._initial_seq += 1
            self._initial = {
                "id": self._initial_seq,
                "x": round(pose[0], 4),
                "y": round(pose[1], 4),
                "yaw": round(wrap_angle(pose[2]), 5),
            }
            self._initial_pending = self._initial_seq
            self._map_to_odom = compose(pose, inverse(odom))
            self._pose_at = time.monotonic()
            self._pose_ok = False
            self._tight_at = -1e9

    def outbox(self) -> dict:
        with self._lock:
            return {"goal": self._goal, "initial_pose": self._initial}

    # --- ROS → sunucu --------------------------------------------------------------------

    def update(
        self,
        *,
        localization: dict | None = None,
        cmd_vel: dict | None = None,
        nav: dict | None = None,
        node: dict | None = None,
        initial_pose_ack: int | None = None,
    ) -> None:
        now = time.monotonic()
        with self._lock:
            self._seen_at = now
            if node is not None:
                self._node = dict(node)
            if initial_pose_ack is not None and initial_pose_ack == self._initial_pending:
                self._initial_pending = None
            if localization is not None and self._initial_pending is None:
                t = localization["map_to_odom"]
                self._map_to_odom = (float(t["x"]), float(t["y"]), wrap_angle(float(t["yaw"])))
                self._pose_at = now
                self._pose_ok = bool(localization.get("ok", True))
                self.sigma_xy = localization.get("sigma_xy")
                self.sigma_yaw = localization.get("sigma_yaw")
                if self._tight():
                    self._tight_at = now
            if cmd_vel is not None:
                self._cmd = (
                    float(cmd_vel["v"]),
                    float(cmd_vel["w"]),
                    int(cmd_vel.get("goal_id") or 0),
                    now,
                )
            if nav is not None and nav.get("goal_id"):
                self._nav[int(nav["goal_id"])] = {
                    "status": str(nav.get("status") or "active"),
                    "detail": str(nav.get("detail") or "")[:200],
                }
                for old in [k for k in self._nav if k < self._goal_seq - 4]:
                    del self._nav[old]

    # --- sorgular ------------------------------------------------------------------------

    def connected(self) -> bool:
        return time.monotonic() - self._seen_at < SEEN_STALE_S

    def nav_ready(self) -> bool:
        """Köprü bağlı ve Nav2 hedef kabul etmeye hazır mı?"""
        return self.connected() and bool(self._node.get("nav2"))

    def map_pose(self, odom: Pose) -> Pose | None:
        """ROS'un map→odom dönüşümüyle odometriden harita konumu. Dönüşüm hiç gelmediyse
        None; eskiyse son bilinen dönüşüm kullanılır (odometri ilerlemeyi sürdürür)."""
        with self._lock:
            return None if self._map_to_odom is None else compose(self._map_to_odom, odom)

    def _tight(self) -> bool:
        """Bildirilen belirsizlik eşiklerin altında mı? (Bildirilmediyse: evet.)"""
        max_xy, max_yaw, _ = self.limits
        return (self.sigma_xy is None or self.sigma_xy <= max_xy) and (
            self.sigma_yaw is None or self.sigma_yaw <= max_yaw
        )

    def localized(self) -> bool:
        """Konum güvenilir mi: dönüşüm taze, AMCL "tamam" diyor ve belirsizlik eşiğin altında
        (ya da eşiği yalnız kısa süredir aşıyor)."""
        with self._lock:
            now = time.monotonic()
            if self._map_to_odom is None or self._initial_pending is not None:
                return False
            if not self._pose_ok or now - self._pose_at > POSE_STALE_S:
                return False
            return self._tight() or now - self._tight_at <= self.limits[2]

    def problem(self) -> str:
        """Konum neden güvenilir değil (operatöre gösterilen açıklama)."""
        max_sigma_xy, max_sigma_yaw, _ = self.limits
        with self._lock:
            if not self.connected():
                return (
                    "ROS 2 köprüsü bağlı değil: Jetson'da “ros2 launch depogoz_ros "
                    "gezinme.launch.py” çalışıyor mu?"
                )
            if self._initial_pending is not None:
                return "Bildirilen konum AMCL'ye iletildi, onay bekleniyor"
            if self._map_to_odom is None:
                return (
                    "AMCL henüz konum yayınlamadı: “Konumu ayarla” ile başlangıç konumunu bildirin"
                )
            if time.monotonic() - self._pose_at > POSE_STALE_S:
                return "AMCL'den konum gelmiyor"
            if not self._pose_ok:
                return "AMCL konumu bulamadı"
            if self.sigma_xy is not None and self.sigma_xy > max_sigma_xy:
                return f"AMCL'nin konum belirsizliği büyük ({self.sigma_xy:.2f} m)"
            if self.sigma_yaw is not None and self.sigma_yaw > max_sigma_yaw:
                return f"AMCL'nin yön belirsizliği büyük ({math.degrees(self.sigma_yaw):.0f}°)"
            return "bilinmiyor"

    def command(self, goal_id: int) -> tuple[float, float] | None:
        """Nav2'nin bu hedef için son hız komutu; eskiyse ya da başka hedefe aitse None."""
        with self._lock:
            cmd = self._cmd
            if cmd is None or cmd[2] != goal_id or time.monotonic() - cmd[3] > CMD_STALE_S:
                return None
            return cmd[0], cmd[1]

    def nav_status(self, goal_id: int) -> dict | None:
        with self._lock:
            return self._nav.get(goal_id)

    def status(self) -> dict:
        with self._lock:
            now = time.monotonic()
            goal = self._goal
            return {
                "connected": self.connected(),
                "node": self._node.get("name"),
                "nav2": bool(self._node.get("nav2")),
                "amcl": self._map_to_odom is not None and now - self._pose_at <= POSE_STALE_S,
                "pose_age_s": None if self._map_to_odom is None else round(now - self._pose_at, 2),
                "sigma_xy": None if self.sigma_xy is None else round(self.sigma_xy, 3),
                "sigma_yaw_deg": None
                if self.sigma_yaw is None
                else round(math.degrees(self.sigma_yaw), 2),
                "awaiting_initial_pose": self._initial_pending is not None,
                "goal": goal,
                "nav": self._nav.get(goal["id"]) if goal else None,
            }


def scan_message(scan: Scan, cfg: LidarSettings) -> dict | None:
    """LiDAR turunu ROS'un LaserScan'ine uygun biçime çevirir: eşit açı adımlı, sensörün kendi
    ekseninde (0 ileri, + saat yönünün tersi). Ters montaj burada düzeltilir; montajın konumu
    ve yönü ayrıca verilir (köprü bunu base_link → laser dönüşümü olarak yayınlar)."""
    angles, ranges = scan.angles, scan.ranges
    if len(angles) < 2:
        return None
    if cfg.upside_down:
        angles, ranges = -angles[::-1], ranges[::-1]
    step = float(angles[-1] - angles[0]) / (len(angles) - 1)
    if step <= 0 or not np.allclose(np.diff(angles), step, atol=abs(step) * 0.2):
        # Açıları düzensiz sensör (RPLIDAR): 1°'lik dilimlere en yakın ölçümü yerleştir.
        step = math.radians(1.0)
        idx = np.round((angles + math.pi) / step).astype(np.int64) % 360
        binned = np.full(360, np.inf)
        ok = np.isfinite(ranges)
        np.minimum.at(binned, idx[ok], ranges[ok])
        angles = -math.pi + np.arange(360) * step
        ranges = np.where(np.isfinite(binned), binned, np.nan)
    ranges = np.where(np.abs(angles) <= math.radians(cfg.fov_deg) / 2 + 1e-6, ranges, np.nan)
    values = np.round(ranges, 3).tolist()
    return {
        "age_s": round(max(0.0, time.monotonic() - scan.stamp), 4),
        "angle_min": float(angles[0]),
        "angle_increment": step,
        "range_min": cfg.min_range_m,
        "range_max": cfg.max_range_m,
        "ranges": [None if r != r else r for r in values],
    }


def layout_grid(warehouse_id: int, use_walls: bool = True) -> dict:
    """Depo düzeninden doluluk haritası (ROS'un OccupancyGrid'i): raf gövdeleri ve duvarlar
    dolu, gerisi boş. Sahada slam_toolbox ile çıkarılmış harita yoksa AMCL ve Nav2 bunu
    kullanır; düzen arayüzden değişince `version` değişir."""
    layout = LayoutMap.from_db(warehouse_id, use_walls)
    occupied = (layout.dist <= GRID_RES_M * 0.8) | layout.inside
    data = np.where(occupied, 100, 0).astype(np.int8)
    raw = data.tobytes()
    return {
        "resolution": layout.res,
        "width": layout.nx,
        "height": layout.ny,
        "origin": [layout.x0 - layout.res / 2, layout.y0 - layout.res / 2],
        "version": f"{zlib.crc32(raw):08x}",
        "data": base64.b64encode(zlib.compress(raw)).decode("ascii"),
        "encoding": "zlib+base64, int8, satır satır (y artan)",
    }
