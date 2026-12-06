"""Tarama raporu: turdan sonra eksik, fazla ve yanlış yerdeki kolilerin tek sayfalık özeti.

Arayüz bunu yazdırılabilir sayfa olarak çizer; tarayıcının "PDF olarak kaydet"iyle PDF olur
(Türkçe harfler ve seçilebilir metin için sunucuda PDF kütüphanesi gerekmez).

Yanlış yer: bir gözde beklenmeyen kod, stok kaydında başka bir gözde bekleniyorsa. O göz bu
taramada okunduysa ve kod orada eksik çıktıysa eksik listesinde "şurada bulundu" diye eşlenir.
Stokta hiç olmayan kod "kayıt dışı" sayılır. Koli kodu biçimine uymayan kodlar (kargo barkodu
vb.) bunlara girmez, "yok sayılan" diye ayrı listelenir.

KL numarası ürünü gösterir (K-026): aynı koddan bir gözde birden çok koli olabilir. Rapor her
ürün için taranan gözlerde sayılan ve stokta beklenen koli adedini, gözde adedi tutmayanları da
"adet farkı" diye verir.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (
    ExpectedItem,
    Location,
    Mission,
    Observation,
    ObservationStatus,
    ReviewStatus,
    Scan,
    Warehouse,
)
from .inventory import iso, scan_counts, scan_dict


def build_report(session: Session, scan: Scan) -> dict:
    rows = session.execute(
        select(Location.code, Observation)
        .join(Location, Observation.location_id == Location.id)
        .where(Observation.scan_id == scan.id)
        .order_by(Location.code)
    ).all()
    # Beklenmeyen kodların stokta nerede beklendiği (tek sorguda).
    stray = {c for _, o in rows for c in o.unexpected}
    home: dict[str, list[str]] = {}
    if stray:
        for code, loc in session.execute(
            select(ExpectedItem.code, Location.code)
            .join(Location, ExpectedItem.location_id == Location.id)
            .where(ExpectedItem.code.in_(stray))
            .order_by(Location.code)
        ):
            home.setdefault(code, []).append(loc)

    # Taranan gözlerde stokta beklenen adetler
    qty: dict[str, int] = {}
    loc_ids = [o.location_id for _, o in rows]
    if loc_ids:
        for code, n in session.execute(
            select(ExpectedItem.code, ExpectedItem.quantity).where(
                ExpectedItem.location_id.in_(loc_ids)
            )
        ):
            qty[code] = qty.get(code, 0) + (n or 1)
    seen: dict[str, int] = {}
    count_diffs = []
    for loc, o in rows:
        for c, n in (o.counts or {c: 1 for c in o.codes}).items():
            seen[c] = seen.get(c, 0) + n
        count_diffs += [{"location": loc, **d} for d in o.count_diff or []]
    products = [
        {"code": c, "seen": seen.get(c, 0), "expected": qty.get(c, 0)}
        for c in sorted(set(seen) | set(qty))
    ]

    misplaced, unregistered, unreadable, ignored = [], [], [], []
    found_at: dict[tuple[str, str], str] = {}  # (kod, olması gereken göz) → bulunduğu göz
    for loc, o in rows:
        for c in o.unexpected:
            should = [h for h in home.get(c, []) if h != loc]
            if should:
                misplaced.append({"code": c, "location": loc, "should_be": should})
                for h in should:
                    found_at[(c, h)] = loc
            else:
                unregistered.append({"code": c, "location": loc})
        ignored += [{"code": c, "location": loc} for c in o.ignored or []]
        if o.status == ObservationStatus.UNREADABLE:
            unreadable.append({"location": loc, "reason": o.reason, "box_count": o.box_count})
    missing = [
        {"code": c, "location": loc, "found_at": found_at.get((c, loc))}
        for loc, o in rows
        for c in o.missing
    ]

    wh = session.get(Warehouse, scan.warehouse_id)
    mission = session.scalar(select(Mission).where(Mission.scan_id == scan.id))
    res = (mission.result or {}) if mission else {}
    met = res.get("metrics") or {}
    return {
        "scan": scan_dict(scan, scan_counts(session, scan.id)),
        "warehouse": wh.name if wh else None,
        "mission": {
            "id": mission.id,
            "kind": mission.kind,
            "status": mission.status,
            "message": mission.message,
            "created_by": mission.created_by,
            "started_at": iso(mission.started_at),
            "finished_at": iso(mission.finished_at),
            "duration_s": met.get("duration_s"),
            "distance_m": met.get("distance_m"),
            "read_rate": met.get("read_rate"),
            "home_ok": (res.get("home") or {}).get("ok"),
        }
        if mission
        else None,
        "locations": len(rows),
        "boxes_read": sum(seen.values()),
        "boxes_expected": sum(qty.values()),
        "products": products,
        "count_diffs": count_diffs,
        "missing": missing,
        "misplaced": misplaced,
        "unregistered": unregistered,
        "unreadable": unreadable,
        "ignored": ignored,
        "pending_review": sum(
            1
            for _, o in rows
            if o.status in (ObservationStatus.CONFLICT, ObservationStatus.UNREADABLE)
            and o.review_status == ReviewStatus.PENDING
        ),
    }
