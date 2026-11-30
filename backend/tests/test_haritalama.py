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


def scan(segs, p, rng, n=361, fov=270):
    a = np.linspace(-math.radians(fov / 2), math.radians(fov / 2), n)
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


def wait_idle(h, timeout=30, state="bos"):
    t0 = time.monotonic()
    while h.status()["state"] != state and time.monotonic() - t0 < timeout:
        time.sleep(0.05)
    assert h.status()["state"] == state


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
    wait_idle(h, state="izliyor")  # kaydedince o haritada konum izlemeye geçer
    (m,) = h.maps()
    assert m["name"] == "Okul koridoru" and h.status()["last_saved"] == m["id"]
    d = tmp_path / "haritalar" / m["id"]
    head = (d / "harita.pgm").read_bytes()[:20].split()
    assert head[0] == b"P5" and int(head[1]) == m["frame"]["w"] and int(head[2]) == m["frame"]["h"]
    assert "resolution: 0.05" in (d / "harita.yaml").read_text()
    assert h.archive(m["id"])[:2] == b"PK" and h.info(m["id"])["trail"]
    with pytest.raises(KeyError):
        h.delete("../" + m["id"])
    h.delete(m["id"])  # izlenen harita silinince izleme de durur
    assert h.maps() == [] and h.status()["state"] == "bos"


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


# --- kayıtlı haritada konum ve hedefe gidiş -----------------------------------------------------


def room_map():
    """ROOM'un tam haritası: (dolu, boş, sol alt köşe)."""
    s = ScanSlam("lidar")
    rng = np.random.default_rng(5)
    for p in [(1.2, 1.1, 0.3), (7.8, 1.2, 2.2), (6.4, 4.9, -2.0), (1.5, 4.8, -0.6), (4.3, 4.6, 0)]:
        pts = scan(ROOM, p, rng, 1081)
        s.grid.integrate(p, pts)
        s.grid.integrate(p, pts)
    img, origin = s.grid.image()
    img = img[::-1]
    return img == 0, img == 254, origin


@pytest.fixture(scope="module")
def room():
    return room_map()


def test_robot_is_found_in_saved_map_without_a_hint(room):
    from envanter.robot.slam import Tracker

    rng = np.random.default_rng(8)
    for truth in [(2.0, 4.6, 1.0), (6.9, 1.3, -2.4), (1.4, 1.3, 2.9)]:
        t = Tracker(*room)
        ok, text = t.locate(scan(ROOM, truth, rng))
        assert ok, text
        e = between(truth, t.state.pose)
        assert math.hypot(e[0], e[1]) < 0.08 and abs(e[2]) < math.radians(2)


def test_wrong_hint_and_foreign_place_are_rejected(room):
    from envanter.robot.slam import Tracker

    rng = np.random.default_rng(8)
    t = Tracker(*room)
    other = np.array(box(0, 0, 3.1, 2.2), dtype=float)
    ok, _ = t.locate(scan(other, (1.0, 1.0, 0.4), rng))
    assert not ok
    ok, _ = Tracker(*room).locate(scan(ROOM, (2.0, 4.6, 1.0), rng)[:20])
    assert not ok


def test_changed_room_is_still_found_when_the_map_is_chosen(room):
    """Haritadan beri eşya taşınmış: uyum düşer. Harita operatörce seçildiyse yine bulunur;
    "hangi haritada?" aramasında (sıkı) bulunmaz. Gösterilen yer kaba olsa da bulunur."""
    from envanter.robot.slam import Tracker

    clutter = [box(1.8 + 1.1 * i, 0.4, 2.3 + 1.1 * i, 0.8) for i in range(5)]
    clutter += [box(0.4, 1.8 + 0.9 * i, 0.9, 2.2 + 0.9 * i) for i in range(4)]
    world = np.vstack([ROOM, np.array([s for b in clutter for s in b], dtype=float)])
    truth = (1.4, 1.3, 0.3)
    pts = scan(world, truth, np.random.default_rng(3))
    t = Tracker(*room)
    ok, text = t.locate(pts)
    assert ok, text
    assert math.hypot(*between(truth, t.state.pose)[:2]) < 0.08
    t2 = Tracker(*room)
    ok, text = t2.locate(pts, (1.9, 0.9, 0.3 + math.radians(60)), reach=2.0)
    assert ok, text


def _write_map(root, room, map_id="20261125-161102", name="Lab"):
    """Fixture odasını kayıtlı harita dosyası olarak yazar."""
    import json as _json

    occ, free, origin = room
    img = np.full(occ.shape, 205, dtype=np.uint8)
    img[free], img[occ] = 254, 0
    d = root / map_id
    d.mkdir(parents=True)
    out = img[::-1]
    (d / "harita.pgm").write_bytes(
        f"P5\n{out.shape[1]} {out.shape[0]}\n255\n".encode() + out.tobytes()
    )
    frame = {"w": out.shape[1], "h": out.shape[0], "x": origin[0], "y": origin[1], "res": 0.05}
    (d / "bilgi.json").write_text(_json.dumps({"id": map_id, "name": name, "frame": frame}))
    return map_id


def test_which_map_looks_at_the_last_known_place_first(room, tmp_path):
    """Ortam değişmiş (uyum ~%67): bütün haritada sıkı arama bulamaz, ama robot son bilinen
    yerindeyse "hangi haritada?" onu hemen bulur. Yoksa en yakın haritayı söyler."""
    clutter = [box(1.8 + 1.1 * i, 0.4, 2.3 + 1.1 * i, 0.8) for i in range(5)]
    clutter += [box(0.4, 1.8 + 0.9 * i, 0.9, 2.2 + 0.9 * i) for i in range(4)]
    world = np.vstack([ROOM, np.array([s for b in clutter for s in b], dtype=float)])
    truth = (1.4, 1.3, 0.3)
    pts = scan(world, truth, np.random.default_rng(3))
    h = Haritaci(tmp_path / "haritalar")
    mid = _write_map(h.root, room)
    with pytest.raises(HaritaError, match="Lab"):
        h.find(pts)
    h._save_last(mid, (1.6, 1.1, 0.5))  # son bilinen yer, kabaca
    found, pose = h.find(pts)
    assert found == mid and math.hypot(pose[0] - 1.4, pose[1] - 1.3) < 0.08
    assert h.last_pose()[0] == mid


def test_rays_through_walls_mark_a_wrong_place(room):
    """Görünürlük ölçümü: doğru yerde ışınlar ya yüzeye oturur ya kısa kalır (yeni eşya); yanlış
    yerde ışınlar haritadaki duvarların içinden geçer."""
    from envanter.robot.slam import Tracker, thin, visibility

    t = Tracker(*room)
    truth = (2.0, 4.6, 1.0)
    pts = thin(scan(ROOM, truth, np.random.default_rng(1)))
    good = visibility(t.occ, t.origin, t.field, pts, truth)
    assert good["inlier"] > 0.85 and good["through"] < 0.03 and good["spread"] > math.radians(200)
    bad = visibility(t.occ, t.origin, t.field, pts, (2.9, 3.9, 1.3))
    assert bad["through"] > 0.15 and bad["vis"] < 0.72
    clutter = np.array(box(2.6, 4.9, 3.4, 5.3) + box(1.0, 4.0, 1.4, 4.5), dtype=float)
    moved = thin(scan(np.vstack([ROOM, clutter]), truth, np.random.default_rng(1)))
    ch = visibility(t.occ, t.origin, t.field, moved, truth)
    assert ch["short"] > 0.05 and ch["through"] < 0.03 and ch["vis"] > 0.9


def test_global_search_prunes_most_of_the_map(room):
    """Dal-ve-sınır: bütün haritayı kaba ızgarayla taramak yerine az sayıda kareye bakar."""
    from envanter.robot.slam import BNB_YAW_STEP, Tracker

    t = Tracker(*room)
    ok, text = t.locate(scan(ROOM, (6.9, 1.3, -2.4), np.random.default_rng(2)))
    assert ok, text
    every = int(t.free.sum()) * round(2 * math.pi / BNB_YAW_STEP)
    assert t.bnb_nodes < every / 100


def test_ambiguous_place_asks_for_a_hint():
    """İki yarısı birebir aynı oda: robotun hangisinde olduğu taramadan anlaşılamaz."""
    from envanter.robot.slam import Tracker

    twin = np.array(box(0, 0, 8, 4), dtype=float)  # 180° simetrik
    s = ScanSlam("lidar")
    rng = np.random.default_rng(5)
    for p in [(1.5, 1.2, 0.3), (6.5, 2.8, 3.3), (4.0, 2.0, 1.5)]:
        pts = scan(twin, p, rng, 721)
        s.grid.integrate(p, pts)
        s.grid.integrate(p, pts)
    img, origin = s.grid.image()
    t = Tracker(img[::-1] == 0, img[::-1] == 254, origin)
    pts = scan(twin, (2.0, 1.3, 0.5), rng)
    ok, text = t.locate(pts)
    assert not ok and "yerini gösterin" in text
    ok, _ = t.locate(pts, (2.2, 1.2, 0.4))
    assert ok and math.hypot(t.state.pose[0] - 2.0, t.state.pose[1] - 1.3) < 0.1


def test_tracker_follows_robot_past_new_obstacle(room):
    from envanter.robot.slam import Tracker

    rng = np.random.default_rng(9)
    t = Tracker(*room)
    p = path([(1.2, 1.1), (7.4, 1.1), (6.3, 4.8)])
    world = np.vstack([ROOM, np.array(box(4.0, 0.2, 4.5, 0.5), dtype=float)])  # haritada yok
    assert t.locate(scan(world, p[0], rng))[0]
    worst = 0.0
    for k, pose in enumerate(p):
        st = t.feed(scan(world, pose, rng), None, k * 0.1)
        worst = max(worst, math.hypot(*between(pose, st.pose)[:2]))
    assert worst < 0.12 and not t.state.lost


def test_cauchy_weighting_keeps_new_boxes_by_the_walls_from_pulling_the_pose(room):
    """Duvar diplerine haritada olmayan koliler konmuş oda: Cauchy ağırlıklı izleme en kötü
    konum hatasını ağırlıksızdan küçük tutar (K-021)."""
    from envanter.robot.slam import Tracker

    p = path([(1.2, 1.1), (7.4, 1.1), (6.3, 4.8), (1.5, 4.6)])
    extra = []
    for x0, y0 in [(2.0, 0.15), (3.2, 0.2), (5.0, 0.18), (8.3, 2.0), (8.25, 3.2), (3.0, 5.25)]:
        extra += box(x0, y0, x0 + 0.4, y0 + 0.3)
    world = np.vstack([ROOM, np.array(extra, dtype=float)])
    worst = {}
    for robust in (False, True):
        rng = np.random.default_rng(1)
        t = Tracker(*room)
        t.robust = robust
        assert t.locate(scan(world, p[0], rng))[0]
        errs = []
        for k, pose in enumerate(p):
            st = t.feed(scan(world, pose, rng), None, k * 0.1)
            errs.append(math.hypot(*between(pose, st.pose)[:2]))
        assert not t.state.lost
        worst[robust] = max(errs)
    assert worst[True] < 0.05 and worst[True] < worst[False]


def body_gap(world, pose, dims, n=64):
    """Gövde dikdörtgeninin kenarından en yakın duvara uzaklık (m)."""
    hl, hw = dims
    t = np.linspace(-1, 1, n)
    edge = np.vstack(
        [
            np.column_stack([t * hl, np.full(n, hw)]),
            np.column_stack([t * hl, np.full(n, -hw)]),
            np.column_stack([np.full(n, hl), t * hw]),
            np.column_stack([np.full(n, -hl), t * hw]),
        ]
    )
    c, s = math.cos(pose[2]), math.sin(pose[2])
    pts = edge @ np.array([[c, s], [-s, c]]) + pose[:2]
    a, b = world[:, :2], world[:, 2:]
    ab = b - a
    u = np.clip(((pts[:, None] - a) * ab).sum(-1) / (ab * ab).sum(-1), 0, 1)
    return float(np.hypot(*(pts[:, None] - (a + u[..., None] * ab)).transpose(2, 0, 1)).min())


class FakeMap:
    """Gezgin için hazır konum kaynağı."""

    def __init__(self, room, pose=(1.2, 1.1, 0.0)):
        self.occ, self.free, self.origin = room
        self.pose, self.lost, self.age, self.map_id = pose, False, 0.0, "m"

    def snapshot(self):
        keys = ("occ", "free", "origin", "pose", "lost", "age", "map_id")
        return {k: getattr(self, k) for k in keys}


def drive_to(
    g,
    fm,
    goal,
    world=ROOM,
    limit=900,
    depth=True,
    dt=0.05,
    level="clear",
    yaw=None,
    rear=False,
    log=None,
):
    """Gezgini kapalı çevrim yürütür (hızlandırılmış saatle). (son durum, en küçük açıklık).
    `rear`: LiDAR arkayı da görür (360°). `log`: verilirse her adımın (komut, konum) eklenir."""
    import envanter.robot.gezgin as mod

    clock = [1000.0]
    mod.time = type("T", (), {"monotonic": staticmethod(lambda: clock[0])})
    rng = np.random.default_rng(4)
    gap = 9.0
    try:
        g.start(goal, "test", yaw)
        for _ in range(limit):
            clock[0] += dt
            pts = scan(world, fm.pose, rng, 241 if rear else 181, 360 if rear else 270)
            depth_pts = np.zeros((0, 3)) if depth else None
            cmd = g.tick(pts, depth_pts, True, 0.3, 0.8, level, rear)
            if cmd is None:
                break
            while g._run is not None and g._run.planning:
                time.sleep(0.001)
            fm.pose = compose(fm.pose, (cmd[0] * dt, 0.0, cmd[1] * dt))
            gap = min(gap, float(np.hypot(pts[:, 0], pts[:, 1]).min()))
            if log is not None:
                log.append((cmd, fm.pose))
        return g.status(), gap
    finally:
        mod.time = time


def test_goto_drives_around_the_shelf_and_arrives(room):
    from envanter.robot.gezgin import Gezgin

    fm = FakeMap(room)
    g = Gezgin(fm, lambda: (0.30, 0.26))
    st, gap = drive_to(g, fm, (4.4, 4.6))  # aradaki dolabın öte yanı
    assert st["state"] == "vardi", st
    assert math.hypot(fm.pose[0] - 4.4, fm.pose[1] - 4.6) < 0.15
    assert gap > 0.24  # dolaba ve duvara sürtmedi
    assert not g.active


def test_return_to_start_also_restores_heading(room):
    from envanter.robot.gezgin import Gezgin

    fm = FakeMap(room, pose=(6.9, 1.2, 2.0))
    g = Gezgin(fm, lambda: (0.30, 0.26))
    st, _ = drive_to(g, fm, (1.2, 1.1), yaw=0.0)
    assert st["state"] == "vardi", st
    assert math.hypot(fm.pose[0] - 1.2, fm.pose[1] - 1.1) < 0.16
    assert abs(between((0, 0, 0), (0, 0, fm.pose[2]))[2]) < math.radians(5)


class NoisyMap(FakeMap):
    """Gerçek konum `true`; gezgin ±5 mm, ±0,3° titreyen bir tahmin görür."""

    def __init__(self, room, pose, seed=0):
        super().__init__(room, pose)
        self.true, self.rng = pose, np.random.default_rng(seed)

    def snapshot(self):
        d = super().snapshot()
        t, n = self.true, self.rng.normal
        d["pose"] = (t[0] + n(0, 0.005), t[1] + n(0, 0.005), t[2] + n(0, math.radians(0.3)))
        return d


def drive_noisy(g, fm, goal, yaw, limit=3000, dt=0.05):
    """Teker hızında %5 hata ve yana kaymayla kapalı çevrim. Son durumu döndürür."""
    import envanter.robot.gezgin as mod

    clock = [1000.0]
    mod.time = type("T", (), {"monotonic": staticmethod(lambda: clock[0])})
    rng = np.random.default_rng(7)
    try:
        g.start(goal, "test", yaw)
        for _ in range(limit):
            clock[0] += dt
            pts = scan(ROOM, fm.true, rng, 181)
            cmd = g.tick(pts, np.zeros((0, 3)), True, 0.3, 0.8, "clear")
            if cmd is None:
                break
            while g._run is not None and g._run.planning:
                time.sleep(0.001)
            v, w = cmd[0] * (1 + rng.normal(0, 0.05)), cmd[1] * (1 + rng.normal(0, 0.05))
            fm.true = compose(fm.true, (v * dt, v * dt * rng.normal(0, 0.03), w * dt))
        return g.status()
    finally:
        mod.time = time


@pytest.mark.parametrize("start", [(6.9, 1.2, 2.0), (4.5, 4.6, -1.0)])
def test_precise_return_to_start_within_two_centimetres(room, start):
    """Başlangıca dönüş: gürültülü konum ve kayan tekerle bile 2 cm, 2° içinde durur ve
    ölçtüğü farkı yazar (eskiden 12 cm'lik payda duruyordu)."""
    from envanter.robot.gezgin import Gezgin

    fm = NoisyMap(room, start)
    g = Gezgin(fm, lambda: (0.30, 0.26))
    st = drive_noisy(g, fm, (1.2, 1.1), 0.0)
    assert st["state"] == "vardi", st
    assert math.hypot(fm.true[0] - 1.2, fm.true[1] - 1.1) < 0.02
    assert abs(between((0, 0, 0), (0, 0, fm.true[2]))[2]) < math.radians(2)
    assert "fark" in st["message"] and st["arrival"]["pos_cm"] < 2.0


def test_precise_approach_retries_once_then_reports(room, monkeypatch):
    """Fark kabul payından büyükse bir kez geri gidip yeniden yaklaşır, sonra yine de bitirir."""
    import envanter.robot.gezgin as mod
    from envanter.robot.gezgin import Gezgin

    monkeypatch.setattr(mod, "FINE_TOL", 0.0005)  # hiçbir varış kabul edilmesin
    fm = NoisyMap(room, (4.5, 1.2, 0.0))
    g = Gezgin(fm, lambda: (0.30, 0.26))
    st = drive_noisy(g, fm, (1.2, 1.1), 0.0)
    assert st["state"] == "vardi", st
    assert st["arrival"]["tries"] == 2 and "inilemedi" in st["message"]


def test_precise_approach_shortens_or_skips_staging_near_a_wall(room):
    """Hedefin gerisi duvar: robot yandan yaklaşır, hedefte döner; yine 2 cm içinde."""
    from envanter.robot.gezgin import Gezgin

    fm = NoisyMap(room, (4.0, 1.4, 0.0))
    g = Gezgin(fm, lambda: (0.30, 0.26))
    st = drive_noisy(g, fm, (6.0, 0.45), math.pi / 2)  # arkası güney duvarı (y = 0)
    assert st["state"] == "vardi", st
    assert math.hypot(fm.true[0] - 6.0, fm.true[1] - 0.45) < 0.02
    assert abs(between((0, 0, math.pi / 2), (0, 0, fm.true[2]))[2]) < math.radians(2)


def test_goto_refuses_walls_unknown_places_and_lost_pose(room):
    from envanter.robot.gezgin import Gezgin, GezginError

    fm = FakeMap(room)
    g = Gezgin(fm, lambda: (0.30, 0.26))
    for goal in [(4.3, 2.8), (0.05, 0.05), (30.0, 30.0), (-1.0, 3.0)]:
        with pytest.raises(GezginError):
            g.start(goal, "test")
    fm.lost = True
    with pytest.raises(GezginError):
        g.start((7.0, 1.1), "test")
    assert not g.active


def test_goto_detours_around_a_standing_obstacle(room):
    from envanter.robot.gezgin import Gezgin

    fm = FakeMap(room)
    g = Gezgin(fm, lambda: (0.30, 0.26))
    world = np.vstack([ROOM, np.array(box(4.0, 0.9, 4.4, 1.3), dtype=float)])  # yolun üstünde kutu
    st, gap = drive_to(g, fm, (7.6, 1.1), world=world, limit=1600)
    assert st["state"] == "vardi", st
    assert gap > 0.22


def test_goto_waits_then_gives_up_when_the_way_is_closed(room):
    from envanter.robot.gezgin import Gezgin

    fm = FakeMap(room)
    g = Gezgin(fm, lambda: (0.30, 0.26))
    wall = np.array([(2.6, 0, 2.6, 6), (2.7, 0, 2.7, 6)], dtype=float)  # oda boydan boya kapandı
    # Duvarın dibinde dönebildiği için bir süre yol arar; sonunda yine bırakır.
    st, _ = drive_to(g, fm, (7.6, 1.1), world=np.vstack([ROOM, wall]), limit=2400)
    assert st["state"] == "durdu" and fm.pose[0] < 2.5
    assert "kapalı" in st["message"] or "ilerleyemiyor" in st["message"]


def test_turn_checks_only_the_swept_area():
    """Gövdenin yanındaki engel: küçük dönüşe engel değil, büyük dönüşe engel (iki yönde de)."""
    from envanter.robot.gezgin import Gezgin

    g = Gezgin(None, lambda: (0.30, 0.26))
    side = np.column_stack([np.linspace(-0.05, 0.05, 6), np.full(6, 0.40)])  # yanda 14 cm
    assert np.hypot(side[:, 0], side[:, 1]).max() < math.hypot(0.30, 0.26) + 0.04  # eski daire
    assert g._pick_turn(side, math.radians(30)) is not None
    assert g._pick_turn(side, math.radians(-30)) is not None
    assert g._pick_turn(side, math.radians(90)) is None
    assert g._pick_turn(np.zeros((0, 2)), math.radians(170)) == pytest.approx(math.radians(170))


@pytest.mark.parametrize("rear", [True, False])
def test_backs_up_to_turn_only_when_the_rear_is_seen(room, rear):
    """Duvara 8 cm kala dönük robot: dönerken burnu duvara değer. Arkayı görüyorsa biraz geri
    çekilip döner ve varır; görmüyorsa asla geri gitmez, bekler ve sonunda bırakır."""
    from envanter.robot.gezgin import Gezgin

    fm = FakeMap(room, pose=(8.62, 3.0, 0.0))
    g = Gezgin(fm, lambda: (0.30, 0.26))
    log = []
    st, _ = drive_to(g, fm, (6.5, 1.2), rear=rear, log=log, limit=1200)
    gap = min(body_gap(ROOM, p, (0.30, 0.26)) for _, p in log)
    reverse = min(c[0] for c, _ in log)
    assert gap > 0.03  # duvara değmedi
    if rear:
        assert st["state"] == "vardi", st
        assert -0.1 < reverse < 0
    else:
        assert st["state"] == "durdu" and "ilerleyemiyor" in st["message"]
        assert reverse >= 0


def test_narrow_corridor_gives_up_without_touching(room):
    """Dönmeye yetmeyen koridorda (0,82 m) robot kıpırdayıp dönmeye zorlanmaz, değmeden bırakır."""
    from envanter.robot.gezgin import Gezgin

    walls = np.array([(1.6, 0.70, 6.0, 0.70), (1.6, 1.52, 6.0, 1.52)], dtype=float)
    world = np.vstack([ROOM, walls])
    fm = FakeMap(room, pose=(2.6, 1.11, 0.0))
    g = Gezgin(fm, lambda: (0.30, 0.26))
    log = []
    st, _ = drive_to(g, fm, (1.0, 1.1), world=world, rear=True, log=log, limit=1200)
    assert st["state"] == "durdu", st
    assert min(body_gap(world, p, (0.30, 0.26)) for _, p in log) > 0.1


def test_ghost_obstacle_is_forgotten_and_the_robot_goes(room):
    """Yolu kapatan ama artık görülmeyen engel (kaldırılan eşya, derinlik kamerasının eski
    hafızası): robot sebebini söyler, birkaç saniye sonra onu unutup gider. Gerçek kapalı yol
    ayrıca sınanıyor (test_goto_waits_then_gives_up_when_the_way_is_closed)."""
    import envanter.robot.gezgin as mod
    from envanter.robot.gezgin import Gezgin

    fm = FakeMap(room)
    g = Gezgin(fm, lambda: (0.30, 0.26))
    real = g.start
    seen = {}

    def start(goal, actor, yaw=None, mission=False):
        plan = real(goal, actor, yaw, mission)
        cm, now = g._run.cm, mod.time.monotonic()
        wall = np.column_stack([np.full(120, 2.65), np.linspace(0.05, 5.95, 120)])
        for k in range(6):  # 2,5 sn boyunca görülmüş, oturmuş, uzun hafızalı eski engel
            cm.observe(wall, now - 2.5 + 0.5 * k, 30.0)
        g._run.next_plan = now
        return plan

    g.start = start
    real_tick = g.tick

    def tick(*a, **k):
        out = real_tick(*a, **k)
        run = g._run
        if run is not None and run.state == "bekliyor" and "msg" not in seen:
            seen["msg"] = run.message
            seen["obstacles"] = len(g.status().get("obstacles", []))
        return out

    g.tick = tick
    st, _ = drive_to(g, fm, (7.6, 1.1), limit=1600)
    assert st["state"] == "vardi", st
    assert "kırmızı" in seen["msg"] and seen["obstacles"] > 0


def test_remembered_low_obstacle_blocks_turning_in_place(room):
    """Daha önce kameranın gördüğü alçak bir engel (LiDAR üstünden geçer) robotun yanında: o an
    hiçbir sensör görmese de robot onu süpürecek biçimde yerinde dönmez (27–30 Kasım: robot
    dönerken solundaki alçak şeye çarptı)."""
    import envanter.robot.gezgin as mod
    from envanter.robot.gezgin import Gezgin

    fm = FakeMap(room, pose=(4.0, 1.1, 0.0))
    g = Gezgin(fm, lambda: (0.30, 0.26))
    g.start((1.2, 1.1), "test")  # tam arkası: yerinde dönmesi gerekir
    now = mod.time.monotonic()
    low = np.array([[4.30, 1.42], [4.32, 1.45], [4.36, 1.42], [4.33, 1.40]])
    g._run.cm.observe(low, now, mod.LOW_KEEP_S)
    pts = scan(ROOM, fm.pose, np.random.default_rng(1), 181)  # LiDAR onu görmüyor
    cmd = g.tick(pts, np.zeros((0, 3)), True, 0.3, 0.8, "clear")
    assert g._run.message in ("Dönüş alanında engel var", "Dönebilmek için kıpırdanıyor"), (
        g._run.message,
        cmd,
    )
    g.stop("test")


def test_slow_turn_is_not_mistaken_for_a_stall(room):
    """Robot istenenden çok yavaş dönse de (kızaklı teker, hız sınırı) takıldı sayılmaz
    (30 Kasım: açık alanda yanlış alarm)."""
    import envanter.robot.gezgin as mod
    from envanter.robot.gezgin import Gezgin

    fm = FakeMap(room, pose=(4.0, 1.1, 0.0))
    g = Gezgin(fm, lambda: (0.30, 0.26))
    clock = [1000.0]
    mod.time = type("T", (), {"monotonic": staticmethod(lambda: clock[0])})
    try:
        g.start((1.2, 1.1), "test")
        rng = np.random.default_rng(2)
        for _ in range(300):
            clock[0] += 0.05
            cmd = g.tick(scan(ROOM, fm.pose, rng, 181), np.zeros((0, 3)), True, 0.3, 0.8, "clear")
            if cmd is None:
                break
            while g._run is not None and g._run.planning:
                time.sleep(0.001)
            fm.pose = compose(fm.pose, (cmd[0] * 0.05, 0.0, cmd[1] * 0.05 * 0.25))  # %25 hız
        assert "takıldı" not in g.status()["message"]
    finally:
        mod.time = time
        g.stop("test")


def test_turn_that_does_not_happen_is_noticed(room):
    """Robot dönmesi istendiği hâlde dönmüyorsa (bir şeye değdi, sıkıştı) bunu fark edip durur."""
    import envanter.robot.gezgin as mod
    from envanter.robot.gezgin import Gezgin

    fm = FakeMap(room, pose=(4.0, 1.1, 0.0))
    g = Gezgin(fm, lambda: (0.30, 0.26))
    clock = [1000.0]
    mod.time = type("T", (), {"monotonic": staticmethod(lambda: clock[0])})
    try:
        g.start((1.2, 1.1), "test")
        rng = np.random.default_rng(2)
        for _ in range(200):
            clock[0] += 0.05
            cmd = g.tick(scan(ROOM, fm.pose, rng, 181), np.zeros((0, 3)), True, 0.3, 0.8, "clear")
            if cmd is None:
                break
            while g._run is not None and g._run.planning:
                time.sleep(0.001)
            fm.pose = compose(fm.pose, (cmd[0] * 0.05, 0.0, 0.0))  # dönemiyor
        st = g.status()
        assert st["state"] == "durdu" and "takıldı" in st["message"], st
        assert clock[0] - 1000.0 < 6.0
    finally:
        mod.time = time


def test_goto_stops_without_depth_camera_or_lidar(room):
    from envanter.robot.gezgin import Gezgin

    fm = FakeMap(room)
    g = Gezgin(fm, lambda: (0.30, 0.26))
    st, _ = drive_to(g, fm, (7.6, 1.1), depth=False)
    assert st["state"] == "durdu" and "RealSense" in st["message"]
    g.start((7.6, 1.1), "test")
    assert g.tick(None, np.zeros((0, 3)), True, 0.3, 0.8, "clear") is None
    assert "LiDAR" in g.status()["message"]


def test_goto_holds_still_while_pose_is_lost(room):
    from envanter.robot.gezgin import Gezgin

    fm = FakeMap(room)
    g = Gezgin(fm, lambda: (0.30, 0.26))
    g.start((7.6, 1.1), "test")
    fm.lost = True
    pts = scan(ROOM, fm.pose, np.random.default_rng(0), 181)
    assert g.tick(pts, np.zeros((0, 3)), True, 0.3, 0.8, "clear") == (0.0, 0.0)
    assert g.status()["state"] == "bekliyor"
    g.stop("test")


def test_manual_driving_and_estop_cancel_goto(sim_robot, room):
    from envanter.robot.gezgin import Gezgin

    rt = sim_robot
    rt.gezgin = Gezgin(FakeMap(room), lambda: (0.30, 0.26))
    rt.gezgin.start((7.6, 1.1), "test")
    rt.step(0.05)
    rt.step(0.05)
    assert rt.mode == "auto" and rt.gezgin.active
    rt.gear = 1
    rt.teleop("t", "operator", 0.5, 0.0, True)
    rt.step(0.05)
    assert not rt.gezgin.active and "devraldı" in rt.gezgin.status()["message"]
    rt.teleop("t", "operator", 0.0, 0.0, False)
    for _ in range(30):
        rt.step(0.05)
    rt.gezgin.start((7.6, 1.1), "test")
    rt.emergency_stop("test")
    rt.step(0.05)
    assert not rt.gezgin.active and rt.v == 0.0


def test_robot_finds_which_map_it_is_in(tmp_path):
    """İki ayrı odanın haritası: tarama hangisineyse o açılır; aynı odada en yenisi seçilir."""
    other = np.array(
        box(0, 0, 5, 8) + box(1.0, 5.0, 1.8, 6.2) + box(3.6, 1.6, 4.4, 2.0), dtype=float
    )
    h = Haritaci(tmp_path / "haritalar")
    rng = np.random.default_rng(6)
    ids = []
    for segs, wps in [
        (ROOM, [(1.2, 1.1), (6.8, 1.1)]),
        (other, [(1.0, 1.0), (2.6, 3.4), (2.6, 7.0)]),
        (ROOM, [(1.2, 4.8), (6.4, 4.8)]),
    ]:
        h.start("lidar")
        for k, pose in enumerate(path(wps)):
            h.offer(k * 0.1 + 1, scan(segs, pose, rng, 541), None, "komut", 0.2, 0.0)
            time.sleep(0.02)
        h.finish()
        wait_idle(h, state="izliyor")
        ids.append(h.status()["last_saved"])
    h.untrack()
    assert h.find(scan(other, (2.4, 4.0, 1.2), rng))[0] == ids[1]
    assert h.find(scan(ROOM, (3.0, 4.8, 0.4), rng))[0] in (ids[0], ids[2])
    foreign = np.array(box(0, 0, 3.1, 2.2), dtype=float)
    with pytest.raises(HaritaError):
        h.find(scan(foreign, (1.55, 1.1, 0.2), rng))
    h.close()


def test_goto_api_needs_operator_map_and_clear_state(client, make_user, sim_robot, tmp_path):
    sim_robot.haritaci = Haritaci(tmp_path / "haritalar")
    viewer = make_user("viewer")
    for url, body in [("goto", {"x": 1, "y": 1}), ("plan", {"x": 1, "y": 1}), ("stop", {})]:
        assert viewer.post(f"/api/mapping/{url}", json=body).status_code == 403
    assert client.post("/api/mapping/goto", json={"x": 1, "y": 1}).status_code == 409  # harita yok
    assert client.post("/api/mapping/goto", json={"x": 9e9, "y": 1}).status_code == 422
    r = client.post("/api/mapping/track", json={"map_id": "20260101-000000"})
    assert r.status_code == 404
    sim_robot.emergency_stop("test")
    r = client.post("/api/mapping/goto", json={"x": 1, "y": 1})
    assert r.status_code == 409 and "Acil" in r.json()["detail"]
    sim_robot.reset_estop("test")
    assert client.get("/api/mapping/status").json()["nav"]["state"] in ("bos", "durdu")


def test_tracking_rides_through_a_burst_of_bad_scans(room):
    """Robot 0,3 m/s giderken LiDAR'ın önü birkaç tur kapanıyor (önünden biri geçti): yer son
    hızla ilerletilir, kapanma bitince izleme kaldığı yerden sürer. Eskiden hız sıfırlanıp yer
    donuyordu; robot ilerlediği için sonraki taramalar tutmuyor, konum kayboluyordu (30 Kasım)."""
    from envanter.robot.slam import Tracker

    occ, free, origin = room
    tr = Tracker(occ, free, origin)
    rng = np.random.default_rng(3)
    poses = path([(1.2, 1.1), (7.6, 1.1)], v=0.3, dt=0.1)
    tr.state = type(tr.state)(pose=poses[0])
    a = np.linspace(-0.6, 0.6, 200)
    person = np.column_stack([0.45 * np.cos(a), 0.45 * np.sin(a)])  # 45 cm önünde, her yanı kapatır
    worst = 0.0
    for k, p in enumerate(poses):
        pts = person if 20 <= k < 26 else scan(ROOM, p, rng, 1081)
        st = tr.feed(pts, None, k * 0.1)
        if k >= 30:
            worst = max(worst, math.hypot(st.pose[0] - p[0], st.pose[1] - p[1]))
    assert not st.lost
    assert worst < 0.06, worst


CORRIDOR = np.array(
    [(0, 0, 24, 0), (24, 0, 24, 1.8), (24, 1.8, 0, 1.8), (0, 1.8, 0, 0)], dtype=float
)


def test_drive_speed_carries_the_pose_along_a_featureless_corridor():
    """Enkoder yok, 24 m düz koridor: LiDAR koridor boyunca ilerlemeyi göremez. Sürüş hızı
    verilmezse konum başlangıçta kalır (30 Kasım robotta "Lab Koridor -1"de sürekli kayıp);
    verilince robotla birlikte ilerler."""
    from envanter.robot.slam import Tracker

    s = ScanSlam("lidar")
    rng = np.random.default_rng(5)
    for x in np.arange(0.5, 24, 1.0):
        p = (x, 0.9, 0.0)
        pts = scan(CORRIDOR, p, rng, 1081)
        s.grid.integrate(p, pts)
        s.grid.integrate(p, pts)
    img, origin = s.grid.image()
    img = img[::-1]
    end = {}
    for cmd in (None, (0.3, 0.0)):
        tr = Tracker(img == 0, img == 254, origin)
        rng = np.random.default_rng(7)
        poses = path([(1.0, 0.9), (23.0, 0.9)], v=0.3, dt=0.1)
        tr.state = type(tr.state)(pose=poses[0])
        for k, p in enumerate(poses):
            pts = scan(CORRIDOR, p, rng, 1081)
            pts = pts[np.hypot(pts[:, 0], pts[:, 1]) < 10]  # uzak uç duvarı görülmez
            st = tr.feed(pts, None, k * 0.1, cmd)
        end[cmd is not None] = abs(st.pose[0] - poses[-1][0])
    assert end[False] > 10  # hızsız: geride kaldı
    assert end[True] < 0.3


@pytest.mark.parametrize("scale", [0.7, 1.3])
def test_wrong_drive_speed_does_not_spoil_tracking_where_walls_are_seen(room, scale):
    """Kızaklı teker istenenden farklı hızda gidebilir: köşeli yerde tarama baskın kalır."""
    from envanter.robot.slam import Tracker

    occ, free, origin = room
    tr = Tracker(occ, free, origin)
    rng = np.random.default_rng(9)
    poses = path([(1.2, 1.1), (7.6, 1.1), (6.4, 4.8), (1.2, 4.8)], v=0.3, w=0.8, dt=0.1)
    tr.state = type(tr.state)(pose=poses[0])
    worst = 0.0
    for k, p in enumerate(poses):
        prev = poses[max(0, k - 1)]
        v = math.hypot(p[0] - prev[0], p[1] - prev[1]) / 0.1 / scale  # istenen = gerçek / oran
        st = tr.feed(scan(ROOM, p, rng, 1081), None, k * 0.1, (v, 0.0))
        worst = max(worst, math.hypot(st.pose[0] - p[0], st.pose[1] - p[1]))
    assert not st.lost and worst < 0.06, worst
