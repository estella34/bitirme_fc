"""Robot, görev, kamera ve cihaz uçları (yetkiler dahil); arayüzden sürüş WebSocket'i."""

import time

import pytest
from conftest import run_until

from envanter.services.settings_store import store


def test_robot_endpoints_without_runtime(client):
    assert client.get("/api/robot/state").json() == {"enabled": False}
    assert client.post("/api/robot/estop").status_code == 503
    assert client.get("/api/missions/current").status_code == 503
    devices = client.get("/api/devices").json()
    assert devices["robot_enabled"] is False and devices["simulation"] is True


def test_state_estop_and_roles(client, make_user, sim_robot):
    viewer, operator = make_user("viewer"), make_user("operator")
    st = client.get("/api/robot/state").json()
    assert st["enabled"] and st["mode"] == "idle" and st["sim"] and st["pose_reliable"]

    # Acil duruşa herkes basabilir; kaldırmak operatör işi.
    assert viewer.post("/api/robot/estop", json={"reason": "tehlike"}).json()["estop"] is True
    sim_robot.step(0.05)
    assert sim_robot.mode == "estop" and sim_robot.estop_reason == "tehlike"
    assert viewer.post("/api/robot/estop/reset").status_code == 403
    assert (
        operator.post("/api/missions", json={"kind": "manual"}).status_code == 409
    )  # acil duruş etkin
    assert operator.post("/api/robot/estop/reset").json()["estop"] is False

    assert viewer.post("/api/robot/pose", json={"x": 5, "y": 7, "yaw": 0}).status_code == 403
    moved = operator.post("/api/robot/pose", json={"x": 5, "y": 7, "yaw": 1.0}).json()
    assert (moved["x"], moved["y"], moved["yaw"]) == (5, 7, 1.0)
    assert operator.post("/api/robot/sim", json={"speed": 8}).json() == {"sim_speed": 8}
    assert operator.post("/api/robot/sim", json={"speed": 99}).status_code == 422

    actions = [
        i["action"] for i in client.get("/api/audit", params={"action": "robot"}).json()["items"]
    ]
    assert {"robot.estop", "robot.estop_reset", "robot.pose_set"} <= set(actions)


def test_mission_lifecycle_over_api(client, make_user, sim_robot):
    rt = sim_robot
    viewer = make_user("viewer")
    wid = rt.warehouse_id
    assert viewer.post("/api/missions", json={"kind": "manual"}).status_code == 403
    assert client.post("/api/missions", json={"kind": "ucus"}).status_code == 422

    rt.set_pose(4.6, 8.7, 0.0, "test")
    m = client.post(
        "/api/missions", json={"kind": "manual", "params": {"continuous": False}}
    ).json()
    assert m["kind"] == "manual" and m["status"] == "running" and m["created_by"] == "yonetici"
    assert (
        client.post("/api/missions", json={"kind": "aisle"}).status_code == 409
    )  # biri zaten çalışıyor
    assert client.get("/api/missions/current").json()["id"] == m["id"]

    for _ in range(20):
        rt.step(0.05)
    assert rt.missions.current()["captures"] == 0  # sürekli çekim kapalı: komut bekler
    assert client.post("/api/missions/current/capture").status_code == 200
    run_until(rt, lambda: rt.missions.current()["captures"] == 1, max_s=60)

    assert client.post("/api/missions/current/pause").json()["current"]["status"] == "paused"
    assert client.post("/api/missions/current/resume").json()["current"]["status"] == "running"
    done = client.post("/api/missions/current/stop").json()
    assert done["current"] is None and done["last"]["status"] == "cancelled"
    assert client.post("/api/missions/current/stop").status_code == 409

    history = client.get("/api/missions", params={"warehouse_id": wid}).json()
    assert history[0]["id"] == m["id"] and history[0]["result"]["captures"] == 1
    scan = client.get(f"/api/scans/{m['scan_id']}").json()
    assert scan["mission"]["id"] == m["id"] and scan["status"] == "cancelled"
    assert {o["code"] for o in scan["observations"]} == {"A01-1-1", "A01-2-1", "A01-3-1"}


def test_tour_is_refused_without_reliable_pose(client, sim_robot):
    sim_robot.pose_source = "komut"
    r = client.post("/api/missions", json={"kind": "tour"})
    assert r.status_code == 409 and "konumlama" in r.json()["detail"]


def test_cameras_api(client, make_user, sim_robot):
    rt = sim_robot
    rt.set_pose(4.6, 8.7, 0.0, "test")
    rt.step(0.05)
    data = client.get("/api/cameras").json()
    assert data["simulation"] and [c["id"] for c in data["cameras"]] == [
        "cam1",
        "cam2",
        "cam3",
        "cam4",
    ]
    assert data["cameras"][0]["focus"]["supported"]

    snap = client.get("/api/cameras/cam1/snapshot")
    assert (
        snap.status_code == 200
        and snap.headers["content-type"] == "image/jpeg"
        and snap.content[:2] == b"\xff\xd8"
    )
    assert len(client.get("/api/cameras/cam1/snapshot", params={"full": True}).content) > len(
        snap.content
    )
    assert client.get("/api/cameras/yok/snapshot").status_code == 404

    viewer = make_user("viewer")
    assert viewer.post("/api/cameras/cam1/focus", json={"position": 3}).status_code == 403
    assert (
        client.post("/api/cameras/cam1/focus", json={"position": 3}).json()["focus"]["position"]
        == 3
    )
    assert client.post("/api/cameras/cam1/autofocus").json()["result"]["ok"] is True

    read = client.post(
        "/api/cameras/read", json={"warehouse_id": rt.warehouse_id, "cameras": ["cam2"]}
    ).json()
    assert [c["camera"] for c in read["cameras"]] == ["cam2"]
    assert read["cameras"][0]["locations"][0]["location_code"] == "A01-2-1"
    # Depo verilmezse yalnız okunur, hiçbir şey kaydedilmez.
    dry = client.post("/api/cameras/read", json={"cameras": ["cam1"]}).json()
    assert (
        dry["scan_id"] is None and dry["cameras"][0]["locations"] == [] and dry["total_codes"] >= 0
    )


def test_camera_stream_delivers_frames(client, sim_robot):
    """Canlı görüntü sonsuz bir akıştır; test istemcisi bitmesini bekleyeceği için uç
    doğrudan çağrılıp üreteçten birkaç kare alınır."""
    import asyncio

    from fastapi import HTTPException

    from envanter.api.cameras import stream

    sim_robot.set_pose(4.6, 8.7, 0.0, "test")

    async def scenario():
        resp = await stream("cam1", fps=20)
        frames = resp.body_iterator
        parts = [await frames.__anext__() for _ in range(3)]
        await frames.aclose()
        return resp, parts

    resp, parts = asyncio.run(scenario())
    assert resp.media_type == "multipart/x-mixed-replace; boundary=kare"
    for part in parts:
        head, _, body = part.partition(b"\r\n\r\n")
        assert head.startswith(b"--kare\r\nContent-Type: image/jpeg") and body[:2] == b"\xff\xd8"
        assert f"Content-Length: {len(body) - 2}".encode() in head

    with pytest.raises(HTTPException) as err:
        asyncio.run(stream("yok"))
    assert err.value.status_code == 404


def test_front_view_and_lidar(client, sim_robot):
    for _ in range(4):
        sim_robot.step(0.05)
    img = client.get("/api/robot/front.jpg", params={"view": "depth"})
    assert img.status_code == 200 and img.content[:2] == b"\xff\xd8"
    pts = client.get("/api/robot/lidar").json()["points"]
    assert len(pts) > 40 and len(pts) % 2 == 0


def test_front_frame_waits_for_new_frame(client, sim_robot, monkeypatch):
    """Sürüş ekranı "şu kareden yenisi" diye ister: aynı kare ikinci kez gelmez."""
    from envanter.api import robot as robot_api

    monkeypatch.setattr(robot_api, "FRAME_WAIT_S", 0.3)
    for _ in range(4):
        sim_robot.step(0.05)
    q = {"view": "depth"}
    seq = int(client.get("/api/robot/front.jpg", params=q).headers["X-Frame"])

    # Yeni kare yokken bekler; süre dolunca son kareyi verir (bağlantı askıda kalmaz).
    t0 = time.monotonic()
    same = client.get("/api/robot/front.jpg", params={**q, "after": seq})
    assert same.status_code == 200 and int(same.headers["X-Frame"]) == seq
    assert time.monotonic() - t0 >= 0.25

    # Kamera yeni kare üretince beklemeden onu verir (süre sınırı uzun: yük altında da sağlam).
    monkeypatch.setattr(robot_api, "FRAME_WAIT_S", 3.0)
    for _ in range(4):
        sim_robot.step(0.05)
    t0 = time.monotonic()
    fresh = client.get("/api/robot/front.jpg", params={**q, "after": seq})
    assert int(fresh.headers["X-Frame"]) > seq and fresh.content[:2] == b"\xff\xd8"
    fx, fy, cx, cy = (float(v) for v in fresh.headers["X-Intrinsics"].split(","))
    assert 0.3 < fx < 2 and 0.3 < fy < 2 and abs(cx - 0.5) < 0.1 and abs(cy - 0.5) < 0.1
    assert time.monotonic() - t0 < 1.5

    # Sayaç geriye düştüyse (kamera yeniden kuruldu) beklemez.
    t0 = time.monotonic()
    client.get("/api/robot/front.jpg", params={**q, "after": seq + 1000})
    assert time.monotonic() - t0 < 1.5


def test_devices_overview(client, sim_robot):
    data = client.get("/api/devices").json()
    ids = [d["id"] for d in data["devices"]]
    assert ids[:4] == ["drive", "lidar", "depth", "gamepad"]
    assert ids[4:] == [f"camera:cam{i}" for i in range(1, 5)]
    assert all(d["state"] in ("sim", "offline", "ok", "disabled") for d in data["devices"])
    assert data["ports"] == []  # simülasyonda gerçek portlar yoklanmaz


def test_twin_includes_robot_runtime_fields(client, sim_robot):
    rt = sim_robot
    rt.publish(force=True)
    twin = client.get(f"/api/warehouses/{rt.warehouse_id}/twin").json()
    robot = twin["robot"]
    assert robot["online"] and robot["mode"] == "idle" and robot["sim"] and robot["safety"]["level"]
    assert [c["height_mm"] for c in twin["cameras"]] == [250, 750, 1250, 1750]


def test_map_reset(client, make_user, sim_robot):
    rt = sim_robot
    for _ in range(3):
        rt.publish(force=True)
        rt.step(0.05)
        time.sleep(0.01)
    assert len(client.get(f"/api/warehouses/{rt.warehouse_id}/map").json()["cells"]) > 0
    assert (
        make_user("viewer").post(f"/api/warehouses/{rt.warehouse_id}/map/reset").status_code == 403
    )
    assert client.post(f"/api/warehouses/{rt.warehouse_id}/map/reset").json() == {"ok": True}
    assert client.get(f"/api/warehouses/{rt.warehouse_id}/map").json()["cells"] == []


def test_teleop_websocket_drives_and_reports(client, sim_robot):
    rt = sim_robot
    x0 = rt.x
    with client.websocket_connect("/api/robot/teleop") as ws:
        first = ws.receive_json()
        assert first["t"] == "state" and first["can_drive"] is True and first["control"] is False
        for _ in range(40):
            ws.send_json({"t": "cmd", "v": 1.0, "w": 0.0, "dm": True})
            time.sleep(0.005)
            rt.step(0.05)
        deadline = time.monotonic() + 3
        while True:
            msg = ws.receive_json()
            if msg["control"] and msg["mode"] == "manual":
                break
            assert time.monotonic() < deadline
        assert msg["holder"] == "yonetici" and msg["v"] > 0.1
        assert rt.x > x0 + 0.3
        ws.send_json({"t": "estop"})
        deadline = time.monotonic() + 3
        while not rt.estop:
            assert time.monotonic() < deadline
            time.sleep(0.01)
    rt.step(0.05)
    assert rt.mode == "estop" and rt._holder is None  # bağlantı kapanınca denetim bırakıldı


def test_teleop_websocket_viewer_cannot_drive(make_user, sim_robot):
    rt = sim_robot
    viewer = make_user("viewer")
    with viewer.websocket_connect("/api/robot/teleop") as ws:
        assert ws.receive_json()["can_drive"] is False
        for _ in range(10):
            ws.send_json({"t": "cmd", "v": 1.0, "w": 0.0, "dm": True})
            time.sleep(0.005)
            rt.step(0.05)
    assert rt.mode == "idle" and rt.v == 0


def test_teleop_websocket_requires_login(anon, sim_robot):
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect), anon.websocket_connect("/api/robot/teleop"):
        pass


def test_live_websocket_requires_login_and_streams_robot(client, anon, sim_robot):
    from starlette.websockets import WebSocketDisconnect

    wid = sim_robot.warehouse_id
    with pytest.raises(WebSocketDisconnect), anon.websocket_connect(f"/api/ws?warehouse_id={wid}"):
        pass
    with client.websocket_connect(f"/api/ws?warehouse_id={wid}") as ws:
        sim_robot.publish(force=True)
        msg = ws.receive_json()
        while msg["type"] != "robot":
            msg = ws.receive_json()
        assert msg["robot"]["mode"] == "idle" and "scan" in msg


def test_layout_and_stock_management(client, make_user, sim_robot):
    operator = make_user("operator")
    wh = client.post(
        "/api/warehouses", json={"code": "T1", "name": "Test Deposu", "width_m": 10, "length_m": 8}
    ).json()
    try:
        assert (
            client.post("/api/warehouses", json={"code": "T1", "name": "yine"}).status_code == 409
        )
        body = {
            "warehouse_id": wh["id"],
            "code": "T01",
            "x": 2,
            "y": 5,
            "levels": 2,
            "positions": 3,
        }
        assert operator.post("/api/racks", json=body).status_code == 403
        rack = client.post("/api/racks", json=body).json()
        assert client.post("/api/racks", json=body).status_code == 409
        assert (
            client.post("/api/racks", json={**body, "code": "A01"}).status_code == 409
        )  # başka depoda var
        assert (
            client.patch(f"/api/racks/{rack['id']}", json={"x": 3.5, "yaw_deg": 90}).json()["x"]
            == 3.5
        )
        assert (
            client.patch(f"/api/warehouses/{wh['id']}", json={"name": "Yeni Ad"}).json()["name"]
            == "Yeni Ad"
        )

        csv = "location_code;code;quantity;description\nT01-1-1;KL-1;2;Su\nT01-1-1;KL-2;x;Çay\nYOK-1-1;KL-3;1;?\n"
        files = {"file": ("stok.csv", csv.encode("utf-8-sig"), "text/csv")}
        assert (
            operator.post(
                "/api/stock/import", params={"warehouse_id": wh["id"]}, files=files
            ).status_code
            == 403
        )
        res = client.post(
            "/api/stock/import", params={"warehouse_id": wh["id"]}, files=files
        ).json()
        assert res == {"added": 2, "unknown_locations": ["YOK-1-1"]}

        stock = operator.get("/api/stock", params={"warehouse_id": wh["id"]}).json()
        assert (
            stock["total"] == 2 and stock["counts"] == {"unscanned": 2} and stock["locations"] == 6
        )
        assert [i["quantity"] for i in stock["items"]] == [2, 1]  # bozuk adet 1 sayılır
        assert (
            operator.get("/api/stock", params={"warehouse_id": wh["id"], "q": "Çay"}).json()[
                "total"
            ]
            == 1
        )
        exported = operator.get("/api/stock/export.csv", params={"warehouse_id": wh["id"]}).text
        assert "T01-1-1;KL-1;2;Su;taranmadı" in exported

        # Modüler biçimler: tanım listesi, her biçimin dışa aktarımı, WMS başlık karşılıkları.
        formats = operator.get("/api/formats").json()
        assert {f["ad"] for f in formats["formats"]} == {"stok", "goz_durumu", "sayim_farki", "tarama"}
        assert "conflict" in formats["status_codes"]
        stok = operator.get("/api/export/stok.csv", params={"warehouse_id": wh["id"]}).text
        assert stok.splitlines()[0].lstrip("\ufeff") == "location_code;code;quantity;description"
        assert "T01-1-1;KL-1;2;Su" in stok
        goz = operator.get(
            "/api/export/goz_durumu.csv", params={"warehouse_id": wh["id"], "ayrac": ","}
        ).text
        assert "T01-1-1,T01,1,1,pending,2,0" in goz
        fark = operator.get("/api/export/sayim_farki.csv", params={"warehouse_id": wh["id"]})
        assert fark.status_code == 200 and fark.text.splitlines()[0].startswith("\ufefflocation_code;code;expected_qty")
        assert operator.get("/api/export/yok.csv", params={"warehouse_id": wh["id"]}).status_code == 404
        wms = "Bin,SKU,Qty\nT01-1-2,KL-9,3\n"
        files = {"file": ("wms.csv", wms.encode("utf-8"), "text/csv")}
        res = client.post(
            "/api/stock/import", params={"warehouse_id": wh["id"], "replace": False}, files=files
        ).json()
        assert res == {"added": 1, "unknown_locations": []}

        pdf = operator.get("/api/label-sheet", params={"warehouse_id": wh["id"]})
        assert pdf.status_code == 200 and pdf.content[:5] == b"%PDF-"
        assert client.delete(f"/api/racks/{rack['id']}").json() == {"ok": True}
        assert (
            operator.get("/api/label-sheet", params={"warehouse_id": wh["id"]}).status_code == 404
        )
    finally:
        assert client.delete(f"/api/warehouses/{wh['id']}").json() == {"ok": True}
    assert all(w["code"] != "T1" for w in client.get("/api/warehouses").json())


def test_review_records_who_decided(client, make_user, sim_robot):
    rt = sim_robot
    operator = make_user("operator")
    rt.set_pose(4.6, 8.7, 0.0, "test")  # A01 rafının 1. gözü: kamera N, N. seviyeye bakar
    twin = client.get(f"/api/warehouses/{rt.warehouse_id}/twin").json()
    rack = next(r for r in twin["racks"] if r["code"] == "A01")
    loc = next(x for x in rack["locations"] if x["position"] == 1 and x["expected"])
    rt.world.truth[loc["code"]] = []  # koliler yerinde yok
    rt.world.version += 1
    # Kendi taraması: aynı taramadaki okumalar birleştirildiği için başka testin açık bıraktığı
    # elle taramaya yazılırsa eski okumalar sonucu değiştirir.
    scan = client.post("/api/scans", json={"warehouse_id": rt.warehouse_id}).json()
    res = client.post(
        "/api/cameras/read",
        json={
            "warehouse_id": rt.warehouse_id,
            "cameras": [f"cam{loc['level']}"],
            "scan_id": scan["id"],
        },
    ).json()
    assert res["scan_id"] == scan["id"]
    state = res["cameras"][0]["locations"][0]["location"]
    assert state["code"] == loc["code"] and state["status"] == "conflict"
    assert state["missing"] == loc["expected"] and state["review_status"] == "pending"

    url = f"/api/observations/{state['observation_id']}/review"
    assert make_user("viewer").post(url, json={"action": "approve"}).status_code == 403
    done = operator.post(url, json={"action": "correct", "note": "yerine kondu"}).json()
    assert done["review_status"] == "corrected"
    detail = client.get(f"/api/locations/{state['id']}").json()
    assert detail["reviewed_by"] == operator.username and detail["review_note"] == "yerine kondu"
    audit = client.get("/api/audit", params={"action": "review"}).json()["items"]
    assert audit[0]["actor"] == operator.username and audit[0]["target"] == loc["code"]


def test_settings_change_rebuilds_runtime(client, sim_robot):
    rt = sim_robot
    store.subscribe(rt._on_settings)
    try:
        client.put("/api/settings/safety", json={"stop_distance_m": 0.5})
        assert rt._dirty is False  # koruma ayarı canlı okunur; aygıtlar yeniden kurulmaz
        client.put("/api/settings/robot", json={"track_width_m": 0.5})
        assert rt._dirty is True
    finally:
        store.unsubscribe(rt._on_settings)
        client.post("/api/settings/safety/reset")
        client.post("/api/settings/robot/reset")


def test_pad_speed_follows_ui_speed_step(client, sim_robot):
    """Robottaki kol, arayüzde seçilen hız kademesiyle sınırlanır; bozuk değer bağlantıyı düşürmez."""
    from envanter.robot.gamepad import PadCommand

    rt = sim_robot
    pad = PadCommand(connected=True, deadman=True, v=1.0, w=-1.0)
    assert rt._manual_input(0.0, pad)[:2] == (0.0, 0.0)  # yön N: kol sürmez
    rt.set_gear(1)
    assert rt._manual_input(0.0, pad)[:2] == (0.45, -0.45)  # varsayılan: Normal kademe
    with client.websocket_connect("/api/robot/teleop") as ws:
        ws.receive_json()
        ws.send_json({"t": "gear", "v": -1})
        ws.send_json({"t": "view", "v": "depth"})
        deadline = time.monotonic() + 3
        while rt.gear != -1 or rt.front_view != "depth":
            assert time.monotonic() < deadline
            time.sleep(0.01)
        ws.send_json({"t": "gear", "v": 1})
        while rt.gear != 1:
            assert time.monotonic() < deadline
            time.sleep(0.01)
        ws.send_json({"t": "pad_scale", "v": 0.25})
        deadline = time.monotonic() + 3
        while rt.pad_scale != 0.25:
            assert time.monotonic() < deadline
            time.sleep(0.01)
        ws.send_json({"t": "pad_scale", "v": "nan"})
        ws.send_json({"t": "pad_scale", "v": 5})
        deadline = time.monotonic() + 3
        while rt.pad_scale != 1.0:
            assert time.monotonic() < deadline
            time.sleep(0.01)
        ws.send_json({"t": "pad_scale", "v": 0.5})
        while ws.receive_json().get("pad_scale") != 0.5:
            assert time.monotonic() < deadline + 3
    v, w, source = rt._manual_input(0.0, pad)
    assert (v, w, source) == (0.5, -0.5, "kol")


def test_teleop_answers_ping(client, sim_robot):
    with client.websocket_connect("/api/robot/teleop") as ws:
        ws.send_json({"t": "ping", "c": 41})
        deadline = time.monotonic() + 3
        while True:
            msg = ws.receive_json()
            if msg["t"] == "pong":
                break
            assert time.monotonic() < deadline
        assert msg["c"] == 41


def test_obstacle_slowdown_keeps_turn_arc(sim_robot, monkeypatch):
    """Engel koruması ileri hızı kısınca elle sürüşte dönüş de aynı oranda kısılır (yay korunur);
    yalnız dönüş isteğine (yerinde dönüş) dokunulmaz."""
    from envanter.robot import runtime as rtmod
    from envanter.robot.safety import SafetyState
    from envanter.services.settings_store import store

    rt = sim_robot
    monkeypatch.setattr(rtmod, "evaluate", lambda *a, **k: SafetyState(level="slow", scale=0.5, front_m=0.5))
    rc = store.robot
    for _ in range(60):
        rt.teleop("c1", "yonetici", 1.0, -1.0, True)
        rt.step(0.05)
    assert rt.v == pytest.approx(0.5 * rc.manual_speed_mps, rel=0.05)
    # ileri + dönüş birlikte yay çizer; engel ileri hızı kısınca yay yarıçapı korunur
    assert rt.w == pytest.approx(-rt.v / rc.manual_arc_radius_m, rel=0.05)
    for _ in range(60):
        rt.teleop("c1", "yonetici", 0.0, -1.0, True)
        rt.step(0.05)
    assert rt.w == pytest.approx(-rc.manual_turn_rps, rel=0.05)


def test_map_store_appends_instead_of_rewriting(tmp_path):
    """Harita her kayıtta baştan yazılmaz; ek dosya açılışta birleştirilir."""
    import numpy as np

    from envanter.services import mapping

    ms = mapping.MapStore(tmp_path)
    ms.add_world_points(1, np.array([[1.0, 1.0, 0.5], [2.0, 1.0, 0.5]]))
    ms.flush()
    assert not (tmp_path / "map-1.npy").exists() and (tmp_path / "map-1.ek.bin").exists()
    ms.add_world_points(1, np.array([[3.0, 1.0, 0.5]]))
    ms.flush()
    again = mapping.MapStore(tmp_path)
    assert again.size(1) == 3
    assert (tmp_path / "map-1.npy").exists() and not (tmp_path / "map-1.ek.bin").exists()
    assert len(again.cells(1, limit=2)) == 2
    again.reset_map(1)
    assert not list(tmp_path.glob("map-1*")) and again.size(1) == 0
