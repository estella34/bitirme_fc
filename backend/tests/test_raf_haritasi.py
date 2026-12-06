"""Rafların LiDAR haritasına yerleştirilmesi ve tam turun haritayla yürümesi."""

import json
import math

import numpy as np
import pytest
from conftest import run_until
from sqlalchemy import select

from envanter.db import SessionLocal
from envanter.models import Rack
from envanter.robot.hizalama import parse, pose_to_depo, pose_to_map, to_depo, to_map, two_point
from envanter.robot.slam import RES
from envanter.services.layout import rack_local_to_world
from envanter.services.settings_store import store

T = (1.7, -2.3, 0.45)  # bilerek döndürülmüş ve kaydırılmış harita ekseni (depo → harita)


def test_two_point_recovers_the_transform():
    a, b = (2.0, 1.0), (9.5, 4.0)
    t, scale = two_point(a, b, to_map(T, *a), to_map(T, *b))
    assert t == pytest.approx(T, abs=1e-9) and scale == pytest.approx(1.0)
    p = (3.3, 7.1, 2.0)
    assert pose_to_depo(t, pose_to_map(t, p)) == pytest.approx(p)
    assert to_depo(t, *to_map(t, 4.0, -1.0)) == pytest.approx((4.0, -1.0))
    # ölçü yanlışsa oran 1'den uzaklaşır, orta nokta yine oturur
    _, scale = two_point(a, b, to_map(T, *a), to_map(T, 10.0, 4.3))
    assert abs(scale - 1) > 0.05
    with pytest.raises(ValueError):
        two_point(a, (2.05, 1.0), a, (2.05, 1.0))
    assert parse({"depo": {"warehouse_id": 3, "x": 1, "y": 2, "yaw": 0.1}}, 3) == (1, 2, 0.1)
    assert parse({"depo": {"warehouse_id": 3, "x": 1, "y": 2, "yaw": 0.1}}, 4) is None


class FakeHaritaci:
    """Kayıtlı harita yerine: sanal dünyanın duvar ve rafları `T` ekseninde çizilmiş ızgara ve
    sanal robotun o eksendeki yeri (konum izleme ayrıca sınanıyor)."""

    active = False

    def __init__(self, rt, t):
        self.rt, self.t = rt, t
        pts = []
        for x0, y0, x1, y1 in rt.world.segments:
            n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 0.02))
            for q in np.linspace(0, 1, n):
                pts.append(to_map(t, x0 + (x1 - x0) * q, y0 + (y1 - y0) * q))
        pts = np.array(pts)
        lo = pts.min(axis=0) - 1.0
        size = np.ceil((pts.max(axis=0) + 1.0 - lo) / RES).astype(int)
        occ = np.zeros((size[1], size[0]), dtype=bool)
        c = np.floor((pts - lo) / RES).astype(int)
        occ[c[:, 1], c[:, 0]] = True
        self.occ, self.free, self.origin = occ, ~occ, (float(lo[0]), float(lo[1]))

    def snapshot(self):
        return {
            "map_id": "m",
            "depo": {
                "warehouse_id": self.rt.warehouse_id,
                "x": self.t[0],
                "y": self.t[1],
                "yaw": self.t[2],
            },
            "occ": self.occ,
            "free": self.free,
            "origin": self.origin,
            "pose": pose_to_map(self.t, self.rt.world.pose()),
            "lost": False,
            "age": 0.0,
        }

    def offer(self, *a):
        pass

    def close(self):
        pass


def _first_rack(rt) -> Rack:
    with SessionLocal() as s:
        rack = s.scalars(select(Rack).where(Rack.warehouse_id == rt.warehouse_id)).first()
        s.expunge_all()
    return rack


def _shots(rt) -> list:
    """Her çekimde sanal robotun gerçek yeri (depo ekseni)."""
    out = []
    real = rt.submit_capture

    def capture(*a, **k):
        out.append(rt.world.pose())
        return real(*a, **k)

    rt.submit_capture = capture
    return out


def _expected(rack, pos, side_left=True):
    x, y = rack_local_to_world(rack, (pos - 0.5) * rack.bay_width_m, -store.scan.rack_distance_m)
    return x, y, math.radians(rack.yaw_deg) + (0.0 if side_left else math.pi)


def test_tour_drives_the_saved_map_and_stops_at_each_bay(sim_robot):
    """Raflar haritaya yerleştirilmişse tam tur gezginle yürür: her gözün önünde ~2 cm, 2°
    içinde durup çeker, başlangıca döner. (Harita ekseni depodan bilerek farklı.)"""
    rt = sim_robot
    rt.haritaci = rt.gezgin.h = FakeHaritaci(rt, T)
    assert rt.map_depo() is not None
    rack = _first_rack(rt)
    shots = _shots(rt)
    side_left = rt.camera_side() != "right"
    start = rt.world.pose()
    m = rt.missions.start("tour", {"racks": [rack.code], "reset": False}, "ayse")
    run_until(rt, lambda: rt.missions.current() is None, max_s=3000)
    res = rt.missions.last(m["id"])
    assert res["status"] == "completed", res["message"]
    assert len(shots) == rack.positions and "skipped" not in res["result"]
    order = range(1, rack.positions + 1) if side_left else range(rack.positions, 0, -1)
    for pose, pos in zip(shots, order, strict=True):
        ex, ey, eyaw = _expected(rack, pos, side_left)
        assert math.hypot(pose[0] - ex, pose[1] - ey) < 0.03, (pos, pose)
        assert abs(math.remainder(pose[2] - eyaw, math.tau)) < math.radians(2.5)
    end = rt.world.pose()
    assert math.hypot(end[0] - start[0], end[1] - start[1]) < 0.03
    assert rt.world.collisions == 0


def test_tour_returns_to_the_start_of_the_map(sim_robot):
    """Tur bitince haritanın başlangıç noktasına (haritalamaya başlanan yer ve yön) döner; turun
    başladığı yere değil. (Önceki testte harita başlangıcı duvarın dışında: oraya yol yok, turun
    başladığı yere dönülür.)"""
    rt = sim_robot
    rack = _first_rack(rt)
    side_left = rt.camera_side() != "right"
    px, py, _ = _expected(rack, 1, side_left)  # haritanın başlangıcı bu gözün önünde olsun
    yaw = 0.45
    c, s = math.cos(yaw), math.sin(yaw)
    t = (-(c * px - s * py), -(s * px + c * py), yaw)  # to_map(t, px, py) = (0, 0)
    rt.haritaci = rt.gezgin.h = FakeHaritaci(rt, t)
    start = rt.world.pose()
    m = rt.missions.start("tour", {"racks": [rack.code], "reset": False}, "ayse")
    run_until(rt, lambda: rt.missions.current() is None, max_s=3000)
    assert rt.missions.last(m["id"])["status"] == "completed"
    end = rt.world.pose()
    assert math.hypot(end[0] - px, end[1] - py) < 0.03
    assert math.hypot(start[0] - px, start[1] - py) > 0.3  # başladığı yer başka
    assert abs(math.remainder(end[2] + yaw, math.tau)) < math.radians(3)  # harita yönü 0


def test_single_location_goes_to_that_bay_only(sim_robot):
    rt = sim_robot
    rt.haritaci = rt.gezgin.h = FakeHaritaci(rt, T)
    rack = _first_rack(rt)
    shots = _shots(rt)
    code = f"{rack.code}-1-2"
    m = rt.missions.start("tour", {"location": code}, "ayse")
    run_until(rt, lambda: rt.missions.current() is None, max_s=2000)
    res = rt.missions.last(m["id"])
    assert res["status"] == "completed", res["message"]
    assert len(shots) == 1
    ex, ey, _ = _expected(rack, 2, rt.camera_side() != "right")
    assert math.hypot(shots[0][0] - ex, shots[0][1] - ey) < 0.03
    from envanter.robot.missions import MissionError

    with pytest.raises(MissionError, match="anlaşılamadı"):
        rt.missions.start("tour", {"location": "A01"}, "ayse")


def test_depo_api_stores_the_transform_on_the_map(client, make_user, sim_robot, tmp_path):
    from envanter.robot.haritaci import Haritaci

    h = Haritaci(tmp_path / "haritalar")
    sim_robot.haritaci = h
    mid = "20260101-000000"
    d = h.root / mid
    d.mkdir(parents=True)
    (d / "bilgi.json").write_text(json.dumps({"id": mid, "name": "x"}), encoding="utf-8")
    body = {"x": 1.5, "y": -2.0, "yaw": 0.3}
    assert make_user("viewer").put(f"/api/mapping/maps/{mid}/depo", json=body).status_code == 403
    r = client.put(f"/api/mapping/maps/{mid}/depo", json=body)
    assert r.status_code == 200, r.text
    assert r.json()["depo"] == {"warehouse_id": sim_robot.warehouse_id, **body}
    assert client.get(f"/api/mapping/maps/{mid}").json()["depo"]["yaw"] == 0.3
    assert client.delete(f"/api/mapping/maps/{mid}/depo").json().get("depo") is None
    assert client.put("/api/mapping/maps/20990101-000000/depo", json=body).status_code == 404


def test_tour_that_cannot_return_home_says_so(sim_robot):
    """Raflar tarandı ama başlangıca yol yok: görev "Tamamlandı" diye geçmez, operatör uyarılır."""
    from envanter.robot import missions as mod

    rt = sim_robot
    rack = _first_rack(rt)
    side_left = rt.camera_side() != "right"
    px, py, _ = _expected(rack, 1, side_left)
    yaw = 0.45
    c, s = math.cos(yaw), math.sin(yaw)
    rt.haritaci = rt.gezgin.h = FakeHaritaci(rt, (-(c * px - s * py), -(s * px + c * py), yaw))
    runner = rt.missions
    real = runner._map_goto

    def goto(goal, yaw, fine=True, tol=mod.BAY_TOL):
        if tol == mod.HOME_TOL:  # başlangıca ve turun başladığı yere yol yok
            return False, "Yol bulunamadı"
        return (yield from real(goal, yaw, fine=fine, tol=tol))

    runner._map_goto = goto
    m = runner.start("tour", {"racks": [rack.code], "reset": False}, "ayse")
    run_until(rt, lambda: runner.current() is None, max_s=3000)
    done = runner.last(m["id"])
    assert done["status"] == "completed"
    assert "başlangıca dönülemedi" in done["message"] and "Yol bulunamadı" in done["message"]
    home = done["result"]["home"]
    assert home["ok"] is False and home["target"] == "tour_start"


def test_completed_message_variants():
    from envanter.robot.missions import _completed_message

    assert _completed_message({"home": {"ok": True}}) == ("Tamamlandı", "ok")
    assert _completed_message(None) == ("Tamamlandı", "ok")
    msg, lvl = _completed_message({"bays": {"skipped": 2}, "home": {"ok": True}})
    assert msg == "Tamamlandı (2 göz atlandı)" and lvl == "warn"
    msg, lvl = _completed_message(
        {"bays": {"skipped": 1}, "home": {"ok": False, "message": "Engel"}}
    )
    assert msg.startswith("Raflar tarandı (1 göz atlandı), başlangıca dönülemedi: Engel")
    assert lvl == "warn"
