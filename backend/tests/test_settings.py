"""Ayar deposu: şema, doğrulama, kalıcılık, maskeleme ve değişiklik bildirimi."""

from envanter.db import SessionLocal
from envanter.models import Setting
from envanter.services.settings_store import SECTIONS, store


def test_defaults_and_shape(client):
    data = client.get("/api/settings").json()
    assert set(data["values"]) == set(SECTIONS)
    assert (
        data["simulation"] is True and data["simulation_locked"] is True
    )  # testte ortam değişkeni zorlar
    cams = data["values"]["cameras"]["nodes"]
    assert [c["id"] for c in cams] == ["cam1", "cam2", "cam3", "cam4"]
    assert all(c["kind"] == "pi" and c["address"] == "auto" for c in cams)
    assert data["defaults"]["robot"]["track_width_m"] == 0.4


def test_update_validates_and_persists(client):
    try:
        r = client.put("/api/settings/robot", json={"manual_speed_mps": 0.5, "invert_left": True})
        assert r.status_code == 200 and sorted(r.json()["changed"]) == [
            "invert_left",
            "manual_speed_mps",
        ]
        assert store.robot.manual_speed_mps == 0.5
        with SessionLocal() as s:
            assert s.get(Setting, "robot").value["invert_left"] is True
        # Aynı değer yeniden gönderilince değişiklik yok.
        assert (
            client.put("/api/settings/robot", json={"manual_speed_mps": 0.5}).json()["changed"]
            == []
        )

        bad = client.put("/api/settings/robot", json={"track_width_m": -1})
        assert bad.status_code == 422 and "track_width_m" in bad.json()["detail"]
        assert store.robot.track_width_m == 0.4  # geçersiz istek hiçbir şeyi değiştirmez
        assert client.put("/api/settings/yok", json={}).status_code == 404
    finally:
        client.post("/api/settings/robot/reset")
    assert store.robot.manual_speed_mps == 0.35 and store.robot.invert_left is False


def test_safety_slow_distance_stays_beyond_stop(client):
    try:
        r = client.put(
            "/api/settings/safety", json={"stop_distance_m": 1.0, "slow_distance_m": 0.5}
        )
        assert r.status_code == 200
        v = r.json()["values"]
        assert v["slow_distance_m"] > v["stop_distance_m"]
    finally:
        client.post("/api/settings/safety/reset")


def test_camera_ids_must_be_unique(client):
    nodes = client.get("/api/settings").json()["values"]["cameras"]["nodes"]
    nodes[1]["id"] = nodes[0]["id"]
    r = client.put("/api/settings/cameras", json={"nodes": nodes})
    assert r.status_code == 422 and "benzersiz" in r.json()["detail"]


def test_secret_is_masked_for_non_admins(client, make_user):
    try:
        client.put("/api/settings/cameras", json={"shared_key": "cok-gizli-anahtar"})
        assert (
            client.get("/api/settings").json()["values"]["cameras"]["shared_key"]
            == "cok-gizli-anahtar"
        )
        op = make_user("operator")
        masked = op.get("/api/settings").json()["values"]["cameras"]["shared_key"]
        assert masked and set(masked) == {"•"}
        # Maskeli değer geri gönderilirse gerçek anahtar korunur.
        client.put("/api/settings/cameras", json={"shared_key": masked, "preview_fps": 5})
        assert store.cameras.shared_key == "cok-gizli-anahtar" and store.cameras.preview_fps == 5
        audit = client.get("/api/audit", params={"action": "settings"}).json()["items"]
        assert all("cok-gizli-anahtar" not in str(i["detail"]) for i in audit)
    finally:
        client.post("/api/settings/cameras/reset")


def test_stored_garbage_falls_back_per_field(client):
    with SessionLocal() as s:
        row = s.get(Setting, "scan") or Setting(key="scan", value={})
        row.value = {"step_m": "bozuk", "rack_distance_m": 1.4, "eski_alan": 1}
        s.add(row)
        s.commit()
    store.invalidate()
    try:
        assert store.scan.rack_distance_m == 1.4  # geçerli alan korunur
        assert store.scan.step_m == 0.6  # bozuk alan varsayılana döner
    finally:
        client.post("/api/settings/scan/reset")


def test_listeners_are_notified(client):
    seen = []
    store.subscribe(seen.append)
    try:
        client.put("/api/settings/gamepad", json={"deadzone": 0.2})
        assert seen == ["gamepad"]
    finally:
        store.unsubscribe(seen.append)
        client.post("/api/settings/gamepad/reset")


def test_system_info_and_backup(client):
    info = client.get("/api/system").json()
    assert (
        info["version"] and info["simulation"] is True and info["storage"]["disk_total_bytes"] > 0
    )
    r = client.get("/api/system/backup")
    assert r.status_code == 200 and r.content[:15] == b"SQLite format 3"
    assert isinstance(client.get("/api/system/logs").json(), list)


def test_host_info_skips_unreadable_thermal_zone(monkeypatch):
    """Jetson'da kapalı sensörün dosyası okunurken TypeError gelir; sayfa çökmemeli."""
    from envanter.api import system

    class Zone:
        def __init__(self, text):
            self.text = text

        def read_text(self):
            if self.text is None:
                raise TypeError("can't concat NoneType to bytes")  # EAGAIN, gerçek Jetson
            return self.text

    class FakePath:
        def __init__(self, p):
            self.p = str(p)

        def glob(self, _):
            return [Zone("54625\n"), Zone(None), Zone("55781\n")]

        def read_text(self):
            raise OSError("meminfo yok")

    monkeypatch.setattr(system, "Path", FakePath)
    assert system._host()["cpu_temp_c"] == 55.8
