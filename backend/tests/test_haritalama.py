"""Haritalama: tarama eşleştirme, döngü kapatma, oturum, kayıt ve API."""

import math
import time
from itertools import pairwise

import numpy as np
import pytest

from envanter.robot.haritaci import Haritaci, HaritaError
from envanter.robot.slam import ScanSlam, between, compose, geometry, normals, optimize


def box(x0, y0, x1, y1):
    return [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]


ROOM = np.array(box(0, 0, 9, 6) + box(3.2, 2.2, 5.4, 3.4) + box(7.2, 4.4, 8.0, 5.2), dtype=float)


def scan(segs, p, rng, n=361):
    a = np.linspace(-math.radians(135), math.radians(135), n)
    dx, dy = np.cos(a + p[2])[:, None], np.sin(a + p[2])[:, None]
    ex, ey = (segs[:, 2] - segs[:, 0])[None], (segs[:, 3] - segs[:, 1])[None]
    den = dx * ey - dy * ex
    den = np.where(np.abs(den) < 1e-12, np.nan, den)
    t = ((segs[:, 0] - p[0]) * ey - (segs[:, 1] - p[1]) * ex) / den
    u = ((segs[:, 0] - p[0]) * dy - (segs[:, 1] - p[1]) * dx) / den
    r = np.where((t > 0) & (u >= 0) & (u <= 1), t, np.inf).min(1) + rng.normal(0, 0.01, n)
    ok = np.isfinite(r) & (r < 30)
    return np.column_stack([r[ok] * np.cos(a[ok]), r[ok] * np.sin(a[ok])])


def path(wps, v=0.3, w=0.8, dt=0.1):
    x, y = wps[0]
    th = math.atan2(wps[1][1] - y, wps[1][0] - x)
    out = [(x, y, th)]
    for gx, gy in wps[1:]:
        tg = math.atan2(gy - y, gx - x)
        while abs(between((0, 0, th), (0, 0, tg))[2]) > 1e-3:
            d = between((0, 0, th), (0, 0, tg))[2]
            th += max(-w * dt, min(w * dt, d))
            out.append((x, y, th))
        while math.hypot(gx - x, gy - y) > 1e-3:
            d = min(v * dt, math.hypot(gx - x, gy - y))
            x, y = x + d * math.cos(tg), y + d * math.sin(tg)
            out.append((x, y, tg))
    return out


LOOP = [(1.2, 1.1), (8.0, 1.1), (6.4, 4.8), (1.2, 4.8), (1.2, 1.1), (3.0, 1.1)]


def run(source, odom=True):
    rng = np.random.default_rng(2)
    p = path(LOOP)
    s = ScanSlam(source)
    od = (0.0, 0.0, 0.0)
    for k, pose in enumerate(p):
        if k:
            d = between(p[k - 1], pose)
            od = compose(od, (d[0] * 0.94, 0.0, d[2] * 1.15))  # kayan teker
        s.feed(scan(ROOM, pose, rng), od if odom else None, k * 0.1)
    return s, between(p[0], p[-1]), od


@pytest.mark.parametrize("source", ["lidar", "birlikte"])
def test_scan_matching_tracks_pose_even_without_encoder(source):
    s, truth, od = run(source, odom=source != "lidar")
    e = between(truth, s.state.pose)
    assert math.hypot(e[0], e[1]) < 0.12 and abs(e[2]) < math.radians(2)
    raw = between(truth, od)
    assert math.hypot(raw[0], raw[1]) > 0.5  # odometri tek başına kayıyor
    assert not s.state.lost
    s.finish()
    e = between(truth, s.state.pose)
    assert math.hypot(e[0], e[1]) < 0.10
    img, origin = s.grid.image()
    assert 5.5 < img.shape[0] * 0.05 < 8.0 and 8.5 < img.shape[1] * 0.05 < 11.0
    assert (img == 0).sum() > 200 and (img == 254).sum() > 8000
    assert origin[0] < 0 and origin[1] < 0


def test_encoder_only_source_does_not_correct():
    s, truth, od = run("enkoder")
    assert between(od, s.state.pose)[:2] == pytest.approx((0, 0), abs=1e-6)
    assert math.hypot(*between(truth, s.state.pose)[:2]) > 0.5


def test_return_error_is_measured_at_start_only():
    s, _, _ = run("lidar", odom=False)
    assert s.return_error() is not None
    assert s.return_error()[0] < 0.15
    away = ScanSlam("lidar")
    rng = np.random.default_rng(1)
    for k, pose in enumerate(path([(1.2, 1.1), (6.0, 1.1)])):
        away.feed(scan(ROOM, pose, rng), None, k * 0.1)
    assert away.return_error() is None


def test_straight_corridor_is_flagged_and_rooms_are_not():
    rng = np.random.default_rng(0)
    hall = np.array([(-40, -1.2, 40, -1.2), (-40, 1.2, 40, 1.2)], dtype=float)
    ratio, weak = geometry(*normals(scan(hall, (0, 0, 0.3), rng)), 0.3)
    assert ratio < 0.045
    assert abs(math.sin(weak)) < 0.1  # zayıf yön koridor boyunca (dünya x)
    assert geometry(*normals(scan(ROOM, (2, 1.1, 0.3), rng)), 0.3)[0] > 0.1


def test_pose_graph_spreads_drift_over_the_loop():
    truth = [(math.cos(a), math.sin(a), a + math.pi / 2) for a in np.linspace(0, 2 * math.pi, 41)]
    drift = [truth[0]]
    for a, b in pairwise(truth):
        d = between(a, b)
        drift.append(compose(drift[-1], (d[0] * 1.03, d[1], d[2] + 0.004)))
    before = math.hypot(*between(truth[-1], drift[-1])[:2])
    fixed = optimize(drift, [(0, 40, between(truth[0], truth[40]))])
    after = math.hypot(*between(truth[-1], fixed[-1])[:2])
    assert after < before / 5
    assert fixed[0] == pytest.approx(drift[0])


def feed_session(h, p, rng, pause=0.004):
    for k, pose in enumerate(p):
        h.offer(k * 0.1 + 1, scan(ROOM, pose, rng), None, "komut", 0.2, 0.0)
        time.sleep(pause)


def wait_idle(h, timeout=30):
    t0 = time.monotonic()
    while h.status()["state"] != "bos" and time.monotonic() - t0 < timeout:
        time.sleep(0.05)
    assert h.status()["state"] == "bos"


def test_session_saves_ros_map_and_can_be_listed_and_deleted(tmp_path):
    h = Haritaci(tmp_path / "haritalar")
    assert h.status()["state"] == "bos" and h.maps() == []
    h.start("lidar", "Deneme")
    with pytest.raises(HaritaError):
        h.start("lidar")
    with pytest.raises(HaritaError):
        h.finish()  # henüz yol yok
    feed_session(h, path([(1.2, 1.1), (5.0, 1.1)]), np.random.default_rng(3), 0.03)
    st = h.status()
    assert st["state"] == "calisiyor" and st["distance_m"] > 2 and st["trail"]
    assert h.status(len(st["trail"]))["trail_from"] >= len(st["trail"]) - 1
    assert h.live_png()[:4] == b"\x89PNG"
    h.finish("Okul koridoru")
    wait_idle(h)
    (m,) = h.maps()
    assert m["name"] == "Okul koridoru" and h.status()["last_saved"] == m["id"]
    d = tmp_path / "haritalar" / m["id"]
    head = (d / "harita.pgm").read_bytes()[:20].split()
    assert head[0] == b"P5" and int(head[1]) == m["frame"]["w"] and int(head[2]) == m["frame"]["h"]
    assert "resolution: 0.05" in (d / "harita.yaml").read_text()
    assert h.archive(m["id"])[:2] == b"PK" and h.info(m["id"])["trail"]
    with pytest.raises(KeyError):
        h.delete("../" + m["id"])
    h.delete(m["id"])
    assert h.maps() == []


def test_cancel_discards_the_session(tmp_path):
    h = Haritaci(tmp_path / "haritalar")
    h.start("birlikte")
    feed_session(h, path([(1.2, 1.1), (2.0, 1.1)]), np.random.default_rng(3))
    h.cancel()
    wait_idle(h)
    assert h.maps() == []
    h.start("lidar")  # yeniden başlatılabilir
    h.close()
    wait_idle(h)


def test_offer_never_blocks_the_control_loop(tmp_path):
    h = Haritaci(tmp_path / "haritalar")
    pts = scan(ROOM, (1.2, 1.1, 0), np.random.default_rng(1))
    t0 = time.perf_counter()
    for k in range(200):
        h.offer(k, pts, None, "komut", 0, 0)  # çalışmıyor: yok sayılır
    h.start("lidar")
    for k in range(200):
        h.offer(1000 + k, pts, None, "komut", 0, 0)
    assert time.perf_counter() - t0 < 0.2
    h.close()


def test_api_requires_operator_and_lidar(client, make_user, sim_robot, tmp_path):
    from envanter.robot.haritaci import Haritaci

    sim_robot.haritaci = Haritaci(tmp_path / "haritalar")
    viewer = make_user("viewer")
    assert viewer.get("/api/mapping/status").json()["state"] == "bos"
    assert viewer.post("/api/mapping/start", json={"source": "lidar"}).status_code == 403
    assert client.post("/api/mapping/start", json={"source": "yok"}).status_code == 422
    assert client.get("/api/mapping/live.png").status_code == 404
    assert client.get("/api/mapping/maps/20260101-000000").status_code == 404
    r = client.post("/api/mapping/start", json={"source": "lidar", "name": "Demo"})
    assert r.status_code == 201, r.text
    assert client.post("/api/mapping/start", json={"source": "lidar"}).status_code == 409
    sim_robot.gear = 1
    for _ in range(60):
        sim_robot.teleop("t", "operator", 0.6, 0.0, True)
        sim_robot.step(0.05)
        time.sleep(0.01)
    st = client.get("/api/mapping/status").json()
    assert st["state"] == "calisiyor" and st["keyframes"] >= 1
    assert client.post("/api/mapping/cancel", json={}).status_code == 200
    wait_idle(sim_robot.haritaci)
    sim_robot.lidar.stop()
    assert client.post("/api/mapping/start", json={"source": "lidar"}).status_code == 409
