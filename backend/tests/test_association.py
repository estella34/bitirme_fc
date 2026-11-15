"""Okunan kodun raf gözüne bağlanması ve çok gözlü karelerin işlenmesi."""

import random

import pytest

from envanter.models import ScanMode
from envanter.services.association import associate
from envanter.services.decoder import DecodedCode, DecodeOutcome
from envanter.services.demo import BoxTruth, render_location_image


def code(text, cx, cy, size=40):
    h = size / 2
    return DecodedCode(
        text,
        "QRCode",
        "B0",
        [[cx - h, cy - h], [cx + h, cy - h], [cx + h, cy + h], [cx - h, cy + h]],
    )


@pytest.fixture
def demo(client):
    wh = next(w for w in client.get("/api/warehouses").json() if w["code"] == "DEMO")
    twin = client.get(f"/api/warehouses/{wh['id']}/twin").json()
    locs = [loc for r in twin["racks"] for loc in r["locations"]]
    return wh["id"], locs


def by_loc(assignments):
    return {a.location_code: sorted(c.text for c in a.codes) for a in assignments}


def test_label_assigns_boxes_above_it(demo):
    wid, _ = demo
    codes = [
        code("A01-1-1", 200, 700), code("KL-1", 200, 400), code("KL-2", 300, 420),  # sol göz
        code("A01-1-2", 900, 700), code("KL-3", 950, 380),  # sağ göz
    ]  # fmt: skip
    out = associate(codes, warehouse_id=wid, mode="auto")
    assert by_loc(out) == {"A01-1-1": ["KL-1", "KL-2"], "A01-1-2": ["KL-3"]}
    assert all(a.label is not None and a.label.text == a.location_code for a in out)


def test_label_below_wins_over_nearer_label_above(demo):
    wid, _ = demo
    # Kare iki seviyeyi görüyor: koli üst kirişin etiketine daha yakın ama alt kirişte duruyor.
    codes = [code("A01-2-1", 300, 100), code("KL-9", 320, 180), code("A01-1-1", 300, 700)]
    assert by_loc(associate(codes, warehouse_id=wid))["A01-1-1"] == ["KL-9"]


def test_label_alone_reports_location_without_codes(demo):
    wid, _ = demo
    out = associate([code("A02-3-4", 100, 100)], warehouse_id=wid)
    assert by_loc(out) == {"A02-3-4": []}


def test_label_prefix(demo):
    wid, _ = demo
    codes = [code("LOC:A01-1-1", 200, 700), code("KL-1", 200, 300), code("A01-1-2", 600, 700)]
    out = associate(codes, warehouse_id=wid, prefix="LOC:")
    # Öneksiz "A01-1-2" adres etiketi sayılmaz; koli kodu gibi ele alınır.
    assert by_loc(out) == {"A01-1-1": ["A01-1-2", "KL-1"]}


def test_stock_lookup_groups_by_home_location(demo):
    wid, locs = demo
    a, b = [loc for loc in locs if len(loc["expected"]) >= 2][:2]
    codes = [
        code(a["expected"][0], 100, 100),
        code(b["expected"][0], 500, 100),
        code(a["expected"][1], 150, 100),
    ]
    out = associate(codes, warehouse_id=wid, mode="stock")
    assert by_loc(out) == {a["code"]: sorted(a["expected"][:2]), b["code"]: [b["expected"][0]]}
    assert all(x.label is None for x in out)


def test_unknown_code_joins_majority_location_or_stays_unassigned(demo):
    wid, locs = demo
    a = next(loc for loc in locs if len(loc["expected"]) >= 2)
    codes = [
        code(a["expected"][0], 100, 100),
        code(a["expected"][1], 200, 100),
        code("KL-YABANCI", 300, 100),
    ]
    assert by_loc(associate(codes, warehouse_id=wid))[a["code"]] == sorted(
        [*a["expected"][:2], "KL-YABANCI"]
    )
    lonely = associate([code("KL-YABANCI", 300, 100)], warehouse_id=wid)
    assert by_loc(lonely) == {None: ["KL-YABANCI"]}


def test_modes_and_explicit_location(demo):
    wid, locs = demo
    a = next(loc for loc in locs if loc["expected"])
    known = code(a["expected"][0], 100, 100)
    label = code("B01-1-1", 100, 600)
    # labels kipi: etiket yoksa stok listesine bakılmaz.
    assert by_loc(associate([known], warehouse_id=wid, mode="labels")) == {None: [a["expected"][0]]}
    # stock kipi: etiket görülse de kullanılmaz (koli kodu da sayılmaz).
    assert by_loc(associate([known, label], warehouse_id=wid, mode="stock")) == {
        a["code"]: [a["expected"][0]]
    }
    # Açık göz her şeyin önündedir.
    out = associate([known, label], warehouse_id=wid, explicit="B02-2-2", box_count=3)
    assert by_loc(out) == {"B02-2-2": [a["expected"][0]]} and out[0].box_count == 3
    assert associate([], warehouse_id=wid) == []


def test_frame_spanning_two_locations_is_ingested_once(client, demo):
    from envanter.services.inventory import Assignment, ingest_frame

    wid, locs = demo
    a, b = [loc for loc in locs if len(loc["expected"]) == 2][:2]
    scan = client.post(
        "/api/scans", json={"warehouse_id": wid, "mode": ScanMode.ROBOT.value}
    ).json()
    img = render_location_image([BoxTruth(c, "x") for c in a["expected"]], random.Random(1))
    outcome = DecodeOutcome(width=1280, height=800, sharpness=50.0, elapsed_ms=10.0)
    res = ingest_frame(
        scan["id"],
        img,
        outcome,
        [
            Assignment(
                a["code"],
                [code(c, 100, 100) for c in a["expected"]],
                label=code(a["code"], 100, 700),
            ),
            Assignment(
                b["code"], [code(b["expected"][0], 800, 100)], label=code(b["code"], 800, 700)
            ),
        ],
        camera_id="cam2",
        vertical_position_mm=750,
    )
    assert [r["location"]["status"] for r in res] == ["verified", "unreadable"]
    assert res[0]["capture"]["image_url"] == res[1]["capture"]["image_url"]  # tek dosya
    # Adres etiketi kanıtta görünür ama koli kodu sayılmaz (yoksa "beklenmeyen kod" olurdu).
    reads = {r["text"]: r["method"] for r in res[0]["capture"]["reads"]}
    assert reads[a["code"]] == "LOC" and res[0]["location"]["unexpected"] == []
    assert res[1]["location"]["missing"] == [b["expected"][1]]

    detail = client.get(f"/api/scans/{scan['id']}").json()
    assert {o["code"] for o in detail["observations"]} == {a["code"], b["code"]}
    assert detail["captures"] == 2 and detail["unassigned"] == []
    assert client.get(res[0]["capture"]["image_url"]).status_code == 200


def test_unassigned_reads_are_kept_but_not_reconciled(client, demo):
    from envanter.services.inventory import Assignment, ingest_frame

    wid, _ = demo
    scan = client.post("/api/scans", json={"warehouse_id": wid}).json()
    img = render_location_image([BoxTruth("KL-YABANCI", "x")], random.Random(2))
    outcome = DecodeOutcome(width=1280, height=800)
    res = ingest_frame(scan["id"], img, outcome, [Assignment(None, [code("KL-YABANCI", 5, 5)])])
    assert res[0]["location"] is None
    detail = client.get(f"/api/scans/{scan['id']}").json()
    assert detail["observations"] == [] and len(detail["unassigned"]) == 1
    assert detail["unassigned"][0]["reads"][0]["text"] == "KL-YABANCI"


def test_rendered_location_label_is_decodable():
    """Sanal kameranın çizdiği adres etiketi gerçek çözücüden geçer (simülasyon bununla çalışır)."""
    import io

    from PIL import Image

    from envanter.services.decoder import decode_image

    data = render_location_image(
        [BoxTruth("KL-100200", "x"), BoxTruth("KL-100201", "y")], random.Random(4), "A01-2-3"
    )
    texts = {c.text for c in decode_image(Image.open(io.BytesIO(data)), robust_fallback=True).codes}
    assert texts == {"KL-100200", "KL-100201", "A01-2-3"}
