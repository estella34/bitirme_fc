"""Araçlar: kod okuma testi, yazdırılabilir sayfalar, stok listesi ve içe aktarma."""

from __future__ import annotations

import csv
import io

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response, StreamingResponse
from PIL import Image, UnidentifiedImageError
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from ..db import get_session
from ..models import ExpectedItem, Location, Observation, Rack, Warehouse
from ..robot.runtime import get_runtime
from ..services.audit import audit
from ..services.decoder import decode_image
from ..services.inventory import iso
from ..services.live import broker
from ..services.settings_store import store
from ..services.veri_bicimleri import BICIMLER, DURUM_KODLARI, baslik_cevir, csv_yaz, satirlar
from .deps import Principal, client_ip, require_admin

router = APIRouter(tags=["araçlar"])


@router.post("/decode")
async def decode(image: UploadFile = File(...), robust: bool = True) -> dict:
    """Bir görüntüdeki QR/barkodları çözer; hiçbir şey kaydetmez (okuma testi)."""
    data = await image.read()
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError) as e:
        raise HTTPException(400, "Görüntü okunamadı") from e
    out = await run_in_threadpool(
        decode_image, img, robust_fallback=robust, formats=store.scan.barcode_formats
    )
    return {
        "width": out.width,
        "height": out.height,
        "sharpness": round(out.sharpness, 1),
        "elapsed_ms": round(out.elapsed_ms, 1),
        "methods_tried": out.methods_tried,
        "codes": [
            {"text": c.text, "symbology": c.symbology, "method": c.method, "polygon": c.polygon}
            for c in out.codes
        ],
    }


@router.get("/test-sheet")
async def get_test_sheet(format: str = "pdf"):
    """Yazdırılabilir A4 QR test sayfasını döndürür (PDF veya PNG)."""
    from ..services.test_sheet import generate_test_sheet

    canvas = await run_in_threadpool(generate_test_sheet)
    buf = io.BytesIO()
    if format.lower() == "png":
        canvas.save(buf, format="PNG")
        media_type = "image/png"
        filename = "depogoz_test_sayfasi.png"
    else:
        canvas.save(buf, format="PDF", resolution=150.0)
        media_type = "application/pdf"
        filename = "depogoz_test_sayfasi.pdf"
    buf.seek(0)
    return Response(
        content=buf.getvalue(),
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.get("/label-sheet")
async def get_label_sheet(
    warehouse_id: int, rack: str | None = None, session: Session = Depends(get_session)
) -> Response:
    """Raf adres etiketleri (her göz için QR + yazı), A4 PDF. Kirişe yapıştırılır; tarama
    hattı kolileri aynı karedeki adres etiketine göre göze bağlar."""
    from ..services.label_sheet import generate_label_sheet

    wh = session.get(Warehouse, warehouse_id)
    if wh is None:
        raise HTTPException(404, "Depo bulunamadı")
    q = (
        select(Location.code)
        .join(Rack, Location.rack_id == Rack.id)
        .where(Rack.warehouse_id == warehouse_id)
        .order_by(Rack.code, Location.level, Location.position)
    )
    if rack:
        q = q.where(Rack.code == rack)
    codes = list(session.scalars(q))
    if not codes:
        raise HTTPException(404, "Etiket basılacak göz yok")
    prefix = store.scan.location_label_prefix
    pdf = await run_in_threadpool(generate_label_sheet, codes, prefix, wh.name)
    name = f"depogoz_adres_etiketleri_{rack or wh.code}.pdf"
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{name}"'},
    )


def _stock_query(warehouse_id: int, q: str | None):
    query = (
        select(ExpectedItem, Location, Observation)
        .join(Location, ExpectedItem.location_id == Location.id)
        .join(Rack, Location.rack_id == Rack.id)
        .outerjoin(Observation, Location.last_observation_id == Observation.id)
        .where(Rack.warehouse_id == warehouse_id)
    )
    if q:
        like = f"%{q.strip()}%"
        query = query.where(
            or_(
                ExpectedItem.code.like(like),
                Location.code.like(like),
                ExpectedItem.description.like(like),
            )
        )
    return query


def _stock_state(item: ExpectedItem, obs: Observation | None) -> str:
    """Kolinin son taramadaki durumu: found | missing | unreadable | unscanned."""
    if obs is None:
        return "unscanned"
    if item.code in (obs.codes or []):
        return "found"
    return "unreadable" if obs.status == "unreadable" else "missing"


@router.get("/stock")
def list_stock(
    warehouse_id: int,
    q: str | None = None,
    state: str | None = None,
    limit: int = 100,
    offset: int = 0,
    session: Session = Depends(get_session),
) -> dict:
    """Beklenen stok (WMS kaydı) ve her kolinin son taramadaki durumu."""
    rows = session.execute(
        _stock_query(warehouse_id, q).order_by(Location.code, ExpectedItem.code)
    ).all()
    items = [
        {
            "id": item.id,
            "code": item.code,
            "description": item.description,
            "quantity": item.quantity,
            "source": item.source,
            "location_id": loc.id,
            "location_code": loc.code,
            "state": _stock_state(item, obs),
            "scan_id": obs.scan_id if obs else None,
            "seen_at": iso(obs.updated_at) if obs else None,
        }
        for item, loc, obs in rows
    ]
    counts: dict[str, int] = {}
    for it in items:
        counts[it["state"]] = counts.get(it["state"], 0) + 1
    if state:
        items = [it for it in items if it["state"] == state]
    limit = max(1, min(limit, 1000))
    offset = max(0, offset)
    locations = session.scalar(
        select(func.count(Location.id)).join(Rack).where(Rack.warehouse_id == warehouse_id)
    )
    return {
        "total": len(items),
        "counts": counts,
        "locations": locations,
        "items": items[offset : offset + limit],
    }


@router.get("/stock/export.csv")
def export_stock(warehouse_id: int, session: Session = Depends(get_session)) -> StreamingResponse:
    """Stok listesini içe aktarmayla aynı biçimde (+ son durum) indirir."""
    rows = session.execute(
        _stock_query(warehouse_id, None).order_by(Location.code, ExpectedItem.code)
    ).all()
    buf = io.StringIO()
    buf.write("\ufeff")
    w = csv.writer(buf, delimiter=";")
    w.writerow(["location_code", "code", "quantity", "description", "durum"])
    tr = {
        "found": "bulundu",
        "missing": "eksik",
        "unreadable": "okunamadı",
        "unscanned": "taranmadı",
    }
    for item, loc, obs in rows:
        w.writerow(
            [
                loc.code,
                item.code,
                item.quantity,
                item.description or "",
                tr[_stock_state(item, obs)],
            ]
        )
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="stok-{warehouse_id}.csv"'},
    )


@router.get("/formats")
def list_formats() -> dict:
    """Dışa / içe aktarılan veri biçimleri: amaç, sütunlar, örnek (arayüz ve otomasyon için)."""
    return {"formats": [b.sozluk() for b in BICIMLER.values()], "status_codes": DURUM_KODLARI}


@router.get("/export/{ad}.csv")
def export_format(
    ad: str, warehouse_id: int, ayrac: str = ";", session: Session = Depends(get_session)
) -> Response:
    """Biçimi CSV olarak indirir. Varsayılan ayraç ; (Excel Türkçe); otomasyon için ayrac=, ya da
    ayrac=tab."""
    if ad not in BICIMLER or ad == "tarama":
        raise HTTPException(404, f"Bilinmeyen biçim: {ad}")
    ayraclar = {";": ";", ",": ",", "tab": "\t"}
    if ayrac not in ayraclar:
        raise HTTPException(400, "Ayraç ; , ya da tab olabilir")
    if session.get(Warehouse, warehouse_id) is None:
        raise HTTPException(404, "Depo bulunamadı")
    sutunlar, rows = satirlar(session, warehouse_id, ad)
    return Response(
        csv_yaz(sutunlar, rows, ayraclar[ayrac]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{ad}-{warehouse_id}.csv"'},
    )


@router.post("/stock/import")
async def import_stock(
    warehouse_id: int,
    request: Request,
    file: UploadFile = File(...),
    replace: bool = True,
    admin: Principal = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict:
    """WMS'ten beklenen stok: CSV sütunları location_code, code[, quantity][, description].

    replace=True: bu depodaki mevcut beklenen stok silinip dosyadakiyle değiştirilir.
    """
    if session.get(Warehouse, warehouse_id) is None:
        raise HTTPException(404, "Depo bulunamadı")
    try:
        text = (await file.read()).decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise HTTPException(400, "Dosya UTF-8 değil (Excel'de “CSV UTF-8” olarak kaydedin)") from e
    sample = text[:2048]
    delim = ";" if sample.count(";") > sample.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delim)
    # WMS'lerin yaygın başlık adları da tanınır (sku, barcode, bin, qty…): bkz. veri_bicimleri.
    if reader.fieldnames:
        reader.fieldnames = [baslik_cevir(f) or "" for f in reader.fieldnames]
    need = {"location_code", "code"}
    if not reader.fieldnames or not need <= set(reader.fieldnames):
        raise HTTPException(
            400,
            "CSV başlıkları en az göz ve koli kodunu içermeli (location_code ve code; "
            "sku, barcode, bin, location gibi karşılıkları da olur)",
        )

    locs = {
        code: lid
        for code, lid in session.execute(
            select(Location.code, Location.id).join(Rack).where(Rack.warehouse_id == warehouse_id)
        )
    }
    if replace:
        session.execute(
            delete(ExpectedItem).where(ExpectedItem.location_id.in_(list(locs.values())))
        )

    added, unknown = 0, set()
    seen: set[tuple[int, str]] = set()
    for row in reader:
        lid = locs.get((row.get("location_code") or "").strip())
        code = (row.get("code") or "").strip()
        if lid is None:
            unknown.add(row.get("location_code"))
            continue
        if not code or (lid, code) in seen:
            continue
        seen.add((lid, code))
        session.add(
            ExpectedItem(
                location_id=lid,
                code=code,
                quantity=_quantity(row.get("quantity")),
                description=(row.get("description") or None),
                source="csv",
            )
        )
        added += 1
    session.commit()
    broker.publish(warehouse_id, {"type": "twin_changed"})
    broker.event(warehouse_id, f"Beklenen stok içe aktarıldı: {added} kayıt")
    audit(
        admin.username,
        "stock.imported",
        str(warehouse_id),
        {
            "added": added,
            "replace": replace,
            "unknown_locations": len(unknown),
            "file": file.filename,
        },
        client_ip(request),
    )
    rt = get_runtime()
    if rt is not None and rt.simulated and rt.warehouse_id == warehouse_id:
        rt.restart()  # sanal dünyanın koli içeriği stok kaydından kurulur
    return {"added": added, "unknown_locations": sorted(x for x in unknown if x)}


def _quantity(value: str | None) -> int:
    try:
        return max(1, int(float((value or "1").replace(",", "."))))
    except ValueError:
        return 1
