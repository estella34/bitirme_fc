"""Koli kodu biçimi: yalnız "KL-" ve rakamlar koli sayılır; kargo barkodu, üretici barkodu ve
başka QR'lar "yok sayılan" diye ayrı tutulur, stokla karşılaştırılmaz."""

import random

import pytest
from pydantic import ValidationError
from test_association import code

from envanter.models import ScanMode
from envanter.services.association import associate, is_item_code, split_items
from envanter.services.decoder import DecodeOutcome
from envanter.services.demo import BoxTruth, render_location_image
from envanter.services.settings_store import ScanSettings, store

KL = ScanSettings().item_code_pattern


def test_default_counts_only_kl_and_digits():
    assert KL == r"KL-\d+"
    assert is_item_code("KL-100047", KL) and is_item_code(" KL-7 ", KL)
    for other in ("1Z999AA10123456784", "KL-", "KL-12A", "XKL-12", "8690000000017", "A01-1-2"):
        assert not is_item_code(other, KL), other
    assert is_item_code("herhangi", "")  # boş biçim: her kod
    kept, ignored = split_items([code("KL-1", 0, 0), code("YURTICI123", 0, 0)], KL)
    assert [c.text for c in kept] == ["KL-1"] and [c.text for c in ignored] == ["YURTICI123"]


def test_invalid_pattern_is_rejected():
    with pytest.raises(ValidationError):
        ScanSettings(item_code_pattern="KL-(")


@pytest.fixture
def demo(client):
    wh = next(w for w in client.get("/api/warehouses").json() if w["code"] == "DEMO")
    twin = client.get(f"/api/warehouses/{wh['id']}/twin").json()
    return wh["id"], [loc for r in twin["racks"] for loc in r["locations"]]


def test_associate_separates_ignored_in_every_mode(demo):
    wid, _ = demo
    frame = [
        code("A01-1-1", 200, 700),  # raf etiketi: biçimden etkilenmez
        code("KL-1", 200, 400),
        code("KARGO-55", 210, 380),  # aynı kolideki kargo barkodu
    ]
    (a,) = associate(frame, warehouse_id=wid, item_pattern=KL)
    assert a.location_code == "A01-1-1" and a.label.text == "A01-1-1"
    assert [c.text for c in a.codes] == ["KL-1"] and [c.text for c in a.ignored] == ["KARGO-55"]

    (a,) = associate(frame[1:], warehouse_id=wid, explicit="A01-1-2", item_pattern=KL)
    assert [c.text for c in a.codes] == ["KL-1"] and [c.text for c in a.ignored] == ["KARGO-55"]

    # yalnız kargo barkodu, etiket yok: konumsuz, sayılmayan okuma
    out = associate([code("KARGO-55", 0, 0)], warehouse_id=wid, item_pattern=KL)
    assert [(x.location_code, x.codes, [c.text for c in x.ignored]) for x in out] == [
        (None, [], ["KARGO-55"])
    ]
    # biçim boşsa eski davranış: her kod koli
    (a,) = associate(frame, warehouse_id=wid, item_pattern="")
    assert sorted(c.text for c in a.codes) == ["KARGO-55", "KL-1"] and a.ignored == []


def test_ignored_codes_do_not_make_a_conflict(client, demo):
    """Kolideki kargo barkodu "beklenmeyen kod" ya da "kayıt dışı koli" olmaz; ayrı listelenir."""
    from envanter.services.inventory import ingest_frame

    wid, locs = demo
    loc = next(x for x in locs if x["expected"])
    scan = client.post(
        "/api/scans", json={"warehouse_id": wid, "mode": ScanMode.ROBOT.value}
    ).json()
    frame = [code(c, 100 + 90 * i, 300) for i, c in enumerate(loc["expected"])]
    frame += [code("KARGO-55", 600, 300), code("8690000000017", 700, 300)]
    assignments = associate(frame, warehouse_id=wid, explicit=loc["code"], item_pattern=KL)
    img = render_location_image([BoxTruth(c, "x") for c in loc["expected"]], random.Random(3))
    (res,) = ingest_frame(scan["id"], img, DecodeOutcome(width=1280, height=800), assignments)
    state = res["location"]
    assert state["status"] == "verified", state["reason"]
    assert state["unexpected"] == [] and state["ignored"] == ["8690000000017", "KARGO-55"]
    methods = {r["text"]: r["method"] for r in res["capture"]["reads"]}
    assert methods["KARGO-55"] == "IGN"

    detail = client.get(f"/api/scans/{scan['id']}").json()
    (obs,) = detail["observations"]
    assert obs["ignored"] == ["8690000000017", "KARGO-55"]
    report = client.get(f"/api/scans/{scan['id']}/report").json()
    assert report["unregistered"] == [] and {x["code"] for x in report["ignored"]} == {
        "KARGO-55",
        "8690000000017",
    }
    csv = client.get(f"/api/scans/{scan['id']}/export.csv").text
    assert "yok_sayılan" in csv and "KARGO-55" in csv


def test_robot_capture_marks_ignored_codes(sim_robot):
    """Robotun çekiminde biçime uymayan kod `ignored` türünde döner, sayaca girmez."""
    rt = sim_robot
    rt.set_pose(4.6, 8.7, 0.0, "test")
    old = store.scan.item_code_pattern
    try:
        store.update("scan", {"item_code_pattern": "YOK-\\d+"})  # sanal kolilerin hiçbiri uymaz
        res = rt.submit_capture(None).result(timeout=60)
    finally:
        store.update("scan", {"item_code_pattern": old})
    kinds = {c["kind"] for cam in res["cameras"] for c in cam["codes"]}
    assert "ignored" in kinds and "item" not in kinds and res["total_codes"] == 0
