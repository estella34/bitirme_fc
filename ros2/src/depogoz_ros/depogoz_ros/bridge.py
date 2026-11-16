"""DepoGöz köprü düğümü: sunucu (donanım, güvenlik, görevler) ile ROS 2 (AMCL, Nav2,
slam_toolbox) arasında veri taşır. Sunucudaki ucu: backend/envanter/robot/ros.py.

Sunucudan alıp ROS'a yayınladıkları:
  /scan          sensor_msgs/LaserScan   LiDAR turu (Hokuyo UTM-30LX: 1081 ölçüm, 270°)
  /odom          nav_msgs/Odometry       odometri (hiç sıçramayan odom ekseninde)
  tf             odom → base_link (her turda), base_link → laser (sabit)
  /map           nav_msgs/OccupancyGrid  depo düzeninden harita (publish_map açıksa)
  /initialpose   operatörün arayüzden bildirdiği konum (AMCL'ye)
  navigate_to_pose eylemi                görevin verdiği hedef (Nav2'ye)

ROS'tan alıp sunucuya ilettikleri:
  tf map → odom  konumlama (AMCL ya da slam_toolbox)
  /amcl_pose     konumun belirsizliği
  /cmd_vel       Nav2'nin hız komutu (yalnız etkin bir hedef varken iletilir)
  eylem sonucu   hedefe ulaşıldı / ulaşılamadı

Düğüm ROS'a özgü olmayan hiçbir şeye karar vermez: hız sınırı, engel koruması ve acil duruş
sunucudadır. Sunucuya ulaşamazsa yayın durur, ulaşınca kendiliğinden sürer.
"""

from __future__ import annotations

import base64
import http.client
import json
import math
import os
import threading
import time
import zlib
from urllib.parse import urlsplit

import rclpy
from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseWithCovarianceStamped, TransformStamped, Twist
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import OccupancyGrid, Odometry
from rclpy.action import ActionClient
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from std_srvs.srv import Empty
from tf2_ros import Buffer, StaticTransformBroadcaster, TransformBroadcaster, TransformListener

CMD_FRESH_S = 0.3  # bundan eski /cmd_vel sunucuya iletilmez
TF_FRESH_S = 2.0  # map → odom bundan eskiyse konumlama "yok" sayılır
MAP_CHECK_S = 10.0
INITIAL_RETRY_S = 3.0
# AMCL yalnız robot hareket edince güncellenir: başlangıç konumundan sonra belirsizliği büyük
# kalır ve sunucu konuma güvenmez. Robot dururken AMCL'den "hareketsiz güncelleme" istenir.
SETTLE_SIGMA_XY, SETTLE_SIGMA_YAW = 0.15, math.radians(5)
SETTLE_PERIOD_S, SETTLE_MAX = 0.3, 60
STATUS = {
    GoalStatus.STATUS_SUCCEEDED: "succeeded",
    GoalStatus.STATUS_CANCELED: "canceled",
    GoalStatus.STATUS_ABORTED: "aborted",
}


class Api:
    """Sunucuyla HTTP konuşan küçük istemci (yalnız standart kütüphane; bağlantı açık tutulur).
    İş parçacığı güvenli değildir: her iş parçacığı kendi örneğini kullanır."""

    def __init__(self, url: str, key: str, timeout: float = 3.0) -> None:
        parts = urlsplit(url)
        self.host, self.port = parts.hostname or "127.0.0.1", parts.port or 80
        self.secure = parts.scheme == "https"
        self.key, self.timeout = key, timeout
        self._conn: http.client.HTTPConnection | None = None

    def _connection(self) -> http.client.HTTPConnection:
        if self._conn is None:
            cls = http.client.HTTPSConnection if self.secure else http.client.HTTPConnection
            self._conn = cls(self.host, self.port, timeout=self.timeout)
        return self._conn

    def request(self, method: str, path: str, body: dict | None = None) -> dict:
        data = None if body is None else json.dumps(body).encode()
        headers = {"X-API-Key": self.key, "Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        try:
            conn = self._connection()
            conn.request(method, path, body=data, headers=headers)
            resp = conn.getresponse()
            raw = resp.read()
        except (OSError, http.client.HTTPException):
            self.close()
            raise
        if resp.status >= 400:
            raise RuntimeError(f"{method} {path} → {resp.status}: {raw[:200].decode('utf-8', 'replace')}")
        return json.loads(raw)

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            finally:
                self._conn = None


def yaw_to_quat(yaw: float) -> tuple[float, float]:
    """Düzlemdeki dönüşün dördeyi: (z, w)."""
    return math.sin(yaw / 2), math.cos(yaw / 2)


def quat_to_yaw(q) -> float:
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


class Bridge(Node):
    def __init__(self) -> None:
        super().__init__("depogoz_bridge")
        p = self.declare_parameter
        self.url = p("server_url", "http://127.0.0.1:8000").value
        self.key = p("api_key", "").value or os.environ.get("DEPOGOZ_API_KEY", "")
        self.publish_map = bool(p("publish_map", True).value)
        self.map_frame = p("map_frame", "map").value
        self.odom_frame = p("odom_frame", "odom").value
        self.base_frame = p("base_frame", "base_link").value
        self.laser_frame = p("laser_frame", "laser").value
        update_hz = float(p("update_hz", 15.0).value)
        if not self.key:
            self.get_logger().warn(
                "API anahtarı verilmedi (api_key parametresi ya da DEPOGOZ_API_KEY): sunucu "
                "istekleri reddedecek. Arayüzde Ayarlar → API anahtarları'ndan operatör "
                "anahtarı oluşturun."
            )

        latched = QoSProfile(
            depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL
        )
        self.scan_pub = self.create_publisher(LaserScan, "scan", 5)
        self.odom_pub = self.create_publisher(Odometry, "odom", 10)
        self.map_pub = self.create_publisher(OccupancyGrid, "map", latched)
        self.initial_pub = self.create_publisher(PoseWithCovarianceStamped, "initialpose", 1)
        self.tf_pub = TransformBroadcaster(self)
        self.static_tf_pub = StaticTransformBroadcaster(self)
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.create_subscription(Twist, "cmd_vel", self._on_cmd, 10)
        self.create_subscription(PoseWithCovarianceStamped, "amcl_pose", self._on_amcl, 10)
        self.nav = ActionClient(self, NavigateToPose, "navigate_to_pose")
        self.nomotion = self.create_client(Empty, "request_nomotion_update")

        self._lock = threading.Lock()
        self._outbox: dict = {"goal": None, "initial_pose": None}
        self._cmd: tuple[float, float, float] | None = None  # v, w, zaman
        self._sigma: tuple[float, float] | None = None
        self._amcl_at = 0.0
        # hedef
        self._goal_id = 0  # Nav2'ye iletilen son hedef
        self._goal_handle = None
        self._nav_status: dict | None = None
        # başlangıç konumu
        self._initial_sent = 0
        self._initial_sent_at = 0.0
        self._initial_done = 0
        self._settle_left = SETTLE_MAX
        self._settle_at = 0.0
        self._still = True  # robot duruyor mu (son odometriye göre)
        self._connected = False
        self._stop = threading.Event()

        self._state_thread = threading.Thread(target=self._state_loop, name="durum", daemon=True)
        self._state_thread.start()
        self._update_api = Api(self.url, self.key)
        self.create_timer(1.0 / update_hz, self._update)
        self.get_logger().info(f"Köprü başladı: {self.url}")

    # --- sunucu → ROS (ayrı iş parçacığı: uzun bekleyen istek zamanlayıcıları tıkamasın) --------

    def _state_loop(self) -> None:
        api = Api(self.url, self.key)
        seq, map_version, map_checked = -1, None, 0.0
        configured = False
        while not self._stop.is_set() and rclpy.ok():
            try:
                if not configured:
                    self._configure(api.request("GET", "/api/ros/config"))
                    configured = True
                if self.publish_map and time.monotonic() - map_checked > MAP_CHECK_S:
                    map_checked = time.monotonic()
                    grid = api.request("GET", "/api/ros/map")
                    if grid["version"] != map_version:
                        self._publish_map(grid)
                        map_version = grid["version"]
                st = api.request("GET", f"/api/ros/state?after={seq}&wait=0.5")
                if st["seq"] < seq:  # sunucu yeniden başladı: ayarlar ve harita değişmiş olabilir
                    configured, map_checked = False, 0.0
                seq = st["seq"]
                self._publish_state(st)
                with self._lock:
                    self._outbox = {"goal": st["goal"], "initial_pose": st["initial_pose"]}
                if not self._connected:
                    self._connected = True
                    self.get_logger().info("Sunucuya bağlandı")
            except Exception as e:  # sunucu kapalı / yeniden başlıyor: bekle, yeniden dene
                if self._connected or not configured:
                    self.get_logger().warn(
                        f"Sunucuya ulaşılamıyor ({e}); yeniden denenecek", throttle_duration_sec=10.0
                    )
                self._connected = False
                api.close()
                self._stop.wait(1.0)

    def _configure(self, cfg: dict) -> None:
        lidar = cfg["lidar"]
        t = TransformStamped()
        t.header.stamp = self.get_clock().now().to_msg()
        t.header.frame_id, t.child_frame_id = self.base_frame, self.laser_frame
        t.transform.translation.x = float(lidar["x"])
        t.transform.translation.y = float(lidar["y"])
        t.transform.translation.z = float(lidar["z"])
        t.transform.rotation.z, t.transform.rotation.w = yaw_to_quat(math.radians(lidar["yaw_deg"]))
        self.static_tf_pub.sendTransform(t)
        self.get_logger().info(
            f"LiDAR montajı: x={lidar['x']} y={lidar['y']} z={lidar['z']} yön={lidar['yaw_deg']}° "
            f"({'simülasyon' if cfg.get('simulation') else 'gerçek donanım'})"
        )

    def _publish_map(self, grid: dict) -> None:
        msg = OccupancyGrid()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.map_frame
        msg.info.map_load_time = msg.header.stamp
        msg.info.resolution = float(grid["resolution"])
        msg.info.width, msg.info.height = int(grid["width"]), int(grid["height"])
        msg.info.origin.position.x, msg.info.origin.position.y = map(float, grid["origin"])
        msg.info.origin.orientation.w = 1.0
        raw = zlib.decompress(base64.b64decode(grid["data"]))
        msg.data = memoryview(raw).cast("b").tolist()
        self.map_pub.publish(msg)
        self.get_logger().info(
            f"Depo düzeninden harita yayınlandı: {msg.info.width}×{msg.info.height} hücre "
            f"(sürüm {grid['version']})"
        )

    def _publish_state(self, st: dict) -> None:
        now = self.get_clock().now()
        odom = st["odom"]
        qz, qw = yaw_to_quat(odom["yaw"])
        t = TransformStamped()
        t.header.stamp = now.to_msg()
        t.header.frame_id, t.child_frame_id = self.odom_frame, self.base_frame
        t.transform.translation.x, t.transform.translation.y = float(odom["x"]), float(odom["y"])
        t.transform.rotation.z, t.transform.rotation.w = qz, qw
        self.tf_pub.sendTransform(t)

        o = Odometry()
        o.header.stamp = t.header.stamp
        o.header.frame_id, o.child_frame_id = self.odom_frame, self.base_frame
        o.pose.pose.position.x, o.pose.pose.position.y = float(odom["x"]), float(odom["y"])
        o.pose.pose.orientation.z, o.pose.pose.orientation.w = qz, qw
        o.twist.twist.linear.x, o.twist.twist.angular.z = float(odom["v"]), float(odom["w"])
        self.odom_pub.publish(o)
        self._still = abs(odom["v"]) < 0.01 and abs(odom["w"]) < 0.02

        scan = st.get("scan")
        if not scan:
            return
        n = len(scan["ranges"])
        msg = LaserScan()
        msg.header.stamp = (now - Duration(seconds=float(scan["age_s"]))).to_msg()
        msg.header.frame_id = self.laser_frame
        msg.angle_min = float(scan["angle_min"])
        msg.angle_increment = float(scan["angle_increment"])
        msg.angle_max = msg.angle_min + (n - 1) * msg.angle_increment
        msg.range_min, msg.range_max = float(scan["range_min"]), float(scan["range_max"])
        msg.ranges = [math.nan if r is None else float(r) for r in scan["ranges"]]
        self.scan_pub.publish(msg)

    # --- ROS → sunucu (zamanlayıcı) ----------------------------------------------------------

    def _on_cmd(self, msg: Twist) -> None:
        with self._lock:
            self._cmd = (msg.linear.x, msg.angular.z, time.monotonic())

    def _on_amcl(self, msg: PoseWithCovarianceStamped) -> None:
        cov = msg.pose.covariance
        with self._lock:
            self._sigma = (math.sqrt(max(0.0, cov[0] + cov[7])), math.sqrt(max(0.0, cov[35])))
            self._amcl_at = time.monotonic()

    def _localization(self) -> dict | None:
        try:
            tf = self.tf_buffer.lookup_transform(self.map_frame, self.odom_frame, Time())
        except Exception:
            return None
        stamp = Time.from_msg(tf.header.stamp)
        age = (self.get_clock().now() - stamp).nanoseconds / 1e9
        if age > TF_FRESH_S:
            return None
        out = {
            "map_to_odom": {
                "x": tf.transform.translation.x,
                "y": tf.transform.translation.y,
                "yaw": quat_to_yaw(tf.transform.rotation),
            },
            "ok": True,
        }
        with self._lock:
            if self._sigma is not None:
                out["sigma_xy"], out["sigma_yaw"] = self._sigma
        return out

    def _initial_pose(self, want: dict | None) -> int | None:
        """Operatörün bildirdiği konumu AMCL'ye iletir. Dönüş: sunucuya onaylanacak kimlik."""
        if not want:
            return None
        ident = want["id"]
        if ident == self._initial_done:
            return ident
        if self.initial_pub.get_subscription_count() == 0:
            # AMCL yok (haritalama kipi ya da henüz açılmadı): bekletme. AMCL sonradan gelirse
            # `_initial_done` hâlâ eski olduğundan konum o zaman iletilir.
            return ident
        now = time.monotonic()
        if ident != self._initial_sent or now - self._initial_sent_at > INITIAL_RETRY_S:
            msg = PoseWithCovarianceStamped()
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.header.frame_id = self.map_frame
            msg.pose.pose.position.x, msg.pose.pose.position.y = float(want["x"]), float(want["y"])
            msg.pose.pose.orientation.z, msg.pose.pose.orientation.w = yaw_to_quat(want["yaw"])
            msg.pose.covariance[0] = msg.pose.covariance[7] = 0.3**2
            msg.pose.covariance[35] = math.radians(12) ** 2
            self.initial_pub.publish(msg)
            self._initial_sent, self._initial_sent_at = ident, now
            self._settle_left = SETTLE_MAX
            self.get_logger().info(
                f"Başlangıç konumu AMCL'ye iletildi: x={want['x']:.2f} y={want['y']:.2f} "
                f"yön={math.degrees(want['yaw']):.0f}°"
            )
            return None
        with self._lock:
            confirmed = self._amcl_at > self._initial_sent_at
        if confirmed:
            self._initial_done = ident
            return ident
        return None

    def _settle(self) -> None:
        """Robot dururken AMCL'nin belirsizliği büyükse hareketsiz güncelleme ister."""
        with self._lock:
            sigma = self._sigma
        if sigma is None or not self._still or self._settle_left <= 0:
            return
        if sigma[0] <= SETTLE_SIGMA_XY and sigma[1] <= SETTLE_SIGMA_YAW:
            return
        now = time.monotonic()
        if now - self._settle_at < SETTLE_PERIOD_S or not self.nomotion.service_is_ready():
            return
        self._settle_at = now
        self._settle_left -= 1
        self.nomotion.call_async(Empty.Request())

    def _goal(self, want: dict | None) -> None:
        """Sunucunun verdiği hedefi Nav2'ye iletir; hedef kalktıysa ya da değiştiyse iptal eder."""
        wanted = want["id"] if want else 0
        if wanted == self._goal_id:
            return
        if self._goal_handle is not None:
            self._goal_handle.cancel_goal_async()
            self._goal_handle = None
        self._goal_id = wanted
        if not want:
            return
        if not self.nav.server_is_ready():
            self._nav_status = {"goal_id": wanted, "status": "rejected", "detail": "Nav2 hazır değil"}
            return
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = self.map_frame
        goal.pose.header.stamp = self.get_clock().now().to_msg()
        goal.pose.pose.position.x, goal.pose.pose.position.y = float(want["x"]), float(want["y"])
        goal.pose.pose.orientation.z, goal.pose.pose.orientation.w = yaw_to_quat(want["yaw"])
        self._nav_status = {"goal_id": wanted, "status": "active", "detail": ""}
        self.nav.send_goal_async(goal).add_done_callback(lambda f, i=wanted: self._on_accepted(i, f))

    def _on_accepted(self, ident: int, future) -> None:
        handle = future.result()
        if ident != self._goal_id:  # bu arada hedef değişti
            if handle.accepted:
                handle.cancel_goal_async()
            return
        if not handle.accepted:
            self._nav_status = {"goal_id": ident, "status": "rejected", "detail": "Nav2 hedefi reddetti"}
            return
        self._goal_handle = handle
        handle.get_result_async().add_done_callback(lambda f, i=ident: self._on_result(i, f))

    def _on_result(self, ident: int, future) -> None:
        status = STATUS.get(future.result().status, "aborted")
        if ident == self._goal_id:
            self._goal_handle = None
            self._nav_status = {"goal_id": ident, "status": status, "detail": ""}
        self.get_logger().info(f"Hedef {ident}: {status}")

    def _update(self) -> None:
        with self._lock:
            outbox = dict(self._outbox)
            cmd = self._cmd
        self._goal(outbox["goal"])
        self._settle()
        body: dict = {
            "node": {"name": self.get_name(), "nav2": self.nav.server_is_ready()},
            "localization": self._localization(),
            "initial_pose_ack": self._initial_pose(outbox["initial_pose"]),
            "nav": self._nav_status if self._goal_id else None,
        }
        active = self._goal_id and (self._nav_status or {}).get("status") == "active"
        if active and cmd is not None and time.monotonic() - cmd[2] < CMD_FRESH_S:
            body["cmd_vel"] = {"v": cmd[0], "w": cmd[1], "goal_id": self._goal_id}
        try:
            self._update_api.request("POST", "/api/ros/update", body)
        except Exception:
            pass  # durum döngüsü zaten uyarıyor; sunucu bayatlamayı kendisi görür

    def destroy_node(self) -> bool:
        self._stop.set()
        return super().destroy_node()


def main() -> None:
    rclpy.init()
    node = Bridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
