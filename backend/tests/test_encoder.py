"""Pico enkoder sayacı: satır çözme, yeniden başlama, odometriye bağlanma."""

import math
import time

import pytest

from envanter.robot import encoder as enc_mod
from envanter.robot import ports, protocol
from envanter.robot.encoder import PicoEncoder, wrap_delta
from envanter.services.settings_store import RobotSettings, store


def line(payload: str) -> bytes:
    return protocol.frame(payload)


class FakePico:
    """Seri portun yerine: kimlik ve sayım satırları üretir."""

    def __init__(self, silent_until_restart=False):
        self.out = bytearray()
        self.silent = silent_until_restart
        self.writes = []
        self.ms = 1000
        self.left = self.right = 0
        self.closed = False
        self.speak = True

    def write(self, data):
        self.writes.append(bytes(data))
        if b"\x04" in data:
            self.silent = False
            self.out += line("ID depogoz-enkoder 0.1.1 hz=50")
        elif b"I\n" in data and not self.silent:
            self.out += line("ID depogoz-enkoder 0.1.1 hz=50")

    def read(self, n):
        if not self.silent and self.speak:
            self.ms += 20
            self.out += line(f"E {self.ms} {self.left} {self.right}")
        time.sleep(0.005)
        data, self.out = bytes(self.out[:n]), self.out[n:]
        return data

    def close(self):
        self.closed = True


@pytest.fixture
def fake_port(monkeypatch):
    info = ports.PortInfo("/dev/pico-test", "", 0x2E8A, 5, None, "pico")
    monkeypatch.setattr(ports, "list_ports", lambda: [info])


def wait_for(cond, timeout=4.0):
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_wrap_delta_crosses_counter_overflow():
    top = 2**31 - 1
    assert wrap_delta(-(2**31) + 9, top) == 10  # ileri giderken başa sardı
    assert wrap_delta(top, -(2**31) + 9) == -10
    assert wrap_delta(5, 2) == 3


def test_pico_port_is_not_probed_by_drive_or_lidar(fake_port):
    assert ports.candidates("auto", ports.ENCODER_HINTS, "enkoder") == ["/dev/pico-test"]
    assert ports.candidates("auto", ports.DRIVE_HINTS, "surus") == []
    assert ports.candidates("auto", ports.HOKUYO_HINTS, "lidar") == []


def test_reads_counts_with_inversion_and_rejects_bad_lines(fake_port):
    fake = FakePico()
    e = PicoEncoder(RobotSettings(), opener=lambda device: fake)
    e.start()
    try:
        assert wait_for(lambda: e.state().fresh)
        fake.left, fake.right = 500, -700
        assert wait_for(lambda: (e.state().left, e.state().right) == (500, 700))  # sağ ters
        fake.out += b"E 1 9999999 9999999*00\n"  # sağlaması yanlış
        fake.out += b"E 1 8888888 8888888\n"  # sağlamasız
        assert wait_for(lambda: e.state().bad_lines >= 1)
        assert e.state().left == 500
        assert all(b"\x03" not in w for w in fake.writes)  # Ctrl-C programı durdururdu
    finally:
        e.stop()
    assert fake.closed
    assert ports.owner_of("/dev/pico-test") is None


def test_stopped_pico_is_restarted_once(fake_port):
    fake = FakePico(silent_until_restart=True)
    e = PicoEncoder(RobotSettings(), opener=lambda device: fake)
    e.start()
    try:
        assert wait_for(lambda: e.state().fresh, timeout=6)
        assert sum(b"\x04" in w for w in fake.writes) == 1
    finally:
        e.stop()


def test_reboot_changes_epoch_and_silence_is_stale(fake_port):
    fake = FakePico()
    e = PicoEncoder(RobotSettings(), opener=lambda device: fake)
    e.start()
    try:
        fake.ms = 50_000
        assert wait_for(lambda: e.state().fresh)
        epoch = e.state().epoch
        fake.ms = 0  # Pico yeniden başladı: sayaçlar sıfırdan
        assert wait_for(lambda: e.state().epoch == epoch + 1)
        fake.speak = False
        assert wait_for(lambda: not e.state().fresh, timeout=2)
    finally:
        e.stop()


class Reading:
    """Odometri denemesi için hazır sayım kaynağı."""

    def __init__(self):
        self.st = enc_mod.EncoderState(connected=True, rx_age_s=0.0)

    def state(self):
        return self.st


def test_odometry_uses_pico_and_falls_back_when_it_goes_silent(sim_robot, monkeypatch):
    rt = sim_robot
    rt.step(0.05)
    ticks = 1_269_350
    old = {k: getattr(store.robot, k) for k in ("encoder_ticks_per_rev", "wheel_diameter_m")}
    store.update("robot", {"encoder_ticks_per_rev": ticks, "wheel_diameter_m": 0.18})
    try:
        monkeypatch.setattr(type(rt), "simulated", property(lambda self: False))
        monkeypatch.setattr(rt, "_sim_truth", False)
        src = Reading()
        rt.encoder = src
        ds = rt._drive_state
        rt.odom = (0.0, 0.0, 0.0)
        rt._enc = None
        rt._odometry(ds, 0.05)
        assert rt.pose_source == "enkoder"
        src.st.left = src.st.right = ticks  # tam tur ileri
        rt._odometry(ds, 0.05)
        x = rt.odom[0]
        assert x == pytest.approx(math.pi * 0.18, rel=1e-3)
        assert rt.odom[1:] == pytest.approx((0.0, 0.0))
        src.st.left = src.st.right = 0  # Pico yeniden başladı: konum sıçramamalı
        src.st.epoch += 1
        rt._odometry(ds, 0.05)
        assert rt.odom[0] == pytest.approx(x)
        paused = []
        monkeypatch.setattr(rt.missions, "pause", paused.append)
        src.st.rx_age_s = 5.0
        rt._odometry(ds, 0.05)
        rt._odometry(ds, 0.05)
        assert rt.pose_source == "komut"
        assert paused == ["Enkoder verisi kesildi"]  # yalnız bir kez
    finally:
        rt.encoder = None
        store.update("robot", old)
