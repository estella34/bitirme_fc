"""Jetson kapanırken kamera Pi'lerini de düzgünce kapatır (`depogoz pi-kapat`).

Pi'nin gücü çalışırken kesilince SD kart bozulabiliyor (22 Kasım'da bir kart böyle öldü).
Jetson kapanırken `jetson/depogoz-pi-kapat.service` bu komutu çalıştırır; komut her Pi
ajanına `POST /api/shutdown` gönderir. Pi'ler iki yoldan bulunur:

  1. Ayarlar → Kameralar'da adresi elle yazılmış, etkin `pi` düğümleri
  2. Ağ duyurusu (UDP 45454): ajanlar birkaç saniyede bir yayın yapar; komut kısa bir süre
     dinler. Sunucu da aynı portu dinlediği için soket `SO_REUSEPORT` ile açılır.

Paylaşılan anahtar (Ayarlar → Kameralar) varsa istekle birlikte gönderilir.
"""

from __future__ import annotations

import json
import socket
import subprocess
import time
from dataclasses import dataclass

import httpx

from ..robot.cameras.hub import DISCOVERY_PORT, DISCOVERY_SERVICE
from .settings_store import store

# Pi'ler 3 sn'de bir duyuru yapar; bir duyuru kaçsa bile ikincisi yakalansın.
LISTEN_S = 7.0


@dataclass
class Target:
    cam_id: str
    url: str
    source: str  # "ayar" | "duyuru"


def system_powering_off() -> bool:
    """Sistem kapanıyor mu (yeniden başlatma değil)? systemd'nin bekleyen işlerine bakar."""
    try:
        out = subprocess.run(
            ["systemctl", "list-jobs", "--no-legend"], capture_output=True, text=True, timeout=5
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return any(t in out for t in ("poweroff.target", "halt.target"))


def listen_for_agents(seconds: float, wanted: set[str] | None = None) -> dict[str, Target]:
    """Ağ duyurularını dinler. `wanted` verilirse hepsi bulununca erken biter."""
    found: dict[str, Target] = {}
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if hasattr(socket, "SO_REUSEPORT"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        sock.bind(("0.0.0.0", DISCOVERY_PORT))
    except OSError:
        sock.close()
        return found
    end = time.monotonic() + seconds
    try:
        while (left := end - time.monotonic()) > 0:
            sock.settimeout(left)
            try:
                data, addr = sock.recvfrom(2048)
            except TimeoutError:
                break
            except OSError:
                break
            try:
                msg = json.loads(data.decode("utf-8"))
                if msg.get("svc") != DISCOVERY_SERVICE:
                    continue
                cam_id = str(msg["id"])[:16]
                port = int(msg.get("port", 8080))
            except (ValueError, KeyError, TypeError):
                continue
            found[cam_id] = Target(cam_id, f"http://{addr[0]}:{port}", "duyuru")
            if wanted and wanted <= set(found):
                break
    finally:
        sock.close()
    return found


def collect_targets(listen_s: float = LISTEN_S) -> dict[str, Target]:
    cfg = store.cameras
    targets: dict[str, Target] = {}
    auto: set[str] = set()
    for node in cfg.nodes:
        if not node.enabled or node.kind != "pi":
            continue
        addr = node.address.strip()
        if addr and addr != "auto":
            url = (addr if "://" in addr else f"http://{addr}").rstrip("/")
            targets[node.id] = Target(node.id, url, "ayar")
        else:
            auto.add(node.id)
    if cfg.discovery and listen_s > 0:
        # Ayarda tanımlı olmayan, ağda duyuru yapan ajanlar da kapatılır.
        for cam_id, t in listen_for_agents(listen_s, wanted=auto or None).items():
            targets.setdefault(cam_id, t)
    return targets


def shutdown_all(listen_s: float = LISTEN_S, timeout: float = 4.0) -> list[tuple[Target, bool, str]]:
    """Bulunan her Pi'ye kapatma isteği gönderir. Dönüş: (hedef, başarılı mı, açıklama)."""
    key = store.cameras.shared_key
    headers = {"X-DepoGoz-Key": key} if key else {}
    results: list[tuple[Target, bool, str]] = []
    with httpx.Client(headers=headers, timeout=timeout) as client:
        for t in collect_targets(listen_s).values():
            try:
                r = client.post(f"{t.url}/api/shutdown", json={})
            except httpx.HTTPError as e:
                results.append((t, False, f"bağlantı kurulamadı ({type(e).__name__})"))
                continue
            if r.status_code == 200:
                msg = r.json().get("message", "kapanıyor") if r.content else "kapanıyor"
                results.append((t, True, str(msg)))
            elif r.status_code == 401:
                results.append((t, False, "anahtar reddedildi (Ayarlar → Kameralar)"))
            elif r.status_code == 404:
                results.append((t, False, "ajan eski: Pi'de kur.sh'yi yeni sürümle çalıştırın"))
            else:
                results.append((t, False, r.text[:200] or str(r.status_code)))
    return results
