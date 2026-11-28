"""Depo, dijital ikiz, raf gözü ayrıntısı ve inceleme kuyruğu."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_session
from ..models import (
    Capture,
    Location,
    Observation,
    Rack,
    ReviewStatus,
    Scan,
    Warehouse,
)
from ..robot.runtime import get_runtime
from ..schemas import RackCreate, ReviewAction, WarehouseCreate
from ..services.audit import audit
from ..services.inventory import capture_dict, expected_codes, iso, location_state, scan_dict
from ..services.layout import create_rack, level_center_mm, rack_dict
from ..services.live import broker
from ..services.mapping import RESOLUTION_M, get_map_store
from ..services.settings_store import store
from .deps import Principal, client_ip, require_admin, require_operator

router = APIRouter(tags=["depo"])


def _warehouse(session: Session, warehouse_id: int) -> Warehouse:
    wh = session.get(Warehouse, warehouse_id)
    if wh is None:
        raise HTTPException(404, "Depo bulunamadı")
    return wh


def _warehouse_dict(wh: Warehouse) -> dict:
    return {
        "id": wh.id,
        "code": wh.code,
        "name": wh.name,
        "width_m": wh.width_m,
        "length_m": wh.length_m,
    }


@router.get("/warehouses")
def list_warehouses(session: Session = Depends(get_session)) -> list[dict]:
    return [_warehouse_dict(w) for w in session.scalars(select(Warehouse).order_by(Warehouse.id))]


def _robot_busy_in(warehouse_id: int) -> bool:
    rt = get_runtime()
    return rt is not None and rt.warehouse_id == warehouse_id and rt.missions.current() is not None


def _layout_changed(warehouse_id: int) -> None:
    """Depo düzeni değişti: arayüz ikizi yeniden çeksin, sanal dünya yeniden kurulsun."""
    broker.publish(warehouse_id, {"type": "twin_changed"})
    rt = get_runtime()
    if rt is not None and rt.simulated and rt.warehouse_id == warehouse_id:
        rt.restart()


@router.post("/warehouses", status_code=201)
def create_warehouse(
    body: WarehouseCreate,
    request: Request,
    admin: Principal = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict:
    if session.scalar(select(Warehouse.id).where(Warehouse.code == body.code)) is not None:
        raise HTTPException(409, "Bu depo kodu kullanılıyor")
    wh = Warehouse(**body.model_dump())
    session.add(wh)
    session.commit()
    audit(admin.username, "warehouse.created", wh.code, ip=client_ip(request))
    return _warehouse_dict(wh)


class WarehouseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    width_m: float | None = Field(default=None, gt=0, le=1000)
    length_m: float | None = Field(default=None, gt=0, le=1000)


@router.patch("/warehouses/{warehouse_id}")
def update_warehouse(
    warehouse_id: int,
    body: WarehouseUpdate,
    request: Request,
    admin: Principal = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict:
    wh = _warehouse(session, warehouse_id)
    changes = body.model_dump(exclude_none=True)
    for key, value in changes.items():
        setattr(wh, key, value)
    session.commit()
    if changes:
        audit(admin.username, "warehouse.updated", wh.code, changes, client_ip(request))
        _layout_changed(wh.id)
    return _warehouse_dict(wh)


@router.delete("/warehouses/{warehouse_id}")
def delete_warehouse(
    warehouse_id: int,
    request: Request,
    admin: Principal = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict:
    """Depoyu bütün rafları, stok kaydı ve taramalarıyla siler (geri alınamaz)."""
    wh = _warehouse(session, warehouse_id)
    if _robot_busy_in(wh.id):
        raise HTTPException(409, "Bu depoda görev sürüyor; önce durdurun")
    if session.scalar(select(func.count(Warehouse.id))) <= 1:
        raise HTTPException(409, "Son depo silinemez")
    code = wh.code
    session.delete(wh)
    session.commit()
    get_map_store().reset(warehouse_id)
    audit(admin.username, "warehouse.deleted", code, ip=client_ip(request))
    rt = get_runtime()
    if rt is not None and rt.warehouse_id == warehouse_id:
        rt.restart()
    return {"ok": True}


@router.post("/racks", status_code=201)
def add_rack(
    body: RackCreate,
    request: Request,
    admin: Principal = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict:
    wh = _warehouse(session, body.warehouse_id)
    clash = session.scalar(
        select(Rack.id).where(Rack.warehouse_id == wh.id, Rack.code == body.code)
    )
    if clash is not None:
        raise HTTPException(409, "Bu depoda aynı kodlu raf var")
    # Göz kodları (RAF-SEVİYE-POZİSYON) sistem genelinde benzersizdir.
    if session.scalar(select(Location.id).where(Location.code.like(f"{body.code}-%"))) is not None:
        raise HTTPException(409, "Bu raf kodu başka bir depoda kullanılıyor")
    data = body.model_dump(exclude={"warehouse_id", "code"})
    rack = create_rack(session, wh, body.code, **data)
    session.commit()
    audit(admin.username, "rack.created", f"{wh.code}/{rack.code}", data, client_ip(request))
    _layout_changed(wh.id)
    return rack_dict(rack)


class RackUpdate(BaseModel):
    x: float | None = None
    y: float | None = None
    yaw_deg: float | None = Field(default=None, ge=-360, le=360)
    aisle: str | None = Field(default=None, max_length=32)
    level_height_m: float | None = Field(default=None, gt=0, le=5)
    base_height_m: float | None = Field(default=None, ge=0, le=20)
    # Etiket bölgesi: ikisi de verilirse yazılır; ikisi de -1 ise silinir (rafın tamamı).
    label_min_m: float | None = Field(default=None, ge=-1, le=25)
    label_max_m: float | None = Field(default=None, ge=-1, le=25)


def _rack(session: Session, rack_id: int) -> Rack:
    rack = session.get(Rack, rack_id)
    if rack is None:
        raise HTTPException(404, "Raf bulunamadı")
    return rack


@router.patch("/racks/{rack_id}")
def update_rack(
    rack_id: int,
    body: RackUpdate,
    request: Request,
    admin: Principal = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict:
    """Rafın konumunu düzeltir. Göz sayısı değişecekse raf silinip yeniden eklenir."""
    rack = _rack(session, rack_id)
    changes = body.model_dump(exclude_none=True)
    lo, hi = changes.get("label_min_m"), changes.get("label_max_m")
    if (lo is None) != (hi is None):
        raise HTTPException(422, "Etiket bölgesinin altı ve üstü birlikte verilmeli")
    if lo is not None and (lo < 0) != (hi < 0):
        raise HTTPException(422, "Etiket bölgesini silmek için ikisi de -1 olmalı")
    if lo is not None and lo >= 0 and hi <= lo:
        raise HTTPException(422, "Etiket bölgesinin üstü altından yüksek olmalı")
    for key, value in changes.items():
        setattr(rack, key, None if key.startswith("label_") and value < 0 else value)
    if "level_height_m" in changes or "base_height_m" in changes:
        for loc in rack.locations:
            loc.camera_height_mm = level_center_mm(rack, loc.level)
    session.commit()
    if changes:
        audit(admin.username, "rack.updated", rack.code, changes, client_ip(request))
        _layout_changed(rack.warehouse_id)
    return rack_dict(rack)


@router.delete("/racks/{rack_id}")
def delete_rack(
    rack_id: int,
    request: Request,
    admin: Principal = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict:
    rack = _rack(session, rack_id)
    if _robot_busy_in(rack.warehouse_id):
        raise HTTPException(409, "Bu depoda görev sürüyor; önce durdurun")
    wid, code = rack.warehouse_id, rack.code
    session.delete(rack)
    session.commit()
    audit(admin.username, "rack.deleted", code, ip=client_ip(request))
    _layout_changed(wid)
    return {"ok": True}


@router.get("/warehouses/{warehouse_id}/coverage")
def coverage(warehouse_id: int, session: Session = Depends(get_session)) -> dict:
    """Kapsama planı: her rafta hangi katı hangi kamera görüyor, direk nerelerde durmalı."""
    from ..services.kapsama import depo_kapsama

    wh = _warehouse(session, warehouse_id)
    racks = session.scalars(
        select(Rack).where(Rack.warehouse_id == wh.id).order_by(Rack.code)
    ).all()
    return depo_kapsama(racks)


@router.get("/warehouses/{warehouse_id}/twin")
def twin(warehouse_id: int, session: Session = Depends(get_session)) -> dict:
    """Dijital ikizin bütün statik + son durum verisi (raflar, gözler, beklenen ve okunan)."""
    wh = _warehouse(session, warehouse_id)
    racks = session.scalars(
        select(Rack)
        .where(Rack.warehouse_id == wh.id)
        .options(
            selectinload(Rack.locations).selectinload(Location.expected_items),
            selectinload(Rack.locations).selectinload(Location.last_observation),
        )
        .order_by(Rack.code)
    ).all()
    robot = get_map_store().robot(wh.id)
    return {
        "warehouse": _warehouse_dict(wh),
        "racks": [
            {
                **rack_dict(r),
                "locations": [
                    location_state(loc, loc.last_observation, expected_codes(loc))
                    for loc in r.locations
                ],
            }
            for r in racks
        ],
        "robot": robot.as_dict(),
        "trail": [list(p) for p in robot.trail],
        # 3B robot modelinin kameraları doğru yükseklikte çizmesi için.
        "cameras": [
            {"id": n.id, "name": n.name, "height_mm": n.height_mm, "side": n.side}
            for n in store.cameras.nodes
            if n.enabled
        ],
    }


MAP_SEND_MAX = 300_000  # arayüz en çok 800 bin hücre tutar; canlı eklemelere yer kalsın


def _map_json(warehouse_id: int) -> bytes:
    cells = get_map_store().cells(warehouse_id, limit=MAP_SEND_MAX)
    return json.dumps({"resolution": RESOLUTION_M, "cells": cells.ravel().tolist()}).encode()


@router.get("/warehouses/{warehouse_id}/map")
async def lidar_map(warehouse_id: int) -> Response:
    """Birikmiş LiDAR haritası: voksel indeksleri [ix, iy, iz, ...] düz liste.

    Çok büyük harita eşit aralıkla seyreltilir ve JSON iş parçacığında hazırlanır: 2 milyon
    hücrelik harita önceden her sayfa açılışında sunucuyu ~5 sn donduruyordu (22 Kasım)."""
    body = await run_in_threadpool(_map_json, warehouse_id)
    return Response(body, media_type="application/json")


@router.post("/warehouses/{warehouse_id}/map/reset")
def reset_map(
    warehouse_id: int,
    request: Request,
    principal: Principal = Depends(require_operator),
    session: Session = Depends(get_session),
) -> dict:
    """Birikmiş LiDAR haritasını ve robot izini siler (konum kaydığında temiz başlamak için)."""
    _warehouse(session, warehouse_id)
    get_map_store().reset_map(warehouse_id)
    broker.publish(warehouse_id, {"type": "map_reset"})
    audit(principal.username, "map.reset", str(warehouse_id), ip=client_ip(request))
    return {"ok": True}


@router.get("/warehouses/{warehouse_id}/summary")
def summary(warehouse_id: int, session: Session = Depends(get_session)) -> dict:
    _warehouse(session, warehouse_id)
    total = session.scalar(
        select(func.count(Location.id)).join(Rack).where(Rack.warehouse_id == warehouse_id)
    )
    rows = session.execute(
        select(Observation.status, func.count())
        .join(Location, Location.last_observation_id == Observation.id)
        .join(Rack, Location.rack_id == Rack.id)
        .where(Rack.warehouse_id == warehouse_id)
        .group_by(Observation.status)
    ).all()
    by_status = {st: n for st, n in rows}
    pending = session.scalar(
        select(func.count(Observation.id))
        .join(Location, Location.last_observation_id == Observation.id)
        .join(Rack, Location.rack_id == Rack.id)
        .where(Rack.warehouse_id == warehouse_id, Observation.review_status == ReviewStatus.PENDING)
    )
    last = session.scalar(
        select(Scan).where(Scan.warehouse_id == warehouse_id).order_by(Scan.started_at.desc())
    )
    scanned = sum(by_status.values())
    return {
        "locations": total,
        "scanned": scanned,
        "by_status": by_status,
        "pending_review": pending,
        "verified_ratio": round(by_status.get("verified", 0) / scanned, 4) if scanned else None,
        "last_scan": scan_dict(last) if last else None,
    }


@router.get("/locations/{location_id}")
def location_detail(location_id: int, session: Session = Depends(get_session)) -> dict:
    loc = session.scalar(
        select(Location)
        .where(Location.id == location_id)
        .options(
            selectinload(Location.expected_items),
            selectinload(Location.last_observation),
            selectinload(Location.rack),
        )
    )
    if loc is None:
        raise HTTPException(404, "Raf gözü bulunamadı")
    obs = loc.last_observation
    captures = []
    if obs is not None:
        captures = [
            capture_dict(c, loc.code)
            for c in session.scalars(
                select(Capture)
                .where(Capture.scan_id == obs.scan_id, Capture.location_id == loc.id)
                .options(selectinload(Capture.reads))
                .order_by(Capture.id.desc())
            )
        ]
    history = session.execute(
        select(Observation.scan_id, Observation.status, Observation.updated_at)
        .where(Observation.location_id == loc.id)
        .order_by(Observation.updated_at.desc())
        .limit(10)
    ).all()
    return {
        **location_state(loc, obs, expected_codes(loc)),
        "rack_code": loc.rack.code,
        "camera_height_mm": loc.camera_height_mm,
        "expected_items": [
            {"code": e.code, "description": e.description, "quantity": e.quantity}
            for e in sorted(loc.expected_items, key=lambda e: e.code)
        ],
        "review_note": obs.review_note if obs else None,
        "reviewed_by": obs.reviewed_by if obs else None,
        "reviewed_at": iso(obs.reviewed_at) if obs else None,
        "captures": captures,
        "history": [{"scan_id": s, "status": st, "updated_at": iso(t)} for s, st, t in history],
    }


@router.get("/review")
def review_queue(warehouse_id: int, session: Session = Depends(get_session)) -> list[dict]:
    """Manuel kontrol bekleyen gözler (her gözün en son sonucu)."""
    rows = session.execute(
        select(Location, Observation)
        .join(Observation, Location.last_observation_id == Observation.id)
        .join(Rack, Location.rack_id == Rack.id)
        .where(Rack.warehouse_id == warehouse_id, Observation.review_status == ReviewStatus.PENDING)
        .options(selectinload(Location.expected_items))
        .order_by(Observation.status, Location.code)
    ).all()
    out = []
    for loc, obs in rows:
        cap = session.scalar(
            select(Capture)
            .where(Capture.scan_id == obs.scan_id, Capture.location_id == loc.id)
            .order_by(Capture.id.desc())
        )
        out.append(
            {
                **location_state(loc, obs, expected_codes(loc)),
                "thumb_url": f"/media/{cap.thumb_path}" if cap else None,
            }
        )
    return out


@router.post("/observations/{observation_id}/review")
def review(
    observation_id: int,
    body: ReviewAction,
    request: Request,
    principal: Principal = Depends(require_operator),
    session: Session = Depends(get_session),
) -> dict:
    obs = session.get(Observation, observation_id)
    if obs is None:
        raise HTTPException(404, "Gözlem bulunamadı")
    obs.review_status = (
        ReviewStatus.APPROVED if body.action == "approve" else ReviewStatus.CORRECTED
    )
    obs.review_note = body.note
    obs.reviewed_at = datetime.now(timezone.utc)
    obs.reviewed_by = principal.username
    session.commit()
    loc = session.scalar(
        select(Location)
        .where(Location.id == obs.location_id)
        .options(selectinload(Location.expected_items), selectinload(Location.rack))
    )
    state = location_state(loc, obs, expected_codes(loc))
    broker.publish(loc.rack.warehouse_id, {"type": "location", "location": state})
    verb = "onaylandı" if body.action == "approve" else "düzeltildi olarak işaretlendi"
    broker.event(
        loc.rack.warehouse_id, f"{loc.code} {verb} ({principal.username})", "ok", location_id=loc.id
    )
    audit(
        principal.username,
        f"review.{body.action}",
        loc.code,
        {"scan_id": obs.scan_id, "status": obs.status, "note": body.note},
        client_ip(request),
    )
    return state
