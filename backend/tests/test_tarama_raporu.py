"""Tarama raporu: eksik, kayıt dışı ve yanlış yerdeki koliler doğru ayrılır."""

from sqlalchemy import select

from envanter.db import SessionLocal, init_db
from envanter.models import (
    Location,
    Observation,
    ObservationStatus,
    ReviewStatus,
    Scan,
    ScanMode,
)
from envanter.services.demo import ensure_demo_world
from envanter.services.inventory import start_scan
from envanter.services.scan_report import build_report


def _exp(loc: Location) -> list[str]:
    return sorted(e.code for e in loc.expected_items)


def _scan_with_anomalies() -> tuple[str, str, str, str, str]:
    init_db()
    wid = ensure_demo_world()
    with SessionLocal() as s:
        locs = s.scalars(
            select(Location).where(Location.expected_items.any()).order_by(Location.code).limit(3)
        ).all()
        a, b, c = locs
        moved = _exp(a)[0]
        scan = start_scan(s, wid, ScanMode.MANUAL, "rapor testi")
        # a: bir koli eksik (b'ye taşınmış)
        s.add(
            Observation(
                scan_id=scan.id,
                location_id=a.id,
                status=ObservationStatus.CONFLICT,
                codes=[x for x in _exp(a) if x != moved],
                expected=_exp(a),
                missing=[moved],
                review_status=ReviewStatus.PENDING,
            )
        )
        # b: a'nın kolisi + kayıt dışı bir koli
        s.add(
            Observation(
                scan_id=scan.id,
                location_id=b.id,
                status=ObservationStatus.CONFLICT,
                codes=[*_exp(b), moved, "KL-999123"],
                expected=_exp(b),
                unexpected=[moved, "KL-999123"],
                review_status=ReviewStatus.PENDING,
            )
        )
        # c: okunamadı
        s.add(
            Observation(
                scan_id=scan.id,
                location_id=c.id,
                status=ObservationStatus.UNREADABLE,
                reason="Etiket hasarlı",
                box_count=2,
                expected=_exp(c),
                review_status=ReviewStatus.APPROVED,
            )
        )
        s.commit()
        return scan.id, a.code, b.code, c.code, moved


def test_report_separates_missing_misplaced_and_unregistered():
    scan_id, a, b, c, moved = _scan_with_anomalies()
    with SessionLocal() as s:
        r = build_report(s, s.get(Scan, scan_id))
    assert r["locations"] == 3 and r["warehouse"]
    assert r["missing"] == [{"code": moved, "location": a, "found_at": b}]
    assert r["misplaced"] == [{"code": moved, "location": b, "should_be": [a]}]
    assert r["unregistered"] == [{"code": "KL-999123", "location": b}]
    assert r["unreadable"] == [{"location": c, "reason": "Etiket hasarlı", "box_count": 2}]
    assert r["pending_review"] == 2
    assert r["mission"] is None


def test_report_endpoint(client):
    scan_id, *_ = _scan_with_anomalies()
    res = client.get(f"/api/scans/{scan_id}/report")
    assert res.status_code == 200, res.text
    assert res.json()["scan"]["id"] == scan_id
    assert client.get("/api/scans/YOK/report").status_code == 404
