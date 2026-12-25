"""USB seri portlarının bulunması ve sürücüler arasında paylaştırılması.

Arduino Uno ve Hokuyo LiDAR'ın ikisi de `/dev/ttyACM*` olarak görünür ve numaraları takılma
sırasına göre değişir; bu yüzden port adına değil USB kimliğine (VID) ve el sıkışmaya bakılır.
Aynı portu iki sürücü birden yoklamasın diye sahiplik burada tutulur.
"""

from __future__ import annotations

import threading
from dataclasses import asdict, dataclass

# USB üretici kimlikleri → ne olabileceğine dair ipucu.
_HINTS = {
    0x15D1: "hokuyo",  # Hokuyo URG / UTM / UBG
    0x2341: "arduino",  # Arduino SA
    0x2A03: "arduino",  # Arduino.org
    0x1A86: "ch340",  # klon Arduino'ların çoğu
    0x10C4: "cp210x",  # RPLIDAR / YDLIDAR adaptörleri, bazı kartlar
    0x0403: "ftdi",
    0x2E8A: "pico",  # Raspberry Pi Pico (enkoder sayacı)
}

# Hangi sürücü hangi ipucunu önce dener.
DRIVE_HINTS = ("arduino", "ch340", "ftdi", "cp210x", None)
RPLIDAR_HINTS = ("cp210x", "ftdi", "ch340", None)
HOKUYO_HINTS = ("hokuyo", None)
ENCODER_HINTS = ("pico",)
MAST_HINTS = ("ch340", "arduino")


@dataclass(frozen=True)
class PortInfo:
    device: str
    description: str
    vid: int | None
    pid: int | None
    serial_number: str | None
    hint: str | None

    def as_dict(self) -> dict:
        d = asdict(self)
        d["usb_id"] = f"{self.vid:04x}:{self.pid:04x}" if self.vid is not None else None
        return d


def list_ports() -> list[PortInfo]:
    """USB üzerinden gelen seri portlar (dahili UART'lar ve Bluetooth portları hariç)."""
    try:
        from serial.tools import list_ports as lp
    except ImportError:
        return []
    out = []
    for p in lp.comports():
        if p.vid is None:
            continue
        out.append(
            PortInfo(
                device=p.device,
                description=p.description or "",
                vid=p.vid,
                pid=p.pid,
                serial_number=p.serial_number,
                hint=_HINTS.get(p.vid),
            )
        )
    return sorted(out, key=lambda p: p.device)


_lock = threading.Lock()
_owners: dict[str, str] = {}
# Yoklama sırayla yapılır: iki sürücü aynı anda aynı porta yazıp birbirinin yanıtını bozmasın.
probe_lock = threading.Lock()


def claim(device: str, owner: str) -> bool:
    with _lock:
        current = _owners.get(device)
        if current not in (None, owner):
            return False
        _owners[device] = owner
        return True


def release(device: str | None, owner: str) -> None:
    if device is None:
        return
    with _lock:
        if _owners.get(device) == owner:
            del _owners[device]


def owner_of(device: str) -> str | None:
    with _lock:
        return _owners.get(device)


def candidates(configured: str, hints: tuple[str | None, ...], owner: str) -> list[str]:
    """Sürücünün deneyeceği portlar, en olası olandan başlayarak.

    `configured` "auto" değilse yalnız o port denenir. "auto" ise başkasının sahiplenmediği
    USB portları ipucu sırasına göre dizilir; ipucu listede yoksa port hiç denenmez.
    """
    if configured and configured != "auto":
        return [configured]
    ports = [p for p in list_ports() if owner_of(p.device) in (None, owner)]
    order = {h: i for i, h in enumerate(hints)}
    ports = [p for p in ports if p.hint in order]
    return [p.device for p in sorted(ports, key=lambda p: (order[p.hint], p.device))]
