"""Sistem bilgisi, günlük ve yedek: sahada SSH açmadan durum görmek için."""

from __future__ import annotations

import os
import platform
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from .. import __version__
from ..config import get_settings, is_jetson
from ..services.audit import audit, log_buffer
from ..services.settings_store import store
from .deps import Principal, client_ip, require_admin, require_user

router = APIRouter(prefix="/system", tags=["sistem"])

STARTED_AT = datetime.now(timezone.utc)
_storage_cache: tuple[float, dict] | None = None


def _addresses() -> list[str]:
    found: list[str] = []
    try:  # dışa giden arayüzün adresi (paket gönderilmez)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            found.append(s.getsockname()[0])
    except OSError:
        pass
    if sys.platform.startswith("linux"):
        try:
            out = subprocess.run(
                ["hostname", "-I"], capture_output=True, text=True, timeout=2, check=False
            ).stdout
            # 172.17.x.x Docker'ın iç köprüsü; kullanıcıya gösterme.
            found += [a for a in out.split() if ":" not in a and not a.startswith("172.17.")]
        except (OSError, subprocess.SubprocessError):
            pass
    return list(dict.fromkeys(a for a in found if not a.startswith("127.")))


def _storage() -> dict:
    """Veri klasörünün boyutu. Çok dosyada yavaş olabildiği için 60 sn önbelleklenir."""
    global _storage_cache
    now = time.monotonic()
    if _storage_cache and now - _storage_cache[0] < 60:
        return _storage_cache[1]
    s = get_settings()
    cap_bytes = cap_count = 0
    for root, _dirs, files in os.walk(s.captures_dir):
        for f in files:
            try:
                cap_bytes += os.path.getsize(os.path.join(root, f))
                cap_count += 1
            except OSError:
                pass
    # WAL kipinde verinin çoğu -wal dosyasında durabilir; ikisi birlikte sayılır.
    db_bytes = sum(
        f.stat().st_size
        for f in (s.data_dir / "envanter.db", s.data_dir / "envanter.db-wal")
        if f.exists()
    )
    usage = shutil.disk_usage(s.data_dir)
    data = {
        "data_dir": str(s.data_dir.resolve()),
        "db_bytes": db_bytes,
        "captures_bytes": cap_bytes,
        "captures_files": cap_count,
        "disk_free_bytes": usage.free,
        "disk_total_bytes": usage.total,
    }
    _storage_cache = (now, data)
    return data


def _host() -> dict:
    out: dict = {"load1": None, "cpu_temp_c": None, "mem_total_bytes": None, "mem_free_bytes": None}
    try:
        out["load1"] = round(os.getloadavg()[0], 2)
    except (AttributeError, OSError):  # Windows'ta getloadavg yok
        pass
    temps = []
    for zone in Path("/sys/devices/virtual/thermal").glob("thermal_zone*/temp"):
        try:
            t = int(zone.read_text().strip()) / 1000
            if 0 < t < 150:
                temps.append(t)
        # Jetson'da kapalı görü hızlandırıcılarının (cv0–cv2) sensörü "şu an okunamıyor"
        # (EAGAIN) döner; Python bunu OSError değil TypeError olarak fırlatıyor ve sistem
        # sayfası ara sıra 500 veriyordu (22 Kasım).
        except (OSError, ValueError, TypeError):
            pass
    if temps:
        out["cpu_temp_c"] = round(max(temps), 1)
    try:
        info = dict(
            line.split(":", 1)
            for line in Path("/proc/meminfo").read_text().splitlines()
            if ":" in line
        )
        out["mem_total_bytes"] = int(info["MemTotal"].split()[0]) * 1024
        out["mem_free_bytes"] = int(info["MemAvailable"].split()[0]) * 1024
    except (OSError, KeyError, ValueError):
        pass
    return out


@router.get("")
def system_info(_: Principal = Depends(require_user)) -> dict:
    now = datetime.now(timezone.utc)
    return {
        "version": __version__,
        "hostname": socket.gethostname(),
        "platform": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "python": platform.python_version(),
        "jetson": is_jetson(),
        "simulation": store.simulation,
        "simulation_locked": store.simulation_locked,
        "robot_enabled": get_settings().robot_enabled,
        "started_at": STARTED_AT.isoformat(),
        "uptime_s": round((now - STARTED_AT).total_seconds()),
        "time": now.isoformat(),
        "addresses": _addresses(),
        "storage": _storage(),
        "host": _host(),
    }


@router.get("/logs")
def logs(
    limit: int = 300, level: str | None = None, _: Principal = Depends(require_admin)
) -> list[dict]:
    return log_buffer.tail(max(1, min(limit, 1500)), level)


@router.get("/backup")
def backup(request: Request, admin: Principal = Depends(require_admin)) -> FileResponse:
    """Veritabanının tutarlı bir kopyasını indirir (görüntüler dahil değildir)."""
    s = get_settings()
    if not s.db_url.startswith("sqlite"):
        raise HTTPException(400, "Yedek indirme yalnız SQLite ile çalışır")
    src_path = s.data_dir / "envanter.db"
    if not src_path.exists():
        raise HTTPException(404, "Veritabanı dosyası bulunamadı")
    fd, tmp = tempfile.mkstemp(prefix="depogoz-yedek-", suffix=".db")
    os.close(fd)
    src = sqlite3.connect(src_path)
    dst = sqlite3.connect(tmp)
    try:
        src.backup(dst)  # WAL'daki yazılmamış sayfalar dahil, kilitlemeden
    finally:
        dst.close()
        src.close()
    audit(admin.username, "system.backup", ip=client_ip(request))
    name = f"depogoz-{datetime.now(timezone.utc).astimezone():%Y%m%d-%H%M}.db"
    return FileResponse(
        tmp,
        filename=name,
        media_type="application/x-sqlite3",
        background=BackgroundTask(lambda: os.unlink(tmp)),
    )
