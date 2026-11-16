"""Hokuyo 2B LiDAR sürücüsü (SCIP 2.0): UTM-30LX / URG-04LX / URG-04LX-UG01 / UBG (USB),
UST-10LX / UST-20LX (Ethernet, tcp://adres:10940).

Robottaki sensör UTM-30LX'tir (etiket: TYPE UTM-30LX, CODE UUTM001, Aralık 2013):
270° görüş, 0,25° adım (1081 ölçüm), 0,1–30 m, 40 tur/sn (25 ms). Veri USB'den gelir ama
sensör USB'den BESLENMEZ: ayrı kablodan 12 V DC ister (kahverengi +12 V, mavi 0 V; en çok
~1 A). Yeşil ve beyaz teller eşzamanlama çıkışıdır, kullanılmaz. Sürücü modele özgü hiçbir
sabit taşımaz: açı aralığını, menzili ve tur hızını sensörün PP yanıtından okur.

SCIP 2.0 satır tabanlı bir metin protokolüdür:
  istek   : <KOMUT><parametreler> LF
  yanıt   : <yankı> LF  <durum(2)><sağlama> LF  [<veri><sağlama> LF ...]  LF
Sayılar 6 bitlik parçalara bölünüp her parçaya 0x30 eklenerek yazılır (mesafe 3 karakter,
zaman damgası 4 karakter). Satır sağlaması: baytların toplamının alt 6 biti + 0x30.

Kullanılan komutlar: SCIP2.0 (eski modelleri 2.0'a alır), VV (sürüm), PP (parametreler),
BM (lazeri aç), GD (son turun mesafeleri), QT (lazeri kapat).

Kaynak: Hokuyo "URG Series Communication Protocol Specification SCIP-Version 2.0".
"""

from __future__ import annotations

import math
import time

import numpy as np

from .. import ports
from .base import SerialTransport, TcpTransport, ThreadedLidar, Transport

SCIP_PORT = 10940


class ScipError(RuntimeError):
    pass


def decode(chars: bytes) -> int:
    """SCIP karakter kodlamasını çözer: her karakter 6 bit (karakter − 0x30)."""
    value = 0
    for c in chars:
        value = (value << 6) | ((c - 0x30) & 0x3F)
    return value


def encode(value: int, width: int) -> bytes:
    """`decode`un tersi (sanal cihaz ve testler için)."""
    return bytes(((value >> (6 * (width - 1 - i))) & 0x3F) + 0x30 for i in range(width))


def check_char(data: bytes) -> int:
    return (sum(data) & 0x3F) + 0x30


def decode_distances(lines: list[bytes]) -> np.ndarray:
    """GD yanıtının veri satırlarını (her biri ≤64 karakter + sağlama) mm dizisine çevirir."""
    payload = bytearray()
    for line in lines:
        if len(line) < 2 or check_char(line[:-1]) != line[-1]:
            raise ScipError("Veri satırının sağlaması bozuk")
        payload += line[:-1]
    if len(payload) % 3:
        raise ScipError("Veri uzunluğu 3'ün katı değil")
    raw = np.frombuffer(bytes(payload), dtype=np.uint8).astype(np.int64) - 0x30
    raw = raw.reshape(-1, 3) & 0x3F
    return (raw[:, 0] << 12) | (raw[:, 1] << 6) | raw[:, 2]


class Scip:
    def __init__(self, transport: Transport) -> None:
        self.t = transport
        self._buf = bytearray()

    def _line(self, deadline: float) -> bytes:
        while b"\n" not in self._buf:
            if time.monotonic() > deadline:
                raise TimeoutError("LiDAR yanıt vermedi")
            self._buf += self.t.read(512)
        line, _, rest = bytes(self._buf).partition(b"\n")
        self._buf = bytearray(rest)
        return line.rstrip(b"\r")

    def reset(self) -> None:
        self._buf.clear()
        self.t.flush_input()

    def request(self, cmd: str, timeout: float = 1.5) -> tuple[str, list[bytes]]:
        """Komutu yollar; (durum, veri satırları) döndürür."""
        raw = cmd.encode("ascii")
        self.t.write(raw + b"\n")
        deadline = time.monotonic() + timeout
        while self._line(deadline) != raw:  # önceki yanıttan kalan satırları atla
            pass
        head = self._line(deadline)
        if len(head) >= 3 and check_char(head[:2]) != head[2]:
            raise ScipError("Durum satırının sağlaması bozuk")
        status = head[:2].decode("ascii", "replace")
        data: list[bytes] = []
        while head:  # boş satır yanıtın sonudur
            line = self._line(deadline)
            if not line:
                break
            data.append(line)
        return status, data

    def info(self, cmd: str) -> dict[str, str]:
        """VV / PP / II yanıtını `{ANAHTAR: değer}` sözlüğüne çevirir."""
        status, lines = self.request(cmd)
        if status != "00":
            raise ScipError(f"{cmd} reddedildi (durum {status})")
        out = {}
        for line in lines:
            text = line.decode("ascii", "replace")
            key, sep, rest = text.partition(":")
            if sep:
                out[key] = rest.rsplit(";", 1)[0]
        return out


class HokuyoLidar(ThreadedLidar):
    kind = "hokuyo"

    def _candidates(self) -> list[str]:
        if self.cfg.port.startswith("tcp://"):
            return [self.cfg.port]
        return ports.candidates(self.cfg.port, ports.HOKUYO_HINTS, self.OWNER)

    def _transport(self, device: str) -> Transport:
        if device.startswith("tcp://"):
            host, _, port = device[6:].partition(":")
            return TcpTransport(host, int(port or SCIP_PORT))
        return SerialTransport(device, 115200, timeout=0.2)

    def _open(self, device: str):
        transport = self._transport(device)
        try:
            scip = Scip(transport)
            transport.write(b"QT\n")  # önceki oturumdan akış kaldıysa durdur
            time.sleep(0.1)
            scip.reset()
            # Eski URG-04LX'ler SCIP 1.1'de açılır. Yalnız 2.0 konuşan modeller (UTM-30LX)
            # bu komuta zararsız bir hata döner.
            try:
                scip.request("SCIP2.0", timeout=0.8)
            except (ScipError, TimeoutError):
                scip.reset()
            version = scip.info("VV")
            params = scip.info("PP")
            self._params = {
                k: int(params[k]) for k in ("DMIN", "DMAX", "ARES", "AMIN", "AMAX", "AFRT")
            }
            self._period = 60.0 / max(int(params.get("SCAN", "600")), 1)
            status, _ = scip.request("BM")
            if status not in ("00", "02"):
                raise ScipError(f"Lazer açılamadı (durum {status})")
            self._scip = scip
            p = self._params
            steps = np.arange(p["AMIN"], p["AMAX"] + 1)
            self._angles = (steps - p["AFRT"]) * (2 * math.pi / p["ARES"])
            info = {
                "model": (params.get("MODL") or version.get("PROD") or "Hokuyo")
                .split("(")[0]
                .strip(),
                "serial": version.get("SERI", ""),
                "firmware": version.get("FIRM", "").split("(")[0].strip(),
                "range_m": [p["DMIN"] / 1000, p["DMAX"] / 1000],
                "fov_deg": round(math.degrees(self._angles[-1] - self._angles[0]), 1),
            }
            return transport, info
        except Exception:
            transport.close()
            raise

    def _read_loop(self, transport) -> None:
        p = self._params
        cmd = f"GD{p['AMIN']:04d}{p['AMAX']:04d}01"
        expected = p["AMAX"] - p["AMIN"] + 1
        errors = 0
        next_t = time.monotonic()
        while not self._stop.is_set():
            try:
                status, data = self._scip.request(cmd)
                if status == "10":  # lazer kapalı: yeniden aç
                    self._scip.request("BM")
                    continue
                if status != "00":
                    raise ScipError(f"Tarama alınamadı (durum {status})")
                mm = decode_distances(data[1:])  # ilk satır zaman damgası
                if len(mm) != expected:
                    raise ScipError(f"{expected} ölçüm beklenirken {len(mm)} geldi")
                errors = 0
            except ScipError as e:
                errors += 1
                if errors > 5:
                    raise
                with self._lock:
                    self._error = str(e)
                self._scip.reset()
                continue
            ranges = mm.astype(np.float64) / 1000.0
            # DMIN'den küçük değerler hata kodudur (yansıma yok, çok yakın, vb.).
            bad = (mm < p["DMIN"]) | (mm > p["DMAX"])
            bad |= (ranges < self.cfg.min_range_m) | (ranges > self.cfg.max_range_m)
            ranges[bad] = np.nan
            self._publish(self._angles, ranges)
            next_t += self._period
            delay = next_t - time.monotonic()
            if delay > 0:
                self._stop.wait(delay)
            else:
                next_t = time.monotonic()

    def _close(self, transport) -> None:
        try:
            transport.write(b"QT\n")
        finally:
            transport.close()
