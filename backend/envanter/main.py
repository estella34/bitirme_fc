"""Uygulama girişi: `uvicorn envanter.main:app` veya `depogoz serve`."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from starlette.requests import Request

from . import __version__
from .api import router as api_router
from .api.deps import require_user
from .config import get_settings
from .db import SessionLocal, init_db
from .models import Warehouse
from .robot.cameras import CameraHub, set_hub
from .robot.runtime import RobotRuntime, set_runtime
from .security import SESSION_COOKIE
from .services.audit import setup_logging
from .services.camera import set_camera
from .services.cekim import kayitci
from .services.demo import ensure_demo_world
from .services.live import broker
from .services.mapping import get_map_store
from .services.settings_store import store

log = logging.getLogger("depogoz")

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

# Arayüz yalnız kendi kökeninden betik ve stil yükler; görüntüler veri/blob da olabilir.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
    "font-src 'self' data:; connect-src 'self' ws: wss:; worker-src 'self' blob:; "
    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    settings = get_settings()
    init_db()
    store.invalidate()
    broker.bind(asyncio.get_running_loop())
    with SessionLocal() as session:
        empty = session.scalar(select(Warehouse.id).limit(1)) is None
    if empty:  # ilk açılışta arayüz boş kalmasın
        await asyncio.to_thread(ensure_demo_world)

    runtime: RobotRuntime | None = None
    hub = CameraHub(world_getter=lambda: runtime.world if runtime is not None else None)
    set_hub(hub)
    await hub.start()
    if settings.robot_enabled:
        runtime = RobotRuntime(hub, asyncio.get_running_loop())
        set_runtime(runtime)
        runtime.start()
    log.info(
        "DepoGöz %s hazır · kip: %s · veri: %s",
        __version__,
        "simülasyon" if store.simulation else "gerçek donanım",
        settings.data_dir.resolve(),
    )
    yield
    with contextlib.suppress(Exception):  # süren çekim yarım kalmasın
        await kayitci.bitir()
    if runtime is not None:
        await asyncio.to_thread(runtime.stop)
        set_runtime(None)
    with contextlib.suppress(Exception):
        await hub.stop()
    set_hub(None)
    get_map_store().flush()
    set_camera(None)  # eski CamArray kamera iş parçacığını kapat, cihazı bırak


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="DepoGöz API",
        version=__version__,
        description="Depo envanter robotu: tarama, kod okuma, mutabakat, robot denetimi ve dijital ikiz.",
        lifespan=lifespan,
    )
    app.add_middleware(GZipMiddleware, minimum_size=2048)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def security(request: Request, call_next):
        # Çerezle gelen değişiklik istekleri yalnız kendi kökenimizden kabul edilir (CSRF).
        # API anahtarıyla gelen isteklerde çerez olmadığı için bu denetim uygulanmaz.
        if request.method in UNSAFE_METHODS and SESSION_COOKIE in request.cookies:
            origin = request.headers.get("origin")
            if origin:
                host = request.headers.get("host", "")
                if urlsplit(origin).netloc != host and origin not in settings.cors_origins:
                    return JSONResponse({"detail": "Kökeni farklı istek reddedildi"}, 403)
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        if not request.url.path.startswith("/api/") and not request.url.path.startswith("/docs"):
            response.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.get("/api/health", tags=["sistem"])
    def health() -> dict:
        return {"ok": True, "version": __version__}

    app.include_router(api_router)

    data_root = settings.data_dir.resolve()

    @app.get("/media/{path:path}", include_in_schema=False, dependencies=[Depends(require_user)])
    def media(path: str) -> FileResponse:
        """Kanıt görüntüleri. Yalnız `captures/` altı sunulur; veritabanı dosyası sunulmaz."""
        f = (data_root / path).resolve()
        if (data_root / "captures") not in f.parents or not f.is_file():
            raise HTTPException(404)
        return FileResponse(f, headers={"Cache-Control": "private, max-age=86400"})

    dist = settings.web_dist
    if (dist / "index.html").exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str) -> FileResponse:
            if path.startswith(("api/", "media/")):
                raise HTTPException(404)
            f = (dist / path).resolve()
            if path and f.is_file() and dist.resolve() in f.parents:
                # Adı içeriğe göre değişmeyen dosyalar (kabin görselleri, simgeler): tarayıcı
                # her seferinde sorsun (değişmediyse 304). Yoksa Safari eskisini saatlerce gösterir.
                return FileResponse(f, headers={"Cache-Control": "no-cache"})
            return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
