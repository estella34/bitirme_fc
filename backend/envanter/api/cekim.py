"""Video çekimi: ham kayıt başlat / bitir, robot bilgileri."""

from __future__ import annotations

import json

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from ..robot.cameras import get_hub
from ..robot.runtime import get_runtime
from ..services.cekim import CekimHatasi, kayitci, robot_bilgisi
from .deps import Principal, require_operator

router = APIRouter(prefix="/cekim", tags=["video"])


class BaslaIn(BaseModel):
    ad: str = Field(default="", max_length=60)


def _hub():
    try:
        return get_hub()
    except RuntimeError as e:
        raise HTTPException(503, str(e)) from e


@router.get("")
async def durum(_: Principal = Depends(require_operator)) -> dict:
    return {
        "aktif": kayitci.aktif.durum() if kayitci.aktif is not None else None,
        "liste": await run_in_threadpool(kayitci.liste),
    }


@router.post("/basla", status_code=201)
async def basla(
    body: BaslaIn, request: Request, who: Principal = Depends(require_operator)
) -> dict:
    # Kayıt, arayüzün okuduğu verileri aynı uçlardan ve aynı kullanıcı olarak okur (ağa çıkmadan).
    yetki = {
        a: v for a, v in request.headers.items() if a in ("cookie", "authorization", "x-api-key")
    }
    tasima = httpx.ASGITransport(app=request.app)

    async def oku(yol: str) -> httpx.Response:
        async with httpx.AsyncClient(transport=tasima, base_url="http://localhost") as c:
            return await c.get(yol, headers=yetki)

    try:
        return await kayitci.basla(_hub(), get_runtime, body.ad.strip(), who.username, oku)
    except CekimHatasi as e:
        raise HTTPException(409, str(e)) from e


@router.post("/bitir")
async def bitir(_: Principal = Depends(require_operator)) -> dict:
    ozet = await kayitci.bitir()
    if ozet is None:
        raise HTTPException(409, "Süren kayıt yok")
    return ozet


@router.get("/bilgi.json")
async def bilgi(_: Principal = Depends(require_operator)) -> Response:
    """Robotun ölçüleri, kalibrasyonu ve ayarları tek dosyada (parola ve anahtar içermez)."""
    veri = await robot_bilgisi(_hub(), get_runtime())
    return Response(
        json.dumps(veri, ensure_ascii=False, indent=1),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="depogoz-robot-bilgisi.json"'},
    )
