"""Kameralar: durum, canlı görüntü, odak ve çek-ve-oku (kamera merkezi üzerinden)."""

from __future__ import annotations

import asyncio
import json
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..robot.cameras import get_hub
from ..robot.cameras.hub import CameraDevice, CameraHub, CameraUnavailable
from ..robot.runtime import get_runtime
from ..services.capture import capture_and_read, rotate_jpeg
from ..services.cekim import kayitci
from ..services.decoder import decode_jpeg
from ..services.settings_store import store
from .deps import require_operator

router = APIRouter(prefix="/cameras", tags=["kamera"])

_BOUNDARY = "kare"


def _hub() -> CameraHub:
    try:
        return get_hub()
    except RuntimeError as e:
        raise HTTPException(503, str(e)) from e


def _device(cam_id: str) -> CameraDevice:
    try:
        return _hub().get(cam_id)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e


@router.get("")
async def list_cameras() -> dict:
    hub = _hub()
    return {
        "cameras": await hub.statuses(),
        "discovered": hub.found(),
        "simulation": store.simulation,
    }


@router.get("/{cam_id}/stream")
async def stream(cam_id: str, fps: float = Query(8, gt=0, le=20)) -> StreamingResponse:
    """Canlı görüntü: <img src="/api/cameras/cam1/stream"> ile gösterilir."""
    dev = _device(cam_id)
    period = 1 / fps

    async def frame() -> bytes:
        # Ayardaki dönüş (ters takılı kamera) canlı görüntüde de uygulanır.
        data = await dev.preview(period)
        rot = dev.node.rotation
        return await run_in_threadpool(rotate_jpeg, data, rot) if rot else data

    try:
        first = await frame()
    except CameraUnavailable as e:
        raise HTTPException(503, str(e)) from e

    def part(data: bytes) -> bytes:
        return (
            f"--{_BOUNDARY}\r\nContent-Type: image/jpeg\r\nContent-Length: {len(data)}\r\n\r\n".encode()
            + data
            + b"\r\n"
        )

    async def frames():
        yield part(first)
        misses = 0
        while misses < 5:
            await asyncio.sleep(period)
            try:
                yield part(await frame())
                misses = 0
            except CameraUnavailable:
                misses += 1  # kısa kesintide akışı kapatma; kamera dönmezse arayüz yeniden bağlanır
                await asyncio.sleep(1.0)

    return StreamingResponse(
        frames(),
        media_type=f"multipart/x-mixed-replace; boundary={_BOUNDARY}",
        # GZip ara katmanı akışı tamponlamasın.
        headers={"Cache-Control": "no-store", "Content-Encoding": "identity"},
    )


@router.get("/{cam_id}/snapshot")
async def snapshot(cam_id: str, full: bool = False) -> Response:
    dev = _device(cam_id)
    try:
        data = await dev.snapshot(full)
    except CameraUnavailable as e:
        raise HTTPException(503, str(e)) from e
    if dev.node.rotation:
        data = await run_in_threadpool(rotate_jpeg, data, dev.node.rotation, 92 if full else 85)
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.get("/{cam_id}/kare")
async def kare(cam_id: str) -> Response:
    """Canlı kare ve üstündeki kodlar (sürüş kabinindeki QR ekranı). Kodlar `X-Kodlar`
    başlığındadır (URL kodlu JSON), köşeleri görüntü boyutuna bölünmüştür: çerçeve hep kendi
    karesinin üstüne çizilir. Yalnız gösterir; taramaya ve stoğa bir şey işlemez."""
    dev = _device(cam_id)
    try:
        data = await dev.preview(1 / 12)
    except CameraUnavailable as e:
        raise HTTPException(503, str(e)) from e
    if dev.node.rotation:
        data = await run_in_threadpool(rotate_jpeg, data, dev.node.rotation)
    out = await run_in_threadpool(decode_jpeg, data, store.scan.barcode_formats)
    kodlar = [
        {
            "text": c.text,
            "symbology": c.symbology,
            "polygon": [[round(x / out.width, 4), round(y / out.height, 4)] for x, y in c.polygon],
        }
        for c in (out.codes if out else [])
    ]
    if kodlar:
        kayitci.olay("kod", kamera=cam_id, kodlar=[k["text"] for k in kodlar], ayrinti=kodlar)
    return Response(
        data,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "no-store",
            "X-Kodlar": quote(json.dumps(kodlar, ensure_ascii=False)),
        },
    )


class FocusBody(BaseModel):
    position: float = Field(ge=0, le=100_000)


@router.post("/{cam_id}/focus", dependencies=[Depends(require_operator)])
async def focus(cam_id: str, body: FocusBody) -> dict:
    dev = _device(cam_id)
    try:
        await dev.set_focus(body.position)
        return await dev.status()
    except CameraUnavailable as e:
        raise HTTPException(503, str(e)) from e


@router.post("/{cam_id}/autofocus", dependencies=[Depends(require_operator)])
async def autofocus(cam_id: str) -> dict:
    dev = _device(cam_id)
    try:
        result = await dev.autofocus()
        return {"result": result, "status": await dev.status()}
    except CameraUnavailable as e:
        raise HTTPException(503, str(e)) from e


class ReadBody(BaseModel):
    # Verilirse okunan kodlar bu deponun taramasına işlenir ve dijital ikiz güncellenir.
    warehouse_id: int | None = None
    # Verilirse bütün kodlar bu göze yazılır; boşsa göz adres etiketinden / stok listesinden bulunur.
    location_code: str | None = Field(default=None, max_length=64)
    scan_id: str | None = Field(default=None, max_length=40)
    cameras: list[str] | None = Field(default=None, max_length=12)


@router.post("/read", dependencies=[Depends(require_operator)])
async def read(body: ReadBody) -> dict:
    """Seçilen (yoksa bütün) kameralardan tam çözünürlüklü kare alır, kodları çözer ve
    isteğe bağlı olarak taramaya işler."""
    hub = _hub()
    if not hub.devices:
        raise HTTPException(503, "Etkin kamera yok (Ayarlar → Kameralar)")
    rt = get_runtime()
    scan_id = body.scan_id or (rt.missions.active_scan if rt and body.warehouse_id else None)
    try:
        return await capture_and_read(
            hub,
            warehouse_id=body.warehouse_id,
            scan_id=scan_id,
            location_code=body.location_code or None,
            camera_ids=body.cameras,
            box_counts=rt.sim_box_counts() if rt else None,
        )
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
