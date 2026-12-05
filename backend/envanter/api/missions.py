"""Görevler: başlat, duraklat, sürdür, durdur; geçmiş."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_session
from ..models import Mission
from ..robot.deney import csv_metni
from ..robot.missions import MissionError, mission_dict
from ..robot.runtime import RobotError
from ..services.audit import audit
from .deps import Principal, client_ip, require_operator
from .robot import runtime

router = APIRouter(tags=["görev"])


class MissionParams(BaseModel):
    """Göreve özgü seçenekler; verilmeyenler Ayarlar → Tarama'dan alınır."""

    side: Literal["left", "right"] | None = None
    # elle tarama
    continuous: bool | None = None
    interval_s: float | None = Field(default=None, ge=0.5, le=120)
    # koridor taraması
    distance_m: float | None = Field(default=None, ge=0.3, le=3)
    step_m: float | None = Field(default=None, ge=0.1, le=3)
    max_length_m: float | None = Field(default=None, gt=0.5, le=500)
    # tam tur
    reset: bool | None = None
    scenario_seed: int | None = Field(default=None, ge=0, le=10_000)
    racks: list[str] | None = Field(default=None, max_length=200)  # yalnız bu raflar
    location: str | None = Field(default=None, max_length=64)  # yalnız bu göz: "A01-2-3"
    # hız ölçümü
    speeds: list[float] | None = Field(default=None, max_length=12)
    spacing_m: float | None = Field(default=None, ge=0.4, le=5)
    save: bool | None = None


class MissionCreate(BaseModel):
    kind: Literal["manual", "aisle", "tour", "speed"]
    params: MissionParams = MissionParams()


@router.get("/missions")
def list_missions(
    warehouse_id: int, limit: int = 50, session: Session = Depends(get_session)
) -> list[dict]:
    rows = session.scalars(
        select(Mission)
        .where(Mission.warehouse_id == warehouse_id)
        .order_by(Mission.started_at.desc())
        .limit(max(1, min(limit, 300)))
    )
    return [mission_dict(m) for m in rows]


@router.get("/missions/metrics.csv")
def missions_csv(
    warehouse_id: int, limit: int = 300, session: Session = Depends(get_session)
) -> Response:
    """Deney kaydı: görevlerin ölçütleri ve koşulları, görev başına bir satır (en yeni üstte)."""
    rows = session.scalars(
        select(Mission)
        .where(Mission.warehouse_id == warehouse_id)
        .order_by(Mission.started_at.desc())
        .limit(max(1, min(limit, 1000)))
    )
    text = csv_metni([mission_dict(m) for m in rows])
    return Response(
        text.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="deney_kaydi.csv"'},
    )


class MissionNote(BaseModel):
    note: str = Field(max_length=500)


@router.post("/missions/{mission_id}/note")
def set_mission_note(
    mission_id: str,
    body: MissionNote,
    principal: Principal = Depends(require_operator),
    session: Session = Depends(get_session),
) -> dict:
    """Deney notu ("R2 rafı, pozlama 1000 µs" gibi): CSV'de görünür."""
    m = session.get(Mission, mission_id)
    if m is None:
        raise HTTPException(404, "Görev bulunamadı")
    m.result = {**(m.result or {}), "note": body.note.strip()}
    session.commit()
    return mission_dict(m)


@router.get("/missions/current")
def current_mission() -> dict | None:
    return runtime().missions.current()


@router.post("/missions", status_code=201)
async def start_mission(
    body: MissionCreate, request: Request, principal: Principal = Depends(require_operator)
) -> dict:
    rt = runtime()
    params = body.params.model_dump(exclude_none=True)
    try:
        data = await run_in_threadpool(rt.missions.start, body.kind, params, principal.username)
    except MissionError as e:
        raise HTTPException(409, str(e)) from e
    audit(
        principal.username,
        "mission.started",
        data["id"],
        {"kind": body.kind, **params},
        client_ip(request),
    )
    return data


@router.post("/missions/current/{action}")
async def control_mission(
    action: Literal["stop", "pause", "resume", "capture"],
    request: Request,
    principal: Principal = Depends(require_operator),
) -> dict:
    rt = runtime()
    current = rt.missions.current()
    if current is None:
        raise HTTPException(409, "Çalışan görev yok")
    try:
        if action == "stop":
            await run_in_threadpool(rt.missions.stop, principal.username)
            audit(principal.username, "mission.stopped", current["id"], ip=client_ip(request))
        elif action == "pause":
            await run_in_threadpool(rt.missions.pause, f"{principal.username} duraklattı")
        elif action == "resume":
            await run_in_threadpool(rt.missions.resume)
        elif not rt.missions.request_capture():
            raise HTTPException(409, "“Şimdi çek” yalnız elle taramada kullanılır")
    except (MissionError, RobotError) as e:
        raise HTTPException(409, str(e)) from e
    return {"current": rt.missions.current(), "last": rt.missions.last(current["id"])}
