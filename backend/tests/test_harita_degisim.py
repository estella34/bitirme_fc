"""Harita değişiklik katmanı (K-023) ve ulaşılamayan hedefte en yakın bakış noktası.

Rapordaki sınama senaryoları: sandalye kaldırma (iki bakış yönü ister), yeni koli (3 sn), yürüyen
insan (eklenmez), konumu bilerek bozma (yazılmaz), alçak koli (yalnız RealSense görür), kayıt ve
operatör onayıyla haritaya işleme, ulaşılamayan hedefte bakıp devam etme ya da nedenini söyleme.
"""

import json
import math

import numpy as np
import pytest
from test_haritalama import ROOM, FakeMap, _write_map, box, drive_to, room_map, scan

from envanter.robot.degisim import (
    ADDED,
    REMOVED,
    Degisim,
    ground_plane,
    structures,
)
from envanter.robot.haritaci import Haritaci, HaritaError
from envanter.robot.slam import RES, Field, ScanSlam

CHAIR = box(6.3, 1.0, 6.7, 1.4)  # haritalarken orada duran, sonra kaldırılan sandalye
POSES = [(1.2, 1.1, 0.3), (7.8, 1.2, 2.2), (6.4, 4.9, -2.0), (1.5, 4.8, -0.6), (4.3, 4.6, 0)]


def map_of(world):
    s = ScanSlam("lidar")
    rng = np.random.default_rng(5)
    for p in POSES:
        pts = scan(world, p, rng, 1081)
        s.grid.integrate(p, pts)
        s.grid.integrate(p, pts)
    img, origin = s.grid.image()
    img = img[::-1]
    return img == 0, img == 254, origin


@pytest.fixture(scope="module")
def chair_room():
    return map_of(np.vstack([ROOM, np.array(CHAIR, dtype=float)]))


@pytest.fixture(scope="module")
def room():
    return room_map()


def layer(m):
    occ, free, origin = m
    return Degisim(occ, free, origin), Field(occ, np.asarray(origin, dtype=float))


def region(d, x0, y0, x1, y1):
    rr, cc = np.mgrid[0 : d.h, 0 : d.w]
    x = d.origin[0] + (cc + 0.5) * RES
    y = d.origin[1] + (rr + 0.5) * RES
    return (x >= x0) & (x <= x1) & (y >= y0) & (y <= y1)


def feed(d, fieldmap, world, pose, t, secs, rng, true_pose=None, **kw):
    """`secs` saniye 20 Hz LiDAR turu. `world` bir işlevse zamana göre dünya. `true_pose`:
    taramanın alındığı gerçek yer (verilen `pose` yanlış olabilir)."""
    end = t + secs
    while t < end:
        segs = world(t) if callable(world) else world
        pts = scan(segs, true_pose or pose, rng, 1081)
        d.feed_scan(
            pts,
            pose,
            t,
            kw.get("settled", True),
            False,
            kw.get("w", 0.0),
            fieldmap,
        )
        t += 0.05
    return t


def test_walls_are_locked_and_small_things_are_not(chair_room):
    d, _ = layer(chair_room)
    chair = region(d, 6.2, 0.9, 6.8, 1.5) & d.occ0
    walls = region(d, -0.2, -0.2, 9.2, 0.1) & d.occ0
    assert chair.sum() > 10 and walls.sum() > 100
    assert not d.locked[chair].any()
    assert d.locked[walls].mean() > 0.95
    # dolap (2,2 m) kilitli, küçük kutu (0,8 m) değil
    cabinet = region(d, 3.1, 2.1, 5.5, 3.5) & d.occ0
    small = region(d, 7.1, 4.3, 8.1, 5.3) & d.occ0
    assert d.locked[cabinet].mean() > 0.95 and not structures(d.occ0)[small].any()


def test_removed_chair_is_carved_only_after_two_viewing_directions(chair_room):
    """Tek yönden bakmak yetmez (cam, sıyıran ışın, konum titremesi); ikinci yönden de içinden
    ışın geçince sandalye haritadan kalkar. Duvarlara dokunulmaz."""
    d, f = layer(chair_room)
    rng = np.random.default_rng(1)
    chair = region(d, 6.2, 0.9, 6.8, 1.5) & d.occ0
    # A: sandalyeye 30° yukarı doğru bakar (tek bakış dilimi), B: 30° aşağı
    a = (6.5 - 1.6 * math.cos(math.radians(30)), 1.2 - 1.6 * math.sin(math.radians(30)), 0.5)
    b = (6.5 - 1.6 * math.cos(math.radians(30)), 1.2 + 1.6 * math.sin(math.radians(30)), -0.5)
    t = feed(d, f, ROOM, a, 0.0, 8.0, rng)
    assert d.gate[0], d.gate
    assert not (d.state[chair] == REMOVED).any()
    feed(d, f, ROOM, b, t, 3.0, rng)
    assert (d.state[chair] == REMOVED).mean() > 0.8
    outside = (d.state == REMOVED) & d.occ0 & ~region(d, 6.1, 0.8, 6.9, 1.6)
    assert outside.sum() == 0
    occ, free = d.effective()
    assert not occ[chair].any() and free[chair].all()


def test_new_box_is_added_after_three_seconds_and_cleared_when_taken_away(room):
    d, f = layer(room)
    rng = np.random.default_rng(2)
    world = np.vstack([ROOM, np.array(box(2.4, 3.8, 2.8, 4.2), dtype=float)])
    pose = (1.2, 4.0, 0.0)
    t = feed(d, f, world, pose, 0.0, 2.0, rng)
    assert d.counts()["added"] == 0  # 2 sn: henüz değil
    t = feed(d, f, world, pose, t, 2.5, rng)
    added = d.state == ADDED
    assert added.sum() >= 5
    assert not (added & ~region(d, 2.3, 3.7, 2.9, 4.3)).any()
    v = d.version
    feed(d, f, ROOM, pose, t, 4.0, rng)  # kutu kaldırıldı
    assert d.counts()["added"] == 0 and d.version > v


def test_walking_person_is_not_added(room):
    d, f = layer(room)
    rng = np.random.default_rng(3)

    def world(t):  # 30 cm'lik "insan" 1 m/sn ile robotun önünden geçip gidiyor
        y = 1.0 + (t % 4.0)
        return np.vstack([ROOM, np.array(box(2.6, y, 2.9, y + 0.3), dtype=float)])

    feed(d, f, world, (1.2, 3.0, 0.0), 0.0, 8.0, rng)
    assert d.gate[0]
    assert d.counts()["added"] == 0


@pytest.mark.parametrize("why", ["yanlis", "donuyor", "yeni"])
def test_nothing_is_written_while_the_pose_is_not_trusted(room, why):
    """Konum kaymışken (bilerek bozuldu), dönerken ya da konum yeni bulunmuşken yazılmaz: harita
    kendini zehirlemez (kaymış konumla çift duvar, sahte boşluk)."""
    d, f = layer(room)
    rng = np.random.default_rng(4)
    world = np.vstack([ROOM, np.array(box(2.4, 3.8, 2.8, 4.2), dtype=float)])
    real = (1.2, 4.0, 0.0)
    if why == "yanlis":
        feed(d, f, world, (1.6, 3.8, 0.12), 0.0, 5.0, rng, true_pose=real)
        assert not d.gate[0] and ("oturan" in d.gate[1] or "duvar" in d.gate[1])
    elif why == "donuyor":
        feed(d, f, world, real, 0.0, 5.0, rng, w=0.5)
        assert d.gate == (False, "Robot dönüyor")
    else:
        feed(d, f, world, real, 0.0, 5.0, rng, settled=False)
        assert not d.gate[0] and "yeni" in d.gate[1]
    c = d.counts()
    assert c["added"] == c["removed"] == c["opened"] == 0


def _ground(x0=0.5, x1=2.4, tilt=0.012, rng=None, hole=None):
    xs, ys = np.meshgrid(np.arange(x0, x1, 0.04), np.arange(-0.8, 0.8, 0.04))
    x, y = xs.ravel(), ys.ravel()
    if hole is not None:  # kutunun ardında kalan yer görünmez
        h = (x > hole[0]) & (np.abs(y) < hole[1])
        x, y = x[~h], y[~h]
    z = tilt * x + (rng.normal(0, 0.004, len(x)) if rng is not None else 0.0)
    return np.column_stack([x, y, z])


def test_ground_plane_is_found_even_when_tilted():
    rng = np.random.default_rng(6)
    a, b, c = ground_plane(_ground(tilt=0.035, rng=rng))  # ~2° eğik
    assert a == pytest.approx(0.035, abs=0.005) and abs(b) < 0.005 and abs(c) < 0.01
    assert ground_plane(np.zeros((10, 3))) is None


def test_low_box_seen_only_by_the_depth_camera_is_remembered_then_cleared(room):
    """LiDAR'ın üstünden geçtiği 20 cm'lik koli: RealSense görür, katman hatırlar; kaldırılınca
    yerini kamera boş görür ve silinir. Haritaya işlenmez (LiDAR görmez)."""
    d, f = layer(room)
    rng = np.random.default_rng(7)
    pose = (1.2, 3.0, 0.0)
    ys, zs = np.meshgrid(np.arange(-0.15, 0.15, 0.02), np.arange(0.07, 0.20, 0.02))
    face = np.column_stack([np.full(ys.size, 1.20), ys.ravel(), zs.ravel()])
    with_box = np.vstack([_ground(rng=rng, hole=(1.18, 0.17)), face])
    t = 0.0
    for depth in (with_box, None):
        end = t + 4.0
        while t < end:
            d.feed_scan(scan(ROOM, pose, rng, 1081), pose, t, True, False, 0.0, f)
            d.feed_depth(depth if depth is not None else _ground(rng=rng), pose, t)
            t += 0.05
        if depth is not None:
            low = d.low
            assert low.sum() >= 3
            assert not (low & ~region(d, 2.3, 2.75, 2.55, 3.25)).any()
            occ, _ = d.effective()
            assert occ[low].all()
            assert not d.effective(low=False)[0][low].any()
    assert d.counts()["low"] == 0


def test_changes_are_saved_for_this_map_only_and_applied_with_approval(room, tmp_path):
    h = Haritaci(tmp_path)
    map_id = _write_map(tmp_path, room)
    folder = tmp_path / map_id
    h.track(map_id, (1.2, 1.1, 0.0))
    try:
        tr = h._track
        d = tr.delta
        new = region(d, 2.4, 3.8, 2.6, 4.0) & ~d.occ0
        gone = region(d, 7.1, 4.3, 8.1, 5.3) & d.occ0  # küçük kutu kalktı
        low = region(d, 2.0, 1.0, 2.1, 1.1)
        d.state[new], d.state[gone], d.low[low] = ADDED, REMOVED, True
        d.version += 1
        c = h.changes(map_id)
        assert c["added"] == int(new.sum()) and c["removed"] == int(gone.sum())
        assert len(c["cells"]["added"]) == 2 * int(new.sum())
        assert len(c["cells"]["removed"]) == 2 * int(gone.sum())
        h._save_delta(tr)
        meta = json.loads((folder / "harita_delta_meta.json").read_text())
        assert meta["harita_sha256"] == tr.sha
        # aynı harita: yüklenir; başka harita (özet farklı): yüklenmez
        other = Degisim(d.occ0, d.free0, d.origin)
        assert other.load(folder, tr.sha) and (other.state == d.state).all()
        assert not Degisim(d.occ0, d.free0, d.origin).load(folder, "baska")
        info = h.apply_changes(map_id)
        assert info["revision"] == 1 and info["applied"]["added"] == int(new.sum())
        assert (folder / "harita_v1.pgm").is_file()
        img = h._image(map_id)
        assert (img[new] == 0).all() and (img[gone] == 254).all()
        assert (img[low] != 0).all()  # alçak engel haritaya yazılmaz
        tr = h._track
        assert tr.map_id == map_id and tr.delta.counts()["added"] == 0
        assert tr.delta.low[low].all()  # alçak engel katmanda kalır
        h.discard_changes(map_id)
        assert tr.delta.counts()["low"] == 0
        assert not (folder / "harita_delta.npz").exists()
        with pytest.raises(HaritaError):
            h.apply_changes(map_id)  # işlenecek değişiklik yok
    finally:
        h.untrack()


# --- ulaşılamayan hedef ---------------------------------------------------------------------


class LearningMap(FakeMap):
    """Gezgin için konum kaynağı + gerçek değişiklik katmanı (robotun gördükleriyle beslenir)."""

    def __init__(self, m, pose=(1.2, 1.1, 0.0)):
        super().__init__(m, pose)
        self.delta, self.field = layer(m)

    def snapshot(self):
        out = super().snapshot()
        occ, free = self.delta.effective()
        out.update(occ=occ, free=free, locked=self.delta.locked, changes_version=self.delta.version)
        return out

    def focus(self, a, b, until):
        self.delta.focus(a, b, 0.45, until)


def learning(g, fm, world):
    """Gezginin her adımında değişiklik katmanını da besler (sık LiDAR turuyla)."""
    import envanter.robot.gezgin as mod

    rng, last = np.random.default_rng(9), [0.0]
    real = g.tick

    def tick(*a, **k):
        now = mod.time.monotonic()
        pts = scan(world, fm.pose, rng, 1081)
        fm.delta.feed_scan(pts, fm.pose, now, True, False, last[0], fm.field)
        out = real(*a, **k)
        last[0] = 0.0 if out is None else out[1]
        return out

    g.tick = tick


def near_start(g):
    real = g.start

    def start(goal, actor, yaw=None, mission=False):
        return real(goal, actor, yaw, mission, near=True)

    g.start = start
    return real


def test_goal_inside_a_cabinet_goes_to_the_nearest_viewpoint_and_says_why(room):
    from envanter.robot.gezgin import NEAR_MAX, Gezgin, GezginError

    fm = FakeMap(room)
    g = Gezgin(fm, lambda: (0.30, 0.26))
    with pytest.raises(GezginError):
        g.preview((4.3, 2.8))  # eski davranış: yol yok
    plan = g.preview((4.3, 2.8), near=True)
    assert plan.near is not None and "duvar" in plan.why
    assert 0.55 <= math.dist(plan.near, (4.3, 2.8)) <= NEAR_MAX
    near_start(g)
    st, gap = drive_to(g, fm, (4.3, 2.8), limit=1400)
    assert st["state"] == "durdu" and st.get("code") == "HEDEF_DUVARDA", st
    assert "en yakın noktaya gelindi" in st["message"]
    assert math.dist(fm.pose[:2], (4.3, 2.8)) <= NEAR_MAX + 0.15
    # hedefe dönüp baktı
    head = math.atan2(2.8 - fm.pose[1], 4.3 - fm.pose[0])
    assert abs(math.remainder(head - fm.pose[2], math.tau)) < math.radians(12)
    assert gap > 0.22


def test_viewpoint_counts_as_reached_when_the_guard_stops_just_short_of_it(room):
    """Engel koruması robotu bakış noktasının birkaç on santim önünde durduruyorsa (rafa yakın
    nokta) robot orada bekleyip vazgeçmez: oradan bakılır."""
    from envanter.robot.gezgin import NEAR_CLOSE, Gezgin

    fm = FakeMap(room)
    g = Gezgin(fm, lambda: (0.30, 0.26))
    near_start(g)
    st, _ = drive_to(g, fm, (4.3, 2.8), limit=1400, level="stop")
    assert st.get("code") == "HEDEF_DUVARDA", st
    assert math.dist(fm.pose[:2], (4.3, 2.8)) < 1.8 + NEAR_CLOSE


def test_viewpoint_is_not_chosen_behind_a_wall(room):
    """Hedef dolabın hemen önünde ama dolaba yapışık (robot sığmıyor): dolabın arkasındaki
    koridor kuş uçuşu daha yakın olsa da arada dolap olduğu için seçilmez."""
    import envanter.robot.gezgin as mod
    from envanter.robot.gezgin import Gezgin

    fm = FakeMap(room)
    g = Gezgin(fm, lambda: (0.30, 0.26))
    goal = (4.3, 2.12)  # dolabın alt yüzünün 8 cm önü
    cm = g._costmap(fm.snapshot())
    p = mod.near_point(cm, fm.pose[:2], goal, 0.0)
    assert p is not None and p[1] < 2.2  # dolabın bu yanında


def test_removed_chair_at_the_goal_is_inspected_and_the_robot_continues(chair_room):
    """Haritalarken hedefte sandalye vardı, şimdi yok: yol "yok" görünür. Robot en yakın
    noktaya gidip bakar, katman sandalyeyi siler, yol açılır ve robot hedefe varır."""
    from envanter.robot.gezgin import Gezgin

    fm = LearningMap(chair_room)
    g = Gezgin(fm, lambda: (0.30, 0.26))
    goal = (6.5, 1.2)
    assert g.preview(goal, near=True).near is not None
    near_start(g)
    learning(g, fm, ROOM)
    st, gap = drive_to(g, fm, goal, limit=1400)
    assert st["state"] == "vardi", st
    assert math.dist(fm.pose[:2], goal) < 0.15
    assert fm.delta.counts()["removed"] > 10
    assert gap > 0.22


def test_changes_api_needs_an_open_map_and_an_operator(
    client, make_user, sim_robot, room, tmp_path
):
    h = sim_robot.haritaci = Haritaci(tmp_path / "haritalar")
    map_id = _write_map(tmp_path / "haritalar", room)
    viewer = make_user("viewer")
    url = f"/api/mapping/maps/{map_id}/changes"
    assert client.get(url).status_code == 409  # harita açık değil
    h.track(map_id, (1.2, 1.1, 0.0))
    try:
        r = client.get(url)
        assert r.status_code == 200 and r.json()["added"] == 0 and "cells" in r.json()
        assert viewer.post(f"{url}/apply").status_code == 403
        assert viewer.delete(url).status_code == 403
        assert client.post(f"{url}/apply").status_code == 409  # işlenecek değişiklik yok
        assert client.delete(url).status_code == 200
        assert client.get("/api/mapping/maps/20260101-000000/changes").status_code == 404
        st = client.get("/api/mapping/status").json()
        assert st["changes"]["writing"] is False and "message" in st["changes"]
    finally:
        h.untrack()


# --- haritayı genişletme -------------------------------------------------------------------


def half_room():
    """ROOM'un yalnız sol kısmı haritalanmış: taramalar 3,5 m'de kesildi, sağ taraf harita
    dışında kaldı."""
    s = ScanSlam("lidar")
    rng = np.random.default_rng(8)
    for p in [(1.2, 1.1, 0.3), (1.5, 4.8, -0.6), (2.5, 3.0, 0.0), (1.0, 3.0, 1.5)]:
        pts = scan(ROOM, p, rng, 1081)
        pts = pts[np.hypot(pts[:, 0], pts[:, 1]) < 3.5]
        s.grid.integrate(p, pts)
        s.grid.integrate(p, pts)
    img, origin = s.grid.image()
    img = img[::-1]
    return img == 0, img == 254, origin


def test_driving_beyond_the_map_extends_it_when_applied(tmp_path):
    """Robot haritalanmış yerden haritanın dışına bakarak ilerler; Haritaya işle haritayı büyütür,
    eski kısım ve harita ekseni (raflar) aynı kalır."""
    m = half_room()
    d, f = layer(m)
    right = d.origin[0] + d.w * RES
    assert right < 6.0  # sağ duvar (x = 9) haritada yok
    rng = np.random.default_rng(10)
    t = 0.0
    for x in np.arange(1.5, 4.6, 0.25):  # sağa doğru ilerler
        t = feed(d, f, ROOM, (float(x), 1.1, 0.0), t, 0.6, rng)
    assert d.counts()["extended"] > 2000, d.counts()
    assert d.cells()["extended"]  # arayüzde yeni duvarlar
    h = Haritaci(tmp_path)
    map_id = _write_map(tmp_path, m)
    old = h._image(map_id).copy()
    h.track(map_id, (4.5, 1.1, 0.0))
    try:
        h._track.delta = d  # beslenmiş katman (izleme iş parçacığı yerine)
        info = h.apply_changes(map_id)
        assert info["applied"]["extended"] > 2000
        new = h._image(map_id)
        frame = info["frame"]
        assert frame["x"] + frame["w"] * RES > 8.8  # sağ duvara kadar
        # eski haritanın bilinen hücreleri (katmanın değiştirmedikleri) aynen yeni haritada;
        # bilinmeyen (gri) yerler doldurulmuş olabilir
        dr = round((d.origin[1] - frame["y"]) / RES)
        dc = round((d.origin[0] - frame["x"]) / RES)
        part = new[dr : dr + old.shape[0], dc : dc + old.shape[1]]
        same = (old != 205) & (d.state == 0)
        assert (part[same] == old[same]).all()
        assert (part != 205).sum() > (old != 205).sum()
        # sağ duvar (x = 9) yeni haritada dolu
        col = round((9.0 - frame["x"]) / RES)
        assert (new[:, max(0, col - 2) : col + 2] == 0).sum() > 60
        yaml = (tmp_path / map_id / "harita.yaml").read_text()
        assert f"[{frame['x']:.3f}, {frame['y']:.3f}" in yaml
        assert h._track.delta.counts()["extended"] == 0
    finally:
        h.untrack()


def test_extension_stops_when_no_known_wall_is_seen():
    """Bilinen duvarların hiçbirini görmeyen yerde konum tutulamaz: çizilmez."""
    m = half_room()
    d, f = layer(m)
    rng = np.random.default_rng(11)
    far = np.array(
        [(6.0, 0.5, 6.0, 5.5), (8.5, 0.5, 8.5, 5.5)], dtype=float
    )  # yalnız yeni duvarlar
    feed(d, f, far, (7.2, 3.0, 0.0), 0.0, 3.0, rng)
    assert d.counts()["extended"] == 0 and not d.gate[0]


def test_full_map_shows_no_new_area_from_wall_noise(chair_room):
    """Haritanın tamamı biliniyorsa robot dolaşınca "yeni alan" çıkmaz: duvarların dış kenarına
    düşen ölçüm gürültüsü sayılmaz (30 Kasım sim: tam haritada 8,6 m² yeni alan görünüyordu)."""
    m = map_of(ROOM)
    d, f = layer(m)
    rng = np.random.default_rng(12)
    t = 0.0
    for x in np.arange(1.2, 8.0, 0.4):
        t = feed(d, f, ROOM, (float(x), 1.1, 0.0), t, 0.6, rng)
    assert d.counts()["extended"] * RES * RES < 0.5, d.counts()
