"""Canlı sürüş kabininin katmanlarını kabin fotoğrafından üretir ve arayüze aktarır.

Kullanım:  backend/.venv/bin/python prototipler/kokpit/katmanlar2.py

Girdi:  kaynak-kabin-3.jpg (2000x1116). Fotoğraf boyama alanlarıyla üretildi: ön cam düz yeşil,
        büyük ekran düz mavi, küçük ekran düz macenta, plakalarda yazı yok. Bu alanların yeri
        renklerden otomatik bulunur; yalnız kumandalar elle ölçülür.
        Eski kabinle aynı koordinat düzeninde çalışılsın diye 2752x1536'ya büyütülür (en-boy
        oranı aynı); aşağıdaki elle ölçüler 2000'lik fotoğrafın pikselleridir, S ile çarpılır.
Çıktı:  katman2/ ve web/public/kabin/ (zemin.jpg, oncam-maske.png, joystick.png, yon.png,
        hiz.png, stop.png, anahtar.png, lamba-0..5.png), web/src/pages/drive/kabin-yerlesim.json.
        Sağ konsol eski kabinden (katmanlar.py'nin katman/ çıktısı) alınır.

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

# ---------------------------------------------------------------- lambalar (yanık hâlleri ayrı katman)
# Merkezler camların renginden ölçüldü (göz kararı ölçüm sağ üst kırmızıda 4-5 px kaymıştı;
# ondan kopyalanan acil stop lambası yuvasına oturmuyordu).
LAMBALAR = [(1158.5, 690.2), (1217.6, 693.5), (1161.9, 747.7), (1223.7, 745.9), (1166.0, 805.2), (1230.5, 805.3)]
# Fotoğrafta sönük çekilmiş lambaların yanık hâli, aynı renkteki gerçekten yanık lambadan alınır
# (0 acil stop ← 1 kırmızı, 3 LiDAR ← 4 yeşil). Parlaklığı artırarak "yakınca" yapay duruyordu.
YANIK_KAYNAK = {0: 1, 3: 4}
r = s(23)
yer["lambalar"] = []
for i, (cx, cy) in enumerate(LAMBALAR):
    cx, cy = s(cx, cy)
    m = elips(cx, cy, r, r)
    kaynak = None
    if i in YANIK_KAYNAK:
        jx, jy = s(*LAMBALAR[YANIK_KAYNAK[i]])
        dx, dy = jx - cx, jy - cy
        x0, y0, x1, y1 = bbox(m, 6)
        kaynak = FOTO.copy()
        kaynak[y0:y1, x0:x1] = FOTO[y0 + dy:y1 + dy, x0 + dx:x1 + dx]
    yer["lambalar"].append(sprite(f"lamba-{i}", m, kaynak=kaynak, yumusak=2.0, pay=2) | {"cx": cx, "cy": cy, "r": r})
    x0, y0, x1, y1 = bbox(m, 2)
    parca = ZEMIN[y0:y1, x0:x1]
    gri_p = parca.mean(axis=2, keepdims=True)
    sonuk = (0.55 * gri_p + 0.45 * parca) * 0.30 + 6
    yumus = yumusat(m[y0:y1, x0:x1].astype(np.float32), 2)[..., None]
    ZEMIN[y0:y1, x0:x1] = parca * (1 - yumus) + sonuk * yumus

# ---------------------------------------------------------------- konsol: eski kabinden
# Sağ konsol (joystick, yön ve hız düğmeleri, anahtar, acil stop) eski kabin fotoğrafından
# işlenmiş hâliyle alınır: iki fotoğrafta konsol aynı yerde (merkezler birkaç piksel içinde),
# eski konsolun düğmeleri ve mantarı düzgün çalışıyordu; yeni fotoğraftan kesilenler dönünce
# bozuluyordu (23 Kasım). Kolçak ve perdeler yeni fotoğraftan kalır; sınır yumuşatılır.
KLASIK = BURASI / "katman"
if not (KLASIK / "yerlesim.json").exists():
    import subprocess
    import sys

    subprocess.run([sys.executable, str(BURASI / "katmanlar.py")], check=True)
klasik_yer = json.loads((KLASIK / "yerlesim.json").read_text())
klasik = np.asarray(Image.open(KLASIK / "zemin.jpg").convert("RGB")).astype(np.float32)
# Sağ kenar üstte yeni fotoğraftaki konsolun kenarını izler: eski konsol orada daha geniş, perdenin
# konsola yakın parçasını eski fotoğrafın koyu camıyla örtüyordu. Altta (priz kapağı) eski kenar.
konsol = cokgen([(1752, 878), (2191, 878), (2236, 960), (2286, 1030), (2341, 1090), (2526, 1250),
                 (2575, 1330), (2575, 1400), (2290, 1400), (2268, 1300), (1985, 1292), (1752, 1292)])
ka = yumusat(konsol.astype(np.float32), 5)[..., None]
ZEMIN[:] = ZEMIN * (1 - ka) + klasik * ka
# Eski kabinde de mantarın altı kırmızı saptan dolmuştu: basınca mantarın üstünde kızarıklık
# kalıyordu. Kırmızımsı pikseller dolguya kaynak olmadan yeniden doldurulur; sap geri konur.
kf = np.asarray(Image.open(BURASI / "kaynak-kabin.jpg").convert("RGB")).astype(np.float32)
kR, kG, kB = kf[..., 0], kf[..., 1], kf[..., 2]
k_sap = ((kR > 95) & (kR > kG * 1.55) & (kR > kB * 1.45)) & kutu(2150, 1262, 2295, 1320) & ~elips(2220, 1240, 66, 44)
zR, zG, zB = ZEMIN[..., 0], ZEMIN[..., 1], ZEMIN[..., 2]
pembe = (zR > zG * 1.15) & (zR > zB * 1.1) & (zR > 45) & ~((zR > 120) & (zG > 100))
# Basınca mantar ~11 px iner: yalnız üst şeridi açığa çıkar; sap ve alt kenar olduğu gibi kalır.
leke = genislet(elips(2220, 1240, 68, 46) & kutu(0, 0, W, 1226), 2)
sil(leke, tohum=7, haric=genislet(pembe, 3) & kutu(2130, 1170, 2320, 1340))
ZEMIN[genislet(k_sap, 1)] = klasik[genislet(k_sap, 1)]
# Yön plakasının üst bandında eski fotoğrafın yazılarından kalan açık lekeler: yalnız plakanın
# koyu pikselleriyle yeniden doldurulur (düğmenin tabanına dokunulmaz).
zl = ZEMIN @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
# Plakanın ışık geçişi temiz piksellerinden düz bir eğim yüzeyi olarak çıkarılır, lekeli bant bu
# yüzey + hafif dokuyla doldurulur (çevreden yayarak doldurmak ton farkı bırakıyordu; ikinci
# dereceden yüzey temiz piksel olmayan üst banda taşıyordu).
yon_plaka = cokgen([(2025, 913), (2150, 912), (2186, 1046), (2053, 1048)])  # köşeler zeminden ölçüldü
ic_plaka = daralt(yon_plaka, 3)
dugme_bolge = elips(2100, 992, 46, 44)
hedef = daralt(yon_plaka, 1) & kutu(0, 0, W, 962) & ~dugme_bolge
temiz = ic_plaka & ~dugme_bolge & ~genislet(hedef, 4) & (zl < 60)
yy_, xx_ = np.nonzero(temiz)
A = np.column_stack([np.ones_like(xx_), xx_ - 2100, yy_ - 980]).astype(np.float64)
ty, tx = np.nonzero(hedef)
At = np.column_stack([np.ones_like(tx), tx - 2100, ty - 980]).astype(np.float64)
gurultu = np.random.default_rng(8).normal(0, 1.1, len(tx))
yuzey = np.zeros((len(tx), 3), np.float32)
for c in range(3):
    katsayi, *_ = np.linalg.lstsq(A, ZEMIN[yy_, xx_, c].astype(np.float64), rcond=None)
    deger = ZEMIN[yy_, xx_, c]
    yuzey[:, c] = np.clip(At @ katsayi, np.percentile(deger, 5), np.percentile(deger, 95)) + gurultu
ha = yumusat(hedef.astype(np.float32), 5) * daralt(yon_plaka, 1)  # geçiş yumuşak, plakadan taşmaz
dolu = ZEMIN.copy()
dolu[ty, tx] = yuzey
ZEMIN[:] = ZEMIN * (1 - ha[..., None]) + dolu * ha[..., None]
for ad in ["joystick", "stop", "anahtar", "anahtar_isik"]:
    yer[ad] = klasik_yer[ad]
yer["yon"] = klasik_yer["yon"] | {"acilar": [-60, -34, -8], "r": 62}
yer["hiz"] = klasik_yer["hiz"] | {"acilar": [-98, -68, -38], "r": 66}
yer["yazilar"] = [
    [2056, 962, "GERİ", 15, 0.9, "yon", -1],
    [2087, 940, "N", 16, 0.9, "yon", 0],
    [2121, 927, "İLERİ", 15, 0.9, "yon", 1],
    [2108, 1152, "HASSAS", 13, 0.72, "hiz", 0],
    [2104, 1118, "NORMAL", 13, 0.72, "hiz", 1],
    [2148, 1100, "HIZLI", 13, 0.72, "hiz", 2],
]
yer["anahtar_alan"] = {"x": 1852, "y": 915, "w": 78, "h": 95}
for ad in ["joystick", "yon", "hiz", "stop", "anahtar"]:
    (CIKTI / f"{ad}.png").write_bytes((KLASIK / f"{ad}.png").read_bytes())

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
