"""API yönlendiricileri.

`/api/auth/*` uçlarının bir kısmı oturumsuz açıktır (durum, giriş, ilk kurulum). Geri kalan
her uç oturum ya da API anahtarı ister; değişiklik yapan uçlar ayrıca rol ister
(operatör / yönetici). Yetki kuralları: api/deps.py.
"""

from fastapi import APIRouter, Depends

from . import (
    admin,
    auth,
    camera,
    cameras,
    cekim,
    devices,
    haritalama,
    live,
    missions,
    robot,
    ros,
    scans,
    system,
    tools,
    warehouses,
)
from .deps import require_user

router = APIRouter(prefix="/api")
router.include_router(auth.router)

protected = APIRouter(dependencies=[Depends(require_user)])
protected.include_router(warehouses.router)
protected.include_router(scans.router)
protected.include_router(missions.router)
protected.include_router(robot.router)
protected.include_router(haritalama.router)
protected.include_router(ros.router)
protected.include_router(cameras.router)
protected.include_router(camera.router)
protected.include_router(cekim.router)
protected.include_router(devices.router)
protected.include_router(tools.router)
protected.include_router(live.router)
protected.include_router(admin.router)
protected.include_router(system.router)
router.include_router(protected)
