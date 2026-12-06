"""Taramalar ve görüntü alımı (robot bu uçları kullanır)."""

from __future__ import annotations

import csv
import io
import shutil

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..config import get_settings
from ..db import get_session
from ..models import Capture, Location, Mission, Observation, Scan, ScanMode, ScanStatus, Warehouse
from ..robot.runtime import get_runtime
from ..schemas import ScanCreate
from ..services.audit import audit
from ..services.inventory import (
    STATUS_TR,
    capture_dict,
    finish_scan,
    ingest_capture,
    iso,
    scan_counts,
    scan_dict,
    start_scan,
)
from ..services.scan_report import build_report
from .deps import Principal, client_ip, require_admin, require_operator

router = APIRouter(tags=["tarama"])

MAX_IMAGE_BYTES = 40 * 1024 * 1024


def _scan(session: Session, scan_id: str) -> Scan:
    scan = session.get(Scan, scan_id)
    if scan is None:
        raise HTTPException(404, "Tarama bulunamadı")
    return scan


@router.get("/scans")
def list_scans(warehouse_id: int, limit: int = 50, session: Session = Depends(get_session)):
    scans = session.scalars(
        select(Scan)
        .where(Scan.warehouse_id == warehouse_id)
        .order_by(Scan.started_at.desc())
        .limit(min(limit, 500))
    ).all()
    return [scan_dict(s, scan_counts(session, s.id)) for s in scans]


@router.post("/scans", status_code=201, dependencies=[Depends(require_operator)])
def create_scan(body: ScanCreate, session: Session = Depends(get_session)) -> dict:
    if session.get(Warehouse, body.warehouse_id) is None:
        raise HTTPException(404, "Depo bulunamadı")
    scan = start_scan(session, body.warehouse_id, ScanMode(body.mode), body.note)
    return scan_dict(scan)


@router.get("/scans/{scan_id}")
def get_scan(scan_id: str, session: Session = Depends(get_session)) -> dict:
    """Tarama ayrıntısı: göz bazında sonuçlar, konumsuz okumalar ve bağlı görev."""
    scan = _scan(session, scan_id)
    rows = session.execute(
        select(Location.code, Location.id, Observation)
        .join(Location, Observation.location_id == Location.id)
        .where(Observation.scan_id == scan_id)
        .order_by(Location.code)
    ).all()
    captures = session.scalar(select(func.count(Capture.id)).where(Capture.scan_id == scan_id))
    loose = session.scalars(
        select(Capture)
        .where(Capture.scan_id == scan_id, Capture.location_id.is_(None))
        .options(selectinload(Capture.reads))
        .order_by(Capture.id.desc())
        .limit(60)
    ).all()
    mission = session.scalar(select(Mission).where(Mission.scan_id == scan_id))
    return {
        **scan_dict(scan, scan_counts(session, scan.id)),
        "captures": captures,
        "mission": {
            "id": mission.id,
            "kind": mission.kind,
            "status": mission.status,
            "message": mission.message,
            "created_by": mission.created_by,
            "result": mission.result,
        }
        if mission
        else None,
        "observations": [
            {
                "location_id": loc_id,
                "code": code,
                "status": o.status,
                "reason": o.reason,
                "codes": o.codes,
                "expected": o.expected,
                "missing": o.missing,
                "unexpected": o.unexpected,
                "ignored": o.ignored or [],
                "counts": o.counts or {c: 1 for c in o.codes},
                "count_diff": o.count_diff or [],
                "box_count": o.box_count,
                "review_status": o.review_status,
                "review_note": o.review_note,
                "reviewed_by": o.reviewed_by,
                "updated_at": iso(o.updated_at),
            }
            for code, loc_id, o in rows
        ],
        # Hiçbir göze bağlanamayan okumalar: görüntü ve kodlar saklanır, stok kaydına yazılmaz.
        "unassigned": [capture_dict(c) for c in loose],
    }


@router.get("/scans/{scan_id}/report")
def scan_report(scan_id: str, session: Session = Depends(get_session)) -> dict:
    """Yazdırılabilir tarama raporu: eksik, fazla (kayıt dışı) ve yanlış yerdeki koliler."""
    return build_report(session, _scan(session, scan_id))


@router.post("/scans/{scan_id}/finish", dependencies=[Depends(require_operator)])
def finish(scan_id: str, session: Session = Depends(get_session)) -> dict:
    scan = _scan(session, scan_id)
    if scan.status != ScanStatus.RUNNING:
        raise HTTPException(409, "Tarama zaten bitmiş")
    rt = get_runtime()
    if rt is not None and rt.missions.active_scan == scan_id:
        raise HTTPException(409, "Bu tarama çalışan göreve ait; görevi durdurun")
    finish_scan(session, scan)
    return scan_dict(scan, scan_counts(session, scan.id))


@router.delete("/scans/{scan_id}")
def delete_scan(
    scan_id: str,
    request: Request,
    admin: Principal = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict:
    """Taramayı, sonuçlarını ve kanıt görüntülerini siler (geri alınamaz)."""
    scan = _scan(session, scan_id)
    rt = get_runtime()
    if scan.status == ScanStatus.RUNNING and rt is not None and rt.missions.active_scan == scan_id:
        raise HTTPException(409, "Çalışan görevin taraması silinemez")
    session.delete(scan)
    session.commit()
    shutil.rmtree(get_settings().captures_dir / scan_id, ignore_errors=True)
    audit(admin.username, "scan.deleted", scan_id, ip=client_ip(request))
    return {"ok": True}


@router.post("/scans/{scan_id}/captures", status_code=201, dependencies=[Depends(require_operator)])
async def add_capture(
    scan_id: str,
    image: UploadFile = File(...),
    location_code: str | None = Form(None),
    camera_id: str = Form("cam0"),
    vertical_position_mm: float | None = Form(None),
    box_count: int | None = Form(None),
) -> dict:
    """Robotun her çekimde çağırdığı uç: görüntü + meta veri → kod çözme + mutabakat."""
    data = await image.read()
    if not data:
        raise HTTPException(400, "Boş görüntü")
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Görüntü çok büyük")
    try:
        return await run_in_threadpool(
            ingest_capture,
            scan_id,
            data,
            location_code=location_code or None,
            camera_id=camera_id,
            vertical_position_mm=vertical_position_mm,
            box_count=box_count,
        )
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except OSError as e:  # PIL: tanınmayan görüntü
        raise HTTPException(400, f"Görüntü okunamadı: {e}") from e


@router.get("/scans/{scan_id}/export.csv")
def export_csv(scan_id: str, session: Session = Depends(get_session)) -> StreamingResponse:
    """Tarama sonucunu Excel'de açılabilir CSV olarak indirir (UTF-8 BOM, ; ayraç)."""
    _scan(session, scan_id)
    rows = session.execute(
        select(Location.code, Observation)
        .join(Location, Observation.location_id == Location.id)
        .where(Observation.scan_id == scan_id)
        .order_by(Location.code)
    ).all()
    buf = io.StringIO()
    buf.write("﻿")
    w = csv.writer(buf, delimiter=";")
    w.writerow(
        [
            "göz",
            "durum",
            "açıklama",
            "görünen_koli",
            "okunan",
            "sayılan_adet",
            "beklenen",
            "eksik",
            "beklenmeyen",
            "yok_sayılan",
            "inceleme",
        ]
    )
    for code, o in rows:
        w.writerow(
            [
                code,
                STATUS_TR.get(o.status, o.status),
                o.reason,
                "" if o.box_count is None else o.box_count,
                " ".join(o.codes),
                " ".join(f"{c}x{n}" for c, n in sorted((o.counts or {}).items())),
                " ".join(o.expected),
                " ".join(o.missing),
                " ".join(o.unexpected),
                " ".join(o.ignored or []),
                o.review_status,
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{scan_id}.csv"'},
    )
