"""İkinci kabin fotoğrafından (yeşil ön cam, bir büyük + bir küçük ekran) sürüş kabininin
katmanlarını üretir ve canlı arayüze aktarır.

Kullanım:  backend/.venv/bin/python prototipler/kokpit/katmanlar2.py

Girdi:  kaynak-kabin-2.jpg (2000x1116). Eski kabinle aynı koordinat düzeninde çalışılsın diye
        2752x1536'ya büyütülür (en-boy oranı aynı); aşağıdaki ölçüler 2000'lik fotoğrafın
        pikselleridir, S ile çarpılır.
Çıktı:  katman2/ ve web/public/kabin/ (zemin.jpg, joystick.png, yon.png, hiz.png, stop.png,
        anahtar.png, lamba-0..5.png, oncam-maske.png), web/src/pages/drive/kabin-yerlesim.json

Canlı kabin bu araçtan üretilir (23 Kasım). Eski fotoğrafın aracı katmanlar.py yalnız prototipi
(kokpit.html) besler; eski kabine dönmek gerekirse git'te 3cbbd20'deki web/public/kabin,
kabin-yerlesim.json ve Kabin.tsx geri alınır.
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

img = Image.open(BURASI / "kaynak-kabin-2.jpg").convert("RGB").resize((W, H), Image.LANCZOS)
K.baslat(np.asarray(img).astype(np.float32), CIKTI)
FOTO, ZEMIN, LUM = K.FOTO, K.ZEMIN, K.LUM
cokgen, elips, kutu, genislet, daralt, bbox, sil, sprite = K.cokgen, K.elips, K.kutu, K.genislet, K.daralt, K.bbox, K.sil, K.sprite


def s(*v):
    """2000'lik fotoğrafın ölçüsünü büyütülmüş fotoğrafa çevirir."""
    out = [round(x * S) for x in v]
    return out[0] if len(out) == 1 else out


def sp(pts):
    return [tuple(s(x, y)) for x, y in pts]


yer: dict = {"foto": {"w": W, "h": H}}

# ---------------------------------------------------------------- silecek dipleri
# Silecek kollarının alt uçları çerçevenin yatay dudağına değiyor; maskenin kenarında koyu bir
# şerit kalıyordu. Dudak yatay olduğu için uçların sütunlarına yanlarındaki temiz sütunlar
# kopyalanır (önce yeşil, sonra dudak).
for hedef, kaynak in [((672, 732), (736, 796)), ((1176, 1236), (1240, 1300))]:
    y0, y1 = s(578), s(618)
    h0, h1 = s(*hedef)
    k0 = s(kaynak[0])
    FOTO[y0:y1, h0:h1] = FOTO[y0:y1, k0:k0 + (h1 - h0)]
    ZEMIN[y0:y1, h0:h1] = FOTO[y0:y1, h0:h1]
LUM[:] = FOTO @ np.array([0.299, 0.587, 0.114], dtype=np.float32)

# ---------------------------------------------------------------- ön cam: yeşil + silecekler
# Ön kamera görüntüsü camın arkasına konur: zeminin üstünde, cam şeklinde yumuşak kenarlı bir
# maskeyle (oncam-maske.png). Çokgenle kırpınca camın yuvarlak alt köşelerine oturmuyor, kenarı
# testere gibi duruyordu. Maske yeşilin kendisinden: kenarda yeşillik oranı kadar saydam.
R, G, B = FOTO[..., 0], FOTO[..., 1], FOTO[..., 2]
yesillik = np.clip((G - np.maximum(R, B) - 25) / 45, 0, 1)
yesillik[s(640):, :] = 0
kati = yesillik > 0.5
# Silecekler yeşilin içinde ince koyu çubuklar: kapatma (genişlet + daralt) ve iç boşluk
# doldurma ile camın parçası sayılır; görüntü onları da örter.
kapali = daralt(genislet(kati, 22), 22)
cam = K.delikleri_doldur(kapali)
alfa = np.maximum(yesillik, daralt(cam, 2).astype(np.float32))
alfa = np.asarray(Image.fromarray((alfa * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.9))).astype(np.float32) / 255
x0, y0, x1, y1 = bbox(alfa > 0.02, 1)
maske = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
maske[..., 3] = (alfa[y0:y1, x0:x1] * 255).astype(np.uint8)
Image.fromarray(maske, "RGBA").save(CIKTI / "oncam-maske.png", optimize=True)
yer["oncam_maske"] = {"x": int(x0), "y": int(y0), "w": int(x1 - x0), "h": int(y1 - y0)}
yer["oncam"] = [[int(x0), int(y0)], [int(x1), int(y0)], [int(x1), int(y1)], [int(x0), int(y1)]]
# Camın altı koyu (görüntü gelmezken yeşil görünmesin); kenar bandında yeşil taşmayı al.
a3 = alfa[..., None]
ZEMIN[:] = ZEMIN * (1 - a3) + np.array([8, 10, 10], np.float32) * a3
bant = genislet(alfa > 0.02, 12)
ust = np.maximum(ZEMIN[..., 0], ZEMIN[..., 2]) * 1.04
ZEMIN[..., 1] = np.where(bant, np.minimum(ZEMIN[..., 1], ust), ZEMIN[..., 1])

# ---------------------------------------------------------------- joystick kolu
# Kol koyu, arkası gri panel: koyu piksellerden çıkarılır (elle çizilen çokgen dar kalıyor,
# kolun sağında bir hayalet kalıyordu). Soldaki anahtar plakası (x < 1411) ve sağdaki yön
# plakası (x > 1466) da koyu olduğu için alan dışında.
alan = cokgen(sp([(1411, 680), (1466, 680), (1466, 794), (1411, 794)]))
kol = (LUM < 72) & alan
kol = K.delikleri_doldur(daralt(genislet(kol, 2), 2)) & alan
# Fotoğraftaki renk saçağı (kolun sol kenarında kırmızı-yeşil) siyah lastikte tuhaf duruyordu.
gri = FOTO.mean(axis=2, keepdims=True).repeat(3, axis=2)
yer["joystick"] = sprite("joystick", kol, kaynak=gri, yumusak=0.8) | {"px": s(1431), "py": s(796)}
# Kolun arkası gri panel: koyu plaka ve körük pikselleri dolguya kaynak olmasın.
sil(genislet(kol, 6) & ~kutu(0, s(793), W, H), tohum=1, haric=(LUM < 75) & kutu(*s(1380, 660, 1490, 800)))

# ---------------------------------------------------------------- döner düğmeler (bütün düğme döner)
# Fotoğraftaki baskılar okunmuyor (üretilmiş görsel); silinir, arayüz kendi yazısını basar.
yon = elips(*s(1537, 721), *s(28, 27)) | cokgen(sp([(1520, 690), (1528, 686), (1552, 744), (1544, 750)]))
yer["yon"] = sprite("yon", yon, yumusak=0.9) | {"px": s(1537), "py": s(721), "k": 0.8, "aci0": -18,
                                                "acilar": [-48, -18, 12], "r": s(45)}
# Plakadaki bütün baskı (çentikler, yazılar, halka) silinir; kenarlardan 4 px içeride kalınır.
plaka_yon = daralt(cokgen(sp([(1472, 662), (1563, 664), (1590, 758), (1492, 759)])), s(4))
etiket_yon = plaka_yon & (LUM > 60) & ~genislet(yon, 2)
etiket_yon = genislet(etiket_yon, 2) & plaka_yon
# Düğmenin altı siyah plaka: açık gri panel dolguya karışmasın.
sil(genislet(yon, 7) | etiket_yon, tohum=2, dokulu=False, haric=(LUM > 55) & kutu(*s(1450, 650, 1610, 780)))

hiz = elips(*s(1589, 829), *s(36, 24)) | cokgen(sp([(1574, 794), (1584, 788), (1634, 826), (1632, 838)]))
# Kolu uzun (merkezden ~58 px): yazılar 70 px'te, kolun ucunun dışında.
yer["hiz"] = sprite("hiz", hiz, yumusak=0.9) | {"px": s(1589), "py": s(829), "k": 0.62, "aci0": -8,
                                                "acilar": [-66, -38, 34], "r": s(48)}
plaka_hiz = daralt(cokgen(sp([(1504, 793), (1655, 789), (1683, 862), (1538, 863)])), s(3))
etiket_hiz = plaka_hiz & (LUM > 60) & ~genislet(hiz, 2)
etiket_hiz = genislet(etiket_hiz, 2) & plaka_hiz
sil(genislet(hiz, 7) | etiket_hiz, tohum=3, dokulu=False, haric=(LUM > 55) & kutu(*s(1490, 780, 1700, 870)))

# Arayüzün bastığı yazılar: [x, y, yazı, boy, basıklık, tür, değer]. Her yazı kendi çentik
# açısında, düğmenin dönüş çemberinin dışında (kol dönünce yazının üstüne gelmesin).


def yazi_yeri(b: dict, aci: float, yaricap: float) -> list[int]:
    a = math.radians(aci)
    return [round(b["px"] + yaricap * S * math.sin(a)), round(b["py"] - yaricap * S * math.cos(a) * b["k"]) + 5]


yer["yazilar"] = [
    *[[*yazi_yeri(yer["yon"], aci, 56), ad, 15, 0.85, "yon", deger]
      for aci, ad, deger in zip(yer["yon"]["acilar"], ["GERİ", "N", "İLERİ"], [-1, 0, 1])],
    *[[*yazi_yeri(yer["hiz"], aci, 70), ad, 11, 0.7, "hiz", deger]
      for aci, ad, deger in zip(yer["hiz"]["acilar"], ["HASSAS", "NORMAL", "HIZLI"], [0, 1, 2])],
]

# ---------------------------------------------------------------- acil stop mantarı
kirmizi = (R > 95) & (R > G * 1.55) & (R > B * 1.45)
sapka = kirmizi & elips(*s(1612, 899), *s(45, 25))
sapka = daralt(K.delikleri_doldur(daralt(genislet(sapka, 2), 2)), 1)
yer["stop"] = sprite("stop", sapka, yumusak=0.8) | {"px": s(1612), "py": s(899)}
sap = kirmizi & kutu(*s(1560, 905, 1665, 965)) & ~elips(*s(1612, 899), *s(45, 25))
sil(genislet(sapka | sap, 3), tohum=4)
sap_alan = genislet(sap, 1) & ~sapka
ZEMIN[sap_alan] = FOTO[sap_alan]

# ---------------------------------------------------------------- ışık anahtarı kolu (ön görüntü türü)
anahtar = cokgen(sp([(1362, 704), (1388, 704), (1391, 727), (1364, 727)]))
yer["anahtar"] = sprite("anahtar", anahtar, yumusak=0.6, pay=2) | {"dx": s(-2), "dy": s(-22)}
yuva = cokgen(sp([(1360, 702), (1390, 702), (1393, 728), (1362, 728)]))
x0, y0, x1, y1 = bbox(yuva, 4)
alfa = np.asarray(Image.fromarray(yuva[y0:y1, x0:x1].astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(0.8))).astype(np.float32)[..., None] / 255
koyu = np.array([16, 16, 18], np.float32) + np.random.default_rng(6).normal(0, 1.2, (y1 - y0, x1 - x0, 1)).astype(np.float32)
ZEMIN[y0:y1, x0:x1] = ZEMIN[y0:y1, x0:x1] * (1 - alfa) + koyu * alfa
yer["anahtar_isik"] = dict(zip("xywh", s(1364, 674, 8, 20)))
yer["anahtar_alan"] = dict(zip("xywh", s(1325, 665, 85, 78)))

# ---------------------------------------------------------------- lambalar (yanık hâlleri ayrı katman)
LAMBALAR = [(1157, 692), (1218, 692), (1162, 747), (1222, 747), (1166, 805), (1229, 805)]
SONUK_FOTO = {0, 3}  # fotoğrafta sönük çekilmiş: yanık hâli için parlatılır
r = s(24)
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
    gri = parca.mean(axis=2, keepdims=True)
    sonuk = (0.55 * gri + 0.45 * parca) * 0.30 + 6
    yumus = np.asarray(Image.fromarray(m[y0:y1, x0:x1].astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(2))).astype(np.float32)[..., None] / 255
    ZEMIN[y0:y1, x0:x1] = parca * (1 - yumus) + sonuk * yumus

# ---------------------------------------------------------------- ekranlar (cam köşeleri: SÜ, SAÜ, SAA, SA)
# Cam kenarları parlaklık kesitlerinden ölçüldü (camla çerçeve arasındaki koyu çizgi). Büyük
# ekranın sol kenarı eğik (çerçevenin iç pahı), sağ kenarı hafif içe kapanıyor.
yer["radar"] = [list(s(479, 656)), list(s(929, 656)), list(s(921, 821)), list(s(434, 821))]
yer["qr"] = [list(s(976, 678)), list(s(1082, 678)), list(s(1088, 814)), list(s(976, 814))]
for q in (yer["radar"], yer["qr"]):
    m = cokgen(q)
    ZEMIN[m] = ZEMIN[m] * 0.35 + 4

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
print("tamam:", HEDEF, "ön cam maskesi", yer["oncam_maske"])
