"""Sürüş kartı sürücüleri: gerçek (Arduino, seri port) ve sanal (simülasyon dünyası).

Üç katmanlı durdurma güvencesi vardır; herhangi biri tek başına motorları durdurur:
  1. Çalışma zamanı, taze komut gelmeyince hedefi sıfırlar.
  2. Bu sürücü, çalışma zamanı `set()` çağırmayı keserse karta sıfır yollar.
  3. Kart (firmware), seri hattan komut kesilirse kendi bekçisiyle durur.
"""

from __future__ import annotations

import logging
import math
import threading
import time
from dataclasses import asdict, dataclass
from typing import Protocol

from ..services.settings_store import RobotSettings
from . import ports, protocol
from .world import SimWorld

log = logging.getLogger("depogoz.surus")

SEND_PERIOD_S = 0.05  # karta komut yineleme aralığı (20 Hz)
BOOT_SILENCE_S = 2.3  # Uno açılırken (önyükleyici) porta yazılmaz; yazılırsa kart yeniden başlar
RX_TIMEOUT_S = 1.5


@dataclass
class DriveState:
    connected: bool = False
    enabled: bool = False
    left: float = 0.0  # uygulanan görev oranı (mantıksal sol), [−1, 1]
    right: float = 0.0
    enc_left: int = 0
    enc_right: int = 0
    battery_v: float | None = None
    current: tuple[float, float] | None = None  # motor akımı (A), mantıksal sol/sağ
    current_peak: tuple[float, float] | None = None
    estop_input: bool = False
    watchdog: bool = False
    fault: bool = False
    firmware: str | None = None
    port: str | None = None
    error: str | None = None
    rx_age_s: float | None = None

    def as_dict(self) -> dict:
        return asdict(self)


class Drive(Protocol):
    kind: str

    def start(self) -> None: ...
    def stop(self) -> None: ...
    def set(self, left: float, right: float) -> None: ...
    def halt(self) -> None: ...
    def reset_encoders(self) -> None: ...
    def state(self) -> DriveState: ...


class SimDrive:
    kind = "sim"

    def __init__(self, world: SimWorld, cfg: RobotSettings) -> None:
        self.world = world
        self.cfg = cfg
        self._enc0 = (0.0, 0.0)

    def start(self) -> None:
        self.world.timeout_s = self.cfg.command_timeout_ms / 1000
        self.world.enabled = True

    def stop(self) -> None:
        self.world.halt()
        self.world.enabled = False

    def set(self, left: float, right: float) -> None:
        self.world.command(left, right)

    def halt(self) -> None:
        self.world.halt()

    def reset_encoders(self) -> None:
        self._enc0 = (self.world.odo[0], self.world.odo[1])

    def state(self) -> DriveState:
        w = self.world
        current = w.motor_current()
        per_m = (
            self.cfg.encoder_ticks_per_rev / (math.pi * self.cfg.wheel_diameter_m)
            if self.cfg.encoder_ticks_per_rev
            else 0.0
        )
        return DriveState(
            connected=True,
            enabled=w.enabled,
            left=w.duty[0],
            right=w.duty[1],
            enc_left=round((w.odo[0] - self._enc0[0]) * per_m),
            enc_right=round((w.odo[1] - self._enc0[1]) * per_m),
            battery_v=round(w.battery_v, 2),
            current=current,
            current_peak=current,
            estop_input=w.estop_input,
            fault=w.driver_fault,
            watchdog=w.watchdog,
            firmware="simülasyon",
            port="sim",
            rx_age_s=0.0,
        )


class SerialDrive:
    """Arduino sürüş kartı. Tek iş parçacığı portu bulur, el sıkışır, okur ve yazar."""

    kind = "serial"
    OWNER = "drive"

    def __init__(self, cfg: RobotSettings, opener=None) -> None:
        self.cfg = cfg
        self._open = opener or self._open_serial
        self._lock = threading.Lock()
        self._state = DriveState()
        self._target = (0.0, 0.0)
        self._target_at = 0.0
        self._halt = False
        self._reset_enc = False
        # Kart oturum sırasında yeniden başlarsa (gerilim düşmesi vb.) motorları kapalı açar:
        # ayarları ve "etkin" komutunu yeniden yollamak için.
        self._resync = False
        self._session_t0 = 0.0
        self._prev_ms: int | None = None
        self._prev_flags: int | None = None
        self._last_rx = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # --- dış arayüz ----------------------------------------------------------------------

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="surus-karti", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3)

    def set(self, left: float, right: float) -> None:
        with self._lock:
            self._target = (left, right)
            self._target_at = time.monotonic()
            self._halt = False

    def halt(self) -> None:
        with self._lock:
            self._target = (0.0, 0.0)
            self._halt = True

    def reset_encoders(self) -> None:
        with self._lock:
            self._reset_enc = True

    def state(self) -> DriveState:
        with self._lock:
            s = DriveState(**asdict(self._state))
            s.rx_age_s = round(time.monotonic() - self._last_rx, 2) if s.connected else None
        return s

    # --- yön eşlemesi (ayarlardaki ters/çapraz bağlantı düzeltmeleri) ------------------------

    def _to_wire(self, left: float, right: float) -> tuple[float, float]:
        if self.cfg.invert_left:
            left = -left
        if self.cfg.invert_right:
            right = -right
        return (right, left) if self.cfg.swap_sides else (left, right)

    def _from_wire(self, a: float, b: float) -> tuple[float, float]:
        left, right = (b, a) if self.cfg.swap_sides else (a, b)
        return (-left if self.cfg.invert_left else left, -right if self.cfg.invert_right else right)

    # --- bağlantı ------------------------------------------------------------------------

    @staticmethod
    def _open_serial(device: str, baud: int):
        import serial

        return serial.Serial(device, baud, timeout=0.02, write_timeout=0.5)

    def _run(self) -> None:
        while not self._stop.is_set():
            conn = None
            device = None
            try:
                found = self._connect()
                if found is None:
                    self._stop.wait(2.0)
                    continue
                conn, device = found
                self._session(conn)
            except Exception as e:  # port koptu, zaman aşımı...
                with self._lock:
                    self._state.error = str(e) or type(e).__name__
                log.warning("Sürüş kartı bağlantısı kesildi: %s", e)
            finally:
                if conn is not None:
                    try:
                        conn.write(protocol.CMD_STOP)
                    except Exception:
                        pass
                    try:
                        conn.close()
                    except Exception:
                        pass
                ports.release(device, self.OWNER)
                with self._lock:
                    err = self._state.error
                    self._state = DriveState(error=err)
            self._stop.wait(1.0)

    def _connect(self):
        devices = ports.candidates(self.cfg.drive_port, ports.DRIVE_HINTS, self.OWNER)
        if not devices:
            with self._lock:
                self._state.error = "Sürüş kartı bulunamadı (USB'ye takılı mı?)"
            return None
        last = "Sürüş kartı yanıt vermedi"
        for device in devices:
            if self._stop.is_set():
                return None
            with ports.probe_lock:
                if not ports.claim(device, self.OWNER):
                    continue
                conn = None
                try:
                    conn = self._open(device, self.cfg.drive_baud)
                    info = self._handshake(conn)
                except Exception as e:
                    info, last = None, f"{device}: {e}"
                if info is None:
                    if conn is not None:
                        try:
                            conn.close()
                        except Exception:
                            pass
                    ports.release(device, self.OWNER)
                    continue
            conn.write(protocol.cmd_config("minpwm", self.cfg.min_pwm))
            conn.write(protocol.cmd_config("timeout", self.cfg.command_timeout_ms))
            conn.write(protocol.cmd_enable(True))
            self._prev_ms = self._prev_flags = None
            self._session_t0 = time.monotonic()
            with self._lock:
                self._state = DriveState(
                    connected=True,
                    port=device,
                    firmware=f"{info.get('name')} {info.get('version')}",
                )
                self._last_rx = time.monotonic()
            log.info("Sürüş kartı bağlandı: %s (%s)", device, info)
            return conn, device
        with self._lock:
            self._state.error = last
        return None

    def _handshake(self, conn) -> dict | None:
        """Kartın kimlik satırını bekler. Uno port açılınca yeniden başlar; önyükleyici
        çalışırken yazılan bayt kartı tekrar sıfırlar, bu yüzden önce sessizce dinlenir."""
        buf = bytearray()
        t0 = time.monotonic()
        next_ask = t0 + BOOT_SILENCE_S
        while time.monotonic() - t0 < BOOT_SILENCE_S + 3.2 and not self._stop.is_set():
            now = time.monotonic()
            if now >= next_ask:
                conn.write(protocol.CMD_IDENT)
                next_ask = now + 1.0
            buf += conn.read(256)
            while b"\n" in buf:
                line, _, rest = bytes(buf).partition(b"\n")
                buf = bytearray(rest)
                payload, ok = protocol.unframe(line)
                info = protocol.parse_ident(payload) if ok else None
                if info is not None:
                    return info
            if len(buf) > 4096:
                return None  # satır sonu gelmiyor: bu bizim kartımız değil
        return None

    def _session(self, conn) -> None:
        buf = bytearray()
        last_tx = 0.0
        timeout_s = self.cfg.command_timeout_ms / 1000
        while not self._stop.is_set():
            now = time.monotonic()
            if now - last_tx >= SEND_PERIOD_S:
                with self._lock:
                    target, fresh = self._target, now - self._target_at < timeout_s
                    halt, self._halt = self._halt, False
                    reset_enc, self._reset_enc = self._reset_enc, False
                    resync, self._resync = self._resync, False
                if resync:
                    conn.write(protocol.cmd_config("minpwm", self.cfg.min_pwm))
                    conn.write(protocol.cmd_config("timeout", self.cfg.command_timeout_ms))
                    conn.write(protocol.cmd_enable(True))
                if halt:
                    conn.write(protocol.CMD_STOP)
                if reset_enc:
                    conn.write(protocol.CMD_RESET_ENCODERS)
                left, right = self._to_wire(*target) if fresh else (0.0, 0.0)
                conn.write(protocol.cmd_motor(left, right))
                last_tx = now
            buf += conn.read(512)
            while b"\n" in buf:
                line, _, rest = bytes(buf).partition(b"\n")
                buf = bytearray(rest)
                self._handle(line)
            if len(buf) > 4096:
                buf.clear()
            if time.monotonic() - self._last_rx > RX_TIMEOUT_S:
                raise TimeoutError("Sürüş kartından veri gelmiyor")

    resets = 0  # oturumda görülen kendiliğinden yeniden başlama sayısı

    def _watch_flags(self, tel: protocol.Telemetry) -> None:
        """Kartın yeniden başlamasını ve arıza / bekçi bayraklarının değişimini kaydeder."""
        prev_ms, prev_flags = self._prev_ms, self._prev_flags
        self._prev_ms, self._prev_flags = tel.ms, tel.flags
        if prev_ms is not None and tel.ms + 1000 < prev_ms:  # sayaç geri gitti: yeniden başladı
            log.warning("Sürüş kartı yeniden başladı (sayaç %d → %d ms)", prev_ms, tel.ms)
            with self._lock:
                self._resync = True
                self.resets += 1
        if prev_flags is None:
            return
        changed = prev_flags ^ tel.flags
        if changed & protocol.FLAG_FAULT:
            if tel.fault:
                log.warning("Motor sürücü ARIZA bildirdi (aşırı akım / ısı / düşük gerilim)")
            else:
                log.info("Motor sürücü arızası kalktı")
        if changed & protocol.FLAG_WATCHDOG and tel.watchdog:
            log.warning("Sürüş kartı bekçisi tetiklendi: Jetson'dan komut gecikti")
        if changed & protocol.FLAG_ENABLED and not tel.enabled and not self._resync:
            log.warning("Sürüş kartı motorları devreden çıkardı; yeniden etkinleştiriliyor")
            with self._lock:
                self._resync = True

    def _handle(self, line: bytes) -> None:
        payload, ok = protocol.unframe(line)
        if not ok or not payload:
            return
        tel = protocol.parse_telemetry(payload)
        if tel is not None:
            self._watch_flags(tel)
            left, right = self._from_wire(tel.left, tel.right)
            enc_l, enc_r = self._from_wire(tel.enc_left, tel.enc_right)
            with self._lock:
                s = self._state
                s.left, s.right = left, right
                s.enc_left, s.enc_right = int(enc_l), int(enc_r)
                s.battery_v = tel.battery_v
                if tel.current is not None and tel.current_peak is not None:
                    # Akım işaretsizdir: yalnız sol/sağ eşlemesi uygulanır, ters çevirme değil.
                    sw = self.cfg.swap_sides
                    s.current = tel.current[::-1] if sw else tel.current
                    s.current_peak = tel.current_peak[::-1] if sw else tel.current_peak
                s.enabled, s.watchdog = tel.enabled, tel.watchdog
                s.estop_input, s.fault = tel.estop, tel.fault
                s.error = None
                self._last_rx = time.monotonic()
            return
        if payload.startswith("ERR"):
            log.warning("Sürüş kartı: %s", payload)
            with self._lock:
                self._state.error = payload
        elif payload.startswith("ID") and time.monotonic() - self._session_t0 > 3.0:
            # Oturum sürerken kimlik satırı: kart kendiliğinden yeniden başladı. (İlk saniyeler
            # el sıkışmadaki "I" sorgusunun geç gelen yanıtı olabilir.)
            log.warning("Sürüş kartı yeniden başladı (güç düşmesi?); yeniden etkinleştiriliyor")
            with self._lock:
                self._last_rx = time.monotonic()
                self._resync = True
                self.resets += 1
        elif payload.startswith(("OK", "PONG")):
            with self._lock:
                self._last_rx = time.monotonic()
