"""Çekimi arayüzde yeniden oynatır: `depogoz oynat <çekim klasörü>`.

Robot bir kez sürülür, sonra aynı sürüş arayüzün istenen sayfasında (Haritalama, Dijital ikiz,
Genel bakış) istendiği kadar yeniden izlenip kaydedilir. Arayüz değişmez; bu küçük sunucu ona
canlı robot yerine kayıttaki verileri, kaydedildikleri anda verir. Robota ve veritabanına dokunmaz.

Saat, sayfa yenilenince ve arayüzden video kaydı başlatılınca (Shift + R) başa döner.
Kabin (sürüş) burada çalışmaz: kumanda bağlantısı yoktur; onun videosu çekim sırasında alınır.
"""

from __future__ import annotations

import asyncio
import bisect
import contextlib
import json
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .services.capture import rotate_jpeg
from .services.cekim import sayfa_dosyasi

KOD_SURE_S = 0.35  # okunan kodun çerçevesi, okunduğu andan sonra bu kadar ekranda kalır


def _satirlar(yol: Path) -> list[dict]:
    """Yarım kalmış son satırı atlar (kayıt sürerken güç kesilmiş olabilir)."""
    out = []
    if yol.exists():
        with open(yol, encoding="utf-8") as f:
            for s in f:
                with contextlib.suppress(ValueError):
                    out.append(json.loads(s))
    return out


class _Kareler:
    def __init__(self, yol: Path, ad: str) -> None:
        self.f = yol / f"{ad}.mjpeg"
        boy = self.f.stat().st_size if self.f.exists() else 0
        self.dizin: list[tuple[int, int]] = []
        self.t: list[float] = []
        with open(yol / f"{ad}.csv", encoding="utf-8") as f:
            next(f, None)
            for s in f:
                p = s.strip().split(",")
                if len(p) == 3 and p[2] and int(p[1]) + int(p[2]) <= boy:
                    self.t.append(float(p[0]))
                    self.dizin.append((int(p[1]), int(p[2])))

    def sira(self, t: float) -> int:
        return max(0, bisect.bisect_right(self.t, t) - 1)

    def oku(self, i: int) -> bytes:
        with open(self.f, "rb") as f:
            f.seek(self.dizin[i][0])
            return f.read(self.dizin[i][1])


class Kayit:
    def __init__(self, yol: Path) -> None:
        self.yol = yol
        self.canli = _satirlar(yol / "canli.jsonl")
        if not self.canli:
            raise FileNotFoundError(f"{yol}: oynatılacak canlı veri yok (eski sürümle çekilmiş)")
        self.canli_t = [s["t"] for s in self.canli]
        self.harita = _satirlar(yol / "harita.jsonl")
        self.harita_t = [s["t"] for s in self.harita]
        # İz kayıtta parça parça durur; her an için (liste, uzunluk) olarak birleştirilir.
        self.iz: list[tuple[list, int]] = []
        iz: list = []
        for s in self.harita:
            if s["d"].get("trail_from", 0) == 0:
                iz = []
            iz.extend(s["d"].get("trail") or [])
            self.iz.append((iz, len(iz)))
        self.kareler = {}
        for c in yol.glob("*.csv"):
            if (yol / f"{c.stem}.mjpeg").exists():
                k = _Kareler(yol, c.stem)
                if k.dizin:
                    self.kareler[c.stem] = k
        self.kodlar = [o for o in _satirlar(yol / "olaylar.jsonl") if o.get("tur") == "kod"]
        self.kod_t = [o["t"] for o in self.kodlar]
        self.sure = max([self.canli_t[-1], *(k.t[-1] for k in self.kareler.values())])
        self.bilgi = {}
        with contextlib.suppress(OSError, ValueError):
            self.bilgi = json.loads((yol / "bilgi.json").read_text(encoding="utf-8"))
        ozet = {}
        with contextlib.suppress(OSError, ValueError):
            ozet = json.loads((yol / "ozet.json").read_text(encoding="utf-8"))
        self.donus = {ad: a.get("donus", 0) for ad, a in ozet.get("akislar", {}).items()}

    def sayfa(self, yol: str) -> Path | None:
        f = self.yol / "sayfalar" / sayfa_dosyasi(yol)
        return f if f.is_file() else None

    def robot(self, t: float) -> dict | None:
        for i in range(bisect.bisect_right(self.canli_t, t) - 1, -1, -1):
            if self.canli[i]["m"].get("type") == "robot":
                return self.canli[i]["m"]["robot"]
        return None

    def okunan(self, kamera: str, t: float) -> list[dict]:
        i = bisect.bisect_right(self.kod_t, t) - 1
        while i >= 0 and self.kod_t[i] > t - KOD_SURE_S:
            if self.kodlar[i]["kamera"] == kamera:
                return self.kodlar[i].get("ayrinti", [])
            i -= 1
        return []


class _Saat:
    def __init__(self, sure: float) -> None:
        self.sure = sure
        self.t0 = time.monotonic()
        self.tur = 0  # her başa dönüşte artar; bağlı sayfalar bunu görüp temizlenir

    def basa(self) -> None:
        self.t0 = time.monotonic()
        self.tur += 1

    @property
    def t(self) -> float:
        """Kayıt bitince son anda durur."""
        return min(self.sure, time.monotonic() - self.t0)


def oynatici_app(klasor: Path, web_dist: Path) -> FastAPI:
    k = Kayit(klasor)
    saat = _Saat(k.sure)
    app = FastAPI(title="DepoGöz kayıt oynatıcı", docs_url=None, redoc_url=None)
    app.state.kayit, app.state.saat = k, saat
    bagli: set[WebSocket] = set()

    @app.websocket("/api/ws")
    async def ws(sock: WebSocket) -> None:
        await sock.accept()
        if not bagli:  # sayfa yeni açıldı ya da yenilendi
            saat.basa()
        bagli.add(sock)

        async def yolla() -> None:
            tur, i = saat.tur, 0
            while True:
                if saat.tur != tur:
                    tur, i = saat.tur, 0
                    await sock.send_json({"type": "reset"})
                    ilk = k.canli[0].get("harita_uc")
                    f = k.sayfa(ilk) if ilk else None
                    if f is not None:
                        m = json.loads(f.read_text(encoding="utf-8"))
                        await sock.send_json({"type": "map", **m})
                t = saat.t
                while i < len(k.canli) and k.canli_t[i] <= t:
                    m = k.canli[i].get("m")
                    if m.get("type") != "baslangic":
                        await sock.send_json(m)
                    i += 1
                await asyncio.sleep(0.01)

        gorev = asyncio.create_task(yolla())
        try:
            while True:
                await sock.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            bagli.discard(sock)
            gorev.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await gorev

    @app.get("/api/mapping/status")
    def harita(trail_from: int = 0) -> dict:
        if not k.harita:
            return {"state": "bos", "error": None, "last_saved": None}
        i = max(0, bisect.bisect_right(k.harita_t, saat.t) - 1)
        d = dict(k.harita[i]["d"])
        if "trail" in d:
            iz, n = k.iz[i]
            d["trail_from"], d["trail"] = trail_from, iz[trail_from:n]
        return d

    @app.get("/api/mapping/live.png")
    def canli_harita() -> Response:
        i = max(0, bisect.bisect_right(k.harita_t, saat.t) - 1)
        for j in range(i, -1, -1):
            if k.harita and (ad := k.harita[j].get("png")):
                return FileResponse(k.yol / "harita" / ad, headers={"Cache-Control": "no-store"})
        raise HTTPException(404)

    @app.get("/api/mapping/maps/{map_id}/harita.png")
    def harita_png(map_id: str, v: int = 0) -> Response:
        taban = f"/api/mapping/maps/{map_id}/harita.png"
        f = (k.sayfa(f"{taban}?v={v}") if v else None) or k.sayfa(taban)
        if f is None:
            raise HTTPException(404)
        return FileResponse(f, media_type="image/png", headers={"Cache-Control": "no-store"})

    @app.get("/api/robot/state")
    def robot() -> dict:
        return {**(k.robot(saat.t) or {}), "enabled": True}

    async def kare_al(ad: str) -> tuple[int, bytes]:
        kr = k.kareler.get(ad)
        if kr is None:
            raise HTTPException(404, "Bu kamera kayıtta yok")
        i = kr.sira(saat.t)
        data = await asyncio.to_thread(kr.oku, i)
        if k.donus.get(ad):
            data = await asyncio.to_thread(rotate_jpeg, data, k.donus[ad], 95)
        return i, data

    @app.get("/api/robot/front.jpg")
    async def on(view: str = "color", after: int | None = None) -> Response:
        ad = "derinlik" if view == "depth" else "on_kamera"
        kr = k.kareler.get(ad)
        son = time.monotonic() + 1.0
        while kr is not None and after == kr.sira(saat.t) and time.monotonic() < son:
            await asyncio.sleep(0.008)
        i, data = await kare_al(ad)
        basliklar = {"Cache-Control": "no-store", "X-Frame": str(i)}
        ic = (k.bilgi.get("realsense_ic_parametre") or {}).get(view)
        if ic:
            basliklar["X-Intrinsics"] = ",".join(f"{v:.5f}" for v in ic)
        return Response(data, media_type="image/jpeg", headers=basliklar)

    @app.get("/api/cameras/{cam_id}/kare")
    async def kare(cam_id: str) -> Response:
        t = saat.t
        _, data = await kare_al(cam_id)
        kodlar = quote(json.dumps(k.okunan(cam_id, t), ensure_ascii=False))
        return Response(
            data,
            media_type="image/jpeg",
            headers={"Cache-Control": "no-store", "X-Kodlar": kodlar},
        )

    @app.get("/api/cameras/{cam_id}/snapshot")
    async def snapshot(cam_id: str) -> Response:
        return Response((await kare_al(cam_id))[1], media_type="image/jpeg")

    @app.get("/api/cameras/{cam_id}/stream")
    async def akis(cam_id: str) -> StreamingResponse:
        await kare_al(cam_id)

        async def uret():
            while True:
                _, d = await kare_al(cam_id)
                yield b"--kare\r\nContent-Type: image/jpeg\r\n\r\n" + d + b"\r\n"
                await asyncio.sleep(1 / 15)

        return StreamingResponse(uret(), media_type="multipart/x-mixed-replace; boundary=kare")

    @app.get("/api/cekim")
    def cekim() -> dict:
        return {"aktif": None, "liste": []}

    @app.post("/api/cekim/basla", status_code=201)
    def basla() -> dict:
        saat.basa()
        return {}

    @app.post("/api/cekim/bitir")
    def bitir() -> dict:
        return {}

    @app.get("/api/{yol:path}")
    def sayfa(yol: str) -> Response:
        f = k.sayfa(f"/api/{yol}")
        if f is None:
            raise HTTPException(404, "Kayıtta yok")
        return FileResponse(f, media_type="application/json", headers={"Cache-Control": "no-store"})

    @app.api_route("/api/{yol:path}", methods=["POST", "PUT", "PATCH", "DELETE"])
    def degistir(yol: str, request: Request) -> Any:
        raise HTTPException(409, "Kayıt oynatılıyor; burada değişiklik yapılamaz")

    app.mount("/assets", StaticFiles(directory=web_dist / "assets", check_dir=False))

    @app.get("/{yol:path}")
    def arayuz(yol: str) -> FileResponse:
        f = (web_dist / yol).resolve()
        if not (yol and f.is_file() and web_dist.resolve() in f.parents):
            f = web_dist / "index.html"
        return FileResponse(f, headers={"Cache-Control": "no-cache"})

    return app
