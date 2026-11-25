"""Teker enkoderi sayacı (Raspberry Pi Pico W/WH, USB seri).

Enkoderler Arduino Uno'ya bağlı değildir: tekerin bir turunda ~1,27 milyon kenar vardır ve Uno
bunları sayarken komutları ve bekçiyi işleyemez (23 Kasım ölçümü). Pico sinyalleri donanımla
(PIO) sayıp saniyede 50 kez yollar; yazılımı `pico/main.py`.

Satırlar (sürüş kartıyla aynı `*HH` sağlaması):
  ID depogoz-enkoder <sürüm> hz=50
  E <ms> <sol> <sağ>          sayımlar 32 bit işaretli; taşınca başa sarar

Bu modül motorlara hiçbir şey göndermez. Pico susarsa sayaçlar "bayat" sayılır; odometri komut
tahminine döner ve otonom görev duraklar (`runtime`).
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import asdict, dataclass

from ..services.settings_store import RobotSettings
from . import ports, protocol

log = logging.getLogger("depogoz.enkoder")

NAME = "depogoz-enkoder"
STALE_S = 0.3  # bundan eski sayım kullanılmaz (50 Hz'de 15 satır)
RX_TIMEOUT_S = 2.0
HANDSHAKE_S = 5.0
WRAP = 1 << 32


def wrap_delta(new: int, old: int) -> int:
    """32 bit sayaçta iki okuma arasındaki fark (sayacın başa sarması dahil)."""
    return ((new - old + WRAP // 2) % WRAP) - WRAP // 2


@dataclass
class EncoderState:
    connected: bool = False
    left: int = 0  # ileri giderken artar (ters çevirme uygulanmış)
    right: int = 0
    epoch: int = 0  # sayaçlar sıfırlandıysa / Pico yeniden başladıysa artar: fark alınmaz
    firmware: str | None = None
    port: str | None = None
    error: str | None = None
    rx_age_s: float | None = None
    hz: float | None = None
    bad_lines: int = 0

    @property
    def fresh(self) -> bool:
        return self.connected and self.rx_age_s is not None and self.rx_age_s <= STALE_S

    def as_dict(self) -> dict:
        return asdict(self)


class PicoEncoder:
    OWNER = "enkoder"

    def __init__(self, cfg: RobotSettings, opener=None) -> None:
        self.cfg = cfg
        self._open = opener or self._open_serial
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._state = EncoderState()
        self._last_rx = 0.0
        self._ms: int | None = None
        self._lines = 0
        self._window = time.monotonic()

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="enkoder", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3)

    def state(self) -> EncoderState:
        with self._lock:
            s = EncoderState(**asdict(self._state))
            s.rx_age_s = round(time.monotonic() - self._last_rx, 3) if s.connected else None
        return s

    @staticmethod
    def _open_serial(device: str):
        import serial

        return serial.Serial(device, 115200, timeout=0.05, write_timeout=0.5)

    def _run(self) -> None:
        while not self._stop.is_set():
            conn = device = None
            try:
                found = self._connect()
                if found is None:
                    self._stop.wait(2.0)
                    continue
                conn, device = found
                self._session(conn)
            except Exception as e:
                with self._lock:
                    self._state.error = str(e) or type(e).__name__
                log.warning("Enkoder bağlantısı kesildi: %s", e)
            finally:
                if conn is not None:
                    try:
                        conn.close()
                    except Exception:
                        pass
                ports.release(device, self.OWNER)
                with self._lock:
                    epoch, err = self._state.epoch, self._state.error
                    self._state = EncoderState(epoch=epoch + 1, error=err)
                self._ms = None
            self._stop.wait(1.0)

    def _connect(self):
        devices = ports.candidates(self.cfg.encoder_port, ports.ENCODER_HINTS, self.OWNER)
        if not devices:
            with self._lock:
                self._state.error = "Enkoder kartı (Pico) bulunamadı (USB'ye takılı mı?)"
            return None
        last = "Enkoder kartı yanıt vermedi"
        for device in devices:
            if self._stop.is_set():
                return None
            # probe_lock gerekmez: yalnız Pico'nun USB kimliğini taşıyan portlar denenir.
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
                self._state.connected = True
                self._state.firmware = firmware
                self._state.port = device
                self._state.error = None
                self._last_rx = time.monotonic()
            self._lines, self._window = 0, time.monotonic()
            log.info("Enkoder bağlandı: %s (%s)", device, firmware)
            return conn, device
        with self._lock:
            self._state.error = last
        return None

    def _handshake(self, conn) -> str | None:
        """Kimlik satırını bekler. Pico komut istemindeyse (program durdurulmuşsa) Ctrl-D ile
        yeniden başlatılır; Ctrl-C hiç gönderilmez (programı durdurur)."""
        buf = bytearray()
        t0 = time.monotonic()
        conn.write(b"\nI\n")
        asked = restarted = False
        while time.monotonic() - t0 < HANDSHAKE_S and not self._stop.is_set():
            buf += conn.read(256)
            while b"\n" in buf:
                line, _, rest = bytes(buf).partition(b"\n")
                buf = bytearray(rest)
                payload, ok = protocol.unframe(line)
                parts = payload.split() if ok else []
                if len(parts) >= 3 and parts[0] == "ID" and parts[1] == NAME:
                    return f"{NAME} {parts[2]}"
            if len(buf) > 4096:
                buf.clear()
            elapsed = time.monotonic() - t0
            if not restarted and elapsed > 1.2:
                conn.write(b"\x04")
                restarted = True
            elif restarted and not asked and elapsed > 3.0:
                conn.write(b"\nI\n")
                asked = True
        return None

    def _session(self, conn) -> None:
        buf = bytearray()
        while not self._stop.is_set():
            buf += conn.read(512)
            while b"\n" in buf:
                line, _, rest = bytes(buf).partition(b"\n")
                buf = bytearray(rest)
                self._handle(line)
            if len(buf) > 4096:
                buf.clear()
            if time.monotonic() - self._last_rx > RX_TIMEOUT_S:
                raise TimeoutError("Enkoder kartından veri gelmiyor")

    def _handle(self, line: bytes) -> None:
        if b"*" not in line:
            return  # sağlamasız satır kabul edilmez (komut istemi çıktısı olabilir)
        payload, ok = protocol.unframe(line)
        parts = payload.split()
        if not ok or len(parts) != 4 or parts[0] != "E":
            if not ok:
                with self._lock:
                    self._state.bad_lines += 1
            return
        try:
            ms, left, right = int(parts[1]), int(parts[2]), int(parts[3])
        except ValueError:
            return
        now = time.monotonic()
        with self._lock:
            s = self._state
            if self._ms is not None and ms + 1000 < self._ms:  # Pico yeniden başladı
                s.epoch += 1
                log.warning("Enkoder kartı yeniden başladı")
            self._ms = ms
            s.left = -left if self.cfg.encoder_invert_left else left
            s.right = -right if self.cfg.encoder_invert_right else right
            s.error = None
            self._last_rx = now
            self._lines += 1
            if now - self._window >= 1.0:
                s.hz = round(self._lines / (now - self._window), 1)
                self._lines, self._window = 0, now
