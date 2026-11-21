"""Firmware döngüde: karta yüklenecek surus.ino'nun AYNISI bilgisayarda derlenip çalıştırılır
(firmware/host_test) ve Jetson tarafındaki sürücüyle konuşturulur.

C++ derleyicisi yoksa bu testler atlanır. Windows'ta da atlanır: koşum takımı (main.cpp) ve
buradaki boru okuma POSIX'e özgüdür (fcntl, select); Linux, macOS ve Jetson'da çalışır.
Kapsamadığı: gerçek PWM donanımı ve AVR'ye özgü kısımlar (enkoder kesmeleri).
"""

import json
import os
import select
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from envanter.robot import protocol
from envanter.robot.drive import SerialDrive
from envanter.services.settings_store import RobotSettings

HOST = Path(__file__).resolve().parents[2] / "firmware" / "host_test"
CXX = shutil.which(os.environ.get("CXX", "c++")) or shutil.which("g++") or shutil.which("clang++")

pytestmark = pytest.mark.skipif(
    CXX is None or os.name == "nt",
    reason="C++ derleyicisi yok ya da Windows (koşum takımı POSIX ister)",
)


@pytest.fixture(scope="module")
def build(tmp_path_factory):
    out_dir = tmp_path_factory.mktemp("firmware")
    built = {}

    def make(*flags: str) -> Path:
        if flags not in built:
            out = out_dir / f"surus{len(built)}"
            r = subprocess.run(
                [str(HOST / "build.sh"), str(out), *flags],
                capture_output=True, text=True, env={**os.environ, "CXX": CXX},
            )  # fmt: skip
            assert r.returncode == 0, r.stderr
            built[flags] = out
        return built[flags]

    return make


class Board:
    """Çalışan firmware süreci; pyserial benzeri read/write ile."""

    def __init__(self, binary: Path):
        self.proc = subprocess.Popen(
            [str(binary)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0
        )
        os.set_blocking(self.proc.stdout.fileno(), False)
        self.host_lines: list[str] = []
        self._buf = b""
        # Açılış satırını bekle (yeni derlenen dosyanın ilk çalışması yavaş olabilir).
        self.boot: list[str] = []
        end = time.monotonic() + 10
        while not self.boot:
            assert time.monotonic() < end, "firmware açılış satırı gelmedi"
            self.boot = [x.decode() for x in self.read(4096).splitlines()]

    def write(self, data: bytes) -> None:
        self.proc.stdin.write(data)
        self.proc.stdin.flush()

    def read(self, n: int) -> bytes:
        """Firmware çıktısı; koşum takımının '#' satırları ayrı tutulur."""
        select.select([self.proc.stdout], [], [], 0.02)
        try:
            self._buf += os.read(self.proc.stdout.fileno(), 4096) or b""
        except BlockingIOError:
            pass
        out = b""
        while b"\n" in self._buf:
            line, _, self._buf = self._buf.partition(b"\n")
            if line.startswith(b"#"):
                self.host_lines.append(line.decode())
            else:
                out += line + b"\n"
        return out

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.stdin.close()
            self.proc.wait(timeout=3)

    # -- test yardımcıları --
    def lines(self, seconds: float) -> list[str]:
        end, out = time.monotonic() + seconds, []
        while time.monotonic() < end:
            out += [x.decode() for x in self.read(4096).splitlines()]
        return out

    def send(self, payload: str) -> None:
        self.write(protocol.frame(payload))

    def pins(self) -> dict:
        self.host_lines.clear()
        self.write(b"#pins\n")
        end = time.monotonic() + 2
        while not self.host_lines and time.monotonic() < end:
            self.read(4096)
        return json.loads(self.host_lines[-1].removeprefix("#PINS "))

    def telemetry(self, seconds: float = 0.15) -> protocol.Telemetry:
        found = [protocol.parse_telemetry(protocol.unframe(x)[0]) for x in self.lines(seconds)]
        found = [t for t in found if t is not None]
        assert found, "telemetri gelmedi"
        return found[-1]


@pytest.fixture
def board(build):
    boards = []

    def start(*flags: str) -> Board:
        # Varsayılan kart artık VNH5019; eski testler BTS7960 pin düzenini sınar.
        if not any(f.startswith("-DDRIVER_STYLE") for f in flags):
            flags = ("-DDRIVER_STYLE=1", *flags)
        boards.append(Board(build(*flags)))
        return boards[-1]

    yield start
    for b in boards:
        b.close()


def test_boot_banner_and_basic_replies(board):
    b = board()
    first = b.boot + b.lines(0.2)
    payload, ok = protocol.unframe(first[0])
    assert ok and protocol.parse_ident(payload) == {
        "name": "depogoz-surus", "version": "1.3.0", "style": "1", "enc": "0", "motors": "2",
    }  # fmt: skip
    assert all(protocol.unframe(x)[1] for x in first)  # her satırın sağlaması doğru
    b.send("P")
    b.write(b"P*00\n")  # bozuk sağlama
    b.write(b"Z\n")  # bilinmeyen komut (sağlamasız satır elle denemeye izinli)
    b.write(b"M 5\n")  # eksik parametre
    replies = [protocol.unframe(x)[0] for x in b.lines(0.2) if not x.startswith("T ")]
    assert replies == ["PONG", "ERR 2 saglama", "ERR 1 bilinmeyen komut", "ERR 3 M sol sag"]


def test_disabled_at_boot_ignores_motion(board):
    b = board()
    b.send("M 800 800")
    t = b.telemetry(0.3)
    assert not t.enabled
    pins = b.pins()
    assert (
        pins["pwm"][9] in (0, -1) and pins["dig"][7] == 0 and pins["dig"][8] == 0
    )  # sürücüler kapalı


def test_ramp_direction_pins_and_min_pwm_bts7960(board):
    b = board()
    b.send("E 1")
    b.send("M 500 -500")
    early = b.telemetry(0.08)
    assert 0 < early.left < 0.5 and -0.5 < early.right < 0  # rampa: hemen tam değere çıkmaz
    for _ in range(4):  # bekçi tetiklenmesin diye komutu yinele
        b.send("M 500 -500")
        t = b.telemetry(0.1)
    assert (t.left, t.right) == (0.5, -0.5) and t.enabled and not t.watchdog
    pins = b.pins()
    # minpwm 45: PWM = 45 + (255 − 45) × 0,5 = 150. Sol ileri → RPWM (9); sağ geri → LPWM (11).
    assert (pins["pwm"][9], pins["pwm"][10], pins["pwm"][3], pins["pwm"][11]) == (150, 0, 0, 150)
    assert pins["dig"][7] == 1 and pins["dig"][8] == 1  # R_EN + L_EN açık

    b.send("C minpwm 100")
    b.send("M 500 -500")
    b.lines(0.06)
    assert b.pins()["pwm"][9] == 100 + (255 - 100) // 2

    b.send("M 1 0")  # en küçük komut bile motoru döndürecek PWM'e taşınır
    b.lines(0.5)
    b.send("M 1 0")
    b.lines(0.05)
    assert b.pins()["pwm"][9] == 100 and b.pins()["pwm"][3] == 0


def test_watchdog_stops_when_host_goes_silent(board):
    b = board()
    b.send("E 1")
    b.send("M 600 600")
    assert b.telemetry(0.3).left == 0.6
    t = b.telemetry(0.8)  # 400 ms'den uzun sessizlik
    assert (t.left, t.right) == (0, 0) and t.watchdog and t.enabled
    assert b.pins()["pwm"][9] == 0
    b.send("M 200 200")  # yeni komut bekçiyi sıfırlar
    t = b.telemetry(0.2)
    assert t.left == 0.2 and not t.watchdog


def test_stop_is_immediate_and_disable_coasts(board):
    b = board()
    b.send("E 1")
    b.send("M 1000 1000")
    b.lines(0.3)
    b.send("S")
    t = b.telemetry(0.07)
    assert (t.left, t.right) == (0, 0)  # rampayla inmez
    b.send("M 400 400")
    b.lines(0.1)
    b.send("E 0")
    t = b.telemetry(0.1)
    assert not t.enabled and t.left == 0
    pins = b.pins()
    assert pins["dig"][7] == 0 and pins["pwm"][9] == 0


def test_config_limits_and_errors(board):
    b = board()
    b.send("C timeout 150")
    b.send("C ramp 20000")
    b.send("C yok 1")
    b.send("C minpwm")
    replies = [protocol.unframe(x)[0] for x in b.lines(0.15) if not x.startswith("T ")]
    assert replies == ["OK C", "OK C", "ERR 4 bilinmeyen ayar", "ERR 4 C ad deger"]
    b.send("E 1")
    b.send("M 1000 -1000")
    assert b.telemetry(0.1).left == 1.0  # hızlı rampa
    assert b.telemetry(0.35).watchdog  # kısa zaman aşımı


def test_overlong_line_is_dropped(board):
    b = board()
    b.write(b"M " + b"9" * 200 + b"\n")
    b.send("P")
    replies = [protocol.unframe(x)[0] for x in b.lines(0.15) if not x.startswith("T ")]
    assert replies == ["PONG"]


def test_l298n_style_pins(board):
    b = board("-DDRIVER_STYLE=2")
    assert "style=2" in b.boot[0]
    b.send("E 1")
    for _ in range(4):
        b.send("M 1000 -1000")
        b.lines(0.1)
    pins = b.pins()
    # Sol ileri: IN1 (7) yüksek, IN2 (8) alçak, ENA (9) tam PWM. Sağ geri: IN3 (12) alçak, IN4 (4) yüksek.
    assert (pins["dig"][7], pins["dig"][8], pins["pwm"][9]) == (1, 0, 255)
    assert (pins["dig"][12], pins["dig"][4], pins["pwm"][10]) == (0, 1, 255)
    b.send("S")
    b.lines(0.05)
    pins = b.pins()
    assert (pins["dig"][7], pins["dig"][8], pins["pwm"][9]) == (
        0,
        0,
        255,
    )  # fren: iki giriş alçak, EN açık


def test_pwm_dir_style_four_channels(board):
    b = board("-DDRIVER_STYLE=3", "-DMOTOR_CHANNELS=4")
    assert "style=3" in b.boot[0] and "motors=4" in b.boot[0]
    b.send("E 1")
    for _ in range(4):
        b.send("M 1000 -1000")
        b.lines(0.1)
    pins = b.pins()
    assert (pins["pwm"][5], pins["pwm"][6], pins["pwm"][9], pins["pwm"][10]) == (255, 255, 255, 255)
    assert (pins["dig"][2], pins["dig"][4], pins["dig"][7], pins["dig"][8]) == (
        1,
        1,
        0,
        0,
    )  # sol ileri, sağ geri


def test_real_driver_talks_to_real_firmware(board):
    """Uçtan uca: SerialDrive ↔ surus.ino (el sıkışma, ayar, sürüş, durdurma)."""
    b = board()
    drive = SerialDrive(
        RobotSettings(drive_port="firmware", simulation=False, min_pwm=70),
        opener=lambda device, baud: b,
    )
    drive.start()
    try:
        end = time.monotonic() + 8
        while not (drive.state().connected and drive.state().enabled):
            assert time.monotonic() < end, drive.state()
            time.sleep(0.02)
        assert drive.state().firmware == "depogoz-surus 1.3.0"
        for _ in range(25):
            drive.set(0.6, 0.6)
            time.sleep(0.03)
        st = drive.state()
        assert (st.left, st.right) == (0.6, 0.6) and not st.watchdog and st.error is None
        assert (
            b.pins()["pwm"][9] == 70 + (255 - 70) * 600 // 1000
        )  # Jetson'ın yolladığı minpwm uygulanmış
        drive.halt()
        time.sleep(0.2)
        assert drive.state().left == 0
    finally:
        drive.stop()


def test_vnh5019_shield_pins_and_fault(board):
    """Robottaki kart: Pololu Dual VNH5019 (M1 = sol: 2, 4, 9 · M2 = sağ: 7, 8, 10)."""
    b = board("-DDRIVER_STYLE=4")
    assert "style=4" in b.boot[0] and "motors=2" in b.boot[0]
    b.write(b"#set 6 1\n#set 12 1\n")  # EN/DIAG uçları kartta yukarı çekili
    b.send("E 1")
    for _ in range(4):
        b.send("M 1000 -1000")
        b.lines(0.1)
    pins = b.pins()
    # Sol ileri: INA (2) yüksek, INB (4) alçak, PWM (9) tam. Sağ geri: INA (7) alçak, INB (8) yüksek.
    assert (pins["dig"][2], pins["dig"][4], pins["pwm"][9]) == (1, 0, 255)
    assert (pins["dig"][7], pins["dig"][8], pins["pwm"][10]) == (0, 1, 255)
    assert not b.telemetry().fault
    # Sürücü arıza görünce EN/DIAG ucunu LOW'a çeker: telemetride arıza bayrağı yanar.
    b.write(b"#set 12 0\n")
    assert b.telemetry(0.2).fault
    b.send("S")
    b.lines(0.05)
    pins = b.pins()
    assert (pins["dig"][2], pins["dig"][4], pins["pwm"][9]) == (0, 0, 255)  # fren


def test_vnh5019_fault_stops_both_sides(board):
    """Bir tarafın sürücüsü arıza verince öbür taraf da durur; arıza sürdükçe M uygulanmaz."""
    b = board("-DDRIVER_STYLE=4")
    b.write(b"#set 6 1\n#set 12 1\n")
    b.send("E 1")
    for _ in range(4):
        b.send("M 800 800")
        b.lines(0.1)
    assert b.pins()["pwm"][9] > 0 and b.pins()["pwm"][10] > 0
    b.write(b"#set 12 0\n")  # sağ sürücü (M2) arıza
    for _ in range(3):
        b.send("M 800 800")  # Jetson henüz fark etmedi, sürmeye devam ediyor
        b.lines(0.05)
    pins = b.pins()
    assert (pins["dig"][2], pins["dig"][4], pins["pwm"][9]) == (0, 0, 255)  # sol da frende
    assert (pins["dig"][7], pins["dig"][8], pins["pwm"][10]) == (0, 0, 255)
    assert b.telemetry(0.2).fault
    b.write(b"#set 12 1\n")  # arıza kalktı: yeni komutla yeniden sürer
    for _ in range(4):
        b.send("M 800 800")
        b.lines(0.1)
    assert b.pins()["dig"][2] == 1 and b.pins()["pwm"][9] > 0


def test_ramp_down_is_faster_than_ramp_up(board):
    """Bırakınca robot uzun süre gitmesin: sıfıra doğru rampa, kalkıştakinin 3 katı hızlı."""
    b = board()
    b.send("E 1")
    for _ in range(6):
        b.send("M 1000 1000")
        t = b.telemetry(0.1)
    assert t.left == 1.0
    b.send("M 0 0")
    t = b.telemetry(0.15)  # kalkış hızıyla (2500/sn) 0,15 sn'de en az 0,6'da olurdu
    assert t.left < 0.35


def test_pwm_20k_compare_value_does_not_overflow(board):
    """20 kHz PWM: 0..255 → 0..400. AVR'de int 16 bit olduğundan çarpım 32 bitte yapılmalı;
    eskiden 163'ün üstü sarıyordu ve görev oranı ~%57'yi geçince motor gücü kesiliyordu."""
    b = board("-DDRIVER_STYLE=4")
    got = {}
    for v in (0, 1, 100, 163, 164, 200, 254, 255):
        b.host_lines.clear()
        b.write(f"#ticks {v}\n".encode())
        end = time.monotonic() + 2
        while not any(x.startswith("#TICKS") for x in b.host_lines):
            assert time.monotonic() < end
            b.read(4096)
        got[v] = int(next(x for x in b.host_lines if x.startswith("#TICKS")).split()[1])
    assert got == {v: v * 400 // 255 for v in got}
    src = (HOST.parent / "surus" / "surus.ino").read_text()
    assert "(uint16_t)value * 400" not in src  # 16 bit çarpım geri gelmesin


def test_vnh5019_reports_motor_current(board):
    """VNH5019 akım çıkışları A0 (sol) ve A1 (sağ): ~140 mV/A → bir ADC adımı ≈ 34,9 mA."""
    b = board("-DDRIVER_STYLE=4")
    b.write(b"#set 6 1\n#set 12 1\n")
    b.write(b"#adc 14 100\n#adc 15 20\n")  # A0 = 14, A1 = 15 (Uno pin numaraları)
    t = b.telemetry(0.4)
    assert t.current is not None and t.current_peak is not None
    assert t.current[0] == pytest.approx(3.49, abs=0.05)  # 100 adım ≈ 3,49 A
    assert t.current[1] == pytest.approx(0.70, abs=0.05)
    assert t.current_peak[0] >= t.current[0] - 0.01


def test_bts7960_telemetry_has_no_current_fields(board):
    t = board().telemetry()
    assert t.current is None and t.current_peak is None


def test_driver_reenables_board_after_spontaneous_reset(board):
    """Kart oturumda yeniden başlarsa (gerilim düşmesi) motorlar kapalı açılır; sürücü bunu
    görüp yeniden etkinleştirmeli (19 Kasım 2026: %100 hızda araç birkaç saniye sonra duruyordu)."""
    b = board()
    drive = SerialDrive(
        RobotSettings(drive_port="firmware", simulation=False), opener=lambda device, baud: b
    )
    drive.start()
    try:
        end = time.monotonic() + 8
        while not (drive.state().connected and drive.state().enabled):
            assert time.monotonic() < end, drive.state()
            time.sleep(0.02)
        time.sleep(3.2)  # el sıkışmanın ilk saniyeleri geçsin
        b.write(b"#reboot\n")  # saat sıfırlanır, kart kimliğini yeniden yollar
        b.send("E 0")  # gerçek kart açılışta motorları kapalı başlatır
        end = time.monotonic() + 3
        seen_disabled = False
        while time.monotonic() < end:
            st = drive.state()
            seen_disabled |= not st.enabled
            if seen_disabled and st.enabled and drive.resets >= 1:
                break
            time.sleep(0.02)
        assert drive.resets >= 1 and drive.state().enabled and drive.state().connected
    finally:
        drive.stop()
