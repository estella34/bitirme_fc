"""Jetson'a bağlı oyun kolu (PS4 DualShock 4): Linux evdev'den doğrudan okunur.

Neden evdev: JetPack 6 çekirdeğinde `joydev` yok, yani `/dev/input/js0` oluşmuyor; olay
aygıtları (`/dev/input/eventN`) ise her zaman var. Ek paket gerekmez (yalnız `struct`,
`fcntl`). Servis kullanıcısı `input` grubunda olmalıdır (jetson/depogoz.service bunu sağlar).

Tuş düzeni (kabin görünümüyle aynı seçimler; yön, hız ve görüntü sunucuda ortaktır):
  L1 (basılı tut)   hareket izni (ölü adam anahtarı)
  sol çubuk         tek çubukla sürüş: ↕ seçili yöne / tersine, ↔ dönüş (sağ çubuk kullanılmaz)
  ok tuşları        klavyedeki WASD gibi (birlikte: yay)
  ○ / □             yön seçici ileri / geri: GERİ · N · İLERİ (N'de robot yürümez)
  △ / ✕             hız kademesi yukarı / aşağı: Hassas · Normal · Hızlı
  L2                ön görüntü: renkli ↔ derinlik
  R2                ACİL DUR (kilitlenir)
  R1 + R2           acil duruşu kaldır (L1 ve çubuk bırakılmış olmalı; R2'den 1 sn sonra)
  OPTIONS           acil duruşu kaldır

Bağlantı güvencesi: evdev yalnız *değişiklik* bildirir; çubuk sabit tutulurken olay gelmez.
Bluetooth menzil dışına çıkınca çekirdek bağlantıyı saniyeler sonra düşürür ve bu sürede son
çubuk konumu geçerli kalırdı. DualShock 4'ün hareket sensörü aygıtı sürekli olay ürettiği
için "kalp atışı" olarak dinlenir: 0,6 sn olay gelmezse kol bağlı sayılmaz.
"""

from __future__ import annotations

import logging
import os
import select
import struct
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from ..services.settings_store import GamepadSettings
from .kinematics import shape_axis

log = logging.getLogger("depogoz.kol")

EV_KEY, EV_ABS = 1, 3
_EVENT = struct.Struct("llHHi")  # struct input_event (64 bit Linux): timeval, type, code, value
_ABSINFO = struct.Struct("iiiiii")
HEARTBEAT_TIMEOUT_S = 0.6
# Ok tuşlarıyla ileri + dönüş: araba gibi virajda yavaşla, tam dön. İleri hız bu orana iner,
# dönüş tamdır; böylece hız ne olursa olsun yay belirgin kalır (arayüzdeki klavyeyle aynı).
DPAD_TURN_SPEED = 0.6

PROFILES: dict[str, dict[str, dict[str, int]]] = {
    # Linux oyun kolu düzeni: hid-sony (≥4.10), hid-playstation, xpad.
    "ds4": {
        "axes": {"lx": 0, "ly": 1, "l2": 2, "rx": 3, "ry": 4, "r2": 5, "hat_x": 16, "hat_y": 17},
        "buttons": {
            "cross": 0x130, "circle": 0x131, "triangle": 0x133, "square": 0x134,
            "l1": 0x136, "r1": 0x137, "l2": 0x138, "r2": 0x139,
            "share": 0x13A, "options": 0x13B, "ps": 0x13C, "l3": 0x13D, "r3": 0x13E,
        },
    },
    # Özel sürücü yüklü değilken (hid-generic) DualShock 4'ün ham HID sırası.
    "ds4_generic": {
        "axes": {"lx": 0, "ly": 1, "rx": 2, "l2": 3, "r2": 4, "ry": 5, "hat_x": 16, "hat_y": 17},
        "buttons": {
            "square": 0x130, "cross": 0x131, "circle": 0x132, "triangle": 0x133,
            "l1": 0x134, "r1": 0x135, "l2": 0x136, "r2": 0x137,
            "share": 0x138, "options": 0x139, "l3": 0x13A, "r3": 0x13B, "ps": 0x13C,
        },
    },
}  # fmt: skip


def kernel_driver(path: str, sys_root: str = "/sys/class/input") -> str | None:
    """Olay aygıtını süren çekirdek sürücüsünün adı (ör. "hid-generic", "playstation")."""
    link = os.path.join(sys_root, os.path.basename(path), "device", "device", "driver")
    try:
        return os.path.basename(os.path.realpath(link)) if os.path.exists(link) else None
    except OSError:
        return None


def resolve_profile(setting: str, driver: str | None) -> str:
    """ "auto": PS4'e özel çekirdek sürücüsü (hid-sony / hid-playstation) varsa "ds4", kol genel
    HID sürücüsüyle okunuyorsa "ds4_generic". JetPack 6 çekirdeğinde özel sürücü yok: Jetson'da
    Bluetooth'lu PS4 kolu "ds4_generic" düzeniyle gelir (19 Kasım 2026'da görüldü)."""
    if setting != "auto":
        return setting
    return "ds4_generic" if driver == "hid-generic" else "ds4"


def _ioc_read(type_char: str, nr: int, size: int) -> int:
    return (2 << 30) | (size << 16) | (ord(type_char) << 8) | nr


def _name(fd: int) -> str:
    import fcntl

    buf = bytearray(256)
    try:
        fcntl.ioctl(fd, _ioc_read("E", 0x06, len(buf)), buf)
    except OSError:
        return ""
    return bytes(buf).split(b"\0", 1)[0].decode("utf-8", "replace")


def _bits(fd: int, ev_type: int, count: int) -> set[int]:
    import fcntl

    buf = bytearray((count + 7) // 8)
    try:
        fcntl.ioctl(fd, _ioc_read("E", 0x20 + ev_type, len(buf)), buf)
    except OSError:
        return set()
    return {i for i in range(count) if buf[i // 8] >> (i % 8) & 1}


def _absinfo(fd: int, axis: int) -> tuple[int, int, int]:
    """(değer, en küçük, en büyük)"""
    import fcntl

    buf = bytearray(_ABSINFO.size)
    fcntl.ioctl(fd, _ioc_read("E", 0x40 + axis, len(buf)), buf)
    value, lo, hi, *_ = _ABSINFO.unpack(buf)
    return value, lo, hi


@dataclass
class PadCommand:
    """Kolun o anki isteği. v, w ∈ [−1, 1]: en yüksek elle sürüş hızının oranı."""

    connected: bool = False
    deadman: bool = False
    v: float = 0.0
    w: float = 0.0
    precision: bool = False


@dataclass
class PadSnapshot:
    connected: bool = False
    name: str | None = None
    device: str | None = None
    heartbeat: bool = False  # hareket sensörü kalp atışı izleniyor mu
    error: str | None = None
    axes: dict[str, float] = field(default_factory=dict)  # adlı eksenler, [−1, 1]
    buttons: dict[str, bool] = field(default_factory=dict)
    raw_axes: dict[int, float] = field(default_factory=dict)  # evdev kodu → değer (kol testi)
    raw_buttons: list[int] = field(default_factory=list)  # basılı tuşların evdev kodları


def pad_command(
    axes: dict[str, float], buttons: dict[str, bool], cfg: GamepadSettings
) -> PadCommand:
    """Adlı eksen/tuş durumundan sürüş isteği çıkarır (donanımsız, test edilebilir)."""
    # Tek çubuk: seçilen çubuk (varsayılan sol) hem ileri-geri hem dönüş; öbür çubuğun hareketi
    # kullanılmaz (21 Kasım 2026; arayüzdeki kabin joystick'iyle aynı alışkanlık).
    sx, sy = ("rx", "ry") if cfg.drive_stick == "right" else ("lx", "ly")
    forward = shape_axis(-axes.get(sy, 0.0), cfg.deadzone, cfg.expo)  # çubuk yukarı = eksi
    turn = shape_axis(-axes.get(sx, 0.0), cfg.deadzone, cfg.expo)  # sağa = saat yönü, −ω
    # Ok tuşları klavyedeki WASD gibi: basılınca tam, ileri ile dönüş birlikteyse geniş yay.
    hx, hy = axes.get("hat_x", 0.0), axes.get("hat_y", 0.0)
    if cfg.dpad_drive and (abs(hx) > 0.5 or abs(hy) > 0.5):
        turn = -float(round(hx))
        forward = -float(round(hy)) * (DPAD_TURN_SPEED if turn else 1.0)  # yukarı ok = eksi
    # L2 artık hassas kip değil (ön görüntüyü değiştirir); hız △/✕ kademeleriyle seçilir.
    precision = False
    hold = cfg.bindings.get("deadman") or "l1"
    deadman = buttons.get(hold, False) if cfg.require_deadman else bool(forward or turn)
    if not deadman:
        forward = turn = 0.0
    return PadCommand(True, deadman, forward, turn, precision)


class GamepadReader:
    """Arka planda kolu bulur, okur, koparsa yeniden arar."""

    def __init__(self, cfg: GamepadSettings) -> None:
        self.cfg = cfg
        self.available = sys.platform.startswith("linux")
        self._lock = threading.Lock()
        self._snap = PadSnapshot(
            error=None if self.available else "Yalnız Linux'ta (Jetson) çalışır"
        )
        self._events: list[str] = []  # basılan tuş adları (çalışma zamanı tüketir)
        self._beat = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if not self.available or (self._thread and self._thread.is_alive()):
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="oyun-kolu", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)

    # --- okuma ---------------------------------------------------------------------------

    def snapshot(self) -> PadSnapshot:
        with self._lock:
            s = self._snap
            alive = s.connected and (
                not s.heartbeat or time.monotonic() - self._beat < HEARTBEAT_TIMEOUT_S
            )
            return PadSnapshot(
                alive, s.name, s.device, s.heartbeat,
                s.error if alive or not s.connected else "Koldan sinyal gelmiyor (menzil dışı?)",
                dict(s.axes), dict(s.buttons), dict(s.raw_axes), list(s.raw_buttons),
            )  # fmt: skip

    def command(self) -> PadCommand:
        s = self.snapshot()
        if not s.connected:
            return PadCommand()
        return pad_command(s.axes, s.buttons, self.cfg)

    def take_events(self) -> list[str]:
        with self._lock:
            out, self._events = self._events, []
        return out

    # --- aygıt ---------------------------------------------------------------------------

    def _find(self) -> tuple[int, str, str, int | None] | None:
        """(fd, yol, ad, kalp atışı fd'si). Oyun kolu = çubuk eksenleri + oyun tuşları olan aygıt."""
        paths = (
            [Path(self.cfg.device)]
            if self.cfg.device != "auto"
            else sorted(Path("/dev/input").glob("event*"), key=lambda p: int(p.name[5:]))
        )
        found = None
        names: dict[str, Path] = {}
        for path in paths:
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            except OSError as e:
                if self.cfg.device != "auto":
                    with self._lock:
                        self._snap.error = f"{path}: {e.strerror}"
                continue
            name = _name(fd)
            names[name] = path
            keys = _bits(fd, EV_KEY, 0x300)
            axes = _bits(fd, EV_ABS, 0x40)
            is_pad = {0, 1} <= axes and bool(keys & {0x130, 0x120})  # BTN_SOUTH / BTN_TRIGGER
            if found is None and is_pad:
                found = (fd, str(path), name)
            else:
                os.close(fd)
        if found is None:
            return None
        beat_fd = None
        sensors = names.get(found[2] + " Motion Sensors")
        if sensors is not None:
            try:
                beat_fd = os.open(sensors, os.O_RDONLY | os.O_NONBLOCK)
            except OSError:
                pass
        return (*found, beat_fd)

    def _run(self) -> None:
        while not self._stop.is_set():
            found = None
            try:
                found = self._find()
            except Exception as e:
                with self._lock:
                    self._snap.error = str(e)
            if found is None:
                self._stop.wait(2.0)
                continue
            fd, path, name, beat_fd = found
            try:
                self._session(fd, path, name, beat_fd)
            except OSError as e:
                log.info("Oyun kolu ayrıldı: %s (%s)", name, e.strerror)
            finally:
                for f in (fd, beat_fd):
                    if f is not None:
                        try:
                            os.close(f)
                        except OSError:
                            pass
                with self._lock:
                    self._snap = PadSnapshot()
            self._stop.wait(1.0)

    def _session(self, fd: int, path: str, name: str, beat_fd: int | None) -> None:
        chosen = resolve_profile(self.cfg.profile, kernel_driver(path))
        profile = PROFILES[chosen]
        axis_name = {code: n for n, code in profile["axes"].items()}
        button_name = {code: n for n, code in profile["buttons"].items()}
        ranges: dict[int, tuple[int, int]] = {}
        raw_axes: dict[int, float] = {}
        for code in _bits(fd, EV_ABS, 0x40):
            try:
                value, lo, hi = _absinfo(fd, code)
            except OSError:
                continue
            if hi > lo:
                ranges[code] = (lo, hi)
                raw_axes[code] = (value - lo) / (hi - lo) * 2 - 1
        log.info("Oyun kolu bağlandı: %s (%s)%s", name, path, " + kalp atışı" if beat_fd else "")
        pressed: set[int] = set()
        with self._lock:
            self._beat = time.monotonic()
            self._snap = PadSnapshot(
                True, name, path, beat_fd is not None, None,
                {axis_name[c]: v for c, v in raw_axes.items() if c in axis_name}, {}, dict(raw_axes), [],
            )  # fmt: skip
        fds = [f for f in (fd, beat_fd) if f is not None]
        while not self._stop.is_set():
            ready, _, _ = select.select(fds, [], [], 0.2)
            for r in ready:
                data = os.read(r, _EVENT.size * 64)
                if not data:
                    raise OSError(19, "aygıt kapandı")
                if r != fd:  # hareket sensörü: yalnız kalp atışı
                    with self._lock:
                        self._beat = time.monotonic()
                    continue
                with self._lock:
                    self._beat = time.monotonic()
                    for off in range(0, len(data) - _EVENT.size + 1, _EVENT.size):
                        _, _, etype, code, value = _EVENT.unpack_from(data, off)
                        if etype == EV_ABS and code in ranges:
                            lo, hi = ranges[code]
                            v = max(-1.0, min(1.0, (value - lo) / (hi - lo) * 2 - 1))
                            self._snap.raw_axes[code] = round(v, 3)
                            if code in axis_name:
                                self._snap.axes[axis_name[code]] = v
                        elif etype == EV_KEY:
                            if value:
                                pressed.add(code)
                            else:
                                pressed.discard(code)
                            self._snap.raw_buttons = sorted(pressed)
                            if code in button_name:
                                self._snap.buttons[button_name[code]] = bool(value)
                                if value == 1:
                                    self._events.append(button_name[code])
                                    del self._events[:-32]
