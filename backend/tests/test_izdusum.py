"""İzdüşüm ve ürün sayımı: kodun hangi göze düştüğü, aynı koli iki kez sayılmaz (K-026)."""

import asyncio
import math

import pytest
from sqlalchemy import select

from envanter.models import ObservationStatus as S
from envanter.services.izdusum import Gorus, RafYuzu, adet_say, gorus_hesapla, izdusur
from envanter.services.reconcile import reconcile

# Yaw 0'daki raf: ön yüzü y = 0 boyunca, koridor y < 0. Üç göz × iki kat, 1 m × 1 m.
RAF = RafYuzu("A01", 0.0, 0.0, 0.0, positions=3, levels=2, bay_w=1.0, level_h=1.0)


def _kamera(x: float, z: float = 0.5, hfov: float = math.radians(90)) -> Gorus:
    # Rafın 1 m önünde, rafa (+y) bakan kamera; 800×800 görüntü, yatay ve dikey 90°
    return Gorus(x, -1.0, z, math.pi / 2, hfov, hfov, 800, 800)


def test_gorus_from_robot_pose():
    g = gorus_hesapla(
        (2.0, 3.0, 0.0), side="left", height_m=0.6, vfov_deg=49.5,
        width=1600, height=1200, lateral_m=0.2, forward_m=0.1,
    )
    assert (g.x, g.y, g.z) == pytest.approx((2.1, 3.2, 0.6))
    assert g.yaw == pytest.approx(math.pi / 2)
    expected_h = 2 * math.atan(math.tan(math.radians(49.5) / 2) * 4 / 3)
    assert g.hfov == pytest.approx(expected_h)
    right = gorus_hesapla(
        (0.0, 0.0, 0.0), side="right", height_m=0.6, vfov_deg=49.5,
        width=4, height=3, lateral_m=0.2, yaw_offset_deg=5,
    )
    assert right.y == pytest.approx(-0.2)
    assert right.yaw == pytest.approx(-math.pi / 2 + math.radians(5))


def test_center_pixel_lands_in_the_bay_in_front():
    n = izdusur(_kamera(1.5), 400, 400, [RAF])
    assert n.location == "A01-1-2"
    assert n.along == pytest.approx(1.5)
    assert n.height == pytest.approx(0.5)
    assert n.distance == pytest.approx(1.0)


def test_edge_pixels_land_in_neighbour_bays_and_levels():
    g = _kamera(1.5)
    # Görüntünün sağı +x yönü (rafa bakınca sağ): 45° → 1 m sağa
    assert izdusur(g, 800, 400, [RAF]).location == "A01-1-3"
    assert izdusur(g, 0, 400, [RAF]).location == "A01-1-1"
    # Görüntünün üstü yukarı: 1 m yukarı → 2. kat
    assert izdusur(g, 400, 0, [RAF]).location == "A01-2-2"
    # Etiket derinliği ışını uzatır: 0.5 m içerideki etiket 1.5 m'de
    n = izdusur(g, 600, 400, [RAF], depth_m=0.5)
    assert n.along == pytest.approx(1.5 + 0.75)


def test_off_rack_and_wrong_side_give_nothing():
    assert izdusur(_kamera(5.0), 400, 400, [RAF]) is None  # rafın yanından boşluğa
    behind = Gorus(1.5, 1.0, 0.5, math.pi / 2, 1.0, 1.0, 800, 800)  # rafın arkasında
    assert izdusur(behind, 400, 400, [RAF]) is None
    away = Gorus(1.5, -1.0, 0.5, -math.pi / 2, 1.0, 1.0, 800, 800)  # koridora bakıyor
    assert izdusur(away, 400, 400, [RAF]) is None


def test_stacked_racks_resolved_by_height():
    alt = RafYuzu("A01", 0.0, 0.0, 0.0, positions=3, levels=1, bay_w=1.0, level_h=1.0)
    ust = RafYuzu("B01", 0.0, 0.0, 0.0, positions=3, levels=1, bay_w=1.0, level_h=1.0, base=1.0)
    g = _kamera(1.5)
    assert izdusur(g, 400, 400, [ust, alt]).location == "A01-1-2"
    assert izdusur(g, 400, 100, [alt, ust]).location == "B01-1-2"


def test_nearer_rack_wins():
    uzak = RafYuzu("Z01", 0.0, 1.0, 0.0, positions=3, levels=2, bay_w=1.0, level_h=1.0)
    assert izdusur(_kamera(1.5), 400, 400, [uzak, RAF]).rack == "A01"


def test_adet_say_clusters_positions():
    # İki karede aynı koli birkaç cm kayık + yanında aynı üründen ikinci koli
    pts = [(0.30, 0.50), (0.33, 0.51), (0.31, 0.49), (0.75, 0.50)]
    assert adet_say(pts, [], 0.15) == 2
    assert adet_say([], [2, 3, 1], 0.15) == 3  # konumsuz: karelerin en büyüğü
    assert adet_say(pts, [4], 0.15) == 4
    assert adet_say([], [], 0.15) == 0


@pytest.mark.parametrize(
    ("seen", "boxes", "status"),
    [
        (5, None, S.VERIFIED),
        (5, 5, S.VERIFIED),
        (3, None, S.UNREADABLE),  # ikisi okunamamış olabilir
        (3, 5, S.UNREADABLE),  # koli var, okunmamış
        (3, 3, S.CONFLICT),  # sayım doğruluyor: iki koli eksik
        (7, None, S.CONFLICT),  # stoktakinden fazla
    ],
)
def test_reconcile_with_quantities(seen, boxes, status):
    v = reconcile({"KL-1"}, {"KL-1"}, boxes, counts={"KL-1": seen}, quantities={"KL-1": 5})
    assert v.status == status
    assert v.count_diff == ([] if seen == 5 else [{"code": "KL-1", "expected": 5, "seen": seen}])


def test_reconcile_without_quantities_is_unchanged():
    assert reconcile({"a", "b"}, {"a", "b"}, 2).status == S.VERIFIED
    assert reconcile({"a", "b"}, {"a", "b"}, 2).count_diff == []


def test_sim_counts_same_product_boxes_once(sim_robot):
    """Gözde aynı üründen üç koli: üç sayılır; göz ikinci kez çekilince altı olmaz."""
    from envanter.db import SessionLocal
    from envanter.models import Location, Observation
    from envanter.services.capture import capture_and_read
    from envanter.services.demo import BoxTruth

    rt = sim_robot
    rt.set_pose(4.6, 8.7, 0.0, "test")  # A01 rafı, 1. göz; kameralar solda
    rt.step(0.05)
    loc = rt.world.camera_target("left", 250).location
    assert loc == "A01-1-1"
    with rt.world._lock:
        rt.world.truth[loc] = [BoxTruth("KL-777", "Deneme")] * 3
        rt.world.version += 1
        rt.world._images.clear()

    async def twice():
        pose = (rt.x, rt.y, rt.yaw)
        first = await capture_and_read(
            rt.hub, warehouse_id=rt.warehouse_id, camera_ids=["cam1"], pose=pose
        )
        await capture_and_read(
            rt.hub, warehouse_id=rt.warehouse_id, scan_id=first["scan_id"],
            camera_ids=["cam1"], pose=pose,
        )
        return first

    res = asyncio.run(twice())
    cam = res["cameras"][0]
    assert [g["location_code"] for g in cam["locations"]] == [loc]
    items = [c for c in cam["codes"] if c["kind"] == "item"]
    assert len(items) == 3 and all(c.get("point") for c in items)

    with SessionLocal() as s:
        obs = s.scalar(
            select(Observation)
            .join(Location, Observation.location_id == Location.id)
            .where(Observation.scan_id == res["scan_id"], Location.code == loc)
        )
        # Elle tarama önceki testlerden açık kalmış olabilir: yalnız bu ürünün adedine bakılır
        assert obs.counts["KL-777"] == 3
