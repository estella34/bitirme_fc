"""Tam turun akarak taraması, üst üste raflar, raf yasak alanı ve kapsama planı."""

import asyncio
import math

import numpy as np
import pytest
from conftest import run_until
from sqlalchemy import select
from test_raf_haritasi import FakeHaritaci, T, _expected, _first_rack, _shots

from envanter.db import SessionLocal
from envanter.models import Rack, Warehouse
from envanter.robot.gezgin import CELL, RACK_MARGIN, Costmap
from envanter.services.kapsama import Kamera, bant, direk_duraklari, gorulen_kat, raf_kapsama
from envanter.services.layout import create_rack, level_at, level_center_mm
from envanter.services.settings_store import store


def _tour(rt, params, max_s=3000, shots=None):
    """Turu bitirir. Dönüş: (sonuç, hareket süresi). Hareket süresi son çekime kadar geçen sanal
    süredir, çekimlerin kendisi hariç: testte çekim gerçek iş parçacığında çözüldüğü için sanal
    saatte gerçekte olduğundan çok uzun sürer."""
    m = rt.missions.start("tour", params, "ayse")
    moving, t_end = 0.0, rt.t + max_s
    while (cur := rt.missions.current()) is not None:
        assert rt.t < t_end, "zaman aşımı"
        if cur["state"] != "capturing" and (shots is None or len(shots) < shots_needed(rt, params)):
            moving += 0.05
        rt.step(0.05)
    res = rt.missions.last(m["id"])
    assert res["status"] == "completed", res["message"]
    return res, moving


def shots_needed(rt, params):
    with SessionLocal() as s:
        return sum(
            r.positions
            for r in s.scalars(select(Rack).where(Rack.warehouse_id == rt.warehouse_id))
            if r.code in params["racks"]
        )


@pytest.fixture
def on_map(sim_robot):
    rt = sim_robot
    rt.haritaci = rt.gezgin.h = FakeHaritaci(rt, T)
    yield rt
    store.update("scan", {"tour_mode": "sweep", "read_speed_mps": 0.0})


def test_sweep_stops_at_every_bay_and_is_much_faster_than_precise(on_map):
    """Akarak tarama her gözün önünde 5 cm / 3° içinde çeker; her göze ayrı hassas yaklaşan
    eski kipten en az 2 kat hızlıdır.

    Süreye rafın başına gidiş de girer (iki kipte aynı, ~20–30 sn) ve raf yalnız 4 gözlü; bu
    yüzden oran 2,3–2,5 çıkıyor. Test ilk yazıldığında 3 kat istiyordu ve o commit'te de
    düşüyordu (5 Aralık'ta ölçüldü: hassas 113–119 sn, akarak 47 sn)."""
    rt = on_map
    rack = _first_rack(rt)
    left = rt.camera_side() != "right"
    order = range(1, rack.positions + 1) if left else range(rack.positions, 0, -1)
    times, errors = {}, {}
    for mode in ("precise", "sweep"):
        store.update("scan", {"tour_mode": mode})
        shots = _shots(rt)
        res, took = _tour(rt, {"racks": [rack.code], "reset": False}, shots=shots)
        rt.submit_capture = type(rt).submit_capture.__get__(rt)
        assert len(shots) == rack.positions and "skipped" not in res["result"]
        errs = []
        for pose, pos in zip(shots, order, strict=True):
            ex, ey, eyaw = _expected(rack, pos, left)
            errs.append(math.hypot(pose[0] - ex, pose[1] - ey))
            assert abs(math.remainder(pose[2] - eyaw, math.tau)) < math.radians(3)
        times[mode], errors[mode] = took, max(errs)
        assert rt.world.collisions == 0
    print(
        f"\nhareket: hassas {times['precise']:.0f} sn, akarak {times['sweep']:.0f} sn; "
        f"en büyük göz hatası: hassas {errors['precise'] * 100:.1f} cm, "
        f"akarak {errors['sweep'] * 100:.1f} cm"
    )
    assert errors["sweep"] < store.scan.bay_tol_m
    assert times["sweep"] * 2 < times["precise"]


def test_moving_capture_does_not_stop_and_rechecks_a_missed_code(on_map):
    """Okuma hızı > 0: gözlerde durmadan çeker. Önizlemenin gördüğü bir kod hareketteyken
    okunamazsa robot durup yeniden çeker."""
    rt = on_map
    rack = _first_rack(rt)
    store.update("scan", {"tour_mode": "sweep", "read_speed_mps": 0.12})
    speeds = []
    real = rt.submit_capture

    def capture(*a, **k):
        speeds.append(abs(rt.v))
        return real(*a, **k)

    rt.submit_capture = capture
    # önizleme bir kez "ŞÜPHELİ" kodunu görür; tam çekim onu hiç okuyamaz
    import concurrent.futures

    calls = {"n": 0}

    def detect():
        f = concurrent.futures.Future()
        calls["n"] += 1
        f.set_result({"ŞÜPHELİ"} if calls["n"] == 3 else set())
        return f

    rt.submit_detect = detect
    res, _ = _tour(rt, {"racks": [rack.code], "reset": False})
    moving = [s for s in speeds if s > 0.05]
    assert len(moving) >= rack.positions, speeds  # göz çekimleri hareket hâlinde
    assert res["result"]["moving_misses"] == 1
    assert len(speeds) >= rack.positions + 2  # şüpheli kod için hareketli + duran çekim
    assert min(speeds) < 0.02  # yeniden çekimde durdu
    assert rt.world.collisions == 0


def _stack_on(rt, rack, code="UST", levels=2):
    with SessionLocal() as s:
        wh = s.get(Warehouse, rack.warehouse_id)
        top = create_rack(
            s,
            wh,
            code,
            x=rack.x,
            y=rack.y,
            yaw_deg=rack.yaw_deg,
            levels=levels,
            positions=rack.positions,
            bay_width_m=rack.bay_width_m,
            depth_m=rack.depth_m,
            level_height_m=rack.level_height_m,
            base_height_m=(rack.base_height_m or 0) + rack.levels * rack.level_height_m,
        )
        s.commit()
        s.expunge_all()
    return top


def _drop_rack(rack_id: int) -> None:
    with SessionLocal() as s:
        s.delete(s.get(Rack, rack_id))
        s.commit()


def test_stacked_racks_are_toured_once_with_hints_by_camera_height(on_map):
    """Üst üste konan raf ayrı gezilmez; her kameranın ipucu yüksekliğine denk gelen raftır."""
    rt = on_map
    rack = _first_rack(rt)
    top = _stack_on(rt, rack)
    shots = _shots(rt)
    hints = []
    real = rt.submit_capture

    def capture(scan_id, h=None, **k):
        hints.append(h or {})
        return real(scan_id, h)

    rt.submit_capture = capture
    try:
        _tour(rt, {"racks": [rack.code, top.code], "reset": False})
    finally:
        _drop_rack(top.id)
    assert len(shots) == rack.positions  # yığın bir kez
    side = rt.camera_side()
    cams = [n for n in store.cameras.nodes if n.enabled and n.side == side]
    upper = [n for n in cams if level_at(top, n.height_mm / 1000)]
    lower = [n for n in cams if level_at(rack, n.height_mm / 1000)]
    assert upper and lower, "demo kameraları iki rafı da görmeli"
    for h in hints:
        for n in upper:
            assert h[n.id].startswith(f"{top.code}-")
        for n in lower:
            assert h[n.id].startswith(f"{rack.code}-")
    assert rt.world.collisions == 0


def test_rack_body_is_a_keepout_zone_in_the_costmap():
    """Haritada boş görünse de raf gövdesi (+ pay) gezgin için girilmez."""
    occ = np.zeros((100, 100), dtype=bool)
    free = np.ones((100, 100), dtype=bool)
    box = (1.0, 2.0, 0.0, 1.5, 0.5)  # ön sol köşe (1, 2), boy 1,5, derinlik 0,5
    cm = Costmap(occ, free, (0.0, 0.0), 0.26, [box])
    blocked, _ = cm.costs(0.0)

    def at(x, y):
        r, c = cm.cell((x, y))
        return bool(cm.racks[r, c]), bool(blocked[r, c])

    assert at(1.75, 2.25) == (True, True)  # gövdenin ortası
    assert at(1.75, 2.0 - RACK_MARGIN / 2)[0]  # ön yüzün hemen önü: pay
    assert not at(1.75, 2.0 - RACK_MARGIN - CELL)[0]
    assert at(1.75, 2.0 - 0.3)[1]  # robotun yarı genişliği kadar daha yaklaşılamaz
    assert not at(1.75, 2.0 - 0.9)[1]  # tarama çizgisi (0,9 m) açık
    assert not Costmap(occ, free, (0.0, 0.0), 0.26).static.any()


def test_coverage_bands_gaps_and_mast_stops():
    cam = Kamera("cam1", "Kamera 1", 1.0, 50.0)
    lo, hi = bant(cam, 0.9)
    half = 0.9 * math.tan(math.radians(25)) - 0.04
    assert (lo, hi) == pytest.approx((1.0 - half, 1.0 + half))

    class R:
        id, code, levels, positions, bay_width_m = 1, "R1", 4, 2, 0.6
        level_height_m, base_height_m, label_min_m, label_max_m = 0.5, 0.0, None, None
        x = y = yaw_deg = 0.0
        depth_m = 0.5

    r = R()
    k = raf_kapsama(r, [cam], 0.9, 0.0)
    states = [lv["state"] for lv in k["levels"]]
    assert states == ["yok", "kismi", "kismi", "yok"]
    assert k["gaps"][0][0] == pytest.approx(0.0) and k["gaps"][-1][1] == pytest.approx(2.0)
    assert gorulen_kat(r, cam, 0.9) == 3  # mercek 1,0 m: 3. katın tabanı
    # direk 1,2 m kaldırabilirse 0–2 m'yi örtmek için birkaç durak yeter, boşluk kalmaz
    stops = direk_duraklari(0.0, 2.0, [cam], 0.9, 1.2)
    k2 = raf_kapsama(r, [Kamera("c", "c", 0.2, 50.0)], 0.9, 1.6)
    assert 2 <= len(stops) <= 4
    assert not k2["gaps"] and all(lv["state"] == "tam" for lv in k2["levels"])
    # etiket bölgesi yalnız alt iki katı kapsıyorsa üst katlar "etiketsiz"
    r.label_min_m, r.label_max_m = 0.1, 0.9
    assert [lv["state"] for lv in raf_kapsama(r, [cam], 0.9, 0.0)["levels"]][2:] == [
        "etiketsiz",
        "etiketsiz",
    ]


def test_rack_api_new_fields_and_coverage_endpoint(client, sim_robot):
    wid = sim_robot.warehouse_id
    body = {
        "warehouse_id": wid,
        "code": "Z9",
        "x": 1.0,
        "y": 1.0,
        "levels": 2,
        "positions": 2,
        "level_height_m": 0.8,
        "base_height_m": 0.4,
        "label_min_m": 0.5,
        "label_max_m": 1.9,
    }
    r = client.post("/api/racks", json=body)
    assert r.status_code == 201, r.text
    rack = r.json()
    assert rack["base_height_m"] == 0.4 and rack["label_max_m"] == 1.9
    bad = client.post("/api/racks", json={**body, "code": "Z8", "label_max_m": 0.3})
    assert bad.status_code == 422
    r = client.patch(f"/api/racks/{rack['id']}", json={"level_height_m": 1.0})
    assert r.status_code == 200 and r.json()["level_height_m"] == 1.0
    with SessionLocal() as s:
        locs = s.scalars(select(Rack).where(Rack.id == rack["id"])).one().locations
        assert {loc.level: loc.camera_height_mm for loc in locs}[2] == 1900
    assert client.patch(f"/api/racks/{rack['id']}", json={"label_min_m": 0.2}).status_code == 422
    r = client.patch(f"/api/racks/{rack['id']}", json={"label_min_m": -1, "label_max_m": -1})
    assert r.json()["label_min_m"] is None
    cov = client.get(f"/api/warehouses/{wid}/coverage").json()
    assert cov["side"] in ("left", "right") and cov["cameras"]
    z9 = next(x for x in cov["racks"] if x["code"] == "Z9")
    assert z9["zone"] == [0.4, 2.4] and len(z9["levels"]) == 2
    assert client.delete(f"/api/racks/{rack['id']}").status_code == 200


def test_level_helpers_respect_base_height():
    class R:
        levels, level_height_m, base_height_m = 3, 0.5, 1.0

    assert level_at(R, 0.9) is None and level_at(R, 1.2) == 1 and level_at(R, 2.49) == 3
    assert level_at(R, 2.5) is None
    assert level_center_mm(R, 1) == 1250


def test_side_warning_when_cameras_are_split(sim_robot):
    rt = sim_robot
    nodes = [n.model_dump() for n in store.cameras.nodes]
    try:
        split = [dict(n, side="right" if i == 0 else "left") for i, n in enumerate(nodes)]
        store.update("cameras", {"nodes": split})
        asyncio.run(rt.hub.reload())
        st = rt.public_state()
        assert st["scan_side"] == "left" and "iki yana bölünmüş" in st["side_warning"]
        store.update("cameras", {"nodes": [dict(n, side="right") for n in nodes]})
        asyncio.run(rt.hub.reload())
        st = rt.public_state()
        assert st["scan_side"] == "right" and st["side_warning"] is None
    finally:
        store.update("cameras", {"nodes": nodes})
        asyncio.run(rt.hub.reload())


def test_speed_test_finds_the_fastest_speed_that_still_reads_everything(sim_robot):
    """Hız ölçümü: durarak okunan kodların hepsini hareket hâlinde okuduğu en yüksek hız.
    Bulanıklık sahte: 0,13 m/s'den hızlıda barkod, 0,22'den hızlıda QR kaçıyor."""
    import concurrent.futures

    rt = sim_robot
    rt.set_pose(4.6, 8.7, 0.0, "test")  # A01'in önü, raf solda
    nodes = [n.model_dump() for n in store.cameras.nodes]
    store.update(
        "cameras", {"nodes": [dict(n.model_dump(), side="left") for n in store.cameras.nodes]}
    )
    asyncio.run(rt.hub.reload())
    shots = []

    def capture(scan_id, hints=None, **k):
        v = abs(rt.v)
        shots.append(v)
        codes = []
        if v <= 0.22:
            codes.append({"text": "QR-1", "symbology": "QRCode", "kind": "item"})
        if v <= 0.13:
            codes.append({"text": "BC-1", "symbology": "Code128", "kind": "item"})
        f = concurrent.futures.Future()
        f.set_result({"cameras": [{"codes": codes}], "total_codes": len(codes), "failed": []})
        return f

    rt.submit_capture = capture
    store.update("robot", {"auto_speed_mps": 0.2})
    m = rt.missions.start("speed", {"spacing_m": 0.6, "save": True}, "ayse")
    run_until(rt, lambda: rt.missions.current() is None, max_s=600)
    res = rt.missions.last(m["id"])
    assert res["status"] == "completed", res["message"]
    r = res["result"]
    assert [row["speed_mps"] for row in r["rows"]] == [0.05, 0.08, 0.12, 0.16, 0.2]
    assert shots[0] < 0.02  # referans durarak
    for row in r["rows"]:  # her etiket o hızda geçilirken çekildi
        assert row["shot_speed_mps"] == pytest.approx(row["speed_mps"], abs=0.02)
    assert r["best_mps"] == 0.12 and r["best_qr_mps"] == 0.2 and r["best_other_mps"] == 0.12
    assert r["rows"][3]["missing"] == ["BC-1"]
    assert store.scan.read_speed_mps == 0.12
    assert rt.world.collisions == 0
    store.update("scan", {"read_speed_mps": 0.0})
    m = rt.missions.start("speed", {"speeds": [0.5]}, "ayse")
    run_until(rt, lambda: rt.missions.current() is None, max_s=60)
    assert "Denenecek hız yok" in rt.missions.last(m["id"])["message"]
    store.update("cameras", {"nodes": nodes})


def test_sweep_lead_in_is_shortened_next_to_an_obstacle(on_map, monkeypatch):
    """Rafa giriş noktası (ilk gözün 0,5 m gerisi) başka bir rafa / duvara çok yakınsa kısaltılır:
    robot oraya burnu engele dönük varıp engel korumasına takılmasın (8 Aralık, robotta R3'ün
    girişi R2'nin 0,4 m önüne düştü)."""
    from envanter.robot.hizalama import to_map

    rt = on_map
    store.update("scan", {"tour_mode": "sweep"})
    rack = _first_rack(rt)
    left = rt.camera_side() != "right"
    first = 1 if left else rack.positions
    bay = to_map(T, *_expected(rack, first, left)[:2])
    goals = []
    real = rt.gezgin.start

    def start(goal, *a, **k):
        goals.append(tuple(goal))
        return real(goal, *a, **k)

    monkeypatch.setattr(rt.gezgin, "start", start)

    def first_goal(clearance):
        goals.clear()
        monkeypatch.setattr(rt.gezgin, "clearance", clearance)
        rt.missions.start("tour", {"racks": [rack.code], "reset": False}, "ayse")
        while not goals and rt.missions.current() is not None:
            rt.step(0.05)
        rt.missions.stop("ayse")
        while rt.missions.current() is not None:
            rt.step(0.05)
        return math.dist(goals[0], bay)

    # Yer varsa 0,5 m geriden girilir.
    assert first_goal(lambda p, reach=1.5: reach) == pytest.approx(0.5, abs=0.01)
    # 0,15 m'den uzağı bir engele dar: giriş kısalır.
    tight = lambda p, reach=1.5: 0.2 if math.dist(p, bay) > 0.2 else reach  # noqa: E731
    assert first_goal(tight) == pytest.approx(0.15, abs=0.01)
    # Hiçbir yerde yer yoksa doğrudan ilk göze gidilir.
    assert first_goal(lambda p, reach=1.5: 0.1) == pytest.approx(0.0, abs=0.01)
