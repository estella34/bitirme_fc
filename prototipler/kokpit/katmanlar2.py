"""Canlı sürüş kabininin katmanlarını kabin fotoğrafından üretir ve arayüze aktarır.

Kullanım:  backend/.venv/bin/python prototipler/kokpit/katmanlar2.py

Girdi:  kaynak-kabin-3.jpg (2000x1116). Fotoğraf boyama alanlarıyla üretildi: ön cam düz yeşil,
        büyük ekran düz mavi, küçük ekran düz macenta, plakalarda yazı yok. Bu alanların yeri
        renklerden otomatik bulunur; yalnız kumandalar elle ölçülür.
        Eski kabinle aynı koordinat düzeninde çalışılsın diye 2752x1536'ya büyütülür (en-boy
        oranı aynı); aşağıdaki elle ölçüler 2000'lik fotoğrafın pikselleridir, S ile çarpılır.
Çıktı:  katman2/ ve web/public/kabin/ (zemin.jpg, oncam-maske.png, joystick.png, yon.png,
        hiz.png, stop.png, anahtar.png, lamba-0..5.png), web/src/pages/drive/kabin-yerlesim.json

Eski fotoğrafın aracı katmanlar.py yalnız prototipi (kokpit.html) besler. Önceki kabinlere
dönmek için git: 3cbbd20 (dört ekranlı ilk kabin), 1059e74 (yeşil camlı ilk deneme).
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import katmanlar_ortak as K

BURASI = Path(__file__).resolve().parent
CIKTI = BURASI / "katman2"
W, H = 2752, 1536
S = W / 2000

img = Image.open(BURASI / "kaynak-kabin-3.jpg").convert("RGB").resize((W, H), Image.LANCZOS)
K.baslat(np.asarray(img).astype(np.float32), CIKTI)
FOTO, ZEMIN, LUM = K.FOTO, K.ZEMIN, K.LUM
cokgen, elips, kutu, genislet, daralt, bbox, sil, sprite = K.cokgen, K.elips, K.kutu, K.genislet, K.daralt, K.bbox, K.sil, K.sprite
R, G, B = FOTO[..., 0], FOTO[..., 1], FOTO[..., 2]


def s(*v):
    """2000'lik fotoğrafın ölçüsünü büyütülmüş fotoğrafa çevirir."""
    out = [round(x * S) for x in v]
    return out[0] if len(out) == 1 else out


def sp(pts):
    return [tuple(s(x, y)) for x, y in pts]


def yumusat(a: np.ndarray, r: float) -> np.ndarray:
    return np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255


def dortgen(m: np.ndarray) -> list[list[int]]:
    """Boyalı alanın dört köşesi (SÜ, SAÜ, SAA, SA): uç noktalardan, 1 px dışa."""
    ys, xs = np.nonzero(m)
    t, f = xs + ys, xs - ys
    k = [(xs[t.argmin()] - 1, ys[t.argmin()] - 1), (xs[f.argmax()] + 1, ys[f.argmax()] - 1),
         (xs[t.argmax()] + 1, ys[t.argmax()] + 1), (xs[f.argmin()] - 1, ys[f.argmin()] + 1)]
    return [[int(x), int(y)] for x, y in k]


yer: dict = {"foto": {"w": W, "h": H}}
koyu_cam = np.array([8, 10, 10], np.float32)

# ---------------------------------------------------------------- ön cam (yeşil)
# Ön kamera görüntüsü camın arkasına konur: cam şeklinde yumuşak kenarlı bir maskeyle
# (oncam-maske.png). Fotoğrafta yeşilin sınırı küçük basamaklı ve çentikli (üretilmiş görsel,
# JPEG): maske pikselden alınınca yan kenarlar tırtıklı görünüyordu. Bu yüzden cam geometriyle
# kurulur: dört kenar sınıra uydurulan doğrular, köşeler ölçülen yarıçapla yuvarlatılır ve
# 4 kat büyük çizilip küçültülerek kenarı yumuşatılır.
yesillik = np.clip((G - np.maximum(R, B) - 25) / 45, 0, 1)
yesillik[s(660):, :] = 0
kati = yesillik > 0.5


def dogru(t: np.ndarray, v: np.ndarray) -> tuple[float, float]:
    """v = a*t + b; uymayan noktalar (çentikler) atılarak."""
    ok = np.ones(len(t), bool)
    for _ in range(5):
        a_, b_ = np.polyfit(t[ok], v[ok], 1)
        res = np.abs(v - (a_ * t + b_))
        ok = res < max(1.5, np.percentile(res[ok], 80) * 2)
    return float(a_), float(b_)


x0, y0, x1, y1 = bbox(kati)
pay = s(40)
satir = np.arange(y0 + pay, y1 - pay)
sol = np.array([np.argmax(kati[y]) for y in satir], float)
sag = np.array([W - 1 - np.argmax(kati[y, ::-1]) for y in satir], float) + 1
sutun = np.arange(int(np.median(sol)) + pay, int(np.median(sag)) - pay)
ust_ = np.array([np.argmax(kati[:, x]) for x in sutun], float)
alt_ = np.array([H - 1 - np.argmax(kati[::-1, x]) for x in sutun], float) + 1
kenar_sol, kenar_sag = dogru(satir, sol), dogru(satir, sag)      # x = a*y + b
kenar_ust, kenar_alt = dogru(sutun, ust_), dogru(sutun, alt_)    # y = a*x + b


def kesis(dik: tuple[float, float], yatay: tuple[float, float]) -> np.ndarray:
    # x = a1*y + b1, y = a2*x + b2
    a1, b1 = dik
    a2, b2 = yatay
    y = (a2 * b1 + b2) / (1 - a1 * a2)
    return np.array([a1 * y + b1, y])


kose = [kesis(kenar_sol, kenar_ust), kesis(kenar_sag, kenar_ust), kesis(kenar_sag, kenar_alt), kesis(kenar_sol, kenar_alt)]
sivri = cokgen([tuple(k) for k in kose])
# Köşe yarıçapı: sivri köşenin içinde kalıp yeşil olmayan alan = r²(1 − π/4).
yaricap = []
for k in kose:
    cx_, cy_ = int(k[0]), int(k[1])
    b_ = s(45)
    kesit = (slice(max(cy_ - b_, 0), cy_ + b_), slice(max(cx_ - b_, 0), cx_ + b_))
    eksik = (sivri[kesit] & ~kati[kesit]).sum()
    yaricap.append(float(np.clip(math.sqrt(eksik / (1 - math.pi / 4)), s(4), s(40))))


def yuvarlak(pts: list[np.ndarray], rr: list[float], n: int = 24) -> list[tuple[float, float]]:
    out = []
    for i, p in enumerate(pts):
        u1 = pts[i - 1] - p
        u2 = pts[(i + 1) % len(pts)] - p
        u1, u2 = u1 / np.linalg.norm(u1), u2 / np.linalg.norm(u2)
        yari = math.acos(float(np.clip(u1 @ u2, -1, 1))) / 2
        t = rr[i] / math.tan(yari)
        bis = (u1 + u2) / np.linalg.norm(u1 + u2)
        c = p + bis * rr[i] / math.sin(yari)
        t1, t2 = p + u1 * t, p + u2 * t
        a1, a2 = math.atan2(*(t1 - c)[::-1]), math.atan2(*(t2 - c)[::-1])
        d = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
        out += [(c[0] + rr[i] * math.cos(a1 + d * j / n), c[1] + rr[i] * math.sin(a1 + d * j / n)) for j in range(n + 1)]
    return out


k4 = 4
tuval = Image.new("L", (W * k4, H * k4), 0)
ImageDraw.Draw(tuval).polygon([(x * k4, y * k4) for x, y in yuvarlak(kose, yaricap)], fill=255)
alfa = np.asarray(tuval.resize((W, H), Image.BOX)).astype(np.float32) / 255
yer["oncam_geometri"] = {"koseler": [[round(float(v), 1) for v in k] for k in kose], "yaricap": [round(r_, 1) for r_ in yaricap]}
x0, y0, x1, y1 = bbox(alfa > 0.02, 1)
maske = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
maske[..., 3] = (alfa[y0:y1, x0:x1] * 255).astype(np.uint8)
Image.fromarray(maske, "RGBA").save(CIKTI / "oncam-maske.png", optimize=True)
yer["oncam_maske"] = {"x": int(x0), "y": int(y0), "w": int(x1 - x0), "h": int(y1 - y0)}
yer["oncam"] = [[int(x0), int(y0)], [int(x1), int(y0)], [int(x1), int(y1)], [int(x0), int(y1)]]
# Camın altı ve sınırdaki yeşil koyu (görüntü gelmezken ya da kenarda yeşil görünmesin).
a3 = np.maximum(alfa, yesillik)[..., None]
ZEMIN[:] = ZEMIN * (1 - a3) + koyu_cam * a3
bant = genislet(alfa > 0.02, 12)
ust = np.maximum(ZEMIN[..., 0], ZEMIN[..., 2]) * 1.04
ZEMIN[..., 1] = np.where(bant, np.minimum(ZEMIN[..., 1], ust), ZEMIN[..., 1])  # yeşil taşma

# ---------------------------------------------------------------- ekranlar (mavi: radar, macenta: QR)
mavilik = np.clip((B - np.maximum(R, G) - 40) / 60, 0, 1)
mavilik[:, s(960):] = 0  # sağdaki mavi lamba
macentalik = np.clip((np.minimum(R, B) - G - 40) / 60, 0, 1)
for ad, boya in [("radar", mavilik), ("qr", macentalik)]:
    yer[ad] = dortgen(boya > 0.5)
    # Boyayı koyu cama çevir (kenardaki yarı boyalı pikseller dahil); görüntü üstüne gelir.
    b3 = yumusat(np.maximum(boya, cokgen(yer[ad]).astype(np.float32)), 0.6)[..., None]
    ZEMIN[:] = ZEMIN * (1 - b3) + np.array([5, 6, 7], np.float32) * b3

# ---------------------------------------------------------------- joystick kolu
# Kol koyu, arkası gri panel: koyu piksellerden çıkarılır. Soldaki anahtar plakası (x < 1411)
# ve sağdaki yön plakası (x > 1468) da koyu olduğu için alan dışında.
alan = cokgen(sp([(1411, 680), (1468, 680), (1468, 796), (1411, 796)]))
kol = (LUM < 72) & alan
kol = K.delikleri_doldur(daralt(genislet(kol, 2), 2)) & alan
gri = FOTO.mean(axis=2, keepdims=True).repeat(3, axis=2)  # kenardaki renk saçağı olmasın
yer["joystick"] = sprite("joystick", kol, kaynak=gri, yumusak=0.8) | {"px": s(1437), "py": s(797)}
sil(genislet(kol, 6) & ~kutu(0, s(794), W, H), tohum=1, haric=(LUM < 75) & kutu(*s(1380, 660, 1495, 800)))

# ---------------------------------------------------------------- döner düğmeler (bütün düğme döner)
# Yön: sivri uçlu düğme, ucu fotoğrafta neredeyse tam yukarıda (+5°). Plaka boş.
yon = elips(*s(1537, 718), *s(29, 30)) | cokgen(sp([(1532, 686), (1549, 686), (1571, 745), (1556, 752)]))
yer["yon"] = sprite("yon", yon, yumusak=0.9) | {"px": s(1537), "py": s(718), "k": 0.8, "aci0": 5,
                                                "acilar": [-45, 5, 50], "r": s(42)}
sil(genislet(yon, 6), tohum=2, dokulu=False, haric=(LUM > 55) & kutu(*s(1450, 650, 1610, 780)))

# Hız: uzun sırtlı düğme, ucu -15°. Plakanın üstü dar: NORMAL ve HIZLI yazıları plakanın hemen
# üstüne, panele basılır (kolun ucunun dışında).
hiz = elips(*s(1598, 822), *s(45, 26)) | cokgen(sp([(1573, 790), (1592, 785), (1604, 806), (1580, 808)]))
yer["hiz"] = sprite("hiz", hiz, yumusak=0.9) | {"px": s(1598), "py": s(822), "k": 0.58, "aci0": -15,
                                                "acilar": [-60, -15, 30], "r": s(48)}
sil(genislet(hiz, 6), tohum=3, dokulu=False, haric=(LUM > 55) & kutu(*s(1480, 780, 1700, 875)))


def yazi_yeri(b: dict, aci: float, yaricap: float) -> list[int]:
    a = math.radians(aci)
    return [round(b["px"] + yaricap * S * math.sin(a)), round(b["py"] - yaricap * S * math.cos(a) * b["k"]) + 5]


# Arayüzün bastığı yazılar: [x, y, yazı, boy, basıklık, tür, değer]; kendi çentik açısında,
# düğmenin kolunun ucunun dışında.
yer["yazilar"] = [
    *[[*yazi_yeri(yer["yon"], aci, r_), ad, 15, 0.85, "yon", deger]
      for aci, r_, ad, deger in zip(yer["yon"]["acilar"], [58, 50, 58], ["GERİ", "N", "İLERİ"], [-1, 0, 1])],
    # Hız düğmesinin kolu uzun (ucu merkezden ~60 px): yazılar 74 px'te, NORMAL ve HIZLI
    # plakanın hemen üstünde panelde.
    *[[*yazi_yeri(yer["hiz"], aci, 74), ad, 11, 0.7, "hiz", deger]
      for aci, ad, deger in zip(yer["hiz"]["acilar"], ["HASSAS", "NORMAL", "HIZLI"], [0, 1, 2])],
]

# ---------------------------------------------------------------- acil stop mantarı
kirmizi = (R > 95) & (R > G * 1.55) & (R > B * 1.45)
sapka = kirmizi & elips(*s(1613, 900), *s(45, 26))
sapka = daralt(K.delikleri_doldur(daralt(genislet(sapka, 2), 2)), 1)
yer["stop"] = sprite("stop", sapka, yumusak=0.8) | {"px": s(1613), "py": s(900)}
sap = kirmizi & kutu(*s(1560, 906, 1665, 965)) & ~elips(*s(1613, 900), *s(45, 26))
sil(genislet(sapka | sap, 3), tohum=4)
sap_alan = genislet(sap, 1) & ~sapka
ZEMIN[sap_alan] = FOTO[sap_alan]

# ---------------------------------------------------------------- anahtar (ön görüntü türü)
# Tırtıklı kapaklı sürgü; kolu altta. Derinliğe geçince yukarı kayar.
anahtar = cokgen(sp([(1364, 702), (1386, 702), (1390, 727), (1367, 727)]))
yer["anahtar"] = sprite("anahtar", anahtar, yumusak=0.6, pay=2) | {"dx": s(-2), "dy": s(-24)}
yuva = cokgen(sp([(1362, 700), (1388, 700), (1392, 729), (1365, 729)]))
x0, y0, x1, y1 = bbox(yuva, 4)
ya = yumusat(yuva[y0:y1, x0:x1].astype(np.float32), 0.8)[..., None]
koyu = np.array([16, 16, 18], np.float32) + np.random.default_rng(6).normal(0, 1.2, (y1 - y0, x1 - x0, 1)).astype(np.float32)
ZEMIN[y0:y1, x0:x1] = ZEMIN[y0:y1, x0:x1] * (1 - ya) + koyu * ya
yer["anahtar_isik"] = dict(zip("xywh", s(1362, 671, 22, 8)))
yer["anahtar_alan"] = dict(zip("xywh", s(1325, 665, 85, 78)))

# ---------------------------------------------------------------- lambalar (yanık hâlleri ayrı katman)
LAMBALAR = [(1160, 690), (1222, 691), (1160, 747), (1224, 747), (1167, 805), (1230, 805)]
SONUK_FOTO = {0, 3}  # fotoğrafta soluk: yanık hâli için parlatılır
r = s(23)
yer["lambalar"] = []
for i, (cx, cy) in enumerate(LAMBALAR):
    cx, cy = s(cx, cy)
    m = elips(cx, cy, r, r)
    kaynak = None
    if i in SONUK_FOTO:
        kaynak = FOTO.copy()
        kaynak[m] = np.clip(FOTO[m] * 2.1 + 18, 0, 255)
    yer["lambalar"].append(sprite(f"lamba-{i}", m, kaynak=kaynak, yumusak=2.0, pay=2) | {"cx": cx, "cy": cy, "r": r})
    x0, y0, x1, y1 = bbox(m, 2)
    parca = ZEMIN[y0:y1, x0:x1]
    gri_p = parca.mean(axis=2, keepdims=True)
    sonuk = (0.55 * gri_p + 0.45 * parca) * 0.30 + 6
    yumus = yumusat(m[y0:y1, x0:x1].astype(np.float32), 2)[..., None]
    ZEMIN[y0:y1, x0:x1] = parca * (1 - yumus) + sonuk * yumus

# ---------------------------------------------------------------- yaz
Image.fromarray(np.clip(ZEMIN, 0, 255).astype(np.uint8)).save(CIKTI / "zemin.jpg", quality=86, optimize=True, progressive=True)
(CIKTI / "yerlesim.json").write_text(json.dumps(yer, ensure_ascii=False, indent=1))

WEB = BURASI.parents[1] / "web"
HEDEF = WEB / "public" / "kabin"
HEDEF.mkdir(parents=True, exist_ok=True)
ozet = hashlib.sha256()
for ad in ["zemin.jpg", "oncam-maske.png", "joystick.png", "yon.png", "hiz.png", "stop.png", "anahtar.png"] + [f"lamba-{i}.png" for i in range(6)]:
    veri = (CIKTI / ad).read_bytes()
    (HEDEF / ad).write_bytes(veri)
    ozet.update(veri)
yer["surum"] = ozet.hexdigest()[:10]
(WEB / "src" / "pages" / "drive" / "kabin-yerlesim.json").write_text(json.dumps(yer, ensure_ascii=False, indent=1) + "\n")
print("tamam:", HEDEF, "radar", yer["radar"], "qr", yer["qr"])
