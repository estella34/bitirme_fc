#!/usr/bin/env python3
"""Robottaki video çekimlerini Mac'e indirir ve mp4'e çevirir; robotun kalibrasyonunu toplar.

    python3 araclar/cekim_indir.py              son çekim
    python3 araclar/cekim_indir.py --liste      robottaki çekimleri göster
    python3 araclar/cekim_indir.py <kimlik>     belirli çekim
    python3 araclar/cekim_indir.py --bilgi      yalnız ölçüler, ayarlar ve haritalar
    python3 araclar/cekim_indir.py --yerel <klasör>   indirilmiş bir çekimi çevir

Çıktı: var.nosync/video/ (git'e girmez). Robotta hiçbir şeyi değiştirmez, silmez.
Gerekenler: ssh anahtarı, rsync, ffmpeg.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import json
import subprocess
import sys
from pathlib import Path

ROBOT = "depogoz_fc@depogoz.local"
UZAK_VERI = "depogoz-veri"
HEDEF = Path(__file__).resolve().parents[1] / "var.nosync" / "video"
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8"]
FPS = {"on_kamera": 30}  # öbür kaynaklar da 30'a tamamlanır: kurguda hepsi aynı hızda


def ssh(komut: str) -> str:
    r = subprocess.run([*SSH, ROBOT, komut], capture_output=True, text=True, check=False)
    if r.returncode:
        sys.exit(f"Robota ulaşılamadı ya da komut hata verdi:\n{r.stderr.strip()}")
    return r.stdout


def rsync(uzak: str, yerel: Path) -> None:
    yerel.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["rsync", "-a", "--partial", "--progress", "-e", " ".join(SSH), f"{ROBOT}:{uzak}", f"{yerel}/"],
        check=True,
    )


def liste() -> list[str]:
    return sorted(ssh(f"ls -1 {UZAK_VERI}/cekimler 2>/dev/null || true").split())


def jpeg_boyu(data: bytes) -> tuple[int, int]:
    """JPEG başlığından genişlik, yükseklik."""
    i = 2
    while i + 9 < len(data) and data[i] == 0xFF:
        tur, boy = data[i + 1], int.from_bytes(data[i + 2 : i + 4], "big")
        if 0xC0 <= tur <= 0xCF and tur not in (0xC4, 0xC8, 0xCC):
            return int.from_bytes(data[i + 7 : i + 9], "big"), int.from_bytes(data[i + 5 : i + 7], "big")
        i += 2 + boy
    return 0, 0


def cevir(klasor: Path) -> None:
    """Her kaynağı sabit hızlı mp4 yapar. Kareler gerçek zamanlarına oturur: bütün videolar aynı
    anda başlar, aynı sürede biter ve arayüz kaydıyla eşlenebilir."""
    ozet = {}
    if (klasor / "ozet.json").exists():
        ozet = json.loads((klasor / "ozet.json").read_text(encoding="utf-8"))
    dizinler = {}
    for c in sorted(klasor.glob("*.csv")):
        ham = c.with_suffix(".mjpeg")
        boy = ham.stat().st_size if ham.exists() else 0
        with open(c, encoding="utf-8") as f:
            # Yarım kalan kayıtta son satır eksik, son kare kesik olabilir.
            kareler = [
                (float(r["t"]), int(r["konum"]), int(r["boy"]))
                for r in csv.DictReader(f)
                if r.get("boy") and int(r["konum"]) + int(r["boy"]) <= boy
            ]
        if kareler:
            dizinler[c.stem] = kareler
    if not dizinler:
        sys.exit(f"{klasor} içinde kare yok")
    sure = ozet.get("sure_s") or max(k[-1][0] for k in dizinler.values())
    for ad, kareler in dizinler.items():
        donus = ozet.get("akislar", {}).get(ad, {}).get("donus", 0)
        cikti = klasor / f"{ad}.mp4"
        fps = FPS.get(ad, 30)
        # yan / ters takılı kamera burada düzelir (sunucudaki yönle aynı)
        cevirme = {90: "transpose=1,", 180: "hflip,vflip,", 270: "transpose=2,"}.get(donus, "")
        # Ağ yavaşlayınca kare boyu düşmüş olabilir: hepsi kayıttaki en büyük boya getirilir.
        with open(klasor / f"{ad}.mjpeg", "rb") as ham:
            boylar = []
            for _, konum, _boy in kareler:
                ham.seek(konum)
                boylar.append(jpeg_boyu(ham.read(4096)))
        w, h = max(boylar)
        olcek = f"scale={w}:{h}:flags=lanczos:in_range=pc:out_range=tv,"
        komut = [
            "ffmpeg", "-y", "-loglevel", "error", "-f", "mjpeg", "-framerate", str(fps), "-i", "-",
            "-vf", f"{olcek}{cevirme}crop=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p",
            "-c:v", "libx264", "-preset", "slow", "-crf", "14",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart", str(cikti),
        ]  # fmt: skip
        zamanlar = [k[0] for k in kareler]
        with open(klasor / f"{ad}.mjpeg", "rb") as ham:
            p = subprocess.Popen(komut, stdin=subprocess.PIPE)
            son, data = -1, b""
            for n in range(max(1, round(sure * fps))):
                i = max(0, bisect.bisect_right(zamanlar, n / fps) - 1)
                if i != son:
                    ham.seek(kareler[i][1])
                    data, son = ham.read(kareler[i][2]), i
                p.stdin.write(data)
            p.stdin.close()
            if p.wait():
                sys.exit(f"ffmpeg hata verdi: {ad}")
        print(f"  {cikti.name}: {w}×{h}, {len(kareler)} kare, {sure:.0f} sn")


def bilgi() -> None:
    k = HEDEF / "robot"
    k.mkdir(parents=True, exist_ok=True)
    veri = ssh(
        f"cd bitirme/backend && ENVANTER_DATA_DIR=$HOME/{UZAK_VERI} .venv/bin/depogoz robot-bilgi"
    )
    b = json.loads(veri)
    (k / "robot-bilgisi.json").write_text(veri, encoding="utf-8")
    satirlar = ["| Ölçü | Değer |", "|---|---|"]
    satirlar += [f"| {o['ad']} | {str(o['deger']).replace('.', ',')} {o['birim']} |" for o in b["olculer"]]
    (k / "olculer.md").write_text(
        f"# Robotun ölçüleri\n\nAyarlar'da kayıtlı değerler, {b['tarih']}.\n\n" + "\n".join(satirlar) + "\n",
        encoding="utf-8",
    )
    for uzak in ("haritalar", "maps", "robot_pose.json"):
        if ssh(f"test -e {UZAK_VERI}/{uzak} && echo var || true").strip():
            rsync(f"{UZAK_VERI}/{uzak}", k)
    print(f"Robot bilgileri: {k}")


def main() -> None:
    a = argparse.ArgumentParser(description="Robottaki çekimleri indir ve mp4'e çevir")
    a.add_argument("kimlik", nargs="?")
    a.add_argument("--liste", action="store_true")
    a.add_argument("--bilgi", action="store_true")
    a.add_argument("--yerel", type=Path)
    s = a.parse_args()
    if s.yerel:
        return cevir(s.yerel)
    if s.bilgi:
        return bilgi()
    var = liste()
    if s.liste or not var:
        print("\n".join(var) or "Robotta çekim yok.")
        return None
    kimlik = s.kimlik or var[-1]
    if kimlik not in var:
        sys.exit(f"Robotta böyle bir çekim yok: {kimlik}\n" + "\n".join(var))
    rsync(f"{UZAK_VERI}/cekimler/{kimlik}", HEDEF)
    cevir(HEDEF / kimlik)
    print(f"Hazır: {HEDEF / kimlik}")
    print("Harita ve dijital ikizi bu çekimle yeniden oynatmak için:")
    print(f"  backend/.venv/bin/depogoz oynat {(HEDEF / kimlik).relative_to(HEDEF.parents[1])}")
    return None


if __name__ == "__main__":
    main()
