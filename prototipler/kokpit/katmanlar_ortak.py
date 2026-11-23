"""Kabin katman araçlarının ortak yardımcıları (katmanlar2.py kullanır).

baslat() ile fotoğraf verilir; FOTO, ZEMIN (silinmiş parçalarla), LUM ve boyutlar bu modülde
tutulur. katmanlar.py eski fotoğrafın aracıdır ve kendi kopyasını taşır.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

FOTO: np.ndarray
ZEMIN: np.ndarray
LUM: np.ndarray
W = H = 0
CIKTI: Path


def baslat(foto: np.ndarray, cikti: Path) -> None:
    global FOTO, ZEMIN, LUM, W, H, CIKTI
    FOTO = foto
    ZEMIN = foto.copy()
    LUM = foto @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    H, W = foto.shape[:2]
    CIKTI = cikti
    CIKTI.mkdir(exist_ok=True)


def dis_kabuk(pts: np.ndarray) -> np.ndarray:
    """Noktaların dışbükey kabuğu (saat yönünde köşeler)."""
    p = sorted(set(map(tuple, pts.tolist())))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for q in p:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], q) <= 0:
            lower.pop()
        lower.append(q)
    for q in reversed(p):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], q) <= 0:
            upper.pop()
        upper.append(q)
    return np.array(lower[:-1] + upper[:-1], dtype=np.float64)


def cokgen(pts) -> np.ndarray:
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([tuple(p) for p in pts], fill=255)
    return np.asarray(m) > 0


def elips(cx, cy, rx, ry) -> np.ndarray:
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=255)
    return np.asarray(m) > 0


def kutu(x0, y0, x1, y1) -> np.ndarray:
    m = np.zeros((H, W), bool)
    m[y0:y1, x0:x1] = True
    return m


def genislet(mask: np.ndarray, r: int) -> np.ndarray:
    if r <= 0:
        return mask
    m = Image.fromarray(mask.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(2 * r + 1))
    return np.asarray(m) > 0


def daralt(mask: np.ndarray, r: int) -> np.ndarray:
    m = Image.fromarray(mask.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(2 * r + 1))
    return np.asarray(m) > 0


def bbox(mask: np.ndarray, pay: int = 0):
    ys, xs = np.nonzero(mask)
    return (max(xs.min() - pay, 0), max(ys.min() - pay, 0), min(xs.max() + 1 + pay, W), min(ys.max() + 1 + pay, H))


def _bulanik(a: np.ndarray) -> np.ndarray:
    p = np.pad(a, ((1, 1), (1, 1), (0, 0)), mode="edge")
    return (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4.0


def _doldur(a: np.ndarray, m: np.ndarray, tur: int) -> np.ndarray:
    """Maskeli pikselleri çevreden yayarak doldurur (çok ölçekli)."""
    if min(m.shape) > 16 and m.any():
        h2, w2 = (m.shape[0] + 1) // 2, (m.shape[1] + 1) // 2
        ak = np.asarray(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((w2, h2), Image.BOX)).astype(np.float32)
        mk = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize((w2, h2), Image.BOX)) > 40
        kaba = _doldur(ak, mk, tur)
        buyuk = np.asarray(Image.fromarray(np.clip(kaba, 0, 255).astype(np.uint8)).resize((m.shape[1], m.shape[0]), Image.BILINEAR)).astype(np.float32)
        a = a.copy()
        a[m] = buyuk[m]
    else:
        a = a.copy()
        if (~m).any():
            a[m] = a[~m].mean(axis=0)
    for _ in range(tur):
        b = _bulanik(a)
        a[m] = b[m]
    return a


def sil(mask: np.ndarray, dokulu: bool = True, tohum: int = 0, haric: np.ndarray | None = None) -> None:
    """Maskeli alanı ZEMIN'de çevresiyle doldurur, çevredeki dokuya benzer kumlanma ekler.

    haric: dolguya kaynak olmasın istenen pikseller (ör. koyu panel); dolgudan sonra eski hâline döner.
    """
    x0, y0, x1, y1 = bbox(mask, 24)
    m = mask[y0:y1, x0:x1]
    h = np.zeros_like(m) if haric is None else (haric[y0:y1, x0:x1] & ~m)
    a = ZEMIN[y0:y1, x0:x1].copy()
    a = _doldur(a, m | h, 60)
    if dokulu:
        halka = genislet(mask, 10)[y0:y1, x0:x1] & ~genislet(mask, 2)[y0:y1, x0:x1]
        orj = ZEMIN[y0:y1, x0:x1]
        yuksek = orj - _bulanik(_bulanik(orj))
        std = 1.4826 * np.median(np.abs(yuksek[halka]), axis=0) * 0.7 if halka.any() else np.zeros(3)
        rng = np.random.default_rng(tohum)
        gurultu = rng.normal(0, 1, (y1 - y0, x1 - x0, 1)).astype(np.float32) * std.mean()
        a[m] += gurultu[m]
    # kenarı yumuşat
    yumusak = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32)[..., None] / 255
    ZEMIN[y0:y1, x0:x1] = ZEMIN[y0:y1, x0:x1] * (1 - yumusak) + a * yumusak


def sprite(ad: str, mask: np.ndarray, kaynak: np.ndarray | None = None, yumusak: float = 0.7, pay: int = 4):
    kaynak = FOTO if kaynak is None else kaynak
    x0, y0, x1, y1 = bbox(mask, pay)
    alfa = Image.fromarray(mask[y0:y1, x0:x1].astype(np.uint8) * 255)
    if yumusak:
        alfa = alfa.filter(ImageFilter.GaussianBlur(yumusak))
    rgb = Image.fromarray(np.clip(kaynak[y0:y1, x0:x1], 0, 255).astype(np.uint8))
    rgb.putalpha(alfa)
    rgb.save(CIKTI / f"{ad}.png", optimize=True)
    return {"x": int(x0), "y": int(y0), "w": int(x1 - x0), "h": int(y1 - y0)}


def delikleri_doldur(mask: np.ndarray) -> np.ndarray:
    """Dışarıdan ulaşılamayan boşlukları maskeye katar."""
    x0, y0, x1, y1 = bbox(mask, 2)
    m = mask[y0:y1, x0:x1]
    dis = np.zeros_like(m)
    dis[0, :] = ~m[0, :]
    dis[-1, :] = ~m[-1, :]
    dis[:, 0] |= ~m[:, 0]
    dis[:, -1] |= ~m[:, -1]
    while True:
        yeni = dis.copy()
        yeni[1:, :] |= dis[:-1, :]
        yeni[:-1, :] |= dis[1:, :]
        yeni[:, 1:] |= dis[:, :-1]
        yeni[:, :-1] |= dis[:, 1:]
        yeni &= ~m
        if (yeni == dis).all():
            break
        dis = yeni
    sonuc = mask.copy()
    sonuc[y0:y1, x0:x1] = ~dis
    return sonuc


