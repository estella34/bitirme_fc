"""`depogoz doctor`: robot başında "neden çalışmıyor"u tek komutla görmek için denetim.

Sunucuyu durdurmadan çalışır: seri portları açmaz (sunucu kullanıyor olabilir), yalnız takılı mı
diye bakar. Her denetim bir satır verir: ✓ tamam, ! dikkat, ✗ sorun, - atlandı; sorunlu satırın
altında ne yapılacağı yazar. Sorun varsa komut 1 ile çıkar.
"""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

import httpx

from .. import __version__
from ..config import get_settings, is_jetson
from ..robot import ports as portlib
from .settings_store import store

REPO = Path(__file__).resolve().parents[3]
DISK_WARN_GB, DISK_FAIL_GB = 5.0, 1.0
PI_HOT_C = 75.0
ICON = {"ok": "✓", "warn": "!", "fail": "✗", "skip": "-"}


@dataclass
class Check:
    group: str
    name: str
    level: str  # ok | warn | fail | skip
    message: str
    hint: str = ""


def _run(cmd: list[str], timeout: float = 5.0) -> str | None:
    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


# --- yazılım --------------------------------------------------------------------------------


def check_software() -> list[Check]:
    out = []
    py = sys.version_info
    out.append(
        Check(
            "Yazılım",
            "Python",
            "ok" if py >= (3, 10) else "fail",
            f"{platform.python_version()} · depogoz {__version__}",
            "" if py >= (3, 10) else "Python 3.10 ya da üstü gerekir",
        )
    )
    head = _run(["git", "-C", str(REPO), "log", "-1", "--format=%h %cs %s"])
    if head:
        dirty = _run(["git", "-C", str(REPO), "status", "--porcelain", "--untracked-files=no"])
        out.append(
            Check(
                "Yazılım",
                "Sürüm (git)",
                "warn" if dirty else "ok",
                head[:90] + (" · kaydedilmemiş değişiklik var" if dirty else ""),
                "Jetson'daki kodda elle değişiklik var: depodakiyle aynı mı?" if dirty else "",
            )
        )
    return out


# --- servis ve sunucu -------------------------------------------------------------------------


def check_service(url: str) -> list[Check]:
    out = []
    if shutil.which("systemctl"):
        state = _run(["systemctl", "is-active", "depogoz"]) or "bilinmiyor"
        ok = state == "active"
        out.append(
            Check(
                "Sunucu",
                "depogoz servisi",
                "ok" if ok else "fail",
                state,
                ""
                if ok
                else "sudo systemctl restart depogoz · günlük: journalctl -u depogoz -n 50",
            )
        )
    else:
        out.append(Check("Sunucu", "depogoz servisi", "skip", "systemd yok (Jetson değil)"))
    try:
        r = httpx.get(f"{url.rstrip('/')}/api/auth/status", timeout=3.0, verify=False)
        level = "ok" if r.status_code == 200 else "fail"
        out.append(Check("Sunucu", "API", level, f"{url} → HTTP {r.status_code}"))
    except httpx.HTTPError as e:
        out.append(
            Check(
                "Sunucu",
                "API",
                "fail",
                f"{url} yanıt vermiyor ({type(e).__name__})",
                "Servis çalışıyor mu? Başka port kullanılıyorsa: depogoz doctor --url http://…",
            )
        )
    return out


# --- disk ve veritabanı --------------------------------------------------------------------------


def check_storage() -> list[Check]:
    s = get_settings()
    out = []
    try:
        free = shutil.disk_usage(s.data_dir).free / 1e9
        level = "fail" if free < DISK_FAIL_GB else "warn" if free < DISK_WARN_GB else "ok"
        out.append(
            Check(
                "Depolama",
                "Boş disk",
                level,
                f"{free:.1f} GB ({s.data_dir.resolve()})",
                "" if level == "ok" else "Eski taramaları silin ya da captures klasörünü taşıyın",
            )
        )
    except OSError as e:
        out.append(Check("Depolama", "Boş disk", "fail", str(e)))
    try:
        from sqlalchemy import func, select

        from ..db import SessionLocal, init_db
        from ..models import Location, Warehouse

        init_db()
        with SessionLocal() as session:
            wh = session.scalar(select(func.count(Warehouse.id))) or 0
            locs = session.scalar(select(func.count(Location.id))) or 0
        out.append(
            Check(
                "Depolama",
                "Veritabanı",
                "ok" if wh else "warn",
                f"{wh} depo, {locs} göz",
                "" if wh else "Depo tanımlı değil: arayüzden depo ve raf ekleyin",
            )
        )
    except Exception as e:
        out.append(Check("Depolama", "Veritabanı", "fail", f"açılamadı: {e}"))
    return out


# --- ayarlar ve donanım -----------------------------------------------------------------------


def check_settings(on_jetson: bool) -> list[Check]:
    sim = store.simulation
    cams = [n for n in store.cameras.nodes if n.enabled]
    return [
        Check(
            "Ayarlar",
            "Kip",
            "warn" if sim and on_jetson else "ok",
            "simülasyon" if sim else "gerçek donanım",
            "Jetson'da simülasyon açık: Ayarlar → Robot → Simülasyon" if sim and on_jetson else "",
        ),
        Check(
            "Ayarlar",
            "Kameralar",
            "ok" if cams else "fail",
            ", ".join(f"{n.id} ({n.kind})" for n in cams) or "etkin kamera yok",
            "" if cams else "Ayarlar → Kameralar",
        ),
    ]


def check_serial(found: list[portlib.PortInfo] | None = None) -> list[Check]:
    if store.simulation:
        return [Check("Donanım", "USB seri", "skip", "simülasyon")]
    found = portlib.list_ports() if found is None else found
    hints = {p.hint for p in found}
    listing = ", ".join(f"{p.device} ({p.hint or '?'})" for p in found) or "hiçbiri"
    out = [Check("Donanım", "USB seri aygıtlar", "ok" if found else "fail", listing)]
    drive_cfg = store.robot.drive_port
    drive_ok = (
        Path(drive_cfg).exists()
        if drive_cfg != "auto"
        else bool(hints & {"arduino", "ch340", "ftdi"})
    )
    out.append(
        Check(
            "Donanım",
            "Sürüş kartı (Arduino)",
            "ok" if drive_ok else "fail",
            "takılı" if drive_ok else "bulunamadı",
            "" if drive_ok else "USB kablosu ve kartın gücü; `depogoz ports` ile bakın",
        )
    )
    lc = store.lidar
    if lc.driver == "off":
        out.append(Check("Donanım", "LiDAR", "skip", "kapalı (Ayarlar → LiDAR)"))
    elif lc.port.startswith("tcp://"):
        out.append(Check("Donanım", "LiDAR", "skip", f"ağ üzerinden: {lc.port}"))
    else:
        want = (
            {"hokuyo"}
            if lc.driver == "hokuyo"
            else {"cp210x"}
            if lc.driver == "rplidar"
            else {"hokuyo", "cp210x"}
        )
        ok = Path(lc.port).exists() if lc.port != "auto" else bool(hints & want)
        out.append(
            Check(
                "Donanım",
                "LiDAR",
                "ok" if ok else "fail",
                "takılı" if ok else "bulunamadı",
                "" if ok else "LiDAR'ın 12 V beslemesi ve USB kablosu",
            )
        )
    return out


def check_realsense(query: Callable[[], list[str]] | None = None) -> list[Check]:
    if store.simulation:
        return [Check("Donanım", "RealSense", "skip", "simülasyon")]
    if not store.depth.enabled:
        return [Check("Donanım", "RealSense", "skip", "kapalı (Ayarlar → Derinlik)")]
    if query is None:
        try:
            import pyrealsense2 as rs  # type: ignore[import-not-found]
        except ImportError:
            return [
                Check(
                    "Donanım",
                    "RealSense",
                    "fail",
                    "pyrealsense2 kurulu değil",
                    'pip install -e ".[realsense]"',
                )
            ]

        def query() -> list[str]:
            return [d.get_info(rs.camera_info.serial_number) for d in rs.context().query_devices()]

    try:
        serials = query()
    except Exception as e:
        return [Check("Donanım", "RealSense", "fail", f"sorgulanamadı: {e}")]
    want = store.depth.serial
    if not serials:
        return [
            Check("Donanım", "RealSense", "fail", "bulunamadı", "USB 3 portuna takılı mı? (mavi)")
        ]
    if want and want not in serials:
        return [Check("Donanım", "RealSense", "fail", f"{want} yok; bulunan: {', '.join(serials)}")]
    return [Check("Donanım", "RealSense", "ok", ", ".join(serials))]


# --- kamera Pi'leri -----------------------------------------------------------------------------


def expected_pi_version() -> str | None:
    """Depodaki Pi ajanının sürümü (Pi'lerdeki bununla aynı olmalı)."""
    try:
        text = (REPO / "pi" / "depogoz_cam.py").read_text(encoding="utf-8")
    except OSError:
        return None
    m = re.search(r'^VERSION\s*=\s*"([^"]+)"', text, re.M)
    return m.group(1) if m else None


def _ver(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def check_pis(
    targets: dict | None = None,
    get: Callable[[str], dict] | None = None,
    listen_s: float = 4.0,
) -> list[Check]:
    from .pi_kapat import collect_targets

    if store.simulation:
        return [Check("Kamera Pi'leri", "Pi'ler", "skip", "simülasyon")]
    wanted = [n.id for n in store.cameras.nodes if n.enabled and n.kind == "pi"]
    if not wanted:
        return [Check("Kamera Pi'leri", "Pi'ler", "skip", "ayarda Pi kamerası yok")]
    targets = collect_targets(listen_s) if targets is None else targets
    key = store.cameras.shared_key
    if get is None:
        client = httpx.Client(timeout=3.0, headers={"X-DepoGoz-Key": key} if key else {})

        def get(url: str) -> dict:
            r = client.get(f"{url}/api/status")
            r.raise_for_status()
            return r.json()

    want_v = expected_pi_version()
    out = []
    for cam_id in wanted:
        t = targets.get(cam_id)
        if t is None:
            out.append(
                Check(
                    "Kamera Pi'leri",
                    cam_id,
                    "fail",
                    "ağda bulunamadı (adres yok, duyuru gelmedi)",
                    "Pi açık mı, robot ağına bağlı mı? Gücü: Pi'nin yeşil ışığı",
                )
            )
            continue
        try:
            st = get(t.url)
        except Exception as e:
            out.append(
                Check(
                    "Kamera Pi'leri",
                    cam_id,
                    "fail",
                    f"{t.url} yanıt vermiyor ({type(e).__name__})",
                    "Pi'de: sudo systemctl status depogoz-cam",
                )
            )
            continue
        v = str(st.get("version", "?"))
        notes, level, hint = [f"{t.url}", f"ajan {v}"], "ok", ""
        if st.get("temp_c") is not None:
            notes.append(f"{st['temp_c']:.0f} °C")
            if st["temp_c"] >= PI_HOT_C:
                level, hint = "warn", "Pi ısınıyor: soğutucu / hava akışı"
        if want_v and v != "?" and _ver(v) < _ver(want_v):
            level, hint = "warn", f"Ajan eski (depoda {want_v}): Pi'de pi/kur.sh'yi çalıştırın"
        if st.get("warning"):
            notes.append(str(st["warning"]))
            level = "warn"
            hint = hint or "Düşük voltaj ise Pi'nin beslemesini (5 V, kalın kablo) kontrol edin"
        if st.get("error"):
            notes.append(f"kamera: {st['error']}")
            level, hint = "fail", "Kamera kablosu / HAT kanalı; Pi'yi yeniden başlatın"
        out.append(Check("Kamera Pi'leri", cam_id, level, " · ".join(notes), hint))
    extra = sorted(set(targets) - set(wanted))
    if extra:
        out.append(
            Check(
                "Kamera Pi'leri", "Ayarda olmayan", "warn", ", ".join(extra), "Ayarlar → Kameralar"
            )
        )
    return out


# --- hepsi ------------------------------------------------------------------------------------


def run_all(url: str = "http://127.0.0.1:8000", listen_s: float = 4.0) -> list[Check]:
    on_jetson = is_jetson()
    checks: list[Check] = []
    steps: Iterable[Callable[[], list[Check]]] = (
        check_software,
        lambda: check_service(url),
        check_storage,
        lambda: check_settings(on_jetson),
        check_serial,
        check_realsense,
        lambda: check_pis(listen_s=listen_s),
    )
    for step in steps:
        try:
            checks += step()
        except Exception as e:  # bir denetimin hatası ötekileri durdurmasın
            checks.append(Check("Denetim", getattr(step, "__name__", "?"), "fail", f"hata: {e}"))
    return checks


def render(checks: list[Check], color: bool | None = None) -> str:
    color = sys.stdout.isatty() and os.name != "nt" if color is None else color
    paint = {"ok": "32", "warn": "33", "fail": "31", "skip": "90"}
    lines, group = [], None
    for c in checks:
        if c.group != group:
            group = c.group
            lines.append(f"\n{group}")
        icon = ICON[c.level]
        if color:
            icon = f"\033[{paint[c.level]}m{icon}\033[0m"
        lines.append(f"  {icon} {c.name:<22} {c.message}")
        if c.hint and c.level in ("warn", "fail"):
            lines.append(f"      → {c.hint}")
    n = {k: sum(1 for c in checks if c.level == k) for k in ICON}
    lines.append(f"\n{n['ok']} tamam, {n['warn']} dikkat, {n['fail']} sorun, {n['skip']} atlandı")
    return "\n".join(lines).lstrip("\n")


def as_json(checks: list[Check]) -> list[dict]:
    return [asdict(c) for c in checks]
