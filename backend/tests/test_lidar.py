"""LiDAR sürücüleri: protokol düzeyinde sahte cihazlara karşı (donanımsız)."""

import math
import struct
import time

import numpy as np
import pytest

from envanter.robot.lidar import hokuyo, rplidar
from envanter.robot.lidar.base import Scan
from envanter.robot.lidar.hokuyo import HokuyoLidar, Scip, ScipError, check_char, decode, encode
from envanter.robot.lidar.rplidar import RplidarLidar, parse_nodes, request
from envanter.services.settings_store import LidarSettings


def wait_for(cond, timeout=5.0):
    t0 = time.monotonic()
    while not cond():
        assert time.monotonic() - t0 < timeout, "zaman aşımı"
        time.sleep(0.01)


# --- SCIP 2.0 kodlaması: Hokuyo belgesindeki örnek değerler -------------------------------


def test_scip_encoding_spec_vectors():
    assert decode(b"CB") == 1234  # 2 karakter
    assert decode(b"1Dh") == 5432  # 3 karakter
    assert decode(b"m2@0") == 16000000  # 4 karakter
    for value, width in [(1234, 2), (5432, 3), (16000000, 4), (0, 3), (262143, 3)]:
        assert decode(encode(value, width)) == value
    assert encode(5432, 3) == b"1Dh"


class FakeHokuyo:
    """URG-04LX-UG01 gibi yanıt veren sahte cihaz (SCIP 2.0)."""

    AMIN, AMAX, AFRT, ARES, DMIN, DMAX, SCAN = 44, 725, 384, 1024, 20, 5600, 6000
    MODEL = "URG-04LX-UG01"
    KNOWS_SCIP_SWITCH = True

    def __init__(self, distances_mm, corrupt_scans=0):
        self.distances = distances_mm
        self.corrupt = corrupt_scans
        self.out = bytearray()
        self.inbuf = bytearray()
        self.laser = False
        self.commands = []
        self.closed = False

    def write(self, data):
        self.inbuf += data
        while b"\n" in self.inbuf:
            line, _, rest = bytes(self.inbuf).partition(b"\n")
            self.inbuf = bytearray(rest)
            self.commands.append(line.decode())
            self._handle(line)

    def read(self, n):
        if not self.out:
            time.sleep(0.002)
        chunk = bytes(self.out[:n])
        del self.out[:n]
        return chunk

    def flush_input(self):
        self.out.clear()

    def close(self):
        self.closed = True

    def _reply(self, cmd, status, lines=()):
        self.out += cmd + b"\n" + status + bytes([check_char(status)]) + b"\n"
        for line in lines:
            self.out += line + bytes([check_char(line)]) + b"\n"
        self.out += b"\n"

    def _handle(self, cmd):
        if cmd == b"SCIP2.0" and self.KNOWS_SCIP_SWITCH:
            self.out += b"SCIP2.0\n0\n\n"
        elif cmd == b"VV":
            self._reply(cmd, b"00", [
                b"VEND:Hokuyo Automatic Co.,Ltd.;",
                b"PROD:SOKUIKI Sensor " + self.MODEL.encode() + b"(Simple-URG);",
                b"FIRM:3.4.03(17/Dec./2012);",
                b"PROT:SCIP 2.0;",
                b"SERI:H1234567;",
            ])  # fmt: skip
        elif cmd == b"PP":
            self._reply(cmd, b"00", [
                b"MODL:" + self.MODEL.encode() + b"(Hokuyo Automatic Co.,Ltd.);",
                *(
                    f"{k}:{getattr(self, k)};".encode()
                    for k in ("DMIN", "DMAX", "ARES", "AMIN", "AMAX", "AFRT", "SCAN")
                ),
            ])  # fmt: skip
        elif cmd == b"BM":
            self._reply(cmd, b"02" if self.laser else b"00")
            self.laser = True
        elif cmd == b"QT":
            self.laser = False
            self._reply(cmd, b"00")
        elif cmd.startswith(b"GD"):
            if not self.laser:
                self._reply(cmd, b"10")
                return
            start, end = int(cmd[2:6]), int(cmd[6:10])
            payload = b"".join(encode(int(self.distances[i]), 3) for i in range(start, end + 1))
            blocks = [payload[i : i + 64] for i in range(0, len(payload), 64)]
            self.out += cmd + b"\n" + b"00P\n"
            ts = encode(123456, 4)
            self.out += ts + bytes([check_char(ts)]) + b"\n"
            for k, block in enumerate(blocks):
                sum_char = check_char(block)
                if self.corrupt and k == 2:
                    sum_char ^= 1  # hat gürültüsü: bir satırın sağlaması bozuk
                self.out += block + bytes([sum_char]) + b"\n"
            self.out += b"\n"
            self.corrupt = max(0, self.corrupt - 1)
        else:
            self._reply(cmd, b"0E")


def _distances():
    d = np.full(1024, 1500)
    d[384] = 2000  # tam ön
    d[640] = 800  # +90° (sol)
    d[128] = 3000  # −90° (sağ)
    d[500] = 7  # hata kodu (yansıma yok)
    d[600] = 5900  # menzil dışı
    return d


def test_scip_request_and_info():
    dev = FakeHokuyo(_distances())
    scip = Scip(dev)
    assert scip.request("BM") == ("00", [])
    assert scip.info("PP")["AFRT"] == "384"
    assert scip.info("VV")["SERI"] == "H1234567"
    dev.out += b"GD0044072501\n00Q\n\n"  # durum satırının sağlaması yanlış
    dev.write = lambda data: None
    with pytest.raises(ScipError):
        scip.request("GD0044072501")


def _hokuyo(monkeypatch, dev):
    monkeypatch.setattr(HokuyoLidar, "_transport", lambda self, device: dev)
    lidar = HokuyoLidar(LidarSettings(port="sahte", max_range_m=8))
    lidar.start()
    return lidar


def test_hokuyo_driver_reads_scans(monkeypatch):
    dev = FakeHokuyo(_distances())
    lidar = _hokuyo(monkeypatch, dev)
    try:
        wait_for(lambda: lidar.latest() is not None)
        scan: Scan = lidar.latest()
        assert len(scan.angles) == 725 - 44 + 1
        idx = lambda step: step - 44  # noqa: E731
        assert scan.angles[idx(384)] == pytest.approx(0.0)
        assert scan.angles[idx(640)] == pytest.approx(math.pi / 2)
        assert scan.angles[idx(128)] == pytest.approx(-math.pi / 2)
        assert scan.ranges[idx(384)] == pytest.approx(2.0)
        assert scan.ranges[idx(640)] == pytest.approx(0.8)
        assert scan.ranges[idx(128)] == pytest.approx(3.0)
        assert math.isnan(scan.ranges[idx(500)]) and math.isnan(scan.ranges[idx(600)])
        # Sol taraftaki 0,8 m'lik ölçüm sensör ekseninde (0, +0,8)'e düşer.
        pts = scan.points()
        assert np.abs(pts - [0.0, 0.8]).sum(axis=1).min() < 1e-6
        st = lidar.status()
        assert st["connected"] and st["model"] == "URG-04LX-UG01" and st["serial"] == "H1234567"
        assert st["fov_deg"] == pytest.approx(239.4, abs=0.2)
        assert dev.commands[:5] == ["QT", "SCIP2.0", "VV", "PP", "BM"]
    finally:
        lidar.stop()
    assert dev.commands[-1] == "QT" and dev.closed and not dev.laser


class FakeUtm30lx(FakeHokuyo):
    """Robottaki sensör: UTM-30LX. 1081 adım, 0,25°, 270°, 60 m'ye kadar değer, 40 tur/sn.
    Yalnız SCIP 2.0 konuşur: "SCIP2.0" geçiş komutunu tanımaz."""

    AMIN, AMAX, AFRT, ARES, DMIN, DMAX, SCAN = 0, 1080, 540, 1440, 23, 60000, 2400
    MODEL = "UTM-30LX"
    KNOWS_SCIP_SWITCH = False


def test_hokuyo_driver_reads_utm30lx(monkeypatch):
    d = np.full(1081, 12000)
    d[540] = 25000  # tam ön, 25 m: 2 karakterlik kodlamaya (4095 mm) sığmayan değer
    d[900] = 4500  # +90° (sol)
    d[180] = 31000  # −90° (sağ): ayarlardaki 30 m sınırının dışı
    d[100] = 5  # hata kodu (DMIN = 23'ün altı)
    dev = FakeUtm30lx(d)
    monkeypatch.setattr(HokuyoLidar, "_transport", lambda self, device: dev)
    lidar = HokuyoLidar(LidarSettings(port="sahte"))  # varsayılan ayarlar UTM-30LX'e göre
    lidar.start()
    try:
        wait_for(lambda: lidar.latest() is not None)
        scan: Scan = lidar.latest()
        assert len(scan.angles) == 1081
        assert math.degrees(scan.angles[0]) == pytest.approx(-135.0)
        assert math.degrees(scan.angles[-1]) == pytest.approx(135.0)
        assert math.degrees(scan.angles[1] - scan.angles[0]) == pytest.approx(0.25)
        assert scan.angles[540] == pytest.approx(0.0)
        assert scan.ranges[540] == pytest.approx(25.0)
        assert scan.ranges[900] == pytest.approx(4.5) and scan.angles[900] == pytest.approx(
            math.pi / 2
        )
        assert math.isnan(scan.ranges[180]) and math.isnan(scan.ranges[100])
        assert np.nanmax(scan.ranges) == pytest.approx(25.0)
        st = lidar.status()
        assert st["connected"] and st["model"] == "UTM-30LX"
        assert st["fov_deg"] == pytest.approx(270.0) and st["range_m"] == [0.023, 60.0]
        assert lidar._period == pytest.approx(0.025)  # 2400 dev/dk = 40 tur/sn
        assert dev.commands[:5] == ["QT", "SCIP2.0", "VV", "PP", "BM"]
        assert "GD0000108001" in dev.commands
    finally:
        lidar.stop()
    assert dev.commands[-1] == "QT" and not dev.laser


def test_hokuyo_recovers_from_corrupt_line(monkeypatch):
    dev = FakeHokuyo(_distances(), corrupt_scans=2)
    lidar = _hokuyo(monkeypatch, dev)
    try:
        wait_for(lambda: lidar.latest() is not None)
        assert lidar.latest().ranges[384 - 44] == pytest.approx(2.0)
        assert lidar.status()["connected"]
    finally:
        lidar.stop()


def test_hokuyo_reports_missing_device():
    lidar = HokuyoLidar(LidarSettings(port="/dev/yok-boyle-port"))
    lidar.start()
    try:
        wait_for(lambda: lidar.status()["error"] is not None)
        st = lidar.status()
        assert not st["connected"] and "/dev/yok-boyle-port" in st["error"]
        assert lidar.latest() is None
    finally:
        lidar.stop()


# --- RPLIDAR -----------------------------------------------------------------------------


def _node(angle_deg, dist_mm, start=False, quality=15):
    aq = int(angle_deg * 64)
    b0 = (quality << 2) | (0b01 if start else 0b10)
    return bytes([b0, ((aq & 0x7F) << 1) | 1, aq >> 7]) + struct.pack("<H", int(dist_mm * 4))


def test_rplidar_request_checksum_and_node_parsing():
    assert request(0x20) == b"\xa5\x20"
    pwm = request(0xF0, struct.pack("<H", 660))
    assert pwm[:5] == b"\xa5\xf0\x02\x94\x02" and pwm[5] == 0xA5 ^ 0xF0 ^ 0x02 ^ 0x94 ^ 0x02

    buf = bytearray(_node(0, 1000, start=True) + _node(90.5, 2500.25) + b"\x00")
    nodes = parse_nodes(buf)
    assert nodes == [(True, 0.0, 1000.0, 15), (False, 90.5, 2500.25, 15)]
    assert bytes(buf) == b"\x00"  # yarım kalan bayt bir sonraki okumaya kalır

    # Hizalama kaymış veri: baştaki çöp atlanır, ölçüm bulunur.
    buf = bytearray(b"\x00\x00" + _node(45, 500))
    assert parse_nodes(buf) == [(False, 45.0, 500.0, 15)]


class FakeRplidar:
    def __init__(self):
        self.out = bytearray()
        self.scanning = False
        self.angle = 0
        self.commands = []
        self.dtr = None
        self.closed = False

    def set_dtr(self, level):
        self.dtr = level

    def flush_input(self):
        self.out.clear()

    def close(self):
        self.closed = True

    def write(self, data):
        cmd = data[1]
        self.commands.append(cmd)
        if cmd == 0x25:
            self.scanning = False
        elif cmd == 0x50:
            self.out += b"\xa5\x5a\x14\x00\x00\x00\x04" + bytes([0x18, 29, 1, 7]) + bytes(range(16))
        elif cmd == 0x52:
            self.out += b"\xa5\x5a\x03\x00\x00\x00\x06" + b"\x00\x00\x00"
        elif cmd == 0x20:
            self.out += b"\xa5\x5a\x05\x00\x00\x40\x81"
            self.scanning = True

    def read(self, n):
        if self.scanning and len(self.out) < n:
            for _ in range(120):
                self.out += _node(self.angle, 1000 + self.angle, start=self.angle == 0,
                                  quality=0 if self.angle == 200 else 15)  # fmt: skip
                self.angle = (self.angle + 1) % 360
        if not self.out:
            time.sleep(0.002)
        chunk = bytes(self.out[:n])
        del self.out[:n]
        return chunk


def test_rplidar_driver_reads_scans(monkeypatch):
    dev = FakeRplidar()
    monkeypatch.setattr(rplidar, "SerialTransport", lambda device, baud, timeout=0.2: dev)
    monkeypatch.setattr(rplidar.time, "sleep", lambda s: None)
    lidar = RplidarLidar(LidarSettings(port="sahte"))
    lidar.start()
    try:
        wait_for(lambda: lidar.latest() is not None)
        scan = lidar.latest()
        assert len(scan.angles) == 360 and np.all(np.diff(scan.angles) > 0)
        # RPLIDAR saat yönünde sayar: 90° (sağ) ortak eksende −90°'dir.
        i = int(np.argmin(np.abs(scan.angles + math.pi / 2)))
        assert scan.ranges[i] == pytest.approx(1.090)
        j = int(np.argmin(np.abs(scan.angles - math.radians(-200 + 360))))
        assert math.isnan(scan.ranges[j])  # kalitesi 0 olan ölçüm geçersiz
        st = lidar.status()
        assert st["model"] == "RPLIDAR A1" and st["firmware"] == "1.29" and st["health"] == "iyi"
        assert dev.dtr is False  # motor çalıştırıldı
    finally:
        lidar.stop()
    assert dev.closed and dev.dtr is True and dev.commands[-2:] == [0x25, 0xF0]


def test_hokuyo_module_exports():
    assert hokuyo.SCIP_PORT == 10940
