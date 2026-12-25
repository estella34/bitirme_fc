"""Robot: durum, acil duruş, arayüzden sürüş (WebSocket), ön görüş ve dış telemetri."""

from __future__ import annotations

import asyncio
import contextlib
import json
import secrets
import time
from typing import Literal

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, WebSocket
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from starlette.websockets import WebSocketDisconnect

from ..models import Role
from ..robot.runtime import RobotError, RobotRuntime, get_runtime
from ..schemas import Scan2D, Telemetry
from ..services.audit import audit
from ..services.mapping import get_map_store
from ..services.settings_store import store
from ..services.telemetry import ingest_telemetry
from .deps import Principal, client_ip, current_principal, require_operator

router = APIRouter(tags=["robot"])

_BOUNDARY = "kare"
TELEOP_STATE_HZ = 10
FRAME_WAIT_S = 1.0  # yeni kare en çok bu kadar beklenir; gelmezse son kare verilir
FRAME_POLL_S = 0.004


def runtime() -> RobotRuntime:
    rt = get_runtime()
    if rt is None:
        raise HTTPException(503, "Robot çalışma zamanı kapalı (ENVANTER_ROBOT_ENABLED)")
    return rt


def _scan2d_points(s: Scan2D) -> np.ndarray:
    r = np.asarray(s.ranges, dtype=np.float64)
    a = s.angle_min + np.arange(len(r)) * s.angle_increment
    ok = np.isfinite(r) & (r > 0.05) & (r < s.range_max)
    return np.column_stack(
        [r[ok] * np.cos(a[ok]), r[ok] * np.sin(a[ok]), np.full(ok.sum(), s.sensor_z)]
    )


@router.post("/robot/telemetry", dependencies=[Depends(require_operator)])
async def telemetry(body: Telemetry) -> dict:
    """Dış bir düğümün (ör. ileride SLAM) konum ve LiDAR verisi göndermesi için. Sunucunun
    kendi robot çalışma zamanı bu ucu kullanmaz; veriyi doğrudan işler."""
    parts = []
    if body.points:
        parts.append(np.asarray(body.points, dtype=np.float64).reshape(-1, 3))
    if body.scan2d:
        parts.append(_scan2d_points(body.scan2d))
    points = np.vstack(parts) if parts else None
    return await run_in_threadpool(
        lambda: ingest_telemetry(
            body.warehouse_id,
            x=body.pose.x,
            y=body.pose.y,
            yaw=body.pose.yaw,
            mast_mm=body.mast_mm,
            state=body.state,
            points=points,
        )
    )


@router.get("/robot")
def robot_state(warehouse_id: int) -> dict:
    r = get_map_store().robot(warehouse_id)
    return {**r.as_dict(), "trail": [list(p) for p in r.trail]}


@router.get("/robot/state")
def state() -> dict:
    rt = get_runtime()
    if rt is None:
        return {"enabled": False}
    return {"enabled": True, **rt.snapshot()}


class EstopBody(BaseModel):
    reason: str = Field(default="Arayüzden acil dur", max_length=120)


@router.post("/robot/estop")
def estop(body: EstopBody | None = None, principal: Principal = Depends(current_principal)) -> dict:
    """Acil duruş: oturum açmış herkes basabilir (izleyici dahil). Kaldırmak operatör işidir."""
    rt = runtime()
    rt.emergency_stop(principal.username, (body.reason if body else None) or "Arayüzden acil dur")
    return rt.snapshot()


@router.post("/robot/estop/reset")
def estop_reset(principal: Principal = Depends(require_operator)) -> dict:
    rt = runtime()
    try:
        rt.reset_estop(principal.username)
    except RobotError as e:
        raise HTTPException(409, str(e)) from e
    return rt.snapshot()


class MastBody(BaseModel):
    direction: Literal[-1, 0, 1] = Field(description="1 yukarı, -1 aşağı, 0 dur")


def _mast_state(rt: RobotRuntime) -> dict:
    mast = rt.mast  # aygıtlar yeniden kurulurken kısa süre None olur
    if mast is None:
        raise HTTPException(503, "Direk motoru hazır değil")
    return {**mast.state().as_dict(), "simulated": mast.kind == "sim", "estop": rt.estop}


@router.get("/robot/mast")
def mast_state(_: Principal = Depends(require_operator)) -> dict:
    """Direk motorunun durumu. Panel açıkken yinelenir: istek kesilirse motor durur."""
    rt = runtime()
    if rt.mast is not None:
        rt.mast.touch()
    return _mast_state(rt)


@router.post("/robot/mast")
def mast_move(body: MastBody, principal: Principal = Depends(require_operator)) -> dict:
    """Direği yukarı / aşağı çekmeye başlar, 0 durdurur. Dur denene kadar sürer."""
    rt = runtime()
    try:
        rt.move_mast(body.direction, principal.username)
    except RobotError as e:
        raise HTTPException(409, str(e)) from e
    return _mast_state(rt)


class PoseBody(BaseModel):
    x: float = Field(ge=-1000, le=1000)
    y: float = Field(ge=-1000, le=1000)
    yaw: float = Field(ge=-7, le=7, description="radyan")


@router.post("/robot/pose")
def set_pose(body: PoseBody, principal: Principal = Depends(require_operator)) -> dict:
    rt = runtime()
    if rt.missions.current() is not None:
        raise HTTPException(409, "Görev sürerken konum değiştirilemez")
    rt.set_pose(body.x, body.y, body.yaw, principal.username)
    rt.publish(force=True)
    return rt.snapshot()


class SimBody(BaseModel):
    speed: int = Field(ge=1, le=20)


@router.post("/robot/sim")
def sim_speed(body: SimBody, _: Principal = Depends(require_operator)) -> dict:
    rt = runtime()
    if not rt.simulated:
        raise HTTPException(409, "Hız çarpanı yalnız simülasyonda değiştirilebilir")
    return {"sim_speed": rt.set_sim_speed(body.speed)}


@router.post("/robot/restart")
def restart(request: Request, principal: Principal = Depends(require_operator)) -> dict:
    """Aygıtları yeniden kurar: kablo takıldıktan sonra beklemeden yeniden bağlanmak için."""
    rt = runtime()
    if rt.missions.current() is not None:
        raise HTTPException(409, "Görev sürerken aygıtlar yeniden başlatılamaz")
    rt.restart()
    audit(principal.username, "robot.restart", ip=client_ip(request))
    return {"ok": True}


@router.get("/robot/lidar")
def lidar() -> dict:
    rt = runtime()
    return {"points": rt.lidar_preview(720), "frame": "robot"}


def _front_frame(view: str, w: int) -> tuple[int, bytes]:
    rt = runtime()
    if rt.depth is None:
        raise HTTPException(503, "Derinlik kamerası kapalı (Ayarlar → Derinlik kamerası)")
    got = rt.depth.jpeg_frame(view, w)
    if got is None:
        raise HTTPException(503, "Derinlik kamerasından görüntü gelmiyor")
    return got


def _front(view: str, w: int) -> bytes:
    return _front_frame(view, w)[1]


async def _wait_new_frame(view: str, after: int) -> None:
    """Sıra numarası `after` olan kareden yenisi çıkana kadar bekler (en çok FRAME_WAIT_S).

    Sayaç geriye düştüyse (kamera yeniden kuruldu) ya da başka görüntü türüne geçildiyse
    beklemez.
    """
    rt = runtime()
    deadline = time.monotonic() + FRAME_WAIT_S
    while rt.depth is not None and rt.depth.frame_seq(view) == after:
        if time.monotonic() >= deadline:
            return
        await asyncio.sleep(FRAME_POLL_S)


@router.get("/robot/front.jpg")
async def front_jpeg(
    view: str = "color",
    w: int = Query(640, ge=160, le=1280),
    after: int | None = Query(None, ge=0),
) -> Response:
    """Ön kameranın son karesi. `after` verilirse o kareden yenisi çıkınca döner: sürüş ekranı
    böylece her kareyi bir kez, kameranın temposunda alır (yoklamayla kareler ikilenip
    atlanıyor, görüntü takılır gibi akıyordu). Karenin numarası `X-Frame` başlığındadır."""
    if after is not None:
        await _wait_new_frame(view, after)
    seq, data = await run_in_threadpool(_front_frame, view, w)
    headers = {"Cache-Control": "no-store", "X-Frame": str(seq)}
    rt = runtime()
    intr = rt.depth.intrinsics(view) if rt.depth is not None else None
    if intr is not None:  # fx, fy, cx, cy; görüntü genişliği/yüksekliğine bölünmüş
        headers["X-Intrinsics"] = ",".join(f"{v:.5f}" for v in intr)
    return Response(data, media_type="image/jpeg", headers=headers)


@router.get("/robot/front/stream")
async def front_stream(
    view: str = "color", w: int = Query(640, ge=160, le=1280), fps: float = Query(6, gt=0, le=15)
) -> StreamingResponse:
    """Öndeki kameranın canlı görüntüsü (renkli ya da derinlik haritası)."""
    await run_in_threadpool(_front, view, w)  # kamera yoksa akışı hiç açma

    async def frames():
        while True:
            try:
                data = await run_in_threadpool(_front, view, w)
            except HTTPException:
                break
            yield (
                f"--{_BOUNDARY}\r\nContent-Type: image/jpeg\r\nContent-Length: {len(data)}\r\n\r\n".encode()
                + data
                + b"\r\n"
            )
            await asyncio.sleep(1 / fps)

    return StreamingResponse(
        frames(),
        media_type=f"multipart/x-mixed-replace; boundary={_BOUNDARY}",
        headers={"Cache-Control": "no-store", "Content-Encoding": "identity"},
    )


@router.websocket("/robot/teleop")
async def teleop(websocket: WebSocket, principal: Principal = Depends(current_principal)) -> None:
    """Arayüzden sürüş kanalı.

    İstemci → sunucu:  {"t":"cmd","v":0.4,"w":-0.2,"dm":true}   v, w ∈ [−1, 1]; dm = ölü adam
                       {"t":"pad_scale","v":0.5}   robottaki kolun hız oranı (0,1–1)
                       {"t":"gear","v":1}   yön seçici (-1 GERİ, 0 N, 1 İLERİ; kabinle kol paylaşır)
                       {"t":"view","v":"depth"}   ön görüntü türü ("color" | "depth")
                       {"t":"estop"}
                       {"t":"ping","c":7}   bağlantı gecikmesi ölçümü
    Sunucu → istemci:  {"t":"state", ...durum..., "control": bool, "scan": [x0, y0, ...]}
                       {"t":"pong","c":7}

    Komutlar ~15 Hz yinelenmelidir; kesilirse robot kendiliğinden durur. İzleyici rolü
    bağlanıp durumu görebilir ama komutları yok sayılır.
    """
    rt = get_runtime()
    await websocket.accept()
    if rt is None:
        await websocket.send_json({"t": "error", "text": "Robot çalışma zamanı kapalı"})
        await websocket.close()
        return
    client = secrets.token_hex(4)
    can_drive = principal.at_least(Role.OPERATOR)
    control = {"mine": False, "holder": None}
    send_lock = asyncio.Lock()  # durum ve pong aynı anda yazılmasın

    async def send(text: str) -> None:
        async with send_lock:
            await websocket.send_text(text)

    async def sender() -> None:
        n = 0
        while True:
            msg = {
                "t": "state",
                **rt.snapshot(),
                "control": control["mine"],
                "can_drive": can_drive,
            }
            if n % 2 == 0:
                msg["scan"] = rt.lidar_preview()
            n += 1
            await send(json.dumps(msg, separators=(",", ":")))
            await asyncio.sleep(1 / TELEOP_STATE_HZ)

    task = asyncio.create_task(sender())
    try:
        while True:
            msg = json.loads(await websocket.receive_text())
            kind = msg.get("t")
            if kind == "estop":
                await run_in_threadpool(
                    rt.emergency_stop, principal.username, "Sürüş ekranından acil dur"
                )
            elif kind == "ping":
                await send(json.dumps({"t": "pong", "c": msg.get("c")}))
            elif kind == "pad_scale" and can_drive:
                rt.set_pad_scale(float(msg.get("v", 1.0)))
            elif kind == "gear" and can_drive:
                rt.set_gear(int(msg.get("v", 0)))
            elif kind == "view" and can_drive:
                rt.set_front_view(str(msg.get("v", "color")))
            elif kind == "cmd" and can_drive:
                res = rt.teleop(
                    client,
                    principal.username,
                    float(msg.get("v", 0.0)),
                    float(msg.get("w", 0.0)),
                    bool(msg.get("dm", False)),
                )
                control["mine"] = bool(res["control"]) and res["holder"] == principal.username
    except (WebSocketDisconnect, ValueError, TypeError, KeyError):
        pass
    finally:
        rt.release(client)
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task
        with contextlib.suppress(Exception):
            await websocket.close()


def simulation_info() -> dict:
    return {"simulation": store.simulation, "locked": store.simulation_locked}
