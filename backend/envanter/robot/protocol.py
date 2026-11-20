"""Jetson ↔ sürüş kartı (Arduino) seri protokolü. Firmware: firmware/surus/surus.ino

Satır tabanlı ASCII, 115200 baud, her satır `\\n` ile biter. Satır sonuna isteğe bağlı
NMEA tarzı sağlama eklenir: `<yük>*HH` (HH = yükteki bütün baytların XOR'u, onaltılık).
Jetson her satırı sağlamalı yollar; kart sağlaması bozuk satırı uygulamaz.

Jetson → kart
  I                kimlik sorgusu
  E <0|1>          sürücüleri devreden çıkar / devreye al (açılışta devre dışı)
  M <sol> <sağ>    hedef görev oranı, binde (−1000..1000). En geç `timeout` ms'de bir
                   yinelenmeli; yoksa kart motorları kendisi durdurur (bekçi)
  S                hemen dur (rampasız)
  C <ad> <değer>   ayar: minpwm (0..200), ramp (binde/sn), timeout (ms)
  R                enkoder sayaçlarını sıfırla
  P                yoklama

Kart → Jetson
  ID depogoz-surus <sürüm> style=<n> enc=<0|1> motors=<n>   (açılışta ve I'ya yanıt)
  T <ms> <sol> <sağ> <encL> <encR> <mV> <bayrak>             (20 Hz telemetri)
  OK <komut>  |  ERR <kod> <açıklama>  |  PONG

Bayraklar (bit): 1 etkin · 2 bekçi tetiklendi · 4 acil stop girişi · 8 sürücü arızası
"""

from __future__ import annotations

from dataclasses import dataclass

FIRMWARE_NAME = "depogoz-surus"
DUTY_SCALE = 1000

FLAG_ENABLED = 1
FLAG_WATCHDOG = 2
FLAG_ESTOP = 4
FLAG_FAULT = 8


def checksum(payload: str) -> int:
    cs = 0
    for b in payload.encode("ascii", "replace"):
        cs ^= b
    return cs


def frame(payload: str) -> bytes:
    return f"{payload}*{checksum(payload):02X}\n".encode("ascii")


def unframe(line: bytes | str) -> tuple[str, bool]:
    """Satırı (yük, sağlama_doğru_mu) olarak ayırır. Sağlamasız satır doğru kabul edilir."""
    text = line.decode("ascii", "replace") if isinstance(line, (bytes, bytearray)) else line
    text = text.strip()
    if "*" not in text:
        return text, True
    payload, _, tail = text.rpartition("*")
    try:
        return payload, int(tail, 16) == checksum(payload)
    except ValueError:
        return payload, False


def cmd_motor(left: float, right: float) -> bytes:
    """Görev oranı [−1, 1] → M satırı."""
    lv = max(-DUTY_SCALE, min(DUTY_SCALE, round(left * DUTY_SCALE)))
    rv = max(-DUTY_SCALE, min(DUTY_SCALE, round(right * DUTY_SCALE)))
    return frame(f"M {lv} {rv}")


def cmd_enable(on: bool) -> bytes:
    return frame(f"E {1 if on else 0}")


def cmd_config(name: str, value: int) -> bytes:
    return frame(f"C {name} {int(value)}")


CMD_STOP = frame("S")
CMD_IDENT = frame("I")
CMD_PING = frame("P")
CMD_RESET_ENCODERS = frame("R")


@dataclass(frozen=True)
class Telemetry:
    ms: int
    left: float  # uygulanan görev oranı, [−1, 1]
    right: float
    enc_left: int
    enc_right: int
    battery_v: float | None
    flags: int
    # Motor akımı (A): ortalama ve son telemetriden beri tepe. Yalnız VNH5019 firmware ≥1.1.
    current: tuple[float, float] | None = None
    current_peak: tuple[float, float] | None = None

    @property
    def enabled(self) -> bool:
        return bool(self.flags & FLAG_ENABLED)

    @property
    def watchdog(self) -> bool:
        return bool(self.flags & FLAG_WATCHDOG)

    @property
    def estop(self) -> bool:
        return bool(self.flags & FLAG_ESTOP)

    @property
    def fault(self) -> bool:
        return bool(self.flags & FLAG_FAULT)


def parse_telemetry(payload: str) -> Telemetry | None:
    parts = payload.split()
    if len(parts) not in (8, 12) or parts[0] != "T":
        return None
    try:
        ms, left, right, el, er, mv, flags = (int(p) for p in parts[1:8])
        amps = [int(p) / 1000 for p in parts[8:]]
    except ValueError:
        return None
    return Telemetry(
        current=(amps[0], amps[1]) if amps else None,
        current_peak=(amps[2], amps[3]) if amps else None,
        ms=ms,
        left=left / DUTY_SCALE,
        right=right / DUTY_SCALE,
        enc_left=el,
        enc_right=er,
        battery_v=mv / 1000 if mv > 0 else None,
        flags=flags,
    )


def parse_ident(payload: str) -> dict[str, str] | None:
    """`ID depogoz-surus 1.0.0 style=1 enc=0 motors=2` → sözlük; başka satırsa None."""
    parts = payload.split()
    if len(parts) < 3 or parts[0] != "ID" or parts[1] != FIRMWARE_NAME:
        return None
    info = {"name": parts[1], "version": parts[2]}
    for item in parts[3:]:
        key, sep, value = item.partition("=")
        if sep:
            info[key] = value
    return info
