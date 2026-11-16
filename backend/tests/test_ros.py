"""ROS 2 köprüsünün sunucudaki ucu: `robot/ros.py` ve `/api/ros/*`.

Burada ROS yoktur: köprünün yerine, AMCL ve Nav2'nin yaptığını taklit eden küçük bir sahte
taraf konur (konumu sanal dünyadan bilir, hedefe doğru hız komutu üretir). Böylece sunucunun
kendi payı sınanır: odom ekseni, map→odom ile konum, hedef ve komut akışı, bayatlama, görevin
duraklaması. Gerçek ROS 2 ile uçtan uca deneme `ros2/README.md`'dedir.
"""

import base64
import math
import time
import zlib

import numpy as np
import pytest
from conftest import run_until

from envanter.robot import ros as rosmod
from envanter.robot.kinematics import wrap_angle
from envanter.robot.lidar.base import Scan
from envanter.robot.missions import MissionError
from envanter.robot.ros import RosLink, compose, inverse, layout_grid, scan_message
from envanter.services.demo import DOCK
from envanter.services.settings_store import LidarSettings, store


class FakeRos:
    """Köprünün ve arkasındaki AMCL + Nav2'nin yerine geçer. Konumu sanal dünyanın gerçeğinden
    hesaplar (kusursuz konumlama) ve hedefe düz giden basit bir izleyiciyle komut üretir."""

    def __init__(self, rt, nav2=True, localize=True):
        self.rt, self.nav2, self.localize = rt, nav2, localize
        self.acked = 0
        self.fail_goals = 0  # ilk kaç hedef "aborted" dönsün
        self.done: dict[int, str] = {}
        self.sent = []

    def tick(self):
        rt, link = self.rt, self.rt.ros
        out = link.outbox()
        truth = rt.world.pose()
        msg: dict = {"node": {"name": "sahte", "nav2": self.nav2}}
        if out["initial_pose"]:
            self.acked = out["initial_pose"]["id"]
            msg["initial_pose_ack"] = self.acked
        if self.localize:
            t = compose(truth, inverse(rt.odom))
            msg["localization"] = {
                "map_to_odom": {"x": t[0], "y": t[1], "yaw": t[2]},
                "ok": True,
                "sigma_xy": 0.03,
                "sigma_yaw": 0.01,
            }
        goal = out["goal"]
        if goal and self.nav2:
            gid = goal["id"]
            if gid not in self.done and self.fail_goals > 0:
                self.fail_goals -= 1
                self.done[gid] = "aborted"
            if gid in self.done:
                msg["nav"] = {"goal_id": gid, "status": self.done[gid], "detail": "sahte"}
            else:
                dx, dy = goal["x"] - truth[0], goal["y"] - truth[1]
                dist = math.hypot(dx, dy)
                if dist < 0.05:
                    err = wrap_angle(goal["yaw"] - truth[2])
                    if abs(err) < 0.05:
                        self.done[gid] = "succeeded"
                        v = w = 0.0
                    else:
                        v, w = 0.0, max(-0.8, min(0.8, 2.0 * err))
                else:
                    err = wrap_angle(math.atan2(dy, dx) - truth[2])
                    w = max(-0.8, min(0.8, 2.0 * err))
                    v = 0.0 if abs(err) > 0.5 else min(0.2, 0.9 * dist + 0.04)
                msg["cmd_vel"] = {"v": v, "w": w, "goal_id": gid}
                msg["nav"] = {"goal_id": gid, "status": self.done.get(gid, "active")}
                self.sent.append((v, w))
        link.update(**msg)


def step(rt, ros, n=1, dt=0.05):
    for _ in range(n):
        ros.tick()
        rt.step(dt)


@pytest.fixture
def sim_robot_ros():
    """Gerçekçi konum kipinde sanal robot; konumlama kipi "ros" (varsayılan)."""
    from envanter.db import init_db
    from envanter.robot.cameras import CameraHub, set_hub
    from envanter.robot.runtime import RobotRuntime, set_runtime
    from envanter.services.demo import ensure_demo_world

    init_db()
    ensure_demo_world()
    store.invalidate()
    store.update("localization", {"sim_realistic": True})
    assert store.localization.mode == "ros"
    rt = RobotRuntime(None)
    hub = CameraHub(world_getter=lambda: rt.world)
    rt.hub = hub
    rt.build()
    set_runtime(rt)
    set_hub(hub)
    for _ in range(3):
        rt.step(0.05)
    yield rt
    rt.missions.stop("test")
    rt._teardown()
    set_runtime(None)
    set_hub(None)
    store.reset("localization")


def drive(rt, ros, v, w, seconds):
    for _ in range(round(seconds / 0.05)):
        rt.teleop("test", "operator", v, w, True)
        step(rt, ros)


# --- dönüşümler ve bağlantı durumu ---------------------------------------------------------


def test_compose_and_inverse():
    a, b = (1.0, 2.0, math.pi / 2), (3.0, 0.5, -0.4)
    c = compose(a, b)
    assert c == pytest.approx((0.5, 5.0, math.pi / 2 - 0.4))
    assert compose(inverse(a), c) == pytest.approx(b)
    assert compose(a, inverse(a)) == pytest.approx((0.0, 0.0, 0.0), abs=1e-12)


def test_link_reports_why_pose_is_not_reliable(monkeypatch):
    link = RosLink()
    assert not link.connected() and not link.localized()
    assert "köprüsü bağlı değil" in link.problem()
    link.update(node={"name": "k", "nav2": False})
    assert link.connected() and not link.nav_ready() and "henüz konum" in link.problem()
    loc = {"map_to_odom": {"x": 1, "y": 2, "yaw": 0.1}, "sigma_xy": 0.6, "sigma_yaw": 0.01}
    link.update(localization=loc, node={"name": "k", "nav2": True})
    assert link.nav_ready() and not link.localized() and "belirsizliği büyük" in link.problem()
    link.update(localization={**loc, "sigma_xy": 0.05})
    assert link.localized()
    assert link.map_pose((1.0, 0.0, 0.0)) == pytest.approx(
        (1 + math.cos(0.1), 2 + math.sin(0.1), 0.1)
    )
    link.update(localization={**loc, "sigma_xy": 0.05, "ok": False})
    assert not link.localized() and "bulamadı" in link.problem()
    # Bayatlama: köprü susarsa önce konum, sonra bağlantı düşer.
    link.update(localization={**loc, "sigma_xy": 0.05})
    now = time.monotonic()
    monkeypatch.setattr(rosmod.time, "monotonic", lambda: now + rosmod.POSE_STALE_S + 0.1)
    assert not link.localized() and link.connected() and "gelmiyor" in link.problem()
    monkeypatch.setattr(rosmod.time, "monotonic", lambda: now + rosmod.SEEN_STALE_S + 0.1)
    assert not link.connected() and not link.nav_ready()


def test_brief_uncertainty_spike_is_tolerated(monkeypatch):
    """AMCL'nin belirsizliği dönüşte bir an eşiği aşar: kısa sürerse konum güvenilir kalır,
    uzun sürerse kalmaz."""
    link = RosLink()
    link.limits = (0.25, math.radians(8), 2.0)
    good = {"map_to_odom": {"x": 0, "y": 0, "yaw": 0}, "sigma_xy": 0.1, "sigma_yaw": 0.02}
    wide = {**good, "sigma_yaw": math.radians(9)}
    link.update(localization=good)
    t0 = time.monotonic()
    clock = [t0]
    monkeypatch.setattr(rosmod.time, "monotonic", lambda: clock[0])
    clock[0] = t0 + 1.0
    link.update(localization=wide)
    assert link.localized()  # 1 sn'dir eşiğin üstünde: hoş görülür
    clock[0] = t0 + 2.5
    link.update(localization=wide)
    assert not link.localized() and "yön belirsizliği büyük" in link.problem()
    link.update(localization=good)
    assert link.localized()


def test_command_belongs_to_one_goal_and_expires(monkeypatch):
    link = RosLink()
    g1 = link.set_goal(1, 2, 0.5)
    assert link.outbox()["goal"] == {"id": g1, "x": 1.0, "y": 2.0, "yaw": 0.5}
    assert link.command(g1) is None
    link.update(
        cmd_vel={"v": 0.2, "w": 0.1, "goal_id": g1}, nav={"goal_id": g1, "status": "active"}
    )
    assert link.command(g1) == (0.2, 0.1) and link.nav_status(g1)["status"] == "active"
    g2 = link.set_goal(3, 4, 0)
    assert g2 == g1 + 1 and link.command(g2) is None  # eski hedefin komutu yeni hedefe geçmez
    link.update(cmd_vel={"v": 0.2, "w": 0.0, "goal_id": g1})
    assert link.command(g2) is None
    link.update(cmd_vel={"v": 0.15, "w": 0.0, "goal_id": g2})
    assert link.command(g2) == (0.15, 0.0)
    now = time.monotonic()
    monkeypatch.setattr(rosmod.time, "monotonic", lambda: now + rosmod.CMD_STALE_S + 0.05)
    assert link.command(g2) is None  # köprü sustu: komut geçersiz, robot durur
    link.clear_goal()
    assert link.outbox()["goal"] is None


def test_initial_pose_waits_for_amcl_ack():
    link = RosLink()
    old = {"map_to_odom": {"x": 9, "y": 9, "yaw": 1.0}, "sigma_xy": 0.02, "sigma_yaw": 0.01}
    link.update(localization=old)
    assert link.localized()
    link.set_initial_pose((2.0, 3.0, 0.5), (0.5, 0.0, 0.0))
    out = link.outbox()["initial_pose"]
    assert out["x"] == 2.0 and out["yaw"] == 0.5
    assert not link.localized() and "onay bekleniyor" in link.problem()
    assert link.map_pose((0.5, 0.0, 0.0)) == pytest.approx((2.0, 3.0, 0.5))  # bildirilen konum
    link.update(localization=old)  # AMCL'nin eski tahmini: onaya kadar yok sayılır
    assert link.map_pose((0.5, 0.0, 0.0)) == pytest.approx((2.0, 3.0, 0.5))
    new = {"map_to_odom": {"x": 1.6, "y": 3.0, "yaw": 0.5}, "sigma_xy": 0.1, "sigma_yaw": 0.05}
    link.update(localization=new, initial_pose_ack=out["id"])
    assert link.localized() and link.status()["awaiting_initial_pose"] is False


# --- LaserScan ve harita -------------------------------------------------------------------


def test_scan_message_is_uniform_and_masks_unused_angles():
    angles = np.radians(np.arange(-135, 135.25, 0.25))
    ranges = np.full(len(angles), 4.0)
    ranges[540] = 12.3456  # tam ön
    ranges[100] = np.nan
    msg = scan_message(Scan(angles, ranges, time.monotonic()), LidarSettings(fov_deg=180))
    assert len(msg["ranges"]) == 1081 and msg["age_s"] < 0.5
    assert msg["angle_min"] == pytest.approx(math.radians(-135))
    assert msg["angle_increment"] == pytest.approx(math.radians(0.25))
    assert msg["range_max"] == 30.0 and msg["ranges"][540] == 12.346
    assert msg["ranges"][100] is None
    assert msg["ranges"][0] is None and msg["ranges"][179] is None  # ±90°'nin dışı
    assert msg["ranges"][180] == 4.0 and msg["ranges"][900] == 4.0


def test_scan_message_flips_upside_down_mount():
    angles = np.radians(np.arange(-135, 135.25, 0.25))
    ranges = np.full(len(angles), 4.0)
    ranges[900] = 1.5  # sensörün kendi ekseninde +90°
    msg = scan_message(Scan(angles, ranges, time.monotonic()), LidarSettings(upside_down=True))
    assert msg["ranges"][180] == 1.5 and msg["ranges"][900] == 4.0  # robotta −90° (sağ)


def test_scan_message_rebins_irregular_angles():
    """RPLIDAR'ın açıları düzensizdir: 1°'lik dilimlere en yakın ölçüm yerleştirilir."""
    rng = np.random.default_rng(0)
    angles = np.sort(rng.uniform(-math.pi, math.pi, 500))
    ranges = np.full(500, 3.0)
    msg = scan_message(Scan(angles, ranges, time.monotonic()), LidarSettings(fov_deg=360))
    assert len(msg["ranges"]) == 360 and msg["angle_increment"] == pytest.approx(math.radians(1))
    assert sum(r is not None for r in msg["ranges"]) > 250


def test_layout_grid_marks_racks_and_walls(sim_robot):
    grid = layout_grid(sim_robot.warehouse_id)
    data = np.frombuffer(zlib.decompress(base64.b64decode(grid["data"])), dtype=np.int8)
    data = data.reshape(grid["height"], grid["width"])
    res, (ox, oy) = grid["resolution"], grid["origin"]

    def cell(x, y):
        return int(data[int((y - oy) / res), int((x - ox) / res)])

    assert res == 0.05 and len(grid["version"]) == 8
    assert cell(6.0, 10.0) == 100  # A01 rafının içi
    assert cell(6.0, 9.6) == 100  # A01'in ön yüzü
    assert cell(0.0, 7.0) == 100  # batı duvarı
    assert cell(*DOCK) == 0 and cell(6.0, 8.5) == 0  # koridor boş
    assert cell(-1.0, 7.0) == 100  # deponun dışı


# --- çalışma zamanıyla ---------------------------------------------------------------------


def test_pose_follows_map_to_odom_from_ros(sim_robot_ros):
    rt = sim_robot_ros
    ros = FakeRos(rt)
    assert rt.pose_source == "komut" and not rt.pose_reliable
    assert "köprüsü bağlı değil" in rt.pose_problem()
    assert rt.odom == pytest.approx((0.0, 0.0, 0.0)) and rt.localizer is None
    step(rt, ros, 5)
    assert rt.pose_reliable and rt.public_state()["ros"]["connected"]
    drive(rt, ros, 1.0, 0.0, 12)
    drive(rt, ros, 0.0, 1.0, 4)
    drive(rt, ros, 1.0, 0.3, 10)
    # Tekerler kaydı: odom ekseni gerçekten sapmış, ama harita konumu ROS sayesinde doğru.
    truth = rt.world.pose()
    odom_world = compose((DOCK[0], DOCK[1], 0.0), rt.odom)
    assert math.hypot(odom_world[0] - truth[0], odom_world[1] - truth[1]) > 0.5
    assert rt.pose_error()["xy_m"] < 0.03 and rt.pose_error()["yaw_deg"] < 1.5
    assert abs(rt.odom_twist[0] - rt.v) < 0.05


def test_pose_becomes_unreliable_when_bridge_goes_silent(sim_robot_ros, monkeypatch):
    rt = sim_robot_ros
    ros = FakeRos(rt)
    step(rt, ros, 5)
    assert rt.pose_reliable
    now = time.monotonic()
    monkeypatch.setattr(rosmod.time, "monotonic", lambda: now + 5.0)
    assert not rt.pose_reliable and "bağlı değil" in rt.pose_problem()


def test_set_pose_is_forwarded_as_initial_pose(sim_robot_ros):
    rt = sim_robot_ros
    ros = FakeRos(rt, localize=False)
    first = rt.ros.outbox()["initial_pose"]  # açılışta bilinen son konum
    assert (first["x"], first["y"]) == pytest.approx(DOCK)
    rt.set_pose(3.0, 4.0, 0.7, "ayse")
    out = rt.ros.outbox()["initial_pose"]
    assert out["id"] == first["id"] + 1 and (out["x"], out["y"], out["yaw"]) == (3.0, 4.0, 0.7)
    assert not rt.pose_reliable and (rt.x, rt.y) == (3.0, 4.0)
    assert rt.world.pose()[:2] == pytest.approx(DOCK)  # sanal robot yerinden oynamaz
    step(rt, ros, 3)
    assert (rt.x, rt.y) == pytest.approx((3.0, 4.0))  # AMCL konum vermedikçe bildirilen geçerli


def test_tour_is_driven_by_nav_commands(sim_robot_ros):
    """Tam tur: yolu "Nav2" (sahte) sürer, konum "AMCL"den (sahte) gelir; engel koruması, hız
    sınırı ve çekimler sunucudadır."""
    rt = sim_robot_ros
    ros = FakeRos(rt)
    step(rt, ros, 5)
    m = rt.missions.start("tour", {"scenario_seed": 7}, "ayse")
    goals = set()

    def done():
        ros.tick()
        g = rt.ros.outbox()["goal"]
        if g:
            goals.add(g["id"])
        assert rt.v <= store.robot.auto_speed_mps + 1e-6
        return rt.missions.current() is None

    run_until(rt, done, max_s=6000)
    res = rt.missions.last(m["id"])
    assert res["status"] == "completed", res["message"]
    sc = res["result"]["scenario"]
    assert sc["anomalies"] == 7 and sc["detected"] == 7 and sc["false_alarms"] == 0
    assert sum(res["result"]["counts"].values()) == 72 and rt.world.collisions == 0
    assert len(goals) == 25  # 24 göz önü + başlangıca dönüş
    assert rt.ros.outbox()["goal"] is None
    assert math.hypot(rt.world.x - DOCK[0], rt.world.y - DOCK[1]) < 0.15


def test_nav_failure_is_retried_then_fails_the_mission(sim_robot_ros):
    rt = sim_robot_ros
    ros = FakeRos(rt)
    step(rt, ros, 5)
    ros.fail_goals = 1  # ilk hedef bir kez düşer, yeniden denenince olur
    rt.missions.start("tour", {"scenario_seed": 7}, "ayse")
    run_until(rt, lambda: ros.tick() or (rt.missions.current() or {}).get("captures", 0) >= 1)
    assert list(ros.done.values())[:2] == ["aborted", "succeeded"]
    ros.fail_goals = 99  # artık hiçbir hedefe ulaşılamıyor
    run_until(rt, lambda: ros.tick() or rt.missions.current() is None, max_s=600)
    with_id = max(ros.done)
    assert ros.done[with_id] == "aborted"
    from envanter.db import SessionLocal
    from envanter.models import Mission

    with SessionLocal() as s:
        last = s.query(Mission).order_by(Mission.started_at.desc()).first()
        assert last.status == "failed" and "Nav2 hedefe ulaşamadı" in last.message
    assert rt.ros.outbox()["goal"] is None and rt.v == 0


def test_silent_bridge_stops_robot_and_pauses_tour(sim_robot_ros, monkeypatch):
    rt = sim_robot_ros
    ros = FakeRos(rt)
    step(rt, ros, 5)
    rt.missions.start("tour", {"scenario_seed": 7}, "ayse")
    run_until(rt, lambda: ros.tick() or (rt.mode == "auto" and rt.v > 0.1), max_s=120)
    # Köprü çöktü: artık güncelleme yok. Komut yarım saniyede, konum bir saniyede bayatlar.
    now = time.monotonic()
    monkeypatch.setattr(rosmod.time, "monotonic", lambda: now + 1.2)
    for _ in range(40):
        rt.step(0.05)
    cur = rt.missions.current()
    assert cur["status"] == "paused" and "Konum güvenilir değil" in cur["pause_reason"]
    assert rt.v == 0 and rt.mode == "idle" and rt.ros.outbox()["goal"] is None
    with pytest.raises(MissionError, match="Konumu ayarla"):
        rt.missions.resume()
    monkeypatch.undo()
    step(rt, ros, 5)
    rt.missions.resume()  # köprü geri geldi: operatör sürdürür, hedef yeniden verilir
    run_until(rt, lambda: ros.tick() or rt.mode == "auto", max_s=30)
    assert rt.ros.outbox()["goal"] is not None
    rt.missions.stop("ayse")


def test_real_robot_tour_needs_nav2(sim_robot_ros, monkeypatch):
    rt = sim_robot_ros
    ros = FakeRos(rt, nav2=False)
    step(rt, ros, 5)
    store.update("localization", {"allow_real_tour": True})
    monkeypatch.setattr(type(rt), "simulated", property(lambda self: False))
    with pytest.raises(MissionError, match="Nav2 hazır değil"):
        rt.missions.start("tour", {}, "ayse")


# --- HTTP uçları ---------------------------------------------------------------------------


def test_ros_api_roundtrip(client, sim_robot_ros):
    rt = sim_robot_ros
    cfg = client.get("/api/ros/config").json()
    assert cfg["lidar"] == {"x": 0.25, "y": 0.0, "z": 0.25, "yaw_deg": 0.0}
    assert cfg["robot"]["width"] == 0.5 and cfg["limits"]["speed"] == 0.2
    assert cfg["localization_mode"] == "ros" and cfg["simulation"] is True

    grid = client.get("/api/ros/map").json()
    assert grid["width"] * grid["height"] == len(zlib.decompress(base64.b64decode(grid["data"])))

    st = client.get("/api/ros/state", params={"after": -1, "wait": 0}).json()
    assert st["seq"] > 0 and len(st["scan"]["ranges"]) == 1081
    assert st["scan"]["angle_increment"] == pytest.approx(math.radians(0.25))
    assert st["odom"] == {"x": 0.0, "y": 0.0, "yaw": 0.0, "v": 0.0, "w": 0.0}
    assert st["goal"] is None and st["initial_pose"]["id"] >= 1
    # Aynı tur ikinci kez verilmez; yeni tur gelmezse bekleme süresi dolunca boş döner.
    t0 = time.monotonic()
    again = client.get("/api/ros/state", params={"after": st["seq"], "wait": 0.15}).json()
    assert again["scan"] is None and time.monotonic() - t0 >= 0.14

    goal = rt.ros.set_goal(5.0, 7.5, 0.0)
    body = {
        "localization": {
            "map_to_odom": {"x": DOCK[0], "y": DOCK[1], "yaw": 0.0},
            "sigma_xy": 0.04,
            "sigma_yaw": 0.02,
        },
        "cmd_vel": {"v": 0.2, "w": 0.0, "goal_id": goal},
        "nav": {"goal_id": goal, "status": "active"},
        "node": {"name": "depogoz_bridge", "nav2": True},
        "initial_pose_ack": st["initial_pose"]["id"],
    }
    r = client.post("/api/ros/update", json=body)
    assert r.status_code == 200 and r.json()["goal"]["id"] == goal
    assert rt.pose_reliable and rt.nav_ready() and rt.ros.command(goal) == (0.2, 0.0)
    live = client.get("/api/robot/state").json()
    assert live["ros"]["connected"] and live["ros"]["nav2"] and live["localization_mode"] == "ros"
    bad = client.post("/api/ros/update", json={"nav": {"goal_id": 1, "status": "bitti"}})
    assert bad.status_code == 422


def test_ros_api_requires_operator(client, sim_robot_ros, make_user, anon):
    assert anon.get("/api/ros/state").status_code == 401
    viewer = make_user("viewer")
    assert viewer.get("/api/ros/state").status_code == 403
    assert viewer.post("/api/ros/update", json={}).status_code == 403
    assert make_user("operator").get("/api/ros/config").status_code == 200
