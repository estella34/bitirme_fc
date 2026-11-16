"""LiDAR ortak arayüzü, bağlantı katmanı ve sürücü seçimi."""

from __future__ import annotations

import logging
import socket
import threading
import time
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from ...services.settings_store import LidarSettings
from .. import ports

log = logging.getLogger("depogoz.lidar")


@dataclass
class Scan:
    """Bir tam tur. Açılar sensörün kendi ekseninde: 0 ileri, + saat yönünün tersi (rad).
    Geçersiz ölçümlerin menzili NaN'dır."""

    angles: np.ndarray
    ranges: np.ndarray
    stamp: float  # time.monotonic()

    def points(self) -> np.ndarray:
        """(N, 2) sensör eksenindeki geçerli noktalar (m)."""
        ok = np.isfinite(self.ranges)
        r, a = self.ranges[ok], self.angles[ok]
        return np.column_stack([r * np.cos(a), r * np.sin(a)])


class Lidar(Protocol):
    kind: str

    def start(self) -> None: ...
    def stop(self) -> None: ...
    def latest(self) -> Scan | None: ...
    def status(self) -> dict: ...


class Transport(Protocol):
    def write(self, data: bytes) -> None: ...
    def read(self, n: int) -> bytes: ...
    def close(self) -> None: ...
    def flush_input(self) -> None: ...


class SerialTransport:
    def __init__(self, device: str, baud: int, timeout: float = 0.3) -> None:
        import serial

        self._ser = serial.Serial(device, baud, timeout=timeout, write_timeout=1.0)

    def write(self, data: bytes) -> None:
        self._ser.write(data)

    def read(self, n: int) -> bytes:
        return self._ser.read(n)

    def flush_input(self) -> None:
        self._ser.reset_input_buffer()

    def set_dtr(self, level: bool) -> None:
        self._ser.dtr = level

    def close(self) -> None:
        self._ser.close()


class TcpTransport:
    """Ethernet'li Hokuyo modelleri (UST-10LX vb.): tcp://adres:10940"""

    def __init__(self, host: str, port: int, timeout: float = 0.5) -> None:
        self._sock = socket.create_connection((host, port), timeout=2.0)
        self._sock.settimeout(timeout)

    def write(self, data: bytes) -> None:
        self._sock.sendall(data)

    def read(self, n: int) -> bytes:
        try:
            return self._sock.recv(n)
        except TimeoutError:
            return b""

    def flush_input(self) -> None:
        self._sock.settimeout(0.01)
        try:
            while self._sock.recv(4096):
                pass
        except (TimeoutError, OSError):
            pass
        self._sock.settimeout(0.5)

    def close(self) -> None:
        self._sock.close()


class ThreadedLidar:
    """Sürücülerin ortak iskeleti: bağlan → oku → koparsa yeniden dene."""

    kind = "?"
    OWNER = "lidar"

    def __init__(self, cfg: LidarSettings) -> None:
        self.cfg = cfg
        self._lock = threading.Lock()
        self._scan: Scan | None = None
        self._info: dict = {}
        self._error: str | None = None
        self._connected = False
        self._port: str | None = None
        self._hz = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._stamps: list[float] = []

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name=f"lidar-{self.kind}", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3)

    def latest(self) -> Scan | None:
        with self._lock:
            return self._scan

    def status(self) -> dict:
        with self._lock:
            age = time.monotonic() - self._scan.stamp if self._scan else None
            return {
                "kind": self.kind,
                "connected": self._connected,
                "port": self._port,
                "hz": round(self._hz, 1),
                "age_s": round(age, 2) if age is not None else None,
                "points": int(np.isfinite(self._scan.ranges).sum()) if self._scan else 0,
                "error": self._error,
                **self._info,
            }

    def _publish(self, angles: np.ndarray, ranges: np.ndarray) -> None:
        now = time.monotonic()
        with self._lock:
            self._scan = Scan(angles, ranges, now)
            self._stamps = [t for t in self._stamps if now - t < 2.0] + [now]
            if len(self._stamps) > 1:
                # Saat çözünürlüğü kaba olabilir (Windows ~16 ms): iki tur aynı ana düşerse bölme.
                span = self._stamps[-1] - self._stamps[0]
                if span > 0:
                    self._hz = (len(self._stamps) - 1) / span
            self._error = None

    # Alt sınıflar doldurur -----------------------------------------------------------------

    def _candidates(self) -> list[str]:
        raise NotImplementedError

    def _open(self, device: str):
        """Portu açıp cihazı doğrular; (transport, bilgi) döndürür ya da hata fırlatır."""
        raise NotImplementedError

    def _read_loop(self, transport) -> None:
        raise NotImplementedError

    def _close(self, transport) -> None:
        transport.close()

    def _run(self) -> None:
        while not self._stop.is_set():
            transport, device = None, None
            try:
                found = self._connect()
                if found is None:
                    self._stop.wait(2.5)
                    continue
                transport, device = found
                self._read_loop(transport)
            except Exception as e:
                with self._lock:
                    self._error = str(e) or type(e).__name__
                log.warning("LiDAR (%s) bağlantısı kesildi: %s", self.kind, e)
            finally:
                if transport is not None:
                    try:
                        self._close(transport)
                    except Exception:
                        pass
                ports.release(device, self.OWNER)
                with self._lock:
                    self._connected = False
                    self._scan = None
            self._stop.wait(1.5)

    def _connect(self):
        devices = self._candidates()
        if not devices:
            with self._lock:
                self._error = "LiDAR bulunamadı (USB'ye takılı mı?)"
            return None
        last = "LiDAR yanıt vermedi"
        for device in devices:
            if self._stop.is_set():
                return None
            is_net = device.startswith("tcp://")
            with ports.probe_lock:
                if not is_net and not ports.claim(device, self.OWNER):
                    continue
                try:
                    transport, info = self._open(device)
                except Exception as e:
                    last = f"{device}: {e}"
                    if not is_net:
                        ports.release(device, self.OWNER)
                    continue
            with self._lock:
                self._connected, self._port, self._info, self._error = True, device, info, None
            log.info("LiDAR bağlandı: %s %s", device, info)
            return transport, (None if is_net else device)
        with self._lock:
            self._error = last
        return None


def open_lidar(cfg: LidarSettings) -> Lidar | None:
    """Ayarlara göre gerçek LiDAR sürücüsünü kurar. "auto"da takılı USB cihazına bakılır:
    Hokuyo kimliği varsa SCIP, yoksa RPLIDAR; hiçbiri belli değilse sırayla denenir."""
    from .hokuyo import HokuyoLidar
    from .rplidar import RplidarLidar

    if cfg.driver == "off":
        return None
    if cfg.driver == "hokuyo" or cfg.port.startswith("tcp://"):
        return HokuyoLidar(cfg)
    if cfg.driver == "rplidar":
        return RplidarLidar(cfg)
    hints = {p.hint for p in ports.list_ports()}
    if "hokuyo" in hints:
        return HokuyoLidar(cfg)
    if "cp210x" in hints:
        return RplidarLidar(cfg)
    return AutoLidar(cfg)


class AutoLidar:
    """Hangi LiDAR'ın takılı olduğu belli değilken iki sürücüyü sırayla dener."""

    kind = "auto"

    def __init__(self, cfg: LidarSettings) -> None:
        from .hokuyo import HokuyoLidar
        from .rplidar import RplidarLidar

        self._options = [HokuyoLidar(cfg), RplidarLidar(cfg)]
        self._active: ThreadedLidar | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="lidar-auto", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        i = 0
        while not self._stop.is_set():
            cand = self._options[i % len(self._options)]
            cand.start()
            deadline = time.monotonic() + 6.0
            while time.monotonic() < deadline and not self._stop.is_set():
                if cand.status()["connected"]:
                    self._active = cand
                    return
                self._stop.wait(0.3)
            cand.stop()
            i += 1

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3)
        for o in self._options:
            o.stop()

    def latest(self) -> Scan | None:
        return self._active.latest() if self._active else None

    def status(self) -> dict:
        if self._active:
            return self._active.status()
        return {
            "kind": "auto",
            "connected": False,
            "port": None,
            "hz": 0.0,
            "age_s": None,
            "points": 0,
            "error": "LiDAR aranıyor (Hokuyo / RPLIDAR)",
        }
