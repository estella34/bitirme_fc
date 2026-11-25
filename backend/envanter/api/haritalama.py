"""Haritalama: elle sürerken LiDAR'la harita çıkarma, canlı görüntü, kayıtlı haritalar."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from ..robot.haritaci import Haritaci, HaritaError
from ..services.audit import audit
from .deps import Principal, client_ip, require_operator
from .robot import runtime

router = APIRouter(prefix="/mapping", tags=["haritalama"])


def haritaci() -> Haritaci:
    return runtime().haritaci


class StartIn(BaseModel):
    source: Literal["lidar", "birlikte", "enkoder"] = "birlikte"
    name: str = Field("", max_length=48)


class NameIn(BaseModel):
    name: str = Field("", max_length=48)


@router.get("/status")
def status(trail_from: int = 0) -> dict:
    return haritaci().status(trail_from)


@router.get("/live.png")
def live_png() -> Response:
    data = haritaci().live_png()
    if data is None:
        raise HTTPException(404, "Çizilen harita yok")
    return Response(data, media_type="image/png", headers={"Cache-Control": "no-store"})


@router.post("/start", status_code=201)
def start(body: StartIn, request: Request, who: Principal = Depends(require_operator)) -> dict:
    rt = runtime()
    if rt.lidar_xy() is None:
        raise HTTPException(409, "LiDAR verisi yok; haritalama başlatılamaz")
    try:
        rt.haritaci.start(body.source, body.name)
    except HaritaError as e:
        raise HTTPException(409, str(e)) from None
    audit(who.username, "mapping.started", None, {"source": body.source}, ip=client_ip(request))
    return rt.haritaci.status()


@router.post("/finish")
def finish(body: NameIn, request: Request, who: Principal = Depends(require_operator)) -> dict:
    h = haritaci()
    try:
        h.finish(body.name)
    except HaritaError as e:
        raise HTTPException(409, str(e)) from None
    audit(who.username, "mapping.saved", body.name or None, ip=client_ip(request))
    return h.status()


@router.post("/cancel")
def cancel(request: Request, who: Principal = Depends(require_operator)) -> dict:
    h = haritaci()
    try:
        h.cancel()
    except HaritaError as e:
        raise HTTPException(409, str(e)) from None
    audit(who.username, "mapping.cancelled", ip=client_ip(request))
    return h.status()


@router.get("/maps")
def maps() -> list[dict]:
    return haritaci().maps()


def _found(fn, *args):
    try:
        return fn(*args)
    except KeyError:
        raise HTTPException(404, "Harita bulunamadı") from None


@router.get("/maps/{map_id}")
def map_info(map_id: str) -> dict:
    return _found(haritaci().info, map_id)


@router.get("/maps/{map_id}/harita.png")
def map_png(map_id: str) -> Response:
    return Response(
        _found(haritaci().png, map_id),
        media_type="image/png",
        headers={"Cache-Control": "private, max-age=3600"},
    )


@router.get("/maps/{map_id}/harita.zip")
async def map_zip(map_id: str) -> Response:
    data = await run_in_threadpool(_found, haritaci().archive, map_id)
    return Response(
        data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="harita-{map_id}.zip"'},
    )


@router.patch("/maps/{map_id}")
def map_rename(
    map_id: str, body: NameIn, request: Request, who: Principal = Depends(require_operator)
) -> dict:
    out = _found(haritaci().rename, map_id, body.name)
    audit(who.username, "map.renamed", map_id, {"name": body.name}, ip=client_ip(request))
    return out


@router.delete("/maps/{map_id}", status_code=204)
def map_delete(map_id: str, request: Request, who: Principal = Depends(require_operator)) -> None:
    _found(haritaci().delete, map_id)
    audit(who.username, "map.deleted", map_id, ip=client_ip(request))
