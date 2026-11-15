"""Slamtec RPLIDAR A1 / A2 / A3 sürücüsü (standart tarama kipi).

İkili protokol: istek `A5 <komut>` (yüklü ise `A5 <komut> <boy> <yük> <xor>`), yanıt önce
7 baytlık tanımlayıcı (`A5 5A <boy+kip:4> <tür>`), sonra veri. Tarama kipinde her ölçüm
5 bayttır:
  b0: kalite(6 bit) | !S | S     (S=1 yeni tur; S ile !S birbirinin tersi olmalı)
  b1: açı[6:0] | C               (C her zaman 1)
  b2: açı[14:7]                  açı = değer / 64 derece, saat yönünde
  b3,b4: mesafe (küçük uç)       mesafe = değer / 4 mm; 0 = ölçüm yok

Motor: A1'de adaptör kartı DTR hattıyla (DTR düşük → döner), A2/A3'te 0xF0 PWM komutuyla
çalıştırılır; ikisi de yollanır.

Kaynak: Slamtec "RPLIDAR Interface Protocol and Application Notes".
"""

from __future__ import annotations

import math
import struct
import time

import numpy as np

from .. import ports
from .base import SerialTransport, ThreadedLidar

SYNC = 0xA5
CMD_STOP, CMD_RESET, CMD_SCAN = 0x25, 0x40, 0x20
CMD_INFO, CMD_HEALTH, CMD_MOTOR_PWM = 0x50, 0x52, 0xF0
BAUDS = (115200, 256000)  # A1/A2M8: 115200 · A2M12/A3: 256000
MODELS = {0x18: "A1", 0x28: "A2", 0x38: "A3"}


def request(cmd: int, payload: bytes = b"") -> bytes:
    if not payload:
        return bytes([SYNC, cmd])
    body = bytes([SYNC, cmd, len(payload)]) + payload
    cs = 0
    for b in body:
        cs ^= b
    return body + bytes([cs])


def parse_nodes(buf: bytearray) -> list[tuple[bool, float, float, int]]:
    """Tampondaki tam ölçümleri (yeni_tur, açı°, mesafe_mm, kalite) olarak çıkarır ve
    tüketir. Hizalama bozuksa bir bayt kaydırarak yeniden eşitlenir."""
    out = []
    i = 0
    n = len(buf)
    while i + 5 <= n:
        b0, b1 = buf[i], buf[i + 1]
        if ((b0 ^ (b0 >> 1)) & 1) != 1 or not b1 & 1:
            i += 1
            continue
        angle = ((b1 >> 1) | (buf[i + 2] << 7)) / 64.0
        dist = (buf[i + 3] | (buf[i + 4] << 8)) / 4.0
        out.append((bool(b0 & 1), angle, dist, b0 >> 2))
        i += 5
    del buf[:i]
    return out


class RplidarLidar(ThreadedLidar):
    kind = "rplidar"

    def _candidates(self) -> list[str]:
        return ports.candidates(self.cfg.port, ports.RPLIDAR_HINTS, self.OWNER)

    @staticmethod
    def _read_exact(t, n: int, timeout: float = 1.0) -> bytes:
        data = bytearray()
        deadline = time.monotonic() + timeout
        while len(data) < n:
            if time.monotonic() > deadline:
                raise TimeoutError("RPLIDAR yanıt vermedi")
            data += t.read(n - len(data))
        return bytes(data)

    def _descriptor(self, t, expect_type: int) -> int:
        """Yanıt tanımlayıcısını okur; veri boyunu döndürür."""
        head = self._read_exact(t, 7)
        if head[0] != SYNC or head[1] != 0x5A or head[6] != expect_type:
            raise ValueError("Beklenmeyen yanıt (RPLIDAR değil?)")
        return struct.unpack("<I", head[2:6])[0] & 0x3FFFFFFF

    def _open(self, device: str):
        last: Exception | None = None
        for baud in BAUDS:
            t = SerialTransport(device, baud, timeout=0.2)
            try:
                t.set_dtr(False)  # A1: motoru çalıştır
                t.write(request(CMD_STOP))
                time.sleep(0.05)
                t.flush_input()
                t.write(request(CMD_INFO))
                size = self._descriptor(t, 0x04)
                raw = self._read_exact(t, size)
                model, fw_minor, fw_major, hw = raw[0], raw[1], raw[2], raw[3]
                t.write(request(CMD_HEALTH))
                size = self._descriptor(t, 0x06)
                health = self._read_exact(t, size)
                if health[0] == 2:  # koruma kipinde: sıfırla
                    t.write(request(CMD_RESET))
                    time.sleep(2.0)
                    t.flush_input()
                t.write(request(CMD_MOTOR_PWM, struct.pack("<H", 660)))  # A2/A3
                time.sleep(0.6)  # motor hızlansın
                t.flush_input()
                t.write(request(CMD_SCAN))
                self._descriptor(t, 0x81)
                info = {
                    "model": f"RPLIDAR {MODELS.get(model & 0xF8, hex(model))}",
                    "serial": raw[4:20].hex().upper(),
                    "firmware": f"{fw_major}.{fw_minor:02d}",
                    "hardware": hw,
                    "baud": baud,
                    "health": {0: "iyi", 1: "uyarı", 2: "hata"}.get(health[0], "?"),
                }
                return t, info
            except Exception as e:
                last = e
                t.close()
        raise last or RuntimeError("RPLIDAR bulunamadı")

    def _read_loop(self, transport) -> None:
        buf = bytearray()
        angles: list[float] = []
        ranges: list[float] = []
        last_data = time.monotonic()
        while not self._stop.is_set():
            chunk = transport.read(2048)
            if chunk:
                last_data = time.monotonic()
                buf += chunk
            elif time.monotonic() - last_data > 2.0:
                raise TimeoutError("RPLIDAR'dan veri gelmiyor (motor dönüyor mu?)")
            for start, angle, dist, quality in parse_nodes(buf):
                if start and len(angles) > 60:
                    self._emit(angles, ranges)
                    angles, ranges = [], []
                if angle < 360.0:
                    angles.append(angle)
                    ranges.append(dist if quality > 0 else 0.0)

    def _emit(self, angles_deg: list[float], dist_mm: list[float]) -> None:
        # RPLIDAR açıları saat yönündedir; ortak arayüz saat yönünün tersini bekler.
        a = -np.radians(np.asarray(angles_deg))
        a = (a + math.pi) % (2 * math.pi) - math.pi
        r = np.asarray(dist_mm) / 1000.0
        r[(r <= 0) | (r < self.cfg.min_range_m) | (r > self.cfg.max_range_m)] = np.nan
        order = np.argsort(a)
        self._publish(a[order], r[order])

    def _close(self, transport) -> None:
        try:
            transport.write(request(CMD_STOP))
            transport.write(request(CMD_MOTOR_PWM, struct.pack("<H", 0)))
            transport.set_dtr(True)  # A1: motoru durdur
        finally:
            transport.close()
