"""Robotun donanımsız çekirdeği: kinematik, seri protokol, engel koruması, kol eşlemesi."""

import math

import numpy as np
import pytest

from envanter.robot import protocol
from envanter.robot.gamepad import PROFILES, pad_command
from envanter.robot.kinematics import (
    Chassis,
    body_velocity,
    integrate,
    mix,
    shape_axis,
    slew,
    wrap_angle,
)
from envanter.robot.safety import evaluate
from envanter.services.settings_store import GamepadSettings, SafetySettings

CH = Chassis(track_width_m=0.4, max_speed_mps=0.6, turn_efficiency=0.5)


def test_mix_straight_turn_and_saturation():
    assert mix(0.3, 0.0, CH) == pytest.approx((0.5, 0.5))
    left, right = mix(0.0, 1.0, CH)  # yerinde sola dönüş: sol geri, sağ ileri
    assert left == pytest.approx(-right) and right > 0
    # İstek teker sınırını aşarsa oran korunarak küçültülür (eğrilik aynı kalır).
    left, right = mix(0.6, 1.5, CH)
    assert max(abs(left), abs(right)) == pytest.approx(1.0)
    v, w = body_velocity(left * 0.6, right * 0.6, CH)
    assert w / v == pytest.approx(1.5 / 0.6)


def test_mix_and_body_velocity_are_inverse():
    for v, w in [(0.2, 0.3), (-0.1, 0.5), (0.0, -0.4)]:
        left, right = mix(v, w, CH)
        assert body_velocity(left * 0.6, right * 0.6, CH) == pytest.approx((v, w))


def test_turn_efficiency_demands_more_wheel_difference():
    ideal = Chassis(0.4, 0.6, 1.0)
    assert mix(0, 0.5, CH)[1] == pytest.approx(2 * mix(0, 0.5, ideal)[1])
    assert CH.max_turn_rps == pytest.approx(ideal.max_turn_rps / 2)


def test_integrate_line_and_arc():
    assert integrate(0, 0, 0, 0.5, 0, 2) == pytest.approx((1.0, 0.0, 0.0))
    # Çeyrek daire: yarıçap 1 m, sola.
    x, y, yaw = integrate(0, 0, 0, math.pi / 2, math.pi / 2, 1)
    assert (x, y, yaw) == pytest.approx((1.0, 1.0, math.pi / 2))
    # Küçük adımların toplamı tek adımla aynı yere varır.
    p = (0.0, 0.0, 0.0)
    for _ in range(100):
        p = integrate(*p, 0.3, 0.7, 0.01)
    assert p == pytest.approx(integrate(0, 0, 0, 0.3, 0.7, 1.0), abs=1e-9)


def test_wrap_slew_shape():
    assert wrap_angle(3 * math.pi / 2) == pytest.approx(-math.pi / 2)
    assert slew(0.0, 1.0, 0.1) == 0.1 and slew(0.05, 0.0, 0.1) == 0.0 and slew(0, -1, 0.3) == -0.3
    assert shape_axis(0.05, 0.1, 0.5) == 0.0
    assert shape_axis(1.0, 0.1, 0.5) == pytest.approx(1.0) and shape_axis(
        -1.0, 0.1, 0.5
    ) == pytest.approx(-1.0)
    # Üstel eğri çubuğun ortasında daha az hız verir (küçük hareketlerde hassasiyet).
    assert 0 < shape_axis(0.5, 0.1, 0.8) < shape_axis(0.5, 0.1, 0.0)


# --- seri protokol -------------------------------------------------------------------------


def test_frame_and_checksum():
    assert protocol.frame("P") == b"P*50\n"
    assert protocol.unframe(b"P*50\r\n") == ("P", True)
    assert protocol.unframe(b"P*51\n") == ("P", False)
    assert protocol.unframe(b"P*zz\n")[1] is False
    assert protocol.unframe("OK E") == ("OK E", True)  # sağlamasız satır kabul edilir
    assert protocol.cmd_motor(0.5, -1.7) == protocol.frame("M 500 -1000")
    assert protocol.cmd_config("minpwm", 60) == protocol.frame("C minpwm 60")


def test_parse_telemetry_and_ident():
    t = protocol.parse_telemetry("T 1234 500 -250 10 -20 11850 5")
    assert (t.left, t.right, t.enc_left, t.enc_right, t.battery_v) == (0.5, -0.25, 10, -20, 11.85)
    assert t.enabled and t.estop and not t.watchdog and not t.fault
    assert protocol.parse_telemetry("T 1 0 0 0 0 0 0").battery_v is None  # ölçüm bağlı değil
    assert protocol.parse_telemetry("T 1 2 3") is None and protocol.parse_telemetry("X") is None
    info = protocol.parse_ident("ID depogoz-surus 1.0.0 style=1 enc=0 motors=2")
    assert info == {
        "name": "depogoz-surus",
        "version": "1.0.0",
        "style": "1",
        "enc": "0",
        "motors": "2",
    }
    assert protocol.parse_ident("ID baska-kart 1.0") is None


# --- engel koruması ------------------------------------------------------------------------

SAFE = SafetySettings()  # dur 0,35 · yavaşla 0,90 · genişlik 0,50 · boy 0,65 · pay 0,08


def _wall(x: float, n: int = 9, half: float = 0.2) -> np.ndarray:
    return np.column_stack([np.full(n, x), np.linspace(-half, half, n)])


def test_safety_levels_by_distance():
    bumper = SAFE.robot_length_m / 2
    assert evaluate(0.3, _wall(bumper + 2.0), None, SAFE).level == "clear"
    slow = evaluate(0.3, _wall(bumper + 0.6), None, SAFE)
    assert slow.level == "slow" and 0.2 <= slow.scale < 1 and slow.front_m == pytest.approx(0.6)
    stop = evaluate(0.3, _wall(bumper + 0.2), None, SAFE)
    assert stop.level == "stop" and stop.scale == 0 and stop.source == "lidar"


def test_safety_ignores_obstacles_outside_corridor_and_behind():
    side = np.column_stack([np.linspace(0.4, 1.0, 9), np.full(9, 0.6)])  # yandaki raf
    assert evaluate(0.3, side, None, SAFE).level == "clear"
    behind = _wall(-0.6)
    assert (
        evaluate(0.3, behind, None, SAFE).level == "clear"
    )  # ileri giderken arkadaki engel durdurmaz
    assert evaluate(-0.3, behind, None, SAFE).level == "stop"  # geri giderken durdurur


def test_safety_single_noise_point_does_not_stop():
    pts = np.vstack([_wall(3.0), [[0.5, 0.0]]])
    assert evaluate(0.3, pts, None, SAFE).level == "clear"


def test_safety_depth_sees_low_obstacle_lidar_misses():
    lidar = _wall(4.0)
    pallet = np.column_stack([np.full(12, 0.6), np.linspace(-0.2, 0.2, 12), np.full(12, 0.12)])
    floor = np.column_stack([np.full(12, 0.6), np.linspace(-0.2, 0.2, 12), np.full(12, 0.01)])
    assert evaluate(0.3, lidar, floor, SAFE).level == "clear"  # zemin engel değildir
    s = evaluate(0.3, lidar, pallet, SAFE)
    assert s.level == "stop" and s.source == "derinlik"


def test_safety_blind_when_reversing_without_rear_coverage():
    """Öndeki 240° LiDAR arkayı görmez: geri gidişte "yol açık" denmemeli."""
    import json

    empty = np.empty((0, 2))
    assert evaluate(0.3, empty, None, SAFE, rear_visible=False).level == "clear"  # ileri etkilenmez
    blind = evaluate(-0.3, empty, None, SAFE, rear_visible=False)
    assert blind.level == "blind" and blind.rear_m is None and blind.scale == 1.0
    # Arkada gerçekten görülen bir engel varsa yine durdurur.
    behind = np.array([[-0.6, 0.0]] * 5)
    assert evaluate(-0.3, behind, None, SAFE, rear_visible=False).level == "stop"
    # Yalnız derinlik kamerası varken geri gidiş de kördür; durum JSON'a çevrilebilmeli (inf yok).
    depth_only = evaluate(-0.3, None, np.empty((0, 3)), SAFE)
    assert depth_only.level == "blind"
    json.dumps(depth_only.as_dict(), allow_nan=False)
    # 360° LiDAR'da arka görülür: boş koridor açıktır.
    assert evaluate(-0.3, empty, None, SAFE, rear_visible=True).level == "clear"


def test_safety_unknown_without_sensors_and_off():
    assert evaluate(0.3, None, None, SAFE).level == "unknown"
    assert evaluate(0.3, None, None, SafetySettings(enabled=False)).level == "off"
    assert evaluate(0.3, np.empty((0, 2)), None, SAFE).level == "clear"  # veri var, koridor boş


# --- oyun kolu -----------------------------------------------------------------------------

PAD = GamepadSettings()


def test_pad_needs_deadman():
    idle = pad_command({"ly": -1.0, "lx": 0.0}, {}, PAD)
    assert idle.connected and not idle.deadman and idle.v == 0
    go = pad_command({"ly": -1.0, "lx": 0.0}, {"l1": True}, PAD)
    assert go.deadman and go.v == pytest.approx(1.0) and go.w == 0


def test_pad_directions_and_precision():
    back_right = pad_command({"ly": 1.0, "lx": 1.0}, {"l1": True}, PAD)
    assert back_right.v == pytest.approx(-1.0) and back_right.w == pytest.approx(
        -1.0
    )  # sağa = saat yönü
    # L2 hızı değiştirmez (ön görüntüyü değiştirir; hız △/✕ kademeleriyle)
    l2 = pad_command({"ly": -1.0, "l2": 0.6}, {"l1": True, "l2": True}, PAD)
    assert not l2.precision and l2.v == pytest.approx(1.0)
    assert pad_command({"ly": -0.05}, {"l1": True}, PAD).v == 0  # ölü bölge


def test_pad_without_deadman_requirement():
    cfg = GamepadSettings(require_deadman=False)
    assert pad_command({"ly": -1.0}, {}, cfg).deadman
    assert not pad_command({"ly": 0.0}, {}, cfg).deadman


def test_pad_profiles_cover_same_controls():
    names = {k for p in PROFILES.values() for k in p["buttons"]}
    for profile in PROFILES.values():
        assert set(profile["buttons"]) == names
        assert {"lx", "ly", "rx", "ry", "l2", "r2"} <= set(profile["axes"])
        assert len(set(profile["buttons"].values())) == len(profile["buttons"])


def test_realsense_presence_is_checked_without_the_library(tmp_path, monkeypatch):
    """Takılı değilken pyrealsense2 hiç çağrılmamalı (çağrısı bütün süreci 15 sn dondurur)."""
    import sys as _sys

    from envanter.robot.depth import realsense_on_usb

    monkeypatch.setattr(_sys, "platform", "linux")

    def dev(name, vid, product):
        d = tmp_path / name
        d.mkdir()
        (d / "idVendor").write_text(vid + "\n")
        (d / "product").write_text(product + "\n")

    dev("1-2.1", "2a03", "Arduino Uno")
    dev("1-2.4", "15d1", "URG-Series")
    assert realsense_on_usb(str(tmp_path)) is False
    dev("2-1", "8086", "Intel(R) RealSense(TM) Depth Camera 435")
    assert realsense_on_usb(str(tmp_path)) is True
    monkeypatch.setattr(_sys, "platform", "darwin")
    assert realsense_on_usb(str(tmp_path)) is None


def test_pad_profile_auto_follows_kernel_driver(tmp_path):
    from envanter.robot.gamepad import kernel_driver, resolve_profile

    assert resolve_profile("auto", "hid-generic") == "ds4_generic"  # Jetson + Bluetooth
    assert resolve_profile("auto", "playstation") == "ds4"
    assert resolve_profile("auto", None) == "ds4"
    assert resolve_profile("ds4", "hid-generic") == "ds4"  # elle seçim ezilmez
    drv = tmp_path / "drivers" / "hid-generic"
    drv.mkdir(parents=True)
    dev = tmp_path / "input" / "event5" / "device" / "device"
    dev.mkdir(parents=True)
    (dev / "driver").symlink_to(drv)
    assert kernel_driver("/dev/input/event5", str(tmp_path / "input")) == "hid-generic"
    assert kernel_driver("/dev/input/event9", str(tmp_path / "input")) is None


def test_pad_left_stick_alone_drives_and_turns():
    from envanter.robot.gamepad import pad_command

    cfg = GamepadSettings()
    held = {"l1": True}
    assert pad_command({"lx": -1.0}, held, cfg).w == pytest.approx(1.0)  # sol çubuk sola = sola dön
    assert pad_command({"lx": 1.0}, held, cfg).w == pytest.approx(-1.0)
    assert pad_command({"ly": -1.0}, held, cfg).v == pytest.approx(1.0)
    both = pad_command({"ly": -1.0, "lx": 1.0}, held, cfg)  # tek çubukla ileri + sağ
    assert both.v == pytest.approx(1.0) and both.w == pytest.approx(-1.0)
    assert pad_command({"rx": -1.0, "ry": -1.0}, held, cfg).w == 0.0  # sağ çubuk kullanılmaz
    assert pad_command({"rx": -1.0, "ry": -1.0}, held, cfg).v == 0.0
    assert pad_command({"lx": 1.0}, {}, cfg).w == 0.0  # L1 yoksa hareket yok


def test_pad_arrow_keys_drive_like_wasd():
    from envanter.robot.gamepad import DPAD_TURN_SPEED, pad_command

    cfg = GamepadSettings()
    held = {"l1": True}
    up = pad_command({"hat_y": -1.0}, held, cfg)
    assert (up.v, up.w) == (1.0, 0.0)
    right = pad_command({"hat_x": 1.0}, held, cfg)  # yalnız sağ: yerinde tam dönüş
    assert (right.v, right.w) == (0.0, -1.0)
    arc = pad_command({"hat_x": 1.0, "hat_y": -1.0}, held, cfg)  # ileri + sağ: yavaşla, tam dön
    assert arc.v == pytest.approx(DPAD_TURN_SPEED) and arc.w == -1.0
    back = pad_command({"hat_y": 1.0, "ly": -1.0}, held, cfg)  # ok tuşu çubuğun önüne geçer
    assert back.v == -1.0
    assert pad_command({"hat_y": -1.0}, {}, cfg).v == 0.0  # ok tuşu da L1 ister


def test_mix_respects_power_cap_and_keeps_curvature():
    capped = Chassis(0.4, 0.6, 0.65, max_duty=0.5)
    free = Chassis(0.4, 0.6, 0.65)
    left, right = mix(0.25, -0.4, capped)
    assert max(abs(left), abs(right)) <= 0.5 + 1e-9
    fl, fr = mix(0.25, -0.4, free)
    assert abs(left / right - fl / fr) < 1e-9  # aynı yay, daha yavaş
    assert mix(0.1, 0.0, capped) == mix(0.1, 0.0, free)  # sınırın altında değişmez


def test_telemetry_parses_optional_motor_current():
    old = protocol.parse_telemetry("T 1000 500 -500 0 0 0 1")
    assert old is not None and old.current is None
    new = protocol.parse_telemetry("T 1000 500 -500 0 0 0 1 3490 700 5200 900")
    assert new is not None and new.current == (3.49, 0.7) and new.current_peak == (5.2, 0.9)
    assert protocol.parse_telemetry("T 1000 500 -500 0 0 0 1 3490") is None


def test_drive_log_writes_only_while_moving(tmp_path, monkeypatch):
    from envanter.robot import drivelog

    path = tmp_path / "surus_kaydi.csv"
    log = drivelog.DriveLog(path)
    base = dict(source=None, v=0.0, w=0.0, current=None, peak=None, level="clear", front_m=None,
                fault=False, watchdog=False, enabled=True)  # fmt: skip
    log.write(mode="idle", duty=(0.0, 0.0), **base)
    assert not path.exists()  # dururken yazılmaz
    log.write(mode="manual", duty=(0.4, 0.1), **{**base, "current": (3.2, 0.8), "peak": (5.0, 1.1)})
    lines = path.read_text().splitlines()
    assert (
        lines[0].startswith("zaman,kip")
        and ",manual," in lines[1]
        and ",3.20,0.80,5.00,1.10," in lines[1]
    )
    monkeypatch.setattr(drivelog, "PERIOD_S", 0.0)
    monkeypatch.setattr(drivelog, "MAX_BYTES", 10)
    log.write(mode="manual", duty=(0.4, 0.1), **base)  # sınır aşıldı: eski dosya .1'e taşınır
    assert path.with_suffix(".1.csv").exists()


def test_pad_bindings_validation():
    from pydantic import ValidationError

    from envanter.services.settings_store import DEFAULT_PAD_BINDINGS

    assert GamepadSettings().bindings == DEFAULT_PAD_BINDINGS
    partial = GamepadSettings(bindings={"view_toggle": "share"})  # eksikler varsayılanını alır
    assert partial.bindings["view_toggle"] == "share" and partial.bindings["deadman"] == "l1"
    for bad in (
        {"deadman": ""},  # ölü adam atanmamış olamaz
        {"estop": ""},
        {"gear_up": "l1"},  # l1 zaten ölü adam
        {"zıpla": "cross"},  # bilinmeyen iş
        {"view_toggle": "hat_x"},  # ok tuşları atanamaz
    ):
        with pytest.raises(ValidationError):
            GamepadSettings(bindings=bad)


def test_pad_uses_bound_deadman_and_chosen_stick():
    from envanter.robot.gamepad import pad_command

    cfg = GamepadSettings(bindings={"deadman": "r1", "reset_modifier": "l1"}, drive_stick="right")
    assert pad_command({"ry": -1.0}, {"l1": True}, cfg).v == 0.0  # l1 artık ölü adam değil
    cmd = pad_command({"ry": -1.0, "ly": 1.0}, {"r1": True}, cfg)
    assert cmd.v == pytest.approx(1.0)  # sağ çubuk sürer, sol çubuk yok sayılır
    no_dpad = GamepadSettings(dpad_drive=False)
    assert pad_command({"hat_y": -1.0}, {"l1": True}, no_dpad).v == 0.0


def test_lidar_drops_points_on_battery_only_at_scan_height():
    """LiDAR hizasındaki bataryanın noktaları atılır; LiDAR'ın altında kalan batarya etkilemez."""
    import numpy as np

    from envanter.robot.runtime import mask_posts
    from envanter.services.settings_store import BatterySettings, store

    rc = store.robot
    old = [b.model_dump() for b in rc.batteries], rc.model_dump()["posts"]
    level = store.lidar.z_m - rc.deck_height_m
    half_l = store.safety.robot_length_m / 2
    pts = np.array([[0.0, 0.09], [0.09, 0.0], [half_l + 0.05, 0.0]])  # üstü, yanı, öndeki engel

    def run(**kw):
        b = BatterySettings(name="B", x_m=0.0, y_m=0.0, length_m=0.16, width_m=0.05, **kw)
        store.update("robot", {"batteries": [b.model_dump()], "posts": []})
        return mask_posts(pts)

    try:
        boyuna = run(z_m=level - 0.02, height_m=0.05)
        assert boyuna.tolist() == [pts[0].tolist(), pts[2].tolist()]
        enine = run(z_m=level - 0.02, height_m=0.05, across=True)
        assert enine.tolist() == [pts[1].tolist(), pts[2].tolist()]
        assert len(run(z_m=level - 0.30, height_m=0.05)) == 3  # tarama düzleminin çok altında
    finally:
        store.update("robot", {"batteries": old[0], "posts": old[1]})


def test_lidar_drops_points_on_mast_only_above_platform():
    """Kulenin iki profiline düşen noktalar yalnız LiDAR platformun üstündeyken atılır."""
    import numpy as np

    from envanter.robot.runtime import mask_posts
    from envanter.services.settings_store import store

    rc = store.robot
    old_z = store.lidar.z_m
    platform = rc.deck_height_m + max(p.height_m for p in rc.posts)
    pts = np.array(
        [
            [rc.mast_x_m, 0.0],
            [rc.mast_x_m - rc.mast_gap_m, 0.0],
            [store.safety.robot_length_m / 2 + 0.05, 0.0],  # gövdenin önünde engel
        ]
    )
    try:
        store.update("lidar", {"z_m": platform + 0.05})
        assert mask_posts(pts).tolist() == [pts[2].tolist()]
        store.update("lidar", {"z_m": rc.deck_height_m + 0.10})
        assert len(mask_posts(pts)) == 3
    finally:
        store.update("lidar", {"z_m": old_z})


def test_lidar_drops_points_on_body_posts():
    """Gövdedeki profillere düşen noktalar atılır; gövde dışındaki engel asla atılmaz."""
    import numpy as np

    from envanter.robot.runtime import mask_posts
    from envanter.services.settings_store import store

    p = store.robot.posts[0]
    pts = np.array(
        [
            [p.x_m, p.y_m],  # profilin kendisi
            [p.x_m + 0.02, p.y_m - 0.01],  # yanı (gürültü)
            [0.0, 0.0],  # gövdede ama profil yok
            [store.safety.robot_length_m / 2 + 0.05, p.y_m],  # gövdenin önünde engel
        ]
    )
    out = mask_posts(pts)
    assert len(out) == 2
    assert [0.0, 0.0] in out.tolist()
    assert out[:, 0].max() > store.safety.robot_length_m / 2


def test_spinning_in_place_gets_at_least_the_minimum_power():
    """Kızaklı teker düşük güçte yerinde dönemez: yerinde dönüşte iki taraf en az
    `spin_min_duty` alır, oran korunur. Düz ve yaylı sürüşe, çok küçük isteğe dokunulmaz."""
    from envanter.robot.kinematics import Chassis, mix

    c = Chassis(0.44, 0.6, 0.8, 1.0, 0.45)
    left, right = mix(0.0, 0.35, c)  # gezginin en küçük dönüş istemi: eskiden %16
    assert left == pytest.approx(-0.45) and right == pytest.approx(0.45)
    left, right = mix(0.0, -2.0, c)  # zaten güçlü: değişmez
    assert left == pytest.approx(-right) and left > 0.45
    assert mix(0.3, 0.0, c) == mix(0.3, 0.0, Chassis(0.44, 0.6, 0.8, 1.0, 0.0))
    assert mix(0.2, 0.3, c) == mix(0.2, 0.3, Chassis(0.44, 0.6, 0.8, 1.0, 0.0))  # yay
    assert mix(0.0, 0.05, c) == mix(0.0, 0.05, Chassis(0.44, 0.6, 0.8, 1.0, 0.0))  # kıpırtı
    left, right = mix(0.0, 0.35, Chassis(0.44, 0.6, 0.8, 0.3, 0.45))  # güç sınırı aşılmaz
    assert abs(left) <= 0.3 + 1e-9
