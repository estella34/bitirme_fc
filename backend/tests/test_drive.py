"""Sürüş kartı sürücüsü: Python'da yazılmış sahte karta karşı (her ortamda çalışır).

Gerçek firmware kaynağına karşı aynı sınamalar için bkz. test_firmware.py.
"""

import time

import pytest

from envanter.robot import protocol
from envanter.robot.drive import SerialDrive
from envanter.services.settings_store import RobotSettings


def wait_for(cond, timeout=6.0):
    t0 = time.monotonic()
    while not cond():
        assert time.monotonic() - t0 < timeout, "zaman aşımı"
        time.sleep(0.01)


class FakeMcu:
    """Firmware'in davranışını taklit eden seri aygıt (rampasız; anında uygular)."""

    def __init__(self, silent=False, estop=False):
        self.out = bytearray()
        self.inbuf = bytearray()
        self.received = []
        self.enabled = False
        self.target = (0, 0)
        self.config = {}
        self.estop = estop
        self.closed = False
        self.silent = silent
        self.last_cmd = time.monotonic()
        self.last_tel = 0.0
        self.t0 = time.monotonic()
        if not silent:
            self.out += protocol.frame("ID depogoz-surus 1.0.0 style=1 enc=0 motors=2")

    def write(self, data):
        self.inbuf += data
        while b"\n" in self.inbuf:
            line, _, rest = bytes(self.inbuf).partition(b"\n")
            self.inbuf = bytearray(rest)
            payload, ok = protocol.unframe(line)
            assert ok, f"sürücü bozuk sağlama yolladı: {line!r}"
            self.received.append(payload)
            self._handle(payload)

    def _handle(self, payload):
        if self.silent:
            return
        cmd, *args = payload.split()
        if cmd == "I":
            self.out += protocol.frame("ID depogoz-surus 1.0.0 style=1 enc=0 motors=2")
        elif cmd == "E":
            self.enabled = args[0] == "1"
            self.out += protocol.frame("OK E")
        elif cmd == "M":
            self.target = (int(args[0]), int(args[1]))
            self.last_cmd = time.monotonic()
        elif cmd == "S":
            self.target = (0, 0)
            self.out += protocol.frame("OK S")
        elif cmd == "C":
            self.config[args[0]] = int(args[1])
            self.out += protocol.frame("OK C")

    def read(self, n):
        now = time.monotonic()
        if not self.silent and now - self.last_tel >= 0.05:
            self.last_tel = now
            watchdog = now - self.last_cmd > 0.4
            left, right = (0, 0) if watchdog or not self.enabled else self.target
            flags = (1 if self.enabled else 0) | (2 if watchdog else 0) | (4 if self.estop else 0)
            self.out += protocol.frame(
                f"T {int((now - self.t0) * 1000)} {left} {right} {left * 2} {right * 2} 11900 {flags}"
            )
        if not self.out:
            time.sleep(0.005)
        chunk = bytes(self.out[:n])
        del self.out[:n]
        return chunk

    def close(self):
        self.closed = True


def _drive(mcu, **cfg):
    settings = RobotSettings(drive_port="sahte", simulation=False, **cfg)
    drive = SerialDrive(settings, opener=lambda device, baud: mcu)
    drive.start()
    return drive


def test_handshake_configures_and_enables():
    mcu = FakeMcu()
    drive = _drive(mcu, min_pwm=60, command_timeout_ms=500)
    try:
        wait_for(lambda: drive.state().connected and drive.state().enabled)
        st = drive.state()
        assert st.firmware == "depogoz-surus 1.0.0" and st.port == "sahte" and st.battery_v == 11.9
        assert mcu.config == {"minpwm": 60, "timeout": 500} and mcu.enabled
    finally:
        drive.stop()
    assert mcu.closed and mcu.received[-1] == "S"  # kapanırken motorları durdurur


def test_commands_are_repeated_and_go_stale():
    mcu = FakeMcu()
    drive = _drive(mcu)
    try:
        wait_for(lambda: drive.state().enabled)
        drive.set(0.5, -0.25)
        wait_for(lambda: drive.state().left == 0.5)
        assert drive.state().right == -0.25 and mcu.target == (500, -250)
        assert drive.state().enc_left == 1000  # sahte kart enkoderi 2× bildirir
        # set() çağrılmayı bırakırsa (çalışma zamanı dondu) sürücü karta sıfır yollar.
        wait_for(lambda: mcu.target == (0, 0), timeout=2.0)
        assert drive.state().left == 0
    finally:
        drive.stop()


def test_wiring_corrections_are_applied_both_ways():
    mcu = FakeMcu()
    drive = _drive(mcu, swap_sides=True, invert_left=True)
    try:
        wait_for(lambda: drive.state().enabled)
        for _ in range(8):
            drive.set(0.4, 0.1)
            time.sleep(0.03)
        # Mantıksal sol ters çevrilir, sonra taraflar yer değiştirir.
        assert mcu.target == (100, -400)
        st = drive.state()
        assert (st.left, st.right) == pytest.approx(
            (0.4, 0.1)
        )  # telemetri mantıksal yöne geri çevrilir
    finally:
        drive.stop()


def test_halt_sends_stop():
    mcu = FakeMcu()
    drive = _drive(mcu)
    try:
        wait_for(lambda: drive.state().enabled)
        drive.set(0.3, 0.3)
        wait_for(lambda: mcu.target == (300, 300))
        drive.halt()
        wait_for(lambda: "S" in mcu.received)
        assert mcu.target == (0, 0)
    finally:
        drive.stop()


def test_estop_input_is_reported():
    mcu = FakeMcu(estop=True)
    drive = _drive(mcu)
    try:
        wait_for(lambda: drive.state().estop_input)
    finally:
        drive.stop()


def test_wrong_device_is_not_accepted(monkeypatch):
    from envanter.robot import drive as drive_module

    monkeypatch.setattr(drive_module, "BOOT_SILENCE_S", 0.05)
    mcu = FakeMcu(silent=True)
    drive = _drive(mcu)
    try:
        wait_for(lambda: drive.state().error is not None, timeout=8)
        assert not drive.state().connected and mcu.closed
        assert "I" in mcu.received and not any(p.startswith(("M", "E")) for p in mcu.received)
    finally:
        drive.stop()


def test_reconnects_after_cable_drop(monkeypatch):
    from envanter.robot import drive as drive_module

    monkeypatch.setattr(drive_module, "RX_TIMEOUT_S", 0.3)
    devices = [FakeMcu(), FakeMcu()]
    opened = []

    def opener(device, baud):
        opened.append(devices[len(opened)])
        return opened[-1]

    drive = SerialDrive(RobotSettings(drive_port="sahte", simulation=False), opener=opener)
    drive.start()
    try:
        wait_for(lambda: drive.state().enabled)
        devices[0].silent = True  # kablo çıktı: veri kesildi
        wait_for(lambda: len(opened) == 2 and drive.state().enabled, timeout=8)
        assert devices[0].closed
    finally:
        drive.stop()
