"""Video çekimi: ham kayıt, canlı karede kod okuma, robot bilgisi."""

import csv
import io
import json
import time
from urllib.parse import unquote

import pytest
from PIL import Image

from envanter.services import cekim
from envanter.services.settings_store import store


@pytest.fixture
def kayit(client, sim_robot, monkeypatch):
    monkeypatch.setattr(cekim, "MIN_BOS_GB", 0.0)
    yield client
    client.post("/api/cekim/bitir")


def test_recording_has_frames_telemetry_and_reads(kayit, sim_robot):
    r = kayit.post("/api/cekim/basla", json={"ad": "Üç QR, dış mekân"})
    assert r.status_code == 201, r.text
    kimlik = r.json()["id"]
    assert kimlik.endswith("-uc-qr-dis-mekan")
    assert kayit.post("/api/cekim/basla", json={}).status_code == 409  # aynı anda tek kayıt
    cekim.kayitci.olay("kod", kamera="cam1", kodlar=["KL-1"])
    son = time.monotonic() + 10
    while time.monotonic() < son:
        time.sleep(0.2)
        aktif = kayit.get("/api/cekim").json()["aktif"]
        if aktif["akislar"].get("cam1", 0) >= 3 and aktif["sure_s"] > 1.5:
            break
    ozet = kayit.post("/api/cekim/bitir").json()
    assert ozet["hata"] is None and ozet["okuma"] == 1
    yol = cekim._klasor() / kimlik
    ilk = next(csv.DictReader((yol / "cam1.csv").open(encoding="utf-8")))
    with Image.open(io.BytesIO((yol / "cam1.mjpeg").read_bytes()[: int(ilk["boy"])])) as im:
        assert im.width > store.cameras.preview_width  # ilk kare de yüksek çözünürlükte
    # dizindeki her kare tek başına açılan bir JPEG, zaman artıyor
    for ad in ozet["akislar"]:
        ham = (yol / f"{ad}.mjpeg").read_bytes()
        satirlar = list(csv.DictReader((yol / f"{ad}.csv").open(encoding="utf-8")))
        assert len(satirlar) == ozet["akislar"][ad]["kare"] > 0
        zaman = [float(s["t"]) for s in satirlar]
        assert zaman == sorted(zaman)
        s = satirlar[-1]
        Image.open(io.BytesIO(ham[int(s["konum"]) : int(s["konum"]) + int(s["boy"])])).load()
    veri = [json.loads(x) for x in (yol / "veri.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(veri) >= 10 and {"x", "y", "mode", "source", "direk", "harita"} <= veri[0].keys()
    assert "lidar" in veri[0]
    olay = json.loads((yol / "olaylar.jsonl").read_text(encoding="utf-8"))
    assert olay["kodlar"] == ["KL-1"]
    assert kayit.get("/api/cekim").json()["liste"][0]["id"] == kimlik
    assert kayit.post("/api/cekim/bitir").status_code == 409
    # canlı görüntü ayardaki genişliğe döner
    from envanter.robot.cameras import get_hub

    assert all(d.preview_w is None for d in get_hub().devices.values())


def test_low_disk_refuses(client, sim_robot, monkeypatch):
    monkeypatch.setattr(cekim, "_bos_gb", lambda: 1.0)
    r = client.post("/api/cekim/basla", json={})
    assert r.status_code == 409 and "yer az" in r.json()["detail"]


def test_viewer_cannot_record(sim_robot, make_user, anon):
    assert anon.get("/api/cekim").status_code == 401
    viewer = make_user("viewer")
    assert viewer.post("/api/cekim/basla", json={}).status_code == 403
    assert viewer.get("/api/cekim/bilgi.json").status_code == 403


def test_robot_info_has_no_secrets(client, sim_robot):
    eski = store.cameras.shared_key
    store.update("cameras", {"shared_key": "cok-gizli-anahtar"})
    try:
        r = client.get("/api/cekim/bilgi.json")
    finally:
        store.update("cameras", {"shared_key": eski})
    assert r.status_code == 200
    assert "cok-gizli-anahtar" not in r.text and "shared_key" not in r.text
    b = r.json()
    assert "security" not in b["ayarlar"] and b["depolar"][0]["raflar"]
    assert {"Gövde uzunluğu", "Teker çapı"} <= {o["ad"] for o in b["olculer"]}


def test_live_frame_returns_codes_on_the_same_frame(client, sim_robot):
    """Robot bir gözün önündeyken canlı karede kodlar köşeleriyle döner, stoğa bir şey yazılmaz."""
    from envanter.robot.cameras import get_hub

    dev = get_hub().devices["cam1"]
    from envanter.services.test_sheet import generate_test_sheet

    buf = io.BytesIO()
    generate_test_sheet().convert("RGB").save(buf, format="JPEG", quality=92)

    async def sayfa(_max_age):
        return buf.getvalue()

    dev.preview = sayfa
    r = client.get("/api/cameras/cam1/kare")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    kodlar = json.loads(unquote(r.headers["X-Kodlar"]))
    assert kodlar and all(0 <= x <= 1 and 0 <= y <= 1 for k in kodlar for x, y in k["polygon"])
    assert client.get("/api/cameras/yok/kare").status_code == 404
