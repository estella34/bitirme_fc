"""Stok listesinden göz bulma: birden çok gözde kayıtlı ürün tahminle yazılmaz; stoktan bağlanan
okuma "doğrulandı" değil "okundu" olur (yeri yerinde görülmedi)."""

import random

import pytest

from envanter.db import SessionLocal
from envanter.models import ExpectedItem, Location, ScanMode
from envanter.services.association import associate, stock_homes
from envanter.services.decoder import DecodedCode, DecodeOutcome
from envanter.services.demo import BoxTruth, render_location_image

ORTAK = "KL-ORTAK-77"  # iki gözde birden kayıtlı ürün


def code(text, cx, cy, size=40):
    h = size / 2
    return DecodedCode(
        text,
        "Code128",
        "B0",
        [[cx - h, cy - h], [cx + h, cy - h], [cx + h, cy + h], [cx - h, cy + h]],
    )


def by_loc(assignments):
    return {a.location_code: sorted(c.text for c in a.codes) for a in assignments}


@pytest.fixture
def iki_goz(client):
    """Demo deposunda en az iki kodlu iki göz; ORTAK ürünü ikisine de eklenir, sonra silinir."""
    wh = next(w for w in client.get("/api/warehouses").json() if w["code"] == "DEMO")
    twin = client.get(f"/api/warehouses/{wh['id']}/twin").json()
    locs = [loc for r in twin["racks"] for loc in r["locations"] if len(loc["expected"]) >= 2]
    a, b = locs[0], locs[1]
    with SessionLocal() as s:
        for loc in (a, b):
            s.add(ExpectedItem(location_id=loc["id"], code=ORTAK, quantity=1))
        s.commit()
    yield wh["id"], a, b
    with SessionLocal() as s:
        s.query(ExpectedItem).filter(ExpectedItem.code == ORTAK).delete()
        s.commit()


def test_stok_gozleri_birden_cok_gozu_dondurur(iki_goz):
    wid, a, b = iki_goz
    homes = stock_homes(wid, {ORTAK, a["expected"][0], "KL-YOK"})
    assert homes[ORTAK] == {a["code"], b["code"]}
    assert homes[a["expected"][0]] == {a["code"]}
    assert "KL-YOK" not in homes


def test_tek_basina_gorulen_ortak_urun_konumsuz_kalir(iki_goz):
    wid, _, _ = iki_goz
    out = associate([code(ORTAK, 300, 300)], warehouse_id=wid)
    assert by_loc(out) == {None: [ORTAK]}


def test_ortak_urun_karedeki_oteki_kodlarin_gozune_gider(iki_goz):
    wid, a, _ = iki_goz
    out = associate(
        [code(ORTAK, 300, 300), code(a["expected"][0], 500, 300)], warehouse_id=wid
    )
    assert by_loc(out) == {a["code"]: sorted([ORTAK, a["expected"][0]])}
    assert out[0].source == "stock"


def test_kare_iki_aday_gozu_gosteriyorsa_tahmin_yapilmaz(iki_goz):
    wid, a, b = iki_goz
    out = associate(
        [code(ORTAK, 300, 300), code(a["expected"][0], 100, 300), code(b["expected"][0], 900, 300)],
        warehouse_id=wid,
    )
    got = by_loc(out)
    assert got[None] == [ORTAK]
    assert got[a["code"]] == [a["expected"][0]] and got[b["code"]] == [b["expected"][0]]


def test_kaynaklar_isaretlenir(iki_goz):
    wid, a, _ = iki_goz
    item = code(a["expected"][0], 300, 300)
    assert {x.source for x in associate([item], warehouse_id=wid)} == {"stock"}
    assert {
        x.source for x in associate([item, code(a["code"], 300, 700)], warehouse_id=wid)
    } == {"label"}
    assert {
        x.source for x in associate([item], warehouse_id=wid, explicit=a["code"])
    } == {"explicit"}


def _isle(client, wid, loc, assignment):
    from envanter.services.inventory import ingest_frame

    scan = client.post("/api/scans", json={"warehouse_id": wid, "mode": ScanMode.ROBOT.value}).json()
    img = render_location_image([BoxTruth(c, "x") for c in loc["expected"]], random.Random(3))
    outcome = DecodeOutcome(width=1280, height=800, sharpness=50.0, elapsed_ms=10.0)
    return scan["id"], ingest_frame(scan["id"], img, outcome, [assignment])[0]


def _tam_gozun_kodlari(loc):
    with SessionLocal() as s:
        return sorted(
            e.code for e in s.query(ExpectedItem).join(Location).filter(Location.id == loc["id"])
        )


def test_stoktan_baglanan_tam_goz_dogrulandi_degil_okundu(client, iki_goz):
    from envanter.services.inventory import Assignment

    wid, a, _ = iki_goz
    kodlar = _tam_gozun_kodlari(a)
    _, res = _isle(
        client, wid, a, Assignment(a["code"], [code(c, 100, 100) for c in kodlar], source="stock")
    )
    assert res["location"]["status"] == "observed"
    assert "stok listesinden" in res["location"]["reason"]
    assert res["capture"]["location_source"] == "stock"


def test_gorevin_bildirdigi_ya_da_etiketli_goz_dogrulanir(client, iki_goz):
    from envanter.services.inventory import Assignment

    wid, a, _ = iki_goz
    kodlar = _tam_gozun_kodlari(a)
    for source in ("explicit", "label"):
        _, res = _isle(
            client, wid, a, Assignment(a["code"], [code(c, 100, 100) for c in kodlar], source=source)
        )
        assert res["location"]["status"] == "verified", source
        assert res["capture"]["location_source"] == source


def test_ayni_taramada_etiketle_de_gorulen_kod_dogrulanir(client, iki_goz):
    """Önce stoktan bağlanan kodlar sonra raf etiketiyle de görülürse göz doğrulanır."""
    from envanter.services.inventory import Assignment, ingest_frame

    wid, a, _ = iki_goz
    kodlar = _tam_gozun_kodlari(a)
    scan_id, ilk = _isle(
        client, wid, a, Assignment(a["code"], [code(c, 100, 100) for c in kodlar], source="stock")
    )
    assert ilk["location"]["status"] == "observed"
    img = render_location_image([BoxTruth(c, "x") for c in kodlar], random.Random(4))
    ikinci = ingest_frame(
        scan_id,
        img,
        DecodeOutcome(width=1280, height=800),
        [
            Assignment(
                a["code"],
                [code(c, 100, 100) for c in kodlar],
                label=code(a["code"], 100, 700),
                source="label",
            )
        ],
    )[0]
    assert ikinci["location"]["status"] == "verified"


def test_api_ile_goz_verilen_yukleme_operator_bildirimi_sayilir(client, iki_goz):
    from envanter.services.inventory import ingest_capture

    wid, a, _ = iki_goz
    scan = client.post("/api/scans", json={"warehouse_id": wid}).json()
    img = render_location_image([BoxTruth(c, "x") for c in _tam_gozun_kodlari(a)], random.Random(5))
    res = ingest_capture(scan["id"], img, location_code=a["code"])
    assert res["capture"]["location_source"] == "explicit"
