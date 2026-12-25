"""Direk (vinç) motoru: Arduino Uno + BTS7960, sürüş kartından ayrı kart. `firmware/direk`.

Deneme içindir: yukarı / aşağı komutu "dur" denene kadar sürer. LİMİT ANAHTARI YOK; direk uca
gelince motor kendiliğinden durmaz. Motoru şunların her biri tek başına durdurur:
  1. "Dur" ve acil duruş.
  2. Komutu veren ekran susarsa (sayfa kapandı, ağ koptu) `KEEPALIVE_S` sonra bu sürücü.
  3. Seri hat susarsa kartın kendi bekçisi (0,6 sn).

Kart ancak direk paneli açıkken aranır: arama portu açar, bu da takılı Arduino'yu yeniden
başlatır; kullanılmadığı zaman öteki kartların bağlanmasına karışmasın.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import asdict, dataclass

from ..services.settings_store import RobotSettings
from . import ports, protocol

log = logging.getLogger("depogoz.direk")

NAME = "depogoz-direk"
FULL_POWER = 255
KEEPALIVE_S = 3.0
SEND_PERIOD_S = 0.1
RX_TIMEOUT_S = 1.5
BOOT_SILENCE_S = 2.3  # Uno açılırken porta yazılmaz
HANDSHAKE_S = 5.0


@dataclass
class MastState:
    connected: bool = False
    direction: int = 0  # istenen: 1 yukarı, -1 aşağı, 0 dur
    power: int = 0  # kartın motora verdiği (-255..255; + yukarı)
    firmware: str | None = None
    port: str | None = None
    error: str | None = None
    stopped_by: str | None = None  # kendiliğinden durduysa nedeni

    def as_dict(self) -> dict:
        return asdict(self)


class _Command:
    """İstenen yön ve ekranın canlılık denetimi; gerçek ve sanal direkte ortak."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._direction = 0
        self._seen = float("-inf")
        self._stopped_by: str | None = None

    def touch(self) -> None:
        """Direk panelinin açık olduğunu bildirir."""
        with self._lock:
            self._expire()
            self._seen = time.monotonic()

    def move(self, direction: int) -> None:
        with self._lock:
            self._direction = direction
            self._seen = time.monotonic()
            self._stopped_by = None

    def halt(self, reason: str | None = None) -> None:
        with self._lock:
            if self._direction != 0:
                self._stopped_by = reason
            self._direction = 0

    def _expire(self) -> None:
        if self._direction != 0 and time.monotonic() - self._seen > KEEPALIVE_S:
            self._direction = 0
            self._stopped_by = "Ekranla bağlantı kesildi"

    def _wanted(self) -> tuple[int, str | None]:
        with self._lock:
            self._expire()
            return self._direction, self._stopped_by

    def _watched(self) -> bool:
        with self._lock:
            return time.monotonic() - self._seen <= KEEPALIVE_S


class SimMast(_Command):
    kind = "sim"

    def start(self) -> None: ...

    def stop(self) -> None:
        self.halt()

    def state(self) -> MastState:
        d, why = self._wanted()
        return MastState(True, d, d * FULL_POWER, firmware="simülasyon", port="sim", stopped_by=why)


class SerialMast(_Command):
    kind = "serial"
    OWNER = "mast"

    def __init__(self, cfg: RobotSettings, opener=None) -> None:
        super().__init__()
        self.cfg = cfg
        self._open = opener or self._open_serial
        self._state = MastState()
        self._last_rx = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="direk", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.halt()
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3)

    def state(self) -> MastState:
        d, why = self._wanted()
        with self._lock:
            s = MastState(**asdict(self._state))
        s.direction, s.stopped_by = d, why
        return s

    @staticmethod
    def _open_serial(device: str):
        import serial

        return serial.Serial(device, 115200, timeout=0.02, write_timeout=0.5)

    def _run(self) -> None:
        while not self._stop.is_set():
            if not self._watched():
                self._stop.wait(0.2)
                continue
            conn = device = None
            try:
                found = self._connect()
                if found is None:
                    self._stop.wait(2.0)
                    continue
                conn, device = found
                self._session(conn)
            except Exception as e:  # port koptu, zaman aşımı...
                self.halt("Direk kartının bağlantısı koptu")
                with self._lock:
                    self._state.error = str(e) or type(e).__name__
                log.warning("Direk kartı bağlantısı kesildi: %s", e)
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
                    self._state = MastState(error=self._state.error)
            self._stop.wait(1.0)

    def _connect(self):
        devices = ports.candidates(self.cfg.mast_port, ports.MAST_HINTS, self.OWNER)
        last = "Direk kartı yanıt vermedi (firmware/direk yüklü mü?)"
        if not devices:
            last = "Direk kartı bulunamadı (USB'ye takılı mı?)"
        for device in devices:
            if self._stop.is_set():
                return None
            with ports.probe_lock:
                if not ports.claim(device, self.OWNER):
                    continue
                conn = None
                try:
                    conn = self._open(device)
                    firmware = self._handshake(conn)
                except Exception as e:
                    firmware, last = None, f"{device}: {e}"
                if firmware is None:
                    if conn is not None:
                        try:
                            conn.close()
                        except Exception:
                            pass
                    ports.release(device, self.OWNER)
                    continue
            with self._lock:
                self._state = MastState(connected=True, port=device, firmware=firmware)
                self._last_rx = time.monotonic()
            log.info("Direk kartı bağlandı: %s (%s)", device, firmware)
            return conn, device
        with self._lock:
            self._state.error = last
        return None

    def _handshake(self, conn) -> str | None:
        buf = bytearray()
        t0 = time.monotonic()
        next_ask = t0 + BOOT_SILENCE_S
        while time.monotonic() - t0 < HANDSHAKE_S and not self._stop.is_set():
            now = time.monotonic()
            if now >= next_ask:
                conn.write(protocol.CMD_IDENT)
                next_ask = now + 1.0
            buf += conn.read(256)
            while b"\n" in buf:
                line, _, rest = bytes(buf).partition(b"\n")
                buf = bytearray(rest)
                payload, ok = protocol.unframe(line)
                parts = payload.split()
                if ok and len(parts) >= 3 and parts[0] == "ID":
                    # Başka bir DepoGöz kartıysa (sürüş kartı) beklemeden bırak.
                    return f"{NAME} {parts[2]}" if parts[1] == NAME else None
            if len(buf) > 4096:
                return None
        return None

    def _session(self, conn) -> None:
        buf = bytearray()
        last_tx, sent = 0.0, 0
        sign = -1 if self.cfg.mast_invert else 1
        while not self._stop.is_set():
            now = time.monotonic()
            d, _ = self._wanted()
            if d == 0 and sent != 0:
                conn.write(protocol.CMD_STOP)
            if d != sent or now - last_tx >= SEND_PERIOD_S:
                conn.write(protocol.frame(f"M {d * sign * FULL_POWER}"))
                last_tx, sent = now, d
            buf += conn.read(256)
            while b"\n" in buf:
                line, _, rest = bytes(buf).partition(b"\n")
                buf = bytearray(rest)
                self._handle(line, sign)
            if len(buf) > 4096:
                buf.clear()
            if time.monotonic() - self._last_rx > RX_TIMEOUT_S:
                raise TimeoutError("Direk kartından veri gelmiyor")

    def _handle(self, line: bytes, sign: int) -> None:
        payload, ok = protocol.unframe(line)
        parts = payload.split()
        if not ok or len(parts) != 4 or parts[0] != "D":
            return
        try:
            power = int(parts[2]) * sign
        except ValueError:
            return
        with self._lock:
            self._last_rx = time.monotonic()
            self._state.power = power
