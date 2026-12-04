"""Robot çalışma zamanı: sanal dünyada, elle adımlanan denetim döngüsüyle uçtan uca."""

import math
import time

import pytest
from conftest import run_until
from sqlalchemy import select

from envanter.db import SessionLocal
from envanter.models import Mission, Scan
from envanter.robot.missions import MissionError
from envanter.robot.runtime import RobotError
from envanter.services.demo import DOCK
from envanter.services.settings_store import store


def drive(rt, v, w, seconds, client="test"):
    for _ in range(round(seconds / 0.05)):
        rt.teleop(client, "operator", v, w, True)
        rt.step(0.05)


def test_starts_idle_at_dock_with_sensors(sim_robot):
    rt = sim_robot
    assert (rt.x, rt.y) == pytest.approx(DOCK) and rt.mode == "idle" and rt.simulated
    assert rt.pose_source == "sim" and rt.pose_reliable
    assert rt.lidar_xy() is not None and len(rt.lidar_xy()) > 50
    assert rt.depth_xyz() is not None and len(rt.depth_xyz()) > 200
    assert sorted(rt.hub.devices) == ["cam1", "cam2", "cam3", "cam4"]
    states = {d["id"]: d["state"] for d in rt.devices()}
    assert states["drive"] == "sim" and states["lidar"] == "sim" and states["depth"] == "sim"


def test_manual_drive_respects_speed_limit_and_ramps(sim_robot):
    rt = sim_robot
    x0 = rt.x
    drive(rt, 1.0, 0.0, 0.2)
    assert rt.mode == "manual" and 0 < rt.v < store.robot.manual_speed_mps  # ivme sınırı
    drive(rt, 1.0, 0.0, 3.0)
    assert rt.v == pytest.approx(store.robot.manual_speed_mps)
    assert 0.7 < rt.x - x0 < 1.2 and rt.y == pytest.approx(DOCK[1], abs=0.01)
    assert rt.public_state()["holder"] == "operator" and rt.source == "web"


def test_turn_in_place_follows_sign_convention(sim_robot):
    rt = sim_robot
    drive(rt, 0.0, 1.0, 1.5)
    assert rt.yaw > 0.5  # +ω saat yönünün tersi (sola)
    assert math.hypot(rt.x - DOCK[0], rt.y - DOCK[1]) < 0.05


def test_stops_when_commands_stop(sim_robot):
    rt = sim_robot
    drive(rt, 1.0, 0.0, 1.5)
    assert rt.v > 0.2
    time.sleep(store.robot.command_timeout_ms / 1000 + 0.1)  # tarayıcı dondu / ağ koptu
    for _ in range(30):
        rt.step(0.05)
    assert rt.mode == "idle" and rt.v == 0
    x = rt.x
    for _ in range(20):
        rt.step(0.05)
    assert rt.x == pytest.approx(x, abs=1e-3)


def test_deadman_released_stops_immediately(sim_robot):
    rt = sim_robot
    drive(rt, 1.0, 0.0, 1.0)
    rt.teleop("test", "operator", 1.0, 0.0, False)  # çubuk itili ama izin tuşu bırakıldı
    for _ in range(20):
        rt.step(0.05)
    assert rt.mode == "idle" and rt.v == 0


def test_released_turn_stops_as_quickly_as_forward(sim_robot):
    """Dönüş bırakılınca robot dönmeyi sürdürmez (21 Kasım: 6–20° daha dönüyordu)."""
    rt = sim_robot
    drive(rt, 0.0, 1.0, 1.5)
    assert rt.w == pytest.approx(store.robot.manual_turn_rps)
    rt.teleop("test", "operator", 0.0, 0.0, False)
    for _ in range(2):  # 0,1 sn
        rt.step(0.05)
    assert rt.w == 0  # önce 1 rad/s'den sıfıra ~0,2–0,4 sn sürüyordu
    drive(rt, 1.0, 1.0, 1.5)  # ileri giderken yalnız dönüşü bırakmak da aynı
    drive(rt, 1.0, 0.0, 0.1)
    assert rt.w == 0 and rt.v > 0.2


def test_forward_and_turn_together_drive_an_arc(sim_robot):
    """İleri + dönüş = yay: yarıçap ayardan, dönüş ileri hızı izler (önce ileri gidip sonra
    yerinde dönmez). Yalnız dönüş: yerinde tam dönüş."""
    rt = sim_robot
    rc = store.robot
    drive(rt, 0.0, -1.0, 1.5)  # yalnız dönüş
    assert rt.w == pytest.approx(-rc.manual_turn_rps)
    drive(rt, 0.0, 0.0, 0.5)
    rt.teleop("test", "operator", 1.0, -1.0, True)  # tam ileri + tam sağ, duruştan
    rt.step(0.05)
    rt.step(0.05)
    assert rt.v > 0 and rt.w < 0  # ikisi birlikte başlar
    assert abs(rt.v / rt.w) == pytest.approx(rc.manual_arc_radius_m, rel=0.25)
    drive(rt, 1.0, -1.0, 1.5)
    assert rt.v == pytest.approx(rc.manual_speed_mps)
    assert abs(rt.v / rt.w) == pytest.approx(rc.manual_arc_radius_m, rel=0.05)
    drive(rt, 1.0, -0.25, 1.5)  # tam ileri + biraz sağ: dört kat geniş yay
    assert abs(rt.v / rt.w) == pytest.approx(4 * rc.manual_arc_radius_m, rel=0.05)


def test_driver_fault_stops_both_sides_until_released(sim_robot):
    rt = sim_robot
    drive(rt, 1.0, 0.0, 1.5)
    assert rt.v > 0.2
    rt.world.driver_fault = True
    drive(rt, 1.0, 0.0, 0.1)
    assert rt.drive_fault and rt.v == 0 and rt.w == 0
    assert rt.public_state()["drive_fault"]
    rt.world.driver_fault = False
    drive(rt, 1.0, 0.0, 0.5)  # arıza kalktı ama kol hâlâ itili: yürümez
    assert rt.drive_fault and rt.v == 0
    rt.teleop("test", "operator", 0.0, 0.0, False)  # bırak
    rt.step(0.05)
    assert not rt.drive_fault
    drive(rt, 1.0, 0.0, 0.5)
    assert rt.v > 0


def test_second_client_cannot_take_control(sim_robot):
    rt = sim_robot
    assert rt.teleop("a", "ayse", 0.5, 0, True) == {"control": True, "holder": "ayse"}
    assert rt.teleop("b", "burak", -1, 0, True) == {"control": False, "holder": "ayse"}
    rt.step(0.05)
    assert rt.v >= 0  # ikinci istemcinin komutu uygulanmadı
    rt.release("a")
    assert rt.teleop("b", "burak", 0.2, 0, True)["control"] is True


def test_obstacle_protection_stops_before_wall(sim_robot):
    rt = sim_robot
    rt.set_pose(22.0, 7.5, 0.0, "test")  # doğu duvarı x = 24
    drive(rt, 1.0, 0.0, 12.0)
    assert rt.safety.level == "stop" and rt.safety.source == "lidar" and rt.v == 0
    bumper_gap = 24.0 - rt.x - store.safety.robot_length_m / 2
    assert 0.2 < bumper_gap < 0.5
    assert rt.world.collisions == 0
    # Geri çıkmak ve yerinde dönmek serbest; ama LiDAR arkayı görmediği için yalnız yavaşça.
    x_stop = rt.x
    drive(rt, -1.0, 0.0, 3.0)
    assert rt.safety.level == "blind" and rt.x < x_stop - 0.25
    assert rt.v == pytest.approx(-store.safety.blind_speed_mps)
    assert abs(rt.v) < store.robot.manual_speed_mps


def test_blind_reverse_limit_follows_manual_protection_setting(sim_robot):
    rt = sim_robot
    store.update("safety", {"protect_manual": False})
    try:
        drive(rt, -1.0, 0.0, 3.0)
        assert rt.safety.level == "blind"  # uyarı sürer, sınır uygulanmaz
        assert rt.v == pytest.approx(-store.robot.manual_speed_mps)
    finally:
        store.reset("safety")


def test_protection_can_be_disabled_for_manual(sim_robot):
    rt = sim_robot
    store.update("safety", {"protect_manual": False})
    try:
        rt.set_pose(22.6, 7.5, 0.0, "test")
        drive(rt, 1.0, 0.0, 6.0)
        assert rt.world.collisions > 0  # koruma kapalıyken sanal robot duvara dayanır
    finally:
        store.reset("safety")


def test_estop_latches_until_reset(sim_robot):
    rt = sim_robot
    drive(rt, 1.0, 0.0, 1.0)
    rt.emergency_stop("ayse", "deneme")
    rt.step(0.05)
    assert rt.mode == "estop" and rt.v == 0 and rt.world.duty == [0.0, 0.0]
    drive(rt, 1.0, 0.0, 1.0)
    assert rt.mode == "estop" and rt.v == 0  # komut gelse de hareket yok
    with pytest.raises(RobotError, match="bırakın"):
        rt.reset_estop("ayse")
    rt.release("test")
    time.sleep(store.robot.command_timeout_ms / 1000 + 0.05)
    rt.reset_estop("ayse")
    rt.step(0.05)
    assert rt.mode == "idle" and not rt.estop
    with pytest.raises(MissionError):
        rt.emergency_stop("ayse", "yine")
        rt.missions.start("manual", {}, "ayse")


def test_hardware_estop_input_latches(sim_robot):
    rt = sim_robot
    rt.world.estop_input = True
    rt.step(0.05)
    assert rt.estop and "Donanım" in rt.estop_reason
    with pytest.raises(RobotError, match="Donanım"):
        rt.reset_estop("ayse")
    rt.world.estop_input = False
    rt.step(0.05)
    rt.reset_estop("ayse")
    assert not rt.estop


def test_manual_scan_mission_reads_codes(sim_robot):
    rt = sim_robot
    rt.set_pose(4.6, 8.7, 0.0, "test")  # A01 rafının 1. gözünün önü, raf solda
    m = rt.missions.start("manual", {"interval_s": 1.0}, "ayse")
    run_until(rt, lambda: (rt.missions.current() or {}).get("captures", 0) >= 2)
    cur = rt.missions.current()
    assert cur["kind"] == "manual" and cur["codes"] > 0 and cur["errors"] == 0
    drive(rt, 0.5, 0.0, 0.5)
    assert rt.missions.current()["status"] == "running"  # elle taramada sürmek görevi duraklatmaz
    done = rt.missions.stop("ayse")
    assert done["status"] == "cancelled" and done["result"]["captures"] >= 2
    with SessionLocal() as s:
        scan = s.get(Scan, m["scan_id"])
        assert scan.status == "cancelled" and scan.mode == "manual"
    assert set(done["result"]["counts"]) <= {
        "verified",
        "unreadable",
        "conflict",
        "empty",
        "observed",
    }


def test_aisle_mission_follows_rack_and_stops_at_end(sim_robot):
    rt = sim_robot
    rt.set_pose(13.5, 8.3, math.radians(10), "test")  # A03'e yakın, rafa 1,3 m, 10° çapraz
    m = rt.missions.start("aisle", {}, "ayse")
    run_until(rt, lambda: rt.missions.current() is None, max_s=4000)
    res = rt.missions.last(m["id"])
    assert res["status"] == "completed" and res["result"]["ended"] == "raf bitti"
    assert res["result"]["distance_m"] > 5 and res["result"]["errors"] == 0
    assert rt.world.collisions == 0
    # Yol boyunca rafa hedef mesafede (0,9 m) ve paralel kaldı: rafın ön yüzü y = 9,6.
    assert rt.y == pytest.approx(9.6 - store.scan.rack_distance_m, abs=0.25)
    # A02'nin son gözü + A03'ün dört gözü, üçer seviye: 15 raf gözü; hepsi adres etiketiyle bağlandı.
    counts = res["result"]["counts"]
    assert (
        sum(counts.values()) == 15 and not counts.get("conflict") and not counts.get("unreadable")
    )


def test_aisle_mission_needs_a_rack_beside(sim_robot):
    rt = sim_robot
    rt.set_pose(12.0, 1.2, 0.0, "test")  # solda 3 m içinde hiçbir şey yok
    m = rt.missions.start("aisle", {}, "ayse")
    run_until(rt, lambda: rt.missions.current() is None, max_s=60)
    res = rt.missions.last(m["id"])
    assert res["status"] == "failed" and "raf görünmüyor" in res["message"]
    assert (rt.x, rt.y) == pytest.approx((12.0, 1.2), abs=0.02)  # yerinden oynamadı


def test_aisle_mission_refuses_a_far_structure(sim_robot):
    rt = sim_robot
    rt.set_pose(12.0, 2.0, 0.0, "test")  # solda 2,6 m ötede B02 rafının arkası var
    m = rt.missions.start("aisle", {}, "ayse")
    run_until(rt, lambda: rt.missions.current() is None, max_s=60)
    res = rt.missions.last(m["id"])
    assert res["status"] == "failed" and "uzakta" in res["message"]
    assert (rt.x, rt.y) == pytest.approx((12.0, 2.0), abs=0.02)


def test_operator_takeover_pauses_autonomous_mission(sim_robot):
    rt = sim_robot
    rt.set_pose(4.6, 8.7, 0.0, "test")
    rt.missions.start("aisle", {}, "ayse")
    run_until(rt, lambda: rt.mode == "auto" and abs(rt.v) > 0.05, max_s=120)
    drive(rt, 0.0, 0.0, 0.2)  # operatör izin tuşuna bastı
    cur = rt.missions.current()
    assert cur["status"] == "paused" and "devraldı" in cur["pause_reason"] and rt.mode == "manual"
    rt.release("test")
    time.sleep(store.robot.command_timeout_ms / 1000 + 0.05)
    for _ in range(10):
        rt.step(0.05)
    assert rt.mode == "idle"  # kendiliğinden sürdürmez
    rt.missions.resume()
    run_until(rt, lambda: rt.mode == "auto", max_s=30)
    rt.missions.stop("ayse")


def test_motor_power_cut_pauses_mission_instead_of_ending_it(sim_robot):
    """S-012: röle düşünce kart güç uygular ama motorlar akım çekmez. Görev bitirilmez,
    sebebiyle duraklatılır; güç gelip sürdürülünce devam eder."""
    rt = sim_robot
    rt.set_pose(4.6, 8.7, 0.0, "test")
    rt.missions.start("aisle", {}, "ayse")
    run_until(rt, lambda: rt.mode == "auto" and abs(rt.v) > 0.05, max_s=120)
    assert not rt.motor_power_cut  # normal sürüşte yanlış alarm yok
    rt.world.power_cut = True
    t0 = rt.t
    run_until(rt, lambda: rt.missions.current()["status"] == "paused", max_s=5)
    assert rt.t - t0 < 1.5  # gezginin 2 sn'lik "takıldı" kararından önce
    cur = rt.missions.current()
    assert "Motor gücü kesildi" in cur["pause_reason"]
    assert rt.motor_power_cut and rt.public_state()["motor_power_cut"]
    assert rt.v == 0 and rt.w == 0

    rt.missions.resume()  # güç hâlâ yok: yeniden duraklar
    run_until(rt, lambda: rt.missions.current()["status"] == "paused", max_s=5)

    rt.world.power_cut = False  # operatör röleye bastı
    rt.missions.resume()
    run_until(rt, lambda: rt.mode == "auto" and abs(rt.v) > 0.05, max_s=30)
    run_until(rt, lambda: not rt.motor_power_cut, max_s=5)  # akım görülünce kalkar
    assert rt.missions.current()["status"] == "running"
    rt.missions.stop("ayse")


def test_motor_power_cut_needs_power_applied_and_a_current_reading(sim_robot, monkeypatch):
    rt = sim_robot
    rt.world.power_cut = True
    for _ in range(40):  # komut yok: kart güç uygulamıyor, akımın 0 olması doğal
        rt.step(0.05)
    assert not rt.motor_power_cut
    rt.world.power_cut = False
    drive(rt, 1.0, 0.0, 1.0)
    rt.world.power_cut = True  # kısa kesinti (0,3 sn): alarm yok
    drive(rt, 1.0, 0.0, 0.3)
    rt.world.power_cut = False
    drive(rt, 1.0, 0.0, 0.5)
    assert not rt.motor_power_cut
    rt.world.power_cut = True
    drive(rt, 1.0, 0.0, 2.0)  # elle sürüşte de görülür (görev yoksa yalnız uyarı)
    assert rt.motor_power_cut and rt.mode == "manual"

    rt.world.power_cut = False
    drive(rt, 0.0, 0.0, 1.0)
    rt.motor_power_cut = False
    monkeypatch.setattr(rt.world, "motor_current", lambda: None)  # akım ölçmeyen eski kart
    rt.world.power_cut = True
    drive(rt, 1.0, 0.0, 2.0)
    assert not rt.motor_power_cut


def test_tour_mission_finds_every_planted_anomaly(sim_robot):
    """Tam tur: 72 gözün hepsi taranır; senaryodaki 7 anomalinin hepsi yakalanır."""
    rt = sim_robot
    m = rt.missions.start("tour", {"scenario_seed": 7}, "ayse")
    run_until(rt, lambda: rt.missions.current() is None, max_s=6000)
    res = rt.missions.last(m["id"])
    assert res["status"] == "completed", res["message"]
    sc = res["result"]["scenario"]
    assert sc["anomalies"] == 7 and sc["detected"] == 7 and sc["false_alarms"] == 0
    assert sum(res["result"]["counts"].values()) == 72 and res["result"]["errors"] == 0
    assert rt.world.collisions == 0
    assert math.hypot(rt.x - DOCK[0], rt.y - DOCK[1]) < 0.1  # başlangıca döndü
    with SessionLocal() as s:
        row = s.scalar(select(Mission).where(Mission.id == m["id"]))
        assert row.progress == 1.0 and row.finished_at is not None


def test_tour_requires_reliable_pose(sim_robot):
    rt = sim_robot
    rt.pose_source = "komut"  # gerçek robotta enkodersiz açık çevrim tahmin
    try:
        with pytest.raises(MissionError, match="konumlama"):
            rt.missions.start("tour", {}, "ayse")
    finally:
        rt.pose_source = "sim"


def test_only_one_mission_at_a_time(sim_robot):
    rt = sim_robot
    rt.missions.start("manual", {}, "ayse")
    with pytest.raises(MissionError, match="Zaten"):
        rt.missions.start("aisle", {}, "ayse")
    rt.missions.stop("ayse")


class _FakePad:
    """Robottaki kolun yerine: basılı tuşlar, basılma anları ve çubuk."""

    def __init__(self):
        from envanter.robot.gamepad import PadCommand

        self.cmd = PadCommand(connected=True)
        self.held: dict[str, bool] = {}
        self.events: list[str] = []
        self.axes: dict[str, float] = {}

    def command(self):
        return self.cmd

    def take_events(self):
        out, self.events = self.events, []
        return out

    def snapshot(self):
        from types import SimpleNamespace

        return SimpleNamespace(connected=True, buttons=dict(self.held), axes=dict(self.axes))

    def stop(self):
        pass


def _pad(rt):
    pad = _FakePad()
    rt.gamepad = pad
    return pad


def _press(rt, pad, *names):
    pad.events.extend(names)
    rt.step(0.05)


def test_pad_gear_buttons_and_stick_follow_selector(sim_robot):
    from envanter.robot.gamepad import PadCommand

    rt = sim_robot
    pad = _pad(rt)
    pad.cmd = PadCommand(connected=True, deadman=True, v=1.0, w=0.0)
    for _ in range(10):
        rt.step(0.05)
    assert rt.gear == 0 and rt.v == 0  # N: kol sürmez
    pad.cmd = PadCommand(connected=True)
    _press(rt, pad, "circle")
    assert rt.gear == 1 and rt.public_state()["gear"] == 1
    pad.cmd = PadCommand(connected=True, deadman=True, v=1.0, w=0.0)
    for _ in range(20):
        rt.step(0.05)
    assert rt.v > 0.1
    _press(rt, pad, "square", "square")  # sürerken de geçer: İLERİ → N → GERİ
    assert rt.gear == -1
    _press(rt, pad, "circle")
    assert rt.gear == 0
    pad.cmd = PadCommand(connected=True)
    for _ in range(20):
        rt.step(0.05)
    _press(rt, pad, "square")  # dururken GERİ
    assert rt.gear == -1
    pad.cmd = PadCommand(connected=True, deadman=True, v=1.0, w=0.0)  # çubuk yukarı = geri
    for _ in range(20):
        rt.step(0.05)
    assert rt.v < -0.1
    _press(rt, pad, "square")
    assert rt.gear == -1  # GERİ'de kalır
    pad.axes = {"lx": 1.0, "ly": -1.0}  # ekrandaki joystick kolun çubuğunu izler
    assert rt.public_state()["pad_stick"] == [1.0, 1.0]


def test_pad_speed_steps_and_view_toggle(sim_robot):
    from envanter.robot.runtime import SPEED_STEPS

    rt = sim_robot
    pad = _pad(rt)
    assert rt.pad_scale == SPEED_STEPS[1]
    _press(rt, pad, "triangle")
    assert rt.pad_scale == SPEED_STEPS[2]
    _press(rt, pad, "triangle")
    assert rt.pad_scale == SPEED_STEPS[2]  # en üstte kalır
    _press(rt, pad, "cross", "cross", "cross")
    assert rt.pad_scale == SPEED_STEPS[0]
    _press(rt, pad, "l2")
    assert rt.public_state()["front_view"] == "depth"
    _press(rt, pad, "l2")
    assert rt.front_view == "color"


def test_pad_r2_stops_and_r1_r2_releases_after_guard(sim_robot):
    rt = sim_robot
    pad = _pad(rt)
    rt.set_gear(1)
    _press(rt, pad, "r2")
    assert rt.estop and "R2" in rt.estop_reason and rt.gear == 0
    pad.held = {"r1": True, "r2": True}
    _press(rt, pad, "r1")  # hemen: koruma süresi dolmadı, kalkmaz
    assert rt.estop
    rt._estop_wall -= 2.0
    _press(rt, pad, "r1")
    assert not rt.estop
    pad.held = {"r1": True}
    _press(rt, pad, "r2")  # R1 basılıyken R2 = kaldır, acil dur değil
    assert not rt.estop
    pad.held = {}
    rt.step(0.05)
    rt._r1_seen -= 1.0
    _press(rt, pad, "r2")
    assert rt.estop


def test_pad_r2_chatter_after_reset_does_not_stop_again(sim_robot):
    """R2 analog tetiği bırakılırken titreyip yeniden "basıldı" der: R1+R2 ile kaldırınca robot
    hemen yeniden acil duruşa düşmemeli (22 Kasım, robotta görüldü)."""
    rt = sim_robot
    pad = _pad(rt)
    _press(rt, pad, "r2")
    assert rt.estop
    rt._estop_wall -= 2.0
    pad.held = {"r1": True, "r2": True}
    _press(rt, pad, "r1")
    assert not rt.estop
    pad.held = {"r2": True}  # R1 önce bırakıldı, R2 titriyor
    _press(rt, pad, "r2", "r2")
    assert not rt.estop
    rt._r1_seen -= 1.0
    _press(rt, pad, "r2")
    assert not rt.estop  # iki tetik bırakılana kadar kilit sürer
    pad.held = {}
    rt.step(0.05)
    rt._r1_seen -= 1.0
    _press(rt, pad, "r2")
    assert rt.estop  # sonra R2 yine acil dur


def test_pad_light_r2_press_does_not_stop(sim_robot):
    rt = sim_robot
    pad = _pad(rt)
    pad.axes = {"r2": -0.2}  # tetik hafifçe basılı (~%40)
    _press(rt, pad, "r2")
    assert not rt.estop
    pad.axes = {"r2": 0.9}  # sonuna yakın
    _press(rt, pad, "r2")
    assert rt.estop


def test_pad_buttons_follow_bindings(sim_robot):
    """Ayarlar → Oyun kolu'ndaki atamalar: acil dur ✕'e, yön ileri △'ye alınınca eski tuşlar boşalır."""
    from envanter.services.settings_store import store

    rt = sim_robot
    pad = _pad(rt)
    old = store.gamepad.bindings
    store.gamepad.bindings = {
        **old,
        "estop": "cross",
        "speed_down": "",
        "gear_up": "triangle",
        "speed_up": "",
    }
    try:
        _press(rt, pad, "r2")  # artık acil dur değil
        assert not rt.estop
        _press(rt, pad, "triangle")
        assert rt.gear == 1
        _press(rt, pad, "cross")  # ✕ dijital tuş: hafif basma koruması yok
        assert rt.estop and "✕" in rt.estop_reason
        _press(rt, pad, "options")
        assert not rt.estop
    finally:
        store.gamepad.bindings = old


def test_targeted_aisle_stops_only_for_codes(sim_robot):
    """Hedefli koridor taraması: önizlemede kod görünce durup çeker, kodsuz yerde durmaz;
    sonuç adım adım taramayla aynı (15 göz okundu) ama daha az çekimle."""
    rt = sim_robot
    rt.set_pose(13.5, 8.3, math.radians(10), "test")
    m = rt.missions.start("aisle", {"mode": "targeted"}, "ayse")
    run_until(rt, lambda: rt.missions.current() is None, max_s=4000)
    res = rt.missions.last(m["id"])
    assert res["status"] == "completed" and res["result"]["mode"] == "targeted"
    counts = res["result"]["counts"]
    assert sum(counts.values()) == 15 and not counts.get("unreadable")
    targeted_caps = res["result"]["captures"]

    rt.set_pose(13.5, 8.3, math.radians(10), "test")
    m = rt.missions.start("aisle", {"mode": "step"}, "ayse")
    run_until(rt, lambda: rt.missions.current() is None, max_s=4000)
    step_caps = rt.missions.last(m["id"])["result"]["captures"]
    assert targeted_caps < step_caps, (targeted_caps, step_caps)


def test_gear_returns_to_neutral_when_idle(sim_robot):
    """Bir dakika sürülmezse yön seçici N'e döner; sürerken dönmez."""
    from envanter.robot import runtime as rtmod

    rt = sim_robot
    rt.set_gear(1)
    for _ in range(int(rtmod.GEAR_IDLE_S / 0.5) - 4):
        rt.step(0.5)
    assert rt.gear == 1
    for _ in range(8):
        rt.step(0.5)
    assert rt.gear == 0


def test_manual_start_and_stop_rates_are_separate_settings(sim_robot):
    """Elle kalkış ve duruş ivmeleri ayrı ayarlardır; otonom ivme ayarı bunları değiştirmez."""
    from envanter.services.settings_store import store

    rt = sim_robot
    rc = store.robot
    old = {k: getattr(rc, k) for k in ("accel_mps2", "manual_accel_mps2", "release_decel_mps2")}

    def speed_after(accel, manual):
        store.update("robot", {"accel_mps2": accel, "manual_accel_mps2": manual})
        rt.v = 0.0
        drive(rt, 1.0, 0.0, 0.3)
        return rt.v

    try:
        yavas, hizli = speed_after(0.6, 0.2), speed_after(0.6, 0.8)
        assert 0 < yavas < hizli
        assert speed_after(5.0, 0.2) == pytest.approx(yavas, abs=0.02)  # otonom ivme etkilemez
        # Duruş: ayar otonom ivmeden küçük olsa da geçerlidir.
        store.update("robot", {"accel_mps2": 2.0, "manual_accel_mps2": 2.0, "release_decel_mps2": 0.4})
        drive(rt, 1.0, 0.0, 1.0)
        v0 = rt.v
        rt.teleop("test", "operator", 0.0, 0.0, False)
        rt.step(0.05)
        rt.step(0.05)
        assert v0 - rt.v == pytest.approx(0.4 * 0.10, abs=0.025)
    finally:
        store.update("robot", old)


def test_released_stop_is_gentle_but_bounded(sim_robot):
    """Bırakınca robot yumuşakça durur (bir an daha kayar) ama bir saniye içinde durur."""
    rt = sim_robot
    drive(rt, 1.0, 0.0, 1.5)
    v0 = rt.v
    assert v0 > 0.2
    rt.teleop("test", "operator", 0.0, 0.0, False)
    rt.step(0.05)
    rt.step(0.05)
    assert 0 < rt.v < v0  # şak diye değil
    for _ in range(18):
        rt.step(0.05)
    assert rt.v == 0
