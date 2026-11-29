"""Haritalama: elle sürerken LiDAR'la harita çıkarma, canlı görüntü, kayıtlı haritalar."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from ..robot.gezgin import GezginError
from ..robot.haritaci import Haritaci, HaritaError
from ..services.audit import audit
from ..services.settings_store import store
from .deps import Principal, client_ip, require_operator
from .robot import runtime

router = APIRouter(prefix="/mapping", tags=["haritalama"])


def haritaci() -> Haritaci:
    return runtime().haritaci


def _found(fn, *args):
    try:
        return fn(*args)
    except KeyError:
        raise HTTPException(404, "Harita bulunamadı") from None


class StartIn(BaseModel):
    source: Literal["lidar", "birlikte"] = "birlikte"
    name: str = Field("", max_length=48)


class NameIn(BaseModel):
    name: str = Field("", max_length=48)


class TrackIn(BaseModel):
    # Verilmezse robot hangi haritada olduğunu kendisi bulur.
    map_id: str | None = None
    # Robotun yaklaşık yeri (x, y, yön rad). Verilmezse bütün haritada aranır.
    pose: tuple[float, float, float] | None = None


class PointIn(BaseModel):
    x: float = Field(ge=-500, le=500)
    y: float = Field(ge=-500, le=500)
    # Varınca bakılacak yön (rad, harita ekseni); verilmezse önemsiz.
    yaw: float | None = Field(default=None, ge=-7, le=7)


@router.get("/status")
def status(trail_from: int = 0) -> dict:
    rt = runtime()
    out = rt.haritaci.status(trail_from)
    out["nav"] = rt.gezgin.status()
    return out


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


@router.post("/track")
def track(body: TrackIn, request: Request, who: Principal = Depends(require_operator)) -> dict:
    rt = runtime()
    if rt.gezgin.active:
        raise HTTPException(409, "Robot bir hedefe gidiyor")
    pts = rt.lidar_xy()
    if pts is None:
        raise HTTPException(409, "LiDAR verisi yok")
    map_id, pose = body.map_id, body.pose
    try:
        if map_id is None:
            if not rt.haritaci.maps():
                raise HaritaError("Kayıtlı harita yok")
            map_id, pose = rt.haritaci.find(pts)
        _found(rt.haritaci.track, map_id, pose)
    except HaritaError as e:
        raise HTTPException(409, str(e)) from None
    audit(who.username, "map.tracked", map_id, ip=client_ip(request))
    return rt.haritaci.status()


@router.post("/untrack")
def untrack(who: Principal = Depends(require_operator)) -> dict:
    rt = runtime()
    rt.gezgin.stop("Harita kapatıldı")
    rt.haritaci.untrack()
    return rt.haritaci.status()


@router.post("/plan")
async def plan(body: PointIn, who: Principal = Depends(require_operator)) -> dict:
    """Yolu hesaplar, robotu yürütmez."""
    try:
        p = await run_in_threadpool(runtime().gezgin.preview, (body.x, body.y), True)
    except GezginError as e:
        raise HTTPException(409, str(e)) from None
    return {
        "length_m": round(p.length, 2),
        "path": [[round(x, 2), round(y, 2)] for x, y in p.path],
        # hedefe yol yok: robot bu bakış noktasına gidip hedefe bakacak
        "near": None if p.near is None else [round(p.near[0], 3), round(p.near[1], 3)],
        "why": p.why,
    }


@router.post("/goto", status_code=201)
async def goto(body: PointIn, request: Request, who: Principal = Depends(require_operator)) -> dict:
    rt = runtime()
    if rt.estop:
        raise HTTPException(409, "Acil duruş etkin")
    if rt.missions.current() is not None:
        raise HTTPException(409, "Önce süren görevi durdurun")
    if not rt.drive_ready():
        raise HTTPException(409, "Sürüş kartı bağlı değil")
    if store.depth.enabled and rt.depth_xyz() is None:
        raise HTTPException(409, "Derinlik kamerası (RealSense) verisi yok; otonom gidilmez")
    if not store.safety.enabled:
        raise HTTPException(409, "Engel koruması kapalıyken otonom gidilmez")
    try:
        p = await run_in_threadpool(
            lambda: rt.gezgin.start((body.x, body.y), who.username, body.yaw, near=True)
        )
    except GezginError as e:
        raise HTTPException(409, str(e)) from None
    audit(
        who.username,
        "robot.goto",
        detail={"x": round(body.x, 2), "y": round(body.y, 2), "length_m": round(p.length, 2)},
        ip=client_ip(request),
    )
    return rt.gezgin.status()


@router.post("/stop")
def stop(request: Request, who: Principal = Depends(require_operator)) -> dict:
    rt = runtime()
    rt.gezgin.stop(f"Operatör durdurdu ({who.username})")
    audit(who.username, "robot.goto_stopped", ip=client_ip(request))
    return rt.gezgin.status()


@router.get("/maps")
def maps() -> list[dict]:
    return haritaci().maps()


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


class DepoIn(BaseModel):
    """Depo düzeninin haritadaki yeri: harita = R(yaw) · depo + (x, y)."""

    warehouse_id: int | None = None  # verilmezse robotun deposu
    x: float = Field(ge=-1000, le=1000)
    y: float = Field(ge=-1000, le=1000)
    yaw: float = Field(ge=-7, le=7)


@router.put("/maps/{map_id}/depo")
def map_set_depo(
    map_id: str, body: DepoIn, request: Request, who: Principal = Depends(require_operator)
) -> dict:
    wid = body.warehouse_id if body.warehouse_id is not None else runtime().warehouse_id
    if wid is None:
        raise HTTPException(409, "Tanımlı depo yok")
    out = _found(haritaci().set_depo, map_id, wid, body.x, body.y, body.yaw)
    audit(who.username, "map.depo_set", map_id, out["depo"], ip=client_ip(request))
    return out


@router.delete("/maps/{map_id}/depo")
def map_clear_depo(
    map_id: str, request: Request, who: Principal = Depends(require_operator)
) -> dict:
    out = _found(haritaci().clear_depo, map_id)
    audit(who.username, "map.depo_cleared", map_id, ip=client_ip(request))
    return out


@router.get("/maps/{map_id}/changes")
def map_changes(map_id: str) -> dict:
    """Açık haritada robotun dolaşırken öğrendiği değişiklikler (hücre ortaları)."""
    try:
        return _found(haritaci().changes, map_id)
    except HaritaError as e:
        raise HTTPException(409, str(e)) from None


@router.post("/maps/{map_id}/changes/apply")
def map_changes_apply(
    map_id: str, request: Request, who: Principal = Depends(require_operator)
) -> dict:
    """Biriken değişiklikleri haritaya işler (eskisi harita_v{N}.pgm olarak saklanır)."""
    rt = runtime()
    if rt.gezgin.active:
        raise HTTPException(409, "Robot bir hedefe gidiyor")
    try:
        out = _found(rt.haritaci.apply_changes, map_id)
    except HaritaError as e:
        raise HTTPException(409, str(e)) from None
    audit(who.username, "map.changes_applied", map_id, out["applied"], ip=client_ip(request))
    return out


@router.delete("/maps/{map_id}/changes")
def map_changes_discard(
    map_id: str, request: Request, who: Principal = Depends(require_operator)
) -> dict:
    try:
        out = _found(haritaci().discard_changes, map_id)
    except HaritaError as e:
        raise HTTPException(409, str(e)) from None
    audit(who.username, "map.changes_discarded", map_id, ip=client_ip(request))
    return out


@router.delete("/maps/{map_id}", status_code=204)
def map_delete(map_id: str, request: Request, who: Principal = Depends(require_operator)) -> None:
    _found(haritaci().delete, map_id)
    audit(who.username, "map.deleted", map_id, ip=client_ip(request))
