"""Konumlama: LiDAR taramasını depo düzeniyle eşleştiren parçacık süzgeci.

İlk yarı süzgeci tek başına, küçük bir sanal odada sınar. İkinci yarı çalışma zamanıyla
birlikte, simülasyonun "gerçekçi konum" kipinde sınar: sanal robotun tekerleri kayar, konum
gerçek robottaki gibi komuttan tahmin edilir ve yalnız LiDAR ile düzeltilir.

Kapsamadığı: gerçek LiDAR, açık çerçeveli gerçek raf, yanlış ölçüyle girilmiş depo düzeni.
"""

import math
import time

import numpy as np
import pytest
from conftest import run_until

from envanter.robot.kinematics import integrate, wrap_angle
from envanter.robot.localization import (
    MAX_FIELD_DIST_M,
    LayoutMap,
    Localizer,
    shift_points,
)
from envanter.robot.missions import MissionError
from envanter.services.demo import DOCK
from envanter.services.settings_store import LocalizationSettings, store

# 8 × 6 m oda; içinde iki "raf". Bakışımsız yerleşim: konum tek bir yere oturabilsin.
BOUNDS = (8.0, 6.0)
RACK_A = [(2, 4), (5, 4), (5, 4.8), (2, 4.8)]
RACK_B = [(4.5, 1), (7, 1), (7, 1.8), (4.5, 1.8)]
ROOM_MAP = LayoutMap(solids=[RACK_A, RACK_B], bounds=BOUNDS)
SEGMENTS = ROOM_MAP.segments


FOV = math.radians(240)


def scan(pose, segments=SEGMENTS, *, rays=240, fov=FOV, max_range=5.6, rng=None):
    """Verilen konumdan sanal LiDAR turu: robot eksenindeki (N, 2) noktalar."""
    x, y, yaw = pose
    angles = np.linspace(-fov / 2, fov / 2, rays)
    dx, dy = np.cos(angles + yaw)[:, None], np.sin(angles + yaw)[:, None]
    px, py = segments[:, 0][None], segments[:, 1][None]
    ex, ey = (segments[:, 2] - segments[:, 0])[None], (segments[:, 3] - segments[:, 1])[None]
    denom = dx * ey - dy * ex
    denom = np.where(np.abs(denom) < 1e-12, np.nan, denom)
    t = ((px - x) * ey - (py - y) * ex) / denom
    u = ((px - x) * dy - (py - y) * dx) / denom
    r = np.where((t > 0) & (u >= 0) & (u <= 1), t, np.inf).min(axis=1)
    if rng is not None:
        r = r + rng.normal(0, 0.01, rays)
    ok = np.isfinite(r) & (r < max_range)
    return np.column_stack([r[ok] * np.cos(angles[ok]), r[ok] * np.sin(angles[ok])])


def make(pose, **cfg) -> Localizer:
    loc = Localizer(ROOM_MAP, LocalizationSettings(**cfg))
    loc.reset(*pose)
    return loc


def settle(loc, truth, rng, now=0.0, n=40):
    for i in range(n):
        loc.update(scan(truth, rng=rng), now + i * 0.1)
    return now + n * 0.1


def error(loc, truth):
    ex, ey, eyaw = loc.estimate
    return math.hypot(ex - truth[0], ey - truth[1]), abs(wrap_angle(eyaw - truth[2]))


# --- harita ------------------------------------------------------------------------------


def test_layout_map_gives_distance_to_nearest_surface():
    m = ROOM_MAP
    d = m.distance(np.array([1.0, 3.5, 0.0, 6.0]), np.array([3.0, 3.0, 2.0, 0.4]))
    assert d[0] == pytest.approx(1.0, abs=0.03)  # batı duvarına 1 m
    assert d[1] == pytest.approx(1.0, abs=0.03)  # A rafının ön yüzüne 1 m (y = 4)
    assert d[2] == pytest.approx(0.0, abs=0.03)  # duvarın üstünde
    assert d[3] == pytest.approx(0.4, abs=0.03)  # güney duvarına 0,4 m
    far = m.distance(np.array([100.0, 4.0]), np.array([100.0, 3.0]))
    assert far[0] == MAX_FIELD_DIST_M  # ızgaranın dışı
    assert far[1] == pytest.approx(1.0, abs=0.03)


def test_layout_map_knows_solid_interiors():
    """Rafın içi ve duvarların dışı doludur; yüzeyin hemen yanı (konum payı) dolu sayılmaz."""
    m = ROOM_MAP
    x = np.array([3.5, 3.5, 3.5, 9.0, 4.0, -0.03, 5.5])
    y = np.array([4.4, 4.03, 3.0, 3.0, -1.0, 3.0, 1.4])
    assert m.in_solid(x, y).tolist() == [True, False, False, True, True, False, True]
    assert not m.in_solid(np.array([500.0]), np.array([500.0]))[0]  # ızgaranın dışı


def test_layout_map_handles_rotated_racks():
    quad = [(2.0, 2.0), (4.0, 4.0), (3.4, 4.6), (1.4, 2.6)]  # 45° dönük raf
    m = LayoutMap(solids=[quad])
    assert m.in_solid(np.array([2.7, 3.6, 2.0]), np.array([3.3, 3.0, 4.0])).tolist() == [
        True,
        False,
        False,
    ]
    assert m.distance(np.array([3.0]), np.array([3.0]))[0] == pytest.approx(0.0, abs=0.03)


def test_layout_map_needs_surfaces():
    with pytest.raises(ValueError, match="boş"):
        LayoutMap(np.empty((0, 4)))


def test_shift_points_undoes_motion_since_the_scan():
    """Robot 0,5 m ilerleyip 90° sola döndüyse, eski eksende tam önde 2 m'deki nokta artık
    sağında, 1,5 m ötededir."""
    out = shift_points(np.array([[2.0, 0.0]]), 0.5, math.pi / 2)
    assert out[0] == pytest.approx([0.0, -1.5], abs=1e-9)


# --- süzgeç ------------------------------------------------------------------------------


def test_converges_from_a_rough_initial_pose():
    """Operatör konumu kabaca bildirir (35 cm, 9° hatalı); süzgeç doğru yere oturur."""
    rng = np.random.default_rng(1)
    truth = (2.5, 2.0, 0.4)
    loc = make((2.5 + 0.3, 2.0 - 0.18, 0.4 + math.radians(9)))
    assert loc.state == "init" and not loc.reliable
    settle(loc, truth, rng)
    pos, ang = error(loc, truth)
    assert loc.state == "ok" and loc.reliable and loc.match > 0.9
    assert pos < 0.05 and ang < math.radians(1.5)
    assert len(loc.p) == loc.cfg.particles  # arama bitince parçacık sayısı normale iner


def test_wrong_initial_pose_is_reported_not_trusted():
    """Bildirilen konum gerçekle ilgisizse süzgeç 'oturdum' demez: kayıp bildirir."""
    rng = np.random.default_rng(2)
    loc = make((6.5, 3.2, 2.5))
    settle(loc, (2.5, 2.0, 0.4), rng, n=100)
    assert loc.state == "lost" and not loc.reliable and "eşleşmedi" in loc.reason


def test_tracks_through_biased_odometry():
    """Odometri %10 kısa ölçüyor, dönüşü %15 az bildiriyor: yalnız odometri 8 m'lik yolda
    onlarca santimetre sapar, konumlama birkaç santimetrede kalır."""
    rng = np.random.default_rng(3)
    truth = (1.2, 2.8, 0.0)
    loc = make(truth)
    now = settle(loc, truth, rng)
    dead = truth  # yalnız odometriyle tahmin
    worst = 0.0
    plan = [(0.02, 0.0)] * 150 + [(0.0, 0.05)] * 31 + [(0.02, 0.0)] * 100 + [(0.01, -0.03)] * 60
    for i, (d, dth) in enumerate(plan):
        truth = integrate(*truth, d, dth, 1.0)
        od, odth = d * 0.9, dth * 0.85
        dead = integrate(*dead, od, odth, 1.0)
        loc.accumulate(od, odth)
        if i % 2 == 1:
            now += 0.1
            loc.update(scan(truth, rng=rng), now)
            worst = max(worst, error(loc, truth)[0])
    pos, ang = error(loc, truth)
    assert loc.state == "ok"
    assert pos < 0.08 and ang < math.radians(3) and worst < 0.15
    dead_error = math.hypot(dead[0] - truth[0], dead[1] - truth[1])
    assert dead_error > 0.25 and dead_error > 4 * pos  # karşılaştırma: yalnız odometri


def test_teleport_is_detected_as_lost_and_recovers_after_reset():
    rng = np.random.default_rng(4)
    truth = (2.5, 2.0, 0.4)
    loc = make(truth)
    now = settle(loc, truth, rng)
    assert loc.state == "ok"
    moved = (6.0, 3.0, 2.0)  # robot kaldırılıp başka yere kondu; odometri bunu bilmez
    loc.update(scan(moved, rng=rng), now)
    assert loc.state == "weak" and loc.reliable  # tek tutarsız tarama: hemen bırakma
    for i in range(1, 40):
        loc.update(scan(moved, rng=rng), now + i * 0.1)
    assert loc.state == "lost" and not loc.reliable and "tutmuyor" in loc.reason
    loc.reset(6.1, 2.9, 2.1)  # operatör yeni konumu kabaca bildirir
    settle(loc, moved, rng, now + 10)
    assert loc.state == "ok" and error(loc, moved)[0] < 0.05


def test_stationary_robot_does_not_drift_or_lose_confidence():
    rng = np.random.default_rng(5)
    truth = (2.5, 2.0, 0.4)
    loc = make(truth)
    now = settle(loc, truth, rng)
    before = loc.estimate
    for i in range(600):  # bir dakika kıpırdamadan
        loc.update(scan(truth, rng=rng), now + i * 0.1)
    assert loc.state == "ok" and loc.estimate == before


def test_unmapped_obstacle_is_tolerated():
    """Haritada olmayan bir palet ışınların bir kısmını kesiyor: konum yine güvenilir."""
    rng = np.random.default_rng(6)
    truth = (2.5, 2.0, 0.0)
    pallet = [(4.0, 1.6, 4.0, 2.6), (4.0, 2.6, 4.4, 2.6), (4.0, 1.6, 4.4, 1.6)]
    world = np.vstack([SEGMENTS, np.array(pallet, dtype=float)])
    loc = make(truth)
    now = 0.0
    for i in range(40):
        loc.update(scan(truth, world, rng=rng), now + i * 0.1)
    assert loc.state == "ok" and 0.5 < loc.match < 0.97
    for i in range(100):
        truth = integrate(*truth, 0.01, 0.0, 1.0)
        loc.accumulate(0.01, 0.0)
        if i % 2:
            now += 0.1
            loc.update(scan(truth, world, rng=rng), 4 + now)
    assert loc.state == "ok" and error(loc, truth)[0] < 0.08


def test_without_returns_only_a_limited_distance_is_trusted():
    """Açık alanda (menzilde hiçbir yüzey yok) konum bir süre odometriyle taşınır; izin verilen
    yol aşılınca güvenilmez olur. Beklerken süre işlemez."""
    rng = np.random.default_rng(7)
    truth = (2.5, 2.0, 0.4)
    loc = make(truth, max_blind_m=1.0)
    now = settle(loc, truth, rng)
    empty = np.empty((0, 2))
    for i in range(100):  # 10 sn yerinde, verisiz
        loc.update(empty, now + i * 0.1)
    assert loc.state == "weak" and loc.reliable and "ölçüm yok" in loc.reason
    for i in range(45):
        loc.accumulate(0.02, 0.0)
        loc.update(empty, now + 10 + i * 0.1)
    assert loc.reliable and loc.blind_m == pytest.approx(0.9)
    for _ in range(6):
        loc.accumulate(0.02, 0.0)
    assert loc.state == "lost" and not loc.reliable


def test_long_uniform_wall_makes_position_uncertain():
    """Yalnız uzun, düz bir yüzey görünüyorsa yüzey boyunca konum gözlenemez: belirsizlik büyür
    ve süzgeç bunu saklamaz."""
    rng = np.random.default_rng(8)
    wall = np.array([(-50, 1.0, 50, 1.0)], dtype=float)
    loc = Localizer(LayoutMap(wall), LocalizationSettings())
    truth = (0.0, 0.0, 0.0)
    loc.reset(*truth)
    now = 0.0
    for i in range(40):
        loc.update(scan(truth, wall, rng=rng), now + i * 0.1)
    assert loc.state == "ok"  # başta dar: başlangıç konumu biliniyordu
    for i in range(1200):
        truth = integrate(*truth, 0.02, 0.0, 1.0)
        loc.accumulate(0.02, 0.0)
        if i % 2:
            now += 0.1
            loc.update(scan(truth, wall, rng=rng), 4 + now)
        if not loc.reliable:
            break
    assert loc.state == "lost" and "belirsizliği" in loc.reason
    assert abs(loc.estimate[1] - truth[1]) < 0.1  # duvara uzaklık yine de doğru


# --- çalışma zamanıyla (simülasyon, gerçekçi konum) ---------------------------------------


def drive(rt, v, w, seconds, client="test"):
    worst = 0.0
    for _ in range(round(seconds / 0.05)):
        rt.teleop(client, "operator", v, w, True)
        rt.step(0.05)
        worst = max(worst, (rt.pose_error() or {"xy_m": 0.0})["xy_m"])
    return worst


def release(rt, client="test"):
    rt.release(client)
    time.sleep(store.robot.command_timeout_ms / 1000 + 0.05)
    for _ in range(10):
        rt.step(0.05)


def test_default_simulation_still_uses_true_pose(sim_robot):
    rt = sim_robot
    assert rt.pose_source == "sim" and rt.localizer is None and rt.pose_error() is None
    assert rt.public_state()["localization"] is None and rt.pose_reliable


def test_estimated_pose_is_corrected_by_lidar(sim_robot_estimated):
    rt = sim_robot_estimated
    run_until(rt, lambda: rt.localizer.state == "ok", max_s=10)
    assert rt.pose_source == "komut" and rt.pose_reliable
    worst = drive(rt, 1.0, 0.0, 12) + 0
    worst = max(worst, drive(rt, 0.0, 1.0, 4), drive(rt, 1.0, 0.3, 10))
    st = rt.public_state()
    assert st["localization"]["state"] == "ok" and st["localization"]["match"] > 0.8
    assert worst < 0.12 and st["pose_error"]["xy_m"] < 0.08 and st["pose_error"]["yaw_deg"] < 3
    # Sanal robot gerçekten kaydı: dock'tan düz gitmiş olsaydı y değişmezdi; tahmin onu izledi.
    assert math.hypot(rt.world.x - DOCK[0], rt.world.y - DOCK[1]) > 2


def test_without_localization_pose_drifts_and_tour_is_refused(sim_robot_estimated):
    rt = sim_robot_estimated
    store.update("localization", {"enabled": False})
    rt._teardown()
    rt.build()
    for _ in range(3):
        rt.step(0.05)
    assert rt.localizer is None and rt.pose_source == "komut" and not rt.pose_reliable
    drive(rt, 1.0, 0.0, 12)
    drive(rt, 0.0, 1.0, 4)
    drive(rt, 1.0, 0.3, 10)
    assert rt.pose_error()["xy_m"] > 0.5  # yalnız komuttan tahmin: yarım metreden fazla sapma
    release(rt)
    with pytest.raises(MissionError, match="Konumlama kapalı"):
        rt.missions.start("tour", {}, "ayse")


def test_set_pose_only_corrects_the_estimate(sim_robot_estimated):
    """Gerçekçi kipte "Konumu ayarla" sanal robotu oynatmaz; kabaca verilen konumdan süzgeç
    doğru yere oturur."""
    rt = sim_robot_estimated
    run_until(rt, lambda: rt.localizer.state == "ok", max_s=10)
    truth = rt.world.pose()
    rt.set_pose(truth[0] + 0.3, truth[1] - 0.2, truth[2] + math.radians(8), "ayse")
    assert rt.world.pose() == truth and rt.localizer.state == "init" and not rt.pose_reliable
    run_until(rt, lambda: rt.localizer.state == "ok", max_s=10)
    assert rt.pose_error()["xy_m"] < 0.05 and rt.pose_error()["yaw_deg"] < 1.5


def test_tour_with_estimated_pose_finds_every_anomaly(sim_robot_estimated):
    """Tam tur, konum yalnız kayan odometri + LiDAR konumlamasıyla bilinirken de tamamlanır."""
    rt = sim_robot_estimated
    run_until(rt, lambda: rt.localizer.state == "ok", max_s=10)
    m = rt.missions.start("tour", {"scenario_seed": 7}, "ayse")
    worst = {"xy": 0.0, "yaw": 0.0}

    def done():
        e = rt.pose_error()
        worst["xy"], worst["yaw"] = max(worst["xy"], e["xy_m"]), max(worst["yaw"], e["yaw_deg"])
        cur = rt.missions.current()
        assert cur is None or cur["status"] == "running", cur
        return cur is None

    run_until(rt, done, max_s=6000)
    res = rt.missions.last(m["id"])
    assert res["status"] == "completed", res["message"]
    sc = res["result"]["scenario"]
    assert sc["anomalies"] == 7 and sc["detected"] == 7 and sc["false_alarms"] == 0
    assert sum(res["result"]["counts"].values()) == 72 and res["result"]["errors"] == 0
    assert rt.world.collisions == 0
    assert worst["xy"] < 0.2 and worst["yaw"] < 6
    assert math.hypot(rt.world.x - DOCK[0], rt.world.y - DOCK[1]) < 0.15  # gerçekten döndü


def test_lost_pose_pauses_tour_until_operator_fixes_it(sim_robot_estimated):
    rt = sim_robot_estimated
    run_until(rt, lambda: rt.localizer.state == "ok", max_s=10)
    rt.missions.start("tour", {"scenario_seed": 7}, "ayse")
    run_until(rt, lambda: rt.mode == "auto" and abs(rt.v) > 0.1, max_s=60)
    rt.world.set_pose(11.5, 2.0, 1.2)  # robot kaldırılıp başka yere kondu
    run_until(rt, lambda: (rt.missions.current() or {}).get("status") == "paused", max_s=10)
    cur = rt.missions.current()
    assert "Konum güvenilir değil" in cur["pause_reason"] and not rt.pose_reliable
    for _ in range(40):
        rt.step(0.05)
    assert rt.mode == "idle" and rt.v == 0 and rt.world.collisions == 0
    with pytest.raises(MissionError, match="Konumu ayarla"):
        rt.missions.resume()
    rt.set_pose(11.4, 2.1, 1.25, "ayse")  # operatör robotun yeni yerini kabaca bildirir
    run_until(rt, lambda: rt.pose_reliable, max_s=10)
    assert rt.missions.current()["status"] == "paused"  # kendiliğinden sürdürmez
    rt.missions.resume()
    run_until(rt, lambda: rt.mode == "auto", max_s=30)
    rt.missions.stop("ayse")


def test_real_robot_tour_needs_explicit_permission(sim_robot_estimated, monkeypatch):
    rt = sim_robot_estimated
    run_until(rt, lambda: rt.localizer.state == "ok", max_s=10)
    monkeypatch.setattr(type(rt), "simulated", property(lambda self: False))
    with pytest.raises(MissionError, match="Gerçek robotta tam tur kapalı"):
        rt.missions.start("tour", {}, "ayse")
    store.update("localization", {"allow_real_tour": True})
    m = rt.missions.start("tour", {"reset": False}, "ayse")
    assert m["kind"] == "tour"
    rt.missions.stop("ayse")
