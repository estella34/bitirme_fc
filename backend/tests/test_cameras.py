"""Kamera merkezi ve Raspberry Pi kamera ajanı (sahte kamerayla, gerçek HTTP üzerinden)."""

import asyncio
import importlib.util
import io
import json
import sys
import threading
import time
from pathlib import Path

import pytest
from PIL import Image

from envanter.robot.cameras import CameraHub
from envanter.robot.cameras.hub import CameraUnavailable, PiCamera, _Discovery
from envanter.services.capture import capture_and_read
from envanter.services.settings_store import CameraNode

AGENT_PATH = Path(__file__).resolve().parents[2] / "pi" / "depogoz_cam.py"


def load_agent():
    spec = importlib.util.spec_from_file_location("depogoz_cam", AGENT_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["depogoz_cam"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def agent(monkeypatch):
    """Sahte kamerayla çalışan gerçek ajan sunucusu; (adres, yapılandırma, kamera) verir."""
    mod = load_agent()
    servers = []

    def start(cam_id="cam1", key="", code=""):
        monkeypatch.setenv("DEPOGOZ_CAM_ID", cam_id)
        monkeypatch.setenv("DEPOGOZ_PORT", "0")
        monkeypatch.setenv("DEPOGOZ_KEY", key)
        monkeypatch.setenv("DEPOGOZ_MOCK_CODE", code)
        monkeypatch.setenv("DEPOGOZ_STILL", "1600x1200")
        cfg = mod.Config()
        server, camera, stop = mod.serve(cfg, mock=True, announce_enabled=False)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append((server, camera, stop))
        return f"http://127.0.0.1:{server.server_address[1]}", cfg, camera

    yield start
    for server, camera, stop in servers:
        stop.set()
        camera.stop()
        server.shutdown()
        server.server_close()


def run(coro):
    return asyncio.run(coro)


def pi_device(url, cam_id="cam1", key=""):
    """Tek Pi kameralı merkez (simülasyon ayarından bağımsız, doğrudan kurulur)."""
    import httpx

    hub = CameraHub()
    hub.http = httpx.AsyncClient(headers={"X-DepoGoz-Key": key} if key else {})
    node = CameraNode(id=cam_id, name=f"Kamera {cam_id[-1]}", address=url, height_mm=750)
    hub.devices = {cam_id: PiCamera(node, hub)}
    return hub


def test_agent_default_id_comes_from_hostname(monkeypatch):
    mod = load_agent()
    monkeypatch.setattr(mod.socket, "gethostname", lambda: "depogoz-cam3")
    assert mod.default_cam_id() == "cam3"
    monkeypatch.setattr(mod.socket, "gethostname", lambda: "raspberrypi")
    assert mod.default_cam_id() == "cam1"
    assert mod._size("1152x864", (1, 1)) == (1152, 864) and mod._size("bozuk", (3, 4)) == (3, 4)


def test_agent_status_snapshot_focus(agent):
    url, _cfg, _camera = agent("cam2")

    async def scenario():
        hub = pi_device(url, "cam2")
        dev = hub.devices["cam2"]
        st = await dev.status()
        assert st["online"] and st["agent_id"] == "cam2" and st["model"] == "mock"
        assert (
            st["width"] == 1600 and st["focus"]["supported"] and st["focus"]["unit"] == "diyoptri"
        )

        preview = Image.open(io.BytesIO(await dev.snapshot(full=False)))
        full = Image.open(io.BytesIO(await dev.snapshot(full=True)))
        assert preview.width <= 960 and full.size == (1600, 1200)

        assert (await dev.set_focus(3.25))["position"] == 3.25
        assert (await dev.status())["focus"]["position"] == 3.25
        assert (await dev.autofocus())["ok"] is True
        # Aynı anda izleyenler aynı önizleme karesini paylaşır.
        a, b = await asyncio.gather(dev.preview(5.0), dev.preview(5.0))
        assert a is b
        await hub.stop()

    run(scenario())


def test_agent_stream_is_valid_mjpeg(agent):
    import httpx

    url, _, _ = agent()
    with httpx.stream("GET", f"{url}/stream.mjpg", params={"w": 320, "fps": 20}, timeout=5) as r:
        assert r.headers["content-type"].startswith("multipart/x-mixed-replace")
        buf = b""
        for chunk in r.iter_bytes():
            buf += chunk
            if buf.count(b"\xff\xd9") >= 2:
                break
    start, end = buf.index(b"\xff\xd8"), buf.index(b"\xff\xd9") + 2
    assert Image.open(io.BytesIO(buf[start:end])).width == 320
    assert b"--kare" in buf and b"Content-Type: image/jpeg" in buf


def test_agent_rejects_bad_requests(agent):
    import httpx

    url, _, _ = agent()
    assert httpx.get(f"{url}/yok").status_code == 404
    assert httpx.post(f"{url}/api/focus", json={"konum": 1}).status_code == 400
    assert httpx.post(f"{url}/api/focus", content=b"json degil").status_code == 400
    assert httpx.post(f"{url}/api/controls", json={"ExposureTime": 4000}).json() == {
        "applied": {"ExposureTime": 4000}
    }
    assert "DepoGöz" in httpx.get(url).text


def test_agent_shared_key(agent):
    import httpx

    url, _, _ = agent(key="anahtar-123")
    assert httpx.get(f"{url}/api/status").status_code == 401
    assert httpx.get(f"{url}/snapshot.jpg").status_code == 401

    async def scenario():
        wrong = pi_device(url, key="yanlis")
        st = await wrong.devices["cam1"].status()
        assert not st["online"] and "anahtar" in st["error"]
        with pytest.raises(CameraUnavailable):
            await wrong.devices["cam1"].snapshot()
        right = pi_device(url, key="anahtar-123")
        assert (await right.devices["cam1"].status())["online"]
        await wrong.stop()
        await right.stop()

    run(scenario())


def test_offline_camera_reports_error_quickly():
    async def scenario():
        hub = pi_device("http://127.0.0.1:9")  # kimse dinlemiyor
        t0 = time.monotonic()
        st = await hub.devices["cam1"].status()
        assert not st["online"] and "bağlantı" in st["error"] and time.monotonic() - t0 < 3
        frames = await hub.capture_all()
        assert isinstance(frames["cam1"], CameraUnavailable)
        await hub.stop()

    run(scenario())


def test_discovery_resolves_auto_address(agent):
    url, _, _ = agent("cam4")
    port = int(url.rsplit(":", 1)[1])

    async def scenario():
        hub = pi_device("auto", "cam4")
        dev = hub.devices["cam4"]
        st = await dev.status()
        assert not st["online"] and "ağda bulunamadı" in st["error"]

        proto = _Discovery(hub)
        proto.datagram_received(b"cop", ("10.0.0.9", 1))  # bozuk paket yok sayılır
        proto.datagram_received(json.dumps({"svc": "baska", "id": "x"}).encode(), ("10.0.0.9", 1))
        packet = {"svc": "depogoz-cam", "id": "cam4", "port": port, "v": "1.0.0", "model": "mock"}
        proto.datagram_received(json.dumps(packet).encode(), ("127.0.0.1", 45454))
        found = hub.found()
        assert [(f["id"], f["ip"], f["port"], f["configured"]) for f in found] == [
            ("cam4", "127.0.0.1", port, True)
        ]

        dev._status = None
        assert (await dev.status())["online"]
        await hub.stop()

    run(scenario())


def test_end_to_end_agent_to_inventory(client, agent):
    """Pi ajanı → HTTP → merkez → kod çözme → stok eşlemesi → mutabakat."""
    wh = next(w for w in client.get("/api/warehouses").json() if w["code"] == "DEMO")
    twin = client.get(f"/api/warehouses/{wh['id']}/twin").json()
    loc = next(x for r in twin["racks"] for x in r["locations"] if len(x["expected"]) == 1)
    url, _, _ = agent(code=loc["expected"][0])

    async def scenario():
        hub = pi_device(url)
        try:
            return await capture_and_read(hub, warehouse_id=wh["id"])
        finally:
            await hub.stop()

    res = run(scenario())
    cam = res["cameras"][0]
    assert cam["ok"] and res["total_codes"] == 1 and res["scan_id"]
    assert (
        cam["codes"][0]["text"] == loc["expected"][0]
        and cam["codes"][0]["location_code"] == loc["code"]
    )
    assert cam["locations"][0]["location"]["status"] == "verified"
    detail = client.get(f"/api/locations/{loc['id']}").json()
    assert (
        detail["captures"][0]["camera_id"] == "cam1"
        and detail["captures"][0]["vertical_position_mm"] == 750
    )
    assert detail["captures"][0]["width"] == 1600


def test_one_failing_camera_does_not_block_the_others(client, agent):
    import httpx

    url, _, _ = agent(code="KL-TEK")

    async def scenario():
        hub = CameraHub()
        hub.http = httpx.AsyncClient()
        hub.devices = {
            "cam1": PiCamera(CameraNode(id="cam1", name="Kamera 1", address=url), hub),
            "cam2": PiCamera(
                CameraNode(id="cam2", name="Kamera 2", address="http://127.0.0.1:9"), hub
            ),
        }
        try:
            return await capture_and_read(hub)
        finally:
            await hub.stop()

    res = run(scenario())
    assert res["failed"] == ["cam2"] and res["scan_id"] is None
    ok, bad = res["cameras"]
    assert ok["ok"] and [c["text"] for c in ok["codes"]] == ["KL-TEK"]
    assert not bad["ok"] and "bağlantı" in bad["error"] and bad["codes"] == []


def test_sim_cameras_see_the_location_they_face(sim_robot):
    rt = sim_robot
    rt.set_pose(4.6, 8.7, 0.0, "test")  # A01 rafı, 1. göz; kameralar solda
    rt.step(0.05)

    async def scenario():
        return await rt.hub.statuses(), await capture_and_read(rt.hub, warehouse_id=rt.warehouse_id)

    statuses, res = run(scenario())
    looking = {s["id"]: s["looking_at"] for s in statuses}
    assert looking == {"cam1": "A01-1-1", "cam2": "A01-2-1", "cam3": "A01-3-1", "cam4": None}
    assert all(s["online"] and s["kind"] == "sim" for s in statuses)
    by_cam = {c["camera"]: c for c in res["cameras"]}
    assert not res["failed"]
    for cam_id, loc in looking.items():
        got = [x["location_code"] for x in by_cam[cam_id]["locations"]]
        assert got == ([loc] if loc else [])
        labels = [c["text"] for c in by_cam[cam_id]["codes"] if c["kind"] == "label"]
        assert labels == ([loc] if loc else [])


def test_sim_camera_sees_nothing_when_facing_away(sim_robot):
    rt = sim_robot
    rt.set_pose(4.6, 8.7, 3.14159, "test")  # ters yöne dönük: raf sağda kaldı
    target = rt.world.camera_target("left", 250)
    assert target.location is None
    assert rt.world.camera_target("right", 250).location == "A01-1-1"
