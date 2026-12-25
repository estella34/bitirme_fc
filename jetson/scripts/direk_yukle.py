#!/usr/bin/env python3
"""Direk kartının firmware'ini (firmware/direk) Jetson'dan yükler.

Jetson'da iki Arduino vardır. Yanlışlıkla sürüş kartının üstüne yazmamak için her kartın ne
yazdığına bakılır ve yalnız direk kartı olduğu anlaşılan karta yüklenir. Sürüş kartına, port
elle verilse bile yüklenmez.

Önce 12 V'u kesin ve servisi durdurun (seri portları o tutar):
  sudo systemctl stop depogoz
  sudo -u depogoz_fc -g dialout -H ~/bitirme/backend/.venv/bin/python \\
      ~/bitirme/jetson/scripts/direk_yukle.py
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKETCH = ROOT / "firmware" / "direk"
FQBN = "arduino:avr:uno"
UNO_VIDS = {0x1A86, 0x2341, 0x2A03}  # CH340'lı klon, Arduino

DIREK, SURUS, ESKI_TEST, BILINMIYOR = "direk", "sürüş", "direk (eski deneme kodu)", "bilinmiyor"


def siniflandir(metin: str) -> str:
    if "depogoz-surus" in metin:
        return SURUS
    if "ID depogoz-direk" in metin:
        return DIREK
    if "Hazir. i=ileri g=geri" in metin:  # firmware/direk_test
        return ESKI_TEST
    return BILINMIYOR


def dinle(port: str, sure: float = 6.0) -> str:
    """Kartı açar ve kendini tanıtmasını bekler (Uno port açılınca yeniden başlar)."""
    import serial

    metin = ""
    with serial.Serial(port, 115200, timeout=0.1, write_timeout=1) as s:
        t0 = time.monotonic()
        soruldu = False
        while time.monotonic() - t0 < sure:
            metin += s.read(256).decode("ascii", "replace")
            if siniflandir(metin) != BILINMIYOR:
                break
            if not soruldu and time.monotonic() - t0 > 3:
                s.write(b"\nI*49\n")  # yalnız kimlik sorusu; hiçbir kartta motoru oynatmaz
                soruldu = True
    return metin


def portlar() -> list[str]:
    from serial.tools import list_ports

    return sorted(p.device for p in list_ports.comports() if p.vid in UNO_VIDS)


def sec(kartlar: dict[str, str], istenen: str | None) -> str:
    """Yüklenecek port; kesin değilse açıklamalı hata."""
    if istenen:
        if kartlar.get(istenen) == SURUS:
            raise SystemExit(f"DURDU: {istenen} sürüş kartı, üstüne yazılmaz.")
        if istenen not in kartlar:
            raise SystemExit(f"{istenen} bulunamadı. Görünenler: {', '.join(kartlar) or 'yok'}")
        return istenen
    uygun = [p for p, k in kartlar.items() if k in (DIREK, ESKI_TEST)]
    if len(uygun) == 1:
        return uygun[0]
    if uygun:
        raise SystemExit(f"Birden çok direk kartı var ({', '.join(uygun)}). --port ile seçin.")
    raise SystemExit(
        "Direk kartı bulunamadı, hiçbir şey yüklenmedi. USB'si takılı mı?\n"
        "Kart boşsa ya da başka kod varsa: yalnız ONU takılı bırakıp --port ile verin."
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", help="kart tanınmıyorsa portu (sürüş kartı yine reddedilir)")
    ap.add_argument("--bak", action="store_true", help="yalnız kartları listele, yükleme")
    a = ap.parse_args()

    if shutil.which("systemctl"):
        r = subprocess.run(["systemctl", "is-active", "--quiet", "depogoz"], check=False)
        if r.returncode == 0:
            raise SystemExit("Önce servisi durdurun: sudo systemctl stop depogoz")
    yol = f"{Path.home() / '.local/bin'}{os.pathsep}{os.environ.get('PATH', '')}"
    cli = shutil.which("arduino-cli", path=yol)
    if cli is None and not a.bak:
        raise SystemExit("arduino-cli bulunamadı (~/.local/bin)")

    kartlar: dict[str, str] = {}
    for port in portlar():
        try:
            kartlar[port] = siniflandir(dinle(port))
        except OSError as e:  # SerialException dahil
            ipucu = " (dialout yetkisi yok: komutu sudo -g dialout ile çalıştırın)"
            print(f"{port}: açılamadı: {e}{ipucu if 'ermission' in str(e) else ''}")
            continue
        print(f"{port}: {kartlar[port]}")
    if a.bak:
        return
    port = sec(kartlar, a.port)

    print("Derleniyor…", flush=True)
    subprocess.run([cli, "compile", "--fqbn", FQBN, str(SKETCH)], check=True)
    print(f"{port} kartına yükleniyor…", flush=True)
    subprocess.run([cli, "upload", "-p", port, "--fqbn", FQBN, str(SKETCH)], check=True)
    time.sleep(1)
    if siniflandir(dinle(port)) != DIREK:
        raise SystemExit("Yüklendi ama kart kendini direk kartı olarak tanıtmadı.")
    print("TAMAM: direk kartı hazır.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        sys.exit(f"HATA: komut başarısız oldu: {' '.join(map(str, e.cmd))}")
