"""`depogoz doctor`: donanım denetimleri (seri port, RealSense, Pi'ler) ve çıktı."""

import pytest

from envanter.robot.ports import PortInfo
from envanter.services import doctor
from envanter.services.pi_kapat import Target
from envanter.services.settings_store import store


@pytest.fixture
def real(monkeypatch):
    """Gerçek donanım kipi; ayarlar test sonunda geri alınır."""
    monkeypatch.setattr(type(store), "simulation", property(lambda self: False))
    saved = {k: getattr(store, k).model_dump() for k in ("robot", "lidar", "depth", "cameras")}
    yield
    for k, v in saved.items():
        store.update(k, v)


def _port(dev: str, hint: str | None) -> PortInfo:
    return PortInfo(dev, "", 0x2341 if hint == "arduino" else 0x15D1, 1, None, hint)


def by_name(checks):
    return {c.name: c for c in checks}


def test_serial_finds_drive_and_lidar(real):
    store.update("robot", {"drive_port": "auto"})
    store.update("lidar", {"driver": "auto", "port": "auto"})
    got = by_name(
        doctor.check_serial([_port("/dev/ttyACM0", "arduino"), _port("/dev/ttyACM1", "hokuyo")])
    )
    assert got["Sürüş kartı (Arduino)"].level == "ok" and got["LiDAR"].level == "ok"
    got = by_name(doctor.check_serial([_port("/dev/ttyACM0", "arduino")]))
    assert got["LiDAR"].level == "fail" and got["LiDAR"].hint
    got = by_name(doctor.check_serial([]))
    assert got["USB seri aygıtlar"].level == "fail"
    assert got["Sürüş kartı (Arduino)"].level == "fail"


def test_realsense(real):
    store.update("depth", {"enabled": True, "serial": ""})
    assert doctor.check_realsense(lambda: ["123"])[0].level == "ok"
    assert doctor.check_realsense(lambda: [])[0].level == "fail"
    store.update("depth", {"serial": "999"})
    assert doctor.check_realsense(lambda: ["123"])[0].level == "fail"
    store.update("depth", {"enabled": False})
    assert doctor.check_realsense(lambda: [])[0].level == "skip"


def test_pis_report_missing_old_hot_and_undervoltage(real):
    nodes = [
        {"id": f"cam{i}", "name": f"K{i}", "kind": "pi", "address": "auto", "enabled": True}
        for i in range(1, 5)
    ]
    store.update("cameras", {"nodes": nodes})
    targets = {f"cam{i}": Target(f"cam{i}", f"http://10.0.0.{i}:8080", "duyuru") for i in (1, 2, 3)}
    targets["cam9"] = Target("cam9", "http://10.0.0.9:8080", "duyuru")
    new = doctor.expected_pi_version() or "9.9.9"
    status = {
        "http://10.0.0.1:8080": {"version": new, "temp_c": 52.0},
        "http://10.0.0.2:8080": {"version": "1.0.0", "temp_c": 80.0},
        "http://10.0.0.3:8080": {"version": new, "warning": "Düşük voltaj"},
    }
    got = by_name(doctor.check_pis(targets, get=lambda url: status[url]))
    assert got["cam1"].level == "ok"
    assert got["cam2"].level == "warn" and "kur.sh" in got["cam2"].hint
    assert got["cam3"].level == "warn" and "Düşük voltaj" in got["cam3"].message
    assert got["cam4"].level == "fail" and "bulunamadı" in got["cam4"].message
    assert got["Ayarda olmayan"].message == "cam9"


def test_unreachable_pi_is_a_failure(real):
    store.update(
        "cameras", {"nodes": [{"id": "cam1", "name": "K1", "kind": "pi", "enabled": True}]}
    )

    def down(url):
        raise OSError("bağlantı yok")

    c = doctor.check_pis({"cam1": Target("cam1", "http://x", "ayar")}, get=down)[0]
    assert c.level == "fail" and "yanıt vermiyor" in c.message


def test_simulation_skips_hardware():
    assert store.simulation
    assert {c.level for c in doctor.check_serial() + doctor.check_pis()} == {"skip"}


def test_render_and_exit_code(monkeypatch, capsys):
    from envanter import cli

    checks = [
        doctor.Check("Donanım", "LiDAR", "fail", "bulunamadı", "kabloya bakın"),
        doctor.Check("Donanım", "RealSense", "ok", "123"),
    ]
    text = doctor.render(checks, color=False)
    assert "✗ LiDAR" in text and "→ kabloya bakın" in text and "1 tamam, 0 dikkat, 1 sorun" in text
    monkeypatch.setattr(doctor, "run_all", lambda **k: checks)
    monkeypatch.setattr("sys.argv", ["depogoz", "doctor"])
    with pytest.raises(SystemExit) as e:
        cli.main()
    assert e.value.code == 1 and "LiDAR" in capsys.readouterr().out
