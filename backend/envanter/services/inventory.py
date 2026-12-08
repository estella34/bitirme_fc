"""Tarama hattı: görüntüyü kaydet → kodları çöz → gözün mutabakatını güncelle → yayınla."""

from __future__ import annotations

import io
import secrets
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageOps
from sqlalchemy import exists, select
from sqlalchemy.orm import Session, selectinload

from ..config import get_settings
from ..db import SessionLocal
from ..models import (
    Capture,
    CodeRead,
    ExpectedItem,
    Location,
    Observation,
    ObservationStatus,
    Rack,
    Scan,
    ScanMode,
    ScanStatus,
)
from .decoder import DecodedCode, DecodeOutcome, decode_image
from .izdusum import adet_say, merkez
from .live import broker
from .reconcile import Verdict, reconcile
from .settings_store import store

STATUS_TR = {
    ObservationStatus.VERIFIED: "doğrulandı",
    ObservationStatus.OBSERVED: "okundu",
    ObservationStatus.UNREADABLE: "okunamadı",
    ObservationStatus.EMPTY: "boş",
    ObservationStatus.CONFLICT: "çelişki",
}


def new_scan_id() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("S%y%m%d-%H%M%S-") + secrets.token_hex(
        2
    )


def iso(dt: datetime | None) -> str | None:
    """SQLite saat dilimini saklamaz; okunan saf zamanlar UTC kabul edilir."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def media_url(rel: str | None) -> str | None:
    return f"/media/{rel}" if rel else None


# --- serileştirme ----------------------------------------------------------


def location_state(
    loc: Location,
    obs: Observation | None,
    expected: list[str],
    quantities: dict[str, int] | None = None,
) -> dict:
    if quantities is None and "expected_items" in loc.__dict__:  # yüklüyse sorgu açmaz
        quantities = {e.code: e.quantity or 1 for e in loc.expected_items}
    return {
        "id": loc.id,
        "code": loc.code,
        "rack_id": loc.rack_id,
        "level": loc.level,
        "position": loc.position,
        "expected": expected,
        "status": obs.status if obs else None,
        "reason": obs.reason if obs else None,
        "codes": obs.codes if obs else [],
        "missing": obs.missing if obs else [],
        "unexpected": obs.unexpected if obs else [],
        "ignored": (obs.ignored or []) if obs else [],
        # Koddan sayılan ve beklenen koli adedi (KL numarası ürünü gösterir, K-026)
        "counts": (obs.counts or {c: 1 for c in obs.codes}) if obs else {},
        "expected_qty": quantities or {c: 1 for c in expected},
        "count_diff": (obs.count_diff or []) if obs else [],
        "box_count": obs.box_count if obs else None,
        "review_status": obs.review_status if obs else None,
        "observation_id": obs.id if obs else None,
        "scan_id": obs.scan_id if obs else None,
        "updated_at": iso(obs.updated_at) if obs else None,
    }


def capture_dict(c: Capture, location_code: str | None = None) -> dict:
    return {
        "id": c.id,
        "scan_id": c.scan_id,
        "location_id": c.location_id,
        "location_code": location_code,
        "camera_id": c.camera_id,
        "vertical_position_mm": c.vertical_position_mm,
        "image_url": media_url(c.image_path),
        "thumb_url": media_url(c.thumb_path),
        "width": c.width,
        "height": c.height,
        "sharpness": round(c.sharpness or 0, 1),
        "decode_ms": round(c.decode_ms or 0, 1),
        "location_source": c.location_source,
        "captured_at": iso(c.captured_at),
        "reads": [
            {
                "text": r.text,
                "symbology": r.symbology,
                "method": r.method,
                "confidence": r.confidence,
                "polygon": r.polygon,
            }
            for r in c.reads
        ],
    }


def scan_dict(s: Scan, counts: dict[str, int] | None = None) -> dict:
    return {
        "id": s.id,
        "warehouse_id": s.warehouse_id,
        "status": s.status,
        "mode": s.mode,
        "note": s.note,
        "started_at": iso(s.started_at),
        "finished_at": iso(s.finished_at),
        "counts": counts or {},
    }


# --- yardımcılar -----------------------------------------------------------


def warehouse_has_stock(session: Session, warehouse_id: int) -> bool:
    """Depo için stok listesi içe aktarıldıysa, listede olmayan göz 'boş olmalı' sayılır."""
    q = (
        select(ExpectedItem.id)
        .join(Location, ExpectedItem.location_id == Location.id)
        .join(Rack, Location.rack_id == Rack.id)
        .where(Rack.warehouse_id == warehouse_id)
        .limit(1)
    )
    return session.execute(select(exists(q))).scalar_one()


def expected_codes(loc: Location) -> list[str]:
    return sorted(e.code for e in loc.expected_items)


def start_scan(
    session: Session, warehouse_id: int, mode: ScanMode, note: str | None = None
) -> Scan:
    scan = Scan(id=new_scan_id(), warehouse_id=warehouse_id, mode=mode, note=note)
    session.add(scan)
    session.commit()
    broker.publish(warehouse_id, {"type": "scan", "scan": scan_dict(scan)})
    broker.event(warehouse_id, f"Tarama başladı: {scan.id}")
    return scan


def finish_scan(session: Session, scan: Scan, status: ScanStatus = ScanStatus.COMPLETED) -> Scan:
    scan.status = status
    scan.finished_at = datetime.now(timezone.utc)
    session.commit()
    counts = scan_counts(session, scan.id)
    broker.publish(scan.warehouse_id, {"type": "scan", "scan": scan_dict(scan, counts)})
    issues = counts.get("conflict", 0) + counts.get("unreadable", 0)
    level = "warn" if issues else "ok"
    broker.event(scan.warehouse_id, f"Tarama bitti: {scan.id} · {issues} sorunlu göz", level)
    return scan


def scan_counts(session: Session, scan_id: str) -> dict[str, int]:
    rows = session.execute(select(Observation.status).where(Observation.scan_id == scan_id))
    counts: dict[str, int] = {}
    for (st,) in rows:
        counts[st] = counts.get(st, 0) + 1
    return counts


# --- görüntü kaydı ---------------------------------------------------------


def _store_image(scan_id: str, data: bytes) -> tuple[str, str, Image.Image]:
    s = get_settings()
    img = Image.open(io.BytesIO(data))
    # Biçim döndürmeden önce okunur: `exif_transpose` kopya verir, kopyanın biçimi yoktur. Önceden
    # sonra okunuyordu; her JPEG kare 16 MP PNG olarak yeniden sıkıştırılıyordu (Jetson'da çekim
    # başına ~18 sn, 14 MB; 8 Aralık tam turda "kayıt" süresi).
    fmt = (img.format or "").upper()
    ext = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}.get(fmt)
    if ext:
        # Yalnız küçük resim gerekiyor: JPEG küçültülerek çözülür (tam çözmenin ~1/8'i).
        img.draft("RGB", (s.thumbnail_px * 2, s.thumbnail_px * 2))
    img.load()
    img = ImageOps.exif_transpose(img)
    folder = Path("captures") / scan_id
    (s.data_dir / folder).mkdir(parents=True, exist_ok=True)
    stem = uuid.uuid4().hex[:12]

    if ext:  # özgün baytları aynen sakla (kanıt görüntüsü yeniden sıkıştırılmasın)
        rel = folder / f"{stem}.{ext}"
        (s.data_dir / rel).write_bytes(data)
    else:
        rel = folder / f"{stem}.png"
        img.save(s.data_dir / rel)

    thumb = img.convert("RGB")
    thumb.thumbnail((s.thumbnail_px, s.thumbnail_px))
    thumb_rel = folder / f"{stem}.thumb.jpg"
    thumb.save(s.data_dir / thumb_rel, quality=82)
    return rel.as_posix(), thumb_rel.as_posix(), img


# --- ana giriş noktası -----------------------------------------------------


@dataclass
class Assignment:
    """Bir karedeki kodların bir raf gözüne bağlanması (bkz. services/association.py)."""

    location_code: str | None  # None: göz belirlenemedi (konumsuz okuma)
    codes: list[DecodedCode] = field(default_factory=list)
    label: DecodedCode | None = None  # karede görülen raf adres etiketi
    box_count: int | None = None
    # Göz nereden bulundu (bkz. Capture.location_source): "explicit" | "label" | "stock"
    source: str | None = None
    # Koli kodu biçimine uymayan kodlar (kargo barkodu vb.): kanıt olarak saklanır, sayılmaz
    ignored: list[DecodedCode] = field(default_factory=list)
    # Kodun raf yüzünde düştüğü yer (along, height; m), id(kod) → nokta. İzdüşümle bağlanan
    # okumalarda dolu; aynı koli iki karede görülünce bir kez sayılsın diye saklanır.
    points: dict[int, tuple[float, float]] = field(default_factory=dict)


# Bu kaynaklardan bağlanan okuma kolinin yerini gerçekten gösterir; "stock" göstermez.
# "pose": robotun yeri ve kameranın geometrisiyle görüntüdeki yerinden bulundu (izdüşüm).
TRUSTED_SOURCES = ("explicit", "label", "pose")


LABEL_METHOD = "LOC"  # adres etiketi okuması: kanıtta görünür, mutabakata girmez
IGNORED_METHOD = "IGN"  # koli kodu biçimine uymayan okuma: kanıtta görünür, mutabakata girmez
NOT_ITEM = (LABEL_METHOD, IGNORED_METHOD)


def ingest_frame(
    scan_id: str,
    image_bytes: bytes,
    outcome: DecodeOutcome,
    assignments: list[Assignment],
    *,
    camera_id: str = "cam0",
    vertical_position_mm: float | None = None,
) -> list[dict]:
    """Çözülmüş bir kareyi kaydeder. Kare birden çok gözü içeriyorsa görüntü bir kez
    saklanır, her göz için ayrı `Capture` satırı aynı dosyayı gösterir."""
    with SessionLocal() as session:
        scan = session.get(Scan, scan_id)
        if scan is None:
            raise LookupError(f"Tarama bulunamadı: {scan_id}")

        locs: list[Location | None] = []
        for a in assignments:
            loc = None
            if a.location_code:
                loc = session.scalar(
                    select(Location)
                    .where(Location.code == a.location_code)
                    .options(selectinload(Location.expected_items))
                )
                if loc is None:
                    raise LookupError(f"Raf gözü bulunamadı: {a.location_code}")
            locs.append(loc)

        rel, thumb_rel, _ = _store_image(scan_id, image_bytes)
        rows: list[tuple[Capture, Location | None, dict | None]] = []
        for a, loc in zip(assignments, locs, strict=True):
            cap = Capture(
                scan_id=scan_id,
                location_id=loc.id if loc else None,
                camera_id=camera_id,
                vertical_position_mm=vertical_position_mm,
                image_path=rel,
                thumb_path=thumb_rel,
                width=outcome.width,
                height=outcome.height,
                sharpness=outcome.sharpness,
                decode_ms=outcome.elapsed_ms,
                location_source=a.source if loc is not None else None,
            )
            reads = [(c, c.method) for c in a.codes]
            if a.label is not None:
                reads.append((a.label, LABEL_METHOD))
            reads += [(c, IGNORED_METHOD) for c in a.ignored]
            cap.reads = [
                CodeRead(
                    text=c.text,
                    symbology=c.symbology,
                    method=method,
                    confidence=c.confidence,
                    polygon=c.polygon,
                    along_m=a.points.get(id(c), (None, None))[0],
                    height_m=a.points.get(id(c), (None, None))[1],
                )
                for c, method in reads
            ]
            session.add(cap)
            session.flush()
            state = (
                _update_observation(session, scan, loc, a.box_count) if loc is not None else None
            )
            rows.append((cap, loc, state))
        session.commit()
        results = [
            {"capture": capture_dict(cap, loc.code if loc else None), "location": state}
            for cap, loc, state in rows
        ]
        wid = scan.warehouse_id

    for res in results:
        broker.publish(wid, {"type": "capture", "capture": res["capture"]})
        state = res["location"]
        if state is not None:
            broker.publish(wid, {"type": "location", "location": state})
            st = state["status"]
            level = {"conflict": "error", "unreadable": "warn"}.get(st, "ok")
            broker.event(
                wid,
                f"{state['code']} · {STATUS_TR[ObservationStatus(st)]} — {state['reason']}",
                level,
                location_id=state["id"],
            )
    return results


def ingest_capture(
    scan_id: str,
    image_bytes: bytes,
    *,
    location_code: str | None = None,
    camera_id: str = "cam0",
    vertical_position_mm: float | None = None,
    box_count: int | None = None,
    location_source: str | None = None,
) -> dict:
    """Tek gözlük bir kamera görüntüsünü işler: kodları çözer, göze işler. İş parçacığında
    çağrılabilir (kendi oturumunu açar). Robot dışı istemciler (API yüklemesi) bunu kullanır.
    Göz verilmiş ve kaynağı belirtilmemişse operatörün bildirdiği göz sayılır ("explicit")."""
    img = Image.open(io.BytesIO(image_bytes))
    img.load()
    outcome = decode_image(
        img, fallback=get_settings().decode_fallback, formats=store.scan.barcode_formats
    )
    from .association import split_items

    kept, ignored = split_items(outcome.codes, store.scan.item_code_pattern)
    return ingest_frame(
        scan_id,
        image_bytes,
        outcome,
        [
            Assignment(
                location_code,
                kept,
                box_count=box_count,
                source=(location_source or "explicit") if location_code else None,
                ignored=ignored,
            )
        ],
        camera_id=camera_id,
        vertical_position_mm=vertical_position_mm,
    )[0]


def _distinct(centers: list[tuple[float, float]], tol: float) -> int:
    """Bir karede aynı kodun kaç ayrı yerde görüldüğü (piksel; aynı yerdeki çift okuma bir)."""
    kept: list[tuple[float, float]] = []
    for x, y in centers:
        if all(abs(x - kx) > tol or abs(y - ky) > tol for kx, ky in kept):
            kept.append((x, y))
    return len(kept)


def count_boxes(caps: list[Capture], same_m: float) -> dict[str, int]:
    """Gözde her koddan kaç koli var (KL numarası ürünü gösterir, K-026).

    Raf yüzündeki yeri bilinen okumalar kümelenir: aynı koli iki karede aynı noktaya düşer, bir
    sayılır; aynı ürünün iki kolisi ayrı noktalardadır. Yeri bilinmeyen okumalarda her karede
    görülen ayrı yer sayısının en büyüğü alınır (bkz. izdusum.adet_say)."""
    points: dict[str, list[tuple[float, float]]] = {}
    per_frame: dict[str, list[int]] = {}
    for c in caps:
        local: dict[str, list[tuple[float, float]]] = {}
        for r in c.reads:
            if r.method in NOT_ITEM:
                continue
            if r.along_m is not None and r.height_m is not None:
                points.setdefault(r.text, []).append((r.along_m, r.height_m))
            else:
                local.setdefault(r.text, []).append(merkez(r.polygon))
        tol = 0.03 * max(c.width or 0, c.height or 0, 1)
        for text, centers in local.items():
            per_frame.setdefault(text, []).append(_distinct(centers, tol))
    return {
        t: adet_say(points.get(t, []), per_frame.get(t, []), same_m)
        for t in sorted(set(points) | set(per_frame))
    }


def _update_observation(session: Session, scan: Scan, loc: Location, box_count: int | None) -> dict:
    # Aynı taramada aynı göze ait bütün görüntülerin (kameralar, tekrarlar) kodları birleştirilir.
    caps = session.scalars(
        select(Capture)
        .where(Capture.scan_id == scan.id, Capture.location_id == loc.id)
        .options(selectinload(Capture.reads))
    ).all()
    codes = {r.text for c in caps for r in c.reads if r.method not in NOT_ITEM}
    counts = count_boxes(caps, store.scan.same_box_m)
    ignored = sorted({r.text for c in caps for r in c.reads if r.method == IGNORED_METHOD})

    obs = session.scalar(
        select(Observation).where(Observation.scan_id == scan.id, Observation.location_id == loc.id)
    )
    if box_count is None and obs is not None:
        box_count = obs.box_count
    elif box_count is not None and obs is not None and obs.box_count is not None:
        box_count = max(box_count, obs.box_count)

    exp_list = expected_codes(loc)
    quantities = {e.code: e.quantity or 1 for e in loc.expected_items}
    has_stock = bool(exp_list) or warehouse_has_stock(session, scan.warehouse_id)
    verdict = reconcile(
        codes,
        set(exp_list) if has_stock else None,
        box_count,
        counts=counts,
        quantities=quantities,
    )
    if verdict.status == ObservationStatus.VERIFIED:
        # Stok listesinden bu göze bağlanan kod, kolinin burada durduğunu kanıtlamaz: listede
        # yazdığı için buraya konmuştur. Her kod en az bir kez görevin bildirdiği göz ya da
        # raf etiketiyle görülmediyse sonuç "okundu" olur. (NULL: sütundan önceki kayıtlar.)
        placed = {
            r.text
            for c in caps
            if c.location_source is None or c.location_source in TRUSTED_SOURCES
            for r in c.reads
            if r.method not in NOT_ITEM
        }
        if not codes <= placed:
            verdict = Verdict(
                ObservationStatus.OBSERVED,
                "Beklenen kodlar okundu; yeri stok listesinden alındı, doğrulanmadı",
            )

    if obs is None:
        obs = Observation(scan_id=scan.id, location_id=loc.id)
        session.add(obs)
    obs.status = verdict.status
    obs.reason = verdict.reason
    obs.box_count = box_count
    obs.codes = sorted(codes)
    obs.expected = exp_list
    obs.missing = verdict.missing
    obs.unexpected = verdict.unexpected
    obs.ignored = ignored
    obs.counts = counts
    obs.count_diff = verdict.count_diff
    obs.review_status = verdict.review
    obs.review_note = None
    obs.reviewed_at = None
    obs.updated_at = datetime.now(timezone.utc)
    session.flush()
    loc.last_observation_id = obs.id
    return location_state(loc, obs, exp_list, quantities)
