#!/usr/bin/env python3
"""İlk karede donan arayüz videosunu kayıpsız onarır.

    python3 araclar/video_onar.py ~/Downloads/depogoz-arayuz-….mp4

Neden: Chrome, kayıt sırasında sekmenin boyutu değişince (paylaşım çubuğu, tam ekran) yeni boyutla
sıkıştırmaya devam eder ama mp4'ün başına yalnız ilk boyutu yazar; oynatıcı gerisini açamaz.
Görüntü dosyada sağlamdır. Bu betik her bölümün gerçek boyutunu bulur, en uzun bölümü doğru boyutla
yeni dosyaya yazar (yeniden sıkıştırmaz). Asıl dosyaya dokunmaz. Gereken: ffmpeg.
"""

from __future__ import annotations

import os
import re
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby, pairwise, repeat
from pathlib import Path

KAPLAR = {b"moov", b"trak", b"mdia", b"minf", b"stbl"}
EN_COK_SATIR = 144  # makroblok; 2304 piksel


def kutular(f, p: int, n: int) -> list[tuple[bytes, int, int, int]]:
    """(tür, yer, boy, başlık boyu)"""
    out = []
    while p + 8 <= n:
        f.seek(p)
        b = f.read(16)
        s, t = struct.unpack(">I4s", b[:8])
        h = 8
        if s == 1:
            s, h = struct.unpack(">Q", b[8:16])[0], 16
        if s == 0:
            s = n - p
        if s < h or p + s > n:
            break  # yarım kalmış son parça
        out.append((t, p, s, h))
        p += s
    return out


class Bitler:
    def __init__(self, data: bytes) -> None:
        self.b, self.p = "".join(f"{x:08b}" for x in data), 0

    def u(self, n: int) -> int:
        self.p += n
        return int(self.b[self.p - n : self.p], 2)

    def ue(self) -> int:
        z = 0
        while self.b[self.p] == "0":
            z += 1
            self.p += 1
        return self.u(z + 1) - 1


def _ue(v: int) -> str:
    b = f"{v + 1:b}"
    return "0" * (len(b) - 1) + b


class Sps:
    """H.264 dizi başlığı: yalnız boyutu değiştirmeye yetecek kadar."""

    def __init__(self, nal: bytes) -> None:
        self.nal = nal
        b = Bitler(nal[1:].replace(b"\0\0\3", b"\0\0"))
        profil = b.u(8)
        b.u(16)
        b.ue()
        if profil in (100, 110, 122, 244):
            b.ue(), b.ue(), b.ue(), b.u(1)
            if b.u(1):
                raise ValueError("desteklenmeyen H.264 başlığı")
        b.ue()
        poc = b.ue()
        if poc == 0:
            b.ue()
        elif poc == 1:
            raise ValueError("desteklenmeyen H.264 başlığı")
        b.ue(), b.u(1)
        self._a = b.p
        self.w, self.h = b.ue() + 1, b.ue() + 1  # makroblok
        self._b = b.p
        if not b.u(1):
            raise ValueError("taramalı görüntü desteklenmiyor")
        b.u(1)
        self._c = b.p
        if b.u(1):
            for _ in range(4):
                b.ue()
        self._d, self._bit = b.p, b.b

    def boyutla(self, wpx: int, hpx: int) -> bytes:
        w, h = (wpx + 15) // 16, (hpx + 15) // 16
        sag, alt = (w * 16 - wpx) // 2, (h * 16 - hpx) // 2
        x = self._bit
        kirp = f"1{_ue(0)}{_ue(sag)}{_ue(0)}{_ue(alt)}" if sag or alt else "0"
        y = x[: self._a] + _ue(w - 1) + _ue(h - 1) + x[self._b : self._c] + kirp + x[self._d :]
        y = y.rstrip("0")
        y += "0" * (-len(y) % 8)
        out, z = bytearray(), 0
        for c in (int(y[i : i + 8], 2) for i in range(0, len(y), 8)):
            if z >= 2 and c <= 3:
                out.append(3)
                z = 0
            out.append(c)
            z = z + 1 if c == 0 else 0
        return self.nal[:1] + bytes(out)


def alan(sps: Sps, pps: bytes, nal: bytes, w: int) -> int:
    """Anahtar kare `w` makroblok genişlikle açılınca hatasız çözülen makroblok sayısı."""
    girdi = b"".join(b"\0\0\0\1" + x for x in (sps.boyutla(w * 16, EN_COK_SATIR * 16), pps, nal))
    komut = ["ffmpeg", "-hide_banner", "-threads", "1", "-f", "h264", "-i", "-", "-f", "null", "-"]
    e = subprocess.run(komut, input=girdi, capture_output=True, check=False).stderr.decode(
        errors="replace"
    )
    m = re.search(r"concealing (\d+) DC", e)
    return w * EN_COK_SATIR - int(m[1]) if m else 0


def ilk_anahtar(f, kutu) -> bytes | None:
    _, p, s, h = kutu
    f.seek(p + h)
    son = p + s
    while f.tell() + 5 <= son:
        boy = struct.unpack(">I", f.read(4))[0]
        tur = f.read(1)[0] & 31
        if tur == 5:
            f.seek(-1, os.SEEK_CUR)
            return f.read(boy)
        f.seek(boy - 1, os.SEEK_CUR)
    return None


def boyutlar(sps: Sps, pps: bytes, kareler: list[bytes | None]) -> list[tuple[int, int] | None]:
    bilinen = [(sps.w, sps.h)]
    with ThreadPoolExecutor(max(2, (os.cpu_count() or 4) - 2)) as ex:

        def tani(nal):
            if nal is None:
                return None
            return next((b for b in bilinen if alan(sps, pps, nal, b[0]) == b[0] * b[1]), None)

        out = list(ex.map(tani, kareler))
        while None in out:
            j = max(i for i, x in enumerate(out) if x is None)  # sondan: en uzun bölüm oradadır
            nal = kareler[j]
            en = range(40, 257)
            alanlar = list(ex.map(alan, repeat(sps), repeat(pps), repeat(nal), en)) if nal else []
            n, w = max(zip(alanlar, en), default=(0, 1))
            if n < 20 * w or n % w:
                out[j] = (0, 0)  # tanınamadı
                continue
            bilinen = [(w, n // w)]
            for i, x in zip(
                [i for i, x in enumerate(out) if x is None],
                list(ex.map(tani, [k for k, x in zip(kareler, out) if x is None])),
            ):
                out[i] = x
    return out


def moov_yaz(d: bytes, sps: bytes, wpx: int, hpx: int) -> bytes:
    """moov içindeki H.264 başlığını ve boyutları değiştirir; üst kutuların boyunu düzeltir."""
    out, p = b"", 0
    while p < len(d):
        s, t = struct.unpack(">I4s", d[p : p + 8])
        g = d[p + 8 : p + s]
        if t in KAPLAR:
            g = moov_yaz(g, sps, wpx, hpx)
        elif t == b"stsd":
            g = g[:8] + moov_yaz(g[8:], sps, wpx, hpx)
        elif t in (b"avc1", b"avc3"):
            g = g[:24] + struct.pack(">HH", wpx, hpx) + g[28:78] + moov_yaz(g[78:], sps, wpx, hpx)
        elif t == b"tkhd":
            g = g[:-8] + struct.pack(">II", wpx << 16, hpx << 16)
        elif t == b"avcC":
            eski = struct.unpack(">H", g[6:8])[0]
            g = g[:1] + sps[1:4] + g[4:6] + struct.pack(">H", len(sps)) + sps + g[8 + eski :]
        out += struct.pack(">I4s", len(g) + 8, t) + g
        p += s
    return out


def onar(yol: Path) -> Path | None:
    with open(yol, "rb") as f:
        f.seek(0, os.SEEK_END)
        ks = kutular(f, 0, f.tell())

        def oku(k) -> bytes:
            f.seek(k[1])
            return f.read(k[2])

        ftyp, moov = (oku(next(k for k in ks if k[0] == t)) for t in (b"ftyp", b"moov"))
        i = moov.index(b"avcC") + 4
        n = struct.unpack(">H", moov[i + 6 : i + 8])[0]
        sps = Sps(moov[i + 8 : i + 8 + n])
        m = struct.unpack(">H", moov[i + 9 + n : i + 11 + n])[0]
        pps = moov[i + 11 + n : i + 11 + n + m]
        parcalar = [(a, b) for a, b in pairwise(ks) if (a[0], b[0]) == (b"moof", b"mdat")]
        boy = boyutlar(sps, pps, [ilk_anahtar(f, md) for _, md in parcalar])
        bolum, j = [], 0
        for b, g in groupby(boy):
            k = len(list(g))
            bolum.append((k, j, b))
            j += k
        if len(bolum) == 1:
            print(f"{yol.name}: boyut değişmemiş, onarım gerekmiyor")
            return None
        k, j, (w, h) = max(b for b in bolum if b[2] != (0, 0))
        cikti = yol.with_name(yol.stem + "-duzeltildi.mp4")
        komut = ["ffmpeg", "-y", "-loglevel", "error", "-f", "mp4", "-i", "-", "-c", "copy"]
        p = subprocess.Popen([*komut, "-movflags", "+faststart", str(cikti)], stdin=subprocess.PIPE)
        p.stdin.write(ftyp + moov_yaz(moov, sps.boyutla(w * 16, h * 16), w * 16, h * 16))
        for a, b in parcalar[j : j + k]:
            p.stdin.write(oku(a))
            p.stdin.write(oku(b))
        p.stdin.close()
        if p.wait():
            sys.exit("ffmpeg hata verdi")
        print(
            f"{cikti.name}: {w * 16}×{h * 16}, {len(parcalar)} parçanın {k} tanesi (baştan {j} atlandı)"
        )
        return cikti


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for a in sys.argv[1:]:
        onar(Path(a).expanduser())
