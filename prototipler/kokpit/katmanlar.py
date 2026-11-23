"""Kabin fotoğrafından hareketli kumanda katmanlarını üretir.

Kullanım:  backend/.venv/bin/python prototipler/kokpit/katmanlar.py

Girdi:  kaynak-kabin.jpg (2752x1536)
Çıktı:  katman/ altında
  zemin.jpg        hareketli parçaları silinmiş, lambaları sönük kabin
  joystick.png     joystick kolu
  yon.png, hiz.png döner düğmeler
  stop.png         acil stop mantarı
  anahtar.png      ışık anahtarının kolu
  lamba-N.png      yanık lamba camları (0..5)
  kam-N.jpg        raf kamerası görüntüleri (temsili, fotoğraftan kesilmiş)
  yerlesim.json    her katmanın fotoğraf koordinatlarındaki yeri ve dönme merkezi

Koordinatlar fotoğrafın kendi pikselleridir; arayüz bunları yüzdeye çevirir.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BURASI = Path(__file__).resolve().parent
CIKTI = BURASI / "katman"

img = Image.open(BURASI / "kaynak-kabin.jpg").convert("RGB")
W, H = img.size
FOTO = np.asarray(img).astype(np.float32)
ZEMIN = FOTO.copy()
LUM = FOTO @ np.array([0.299, 0.587, 0.114], dtype=np.float32)


# ---------------------------------------------------------------- yardımcılar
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


CIKTI.mkdir(exist_ok=True)
yer: dict = {"foto": {"w": W, "h": H}}

# ---------------------------------------------------------------- joystick
alan = cokgen([(1939, 936), (2025, 936), (2025, 1000), (2003, 1094), (1944, 1094), (1938, 1000)])
kol = alan & (LUM < 92)
kol = daralt(genislet(kol, 2), 2)
kol = delikleri_doldur(kol)
# Topuzun açık renkli kapağı parlaklık eşiğinde kalıyordu: kolun tepesinde saydam delik vardı.
# Kapak fotoğraftan elle ölçüldü (22 Kasım).
kapak = cokgen([(1946, 960), (1949, 954), (1956, 950), (1968, 947), (1980, 946), (1992, 946), (1998, 948),
                (2003, 951), (2007, 954), (2011, 958), (2015, 963), (2018, 967), (2021, 972), (2021, 980), (1946, 980)])
kol = (kol & ~kutu(0, 0, W, 960)) | kapak
kol &= alan
# Solundaki anahtar plakasının kenarı (x ≤ 1940) kola dahil değil; önceden kolla birlikte
# kayan siyah bir şerit gibi görünüyordu.
kol &= ~kutu(0, 0, 1941, H)
yer["joystick"] = sprite("joystick", kol) | {"px": 1972, "py": 1094}
sil(genislet(genislet(kol, 3) | (alan & (LUM < 120)), 4) & ~kutu(0, 1090, W, H) & ~kutu(2021, 0, W, H), tohum=1,
    haric=(LUM < 75) & kutu(1880, 880, 2080, 1150))
# Silme anahtar plakasının sağ ucunu da yiyordu; kol yana yatınca plaka kesik görünüyordu.
# Plakanın sağ ucu fotoğraftan geri konur: kenarı x ≈ 1940, üst köşe yuvarlak, alt kenarı
# gölgesiyle birlikte.
plaka = kutu(1920, 916, 1941, 1026)
plaka &= ~(kutu(1933, 916, 1941, 924) & ~elips(1933, 924, 8, 8))
plaka &= ~(kutu(1934, 1019, 1941, 1026) & ~elips(1934, 1019, 7, 7))
ZEMIN[plaka] = FOTO[plaka]
_kenar = kutu(1939, 924, 1941, 1018)
ZEMIN[_kenar] *= 0.7

# ---------------------------------------------------------------- döner düğmeler
# Yuvarlak taban dönünce aynı görünür; sabit kalır. Yalnız tutma çubuğu döner.
# Çubuğun üst yüzü perspektif yüzünden tabanın merkezinden kaymış görünür;
# bu yüzden dönme merkezi çubuğun kendi ortasıdır.

# yön seçici (GERİ / N / İLERİ)
# Yalnız tutma çubuğu: önceden yanındaki plaka parçası ve plakanın alt kenarı da katmandaydı,
# düğme dönünce siyah bir uç gibi birlikte dönüyordu (22 Kasım).
yon = cokgen([(2096, 958), (2101, 951), (2112, 947), (2128, 946), (2132, 950), (2153, 1012), (2152, 1021),
              (2141, 1032), (2131, 1037), (2121, 1036), (2113, 1030)])
yer["yon"] = sprite("yon", yon, yumusak=0.9) | {"px": 2133, "py": 995, "k": 0.86, "aci0": -36}
etiket_yon = (kutu(2031, 926, 2078, 950) | kutu(2052, 944, 2070, 968) | kutu(2071, 911, 2114, 936) | kutu(2085, 932, 2100, 954) | kutu(2114, 931, 2154, 955) | kutu(2114, 948, 2136, 974)) & ~genislet(yon, 1)
sil(genislet(yon, 4) | etiket_yon, tohum=2, dokulu=False)

# hız kademesi (HASSAS / NORMAL / HIZLI)
hiz = cokgen([(2161, 1093), (2186, 1080), (2258, 1145), (2246, 1164), (2219, 1161)])
yer["hiz"] = sprite("hiz", hiz, yumusak=0.9) | {"px": 2209, "py": 1122, "k": 0.62, "aci0": -38}
etiket_hiz = (kutu(2076, 1100, 2176, 1121) | kutu(2106, 1093, 2176, 1121) | kutu(2116, 1110, 2152, 1154) | kutu(2212, 1104, 2250, 1126)) & ~genislet(hiz, 1)
sil(genislet(hiz, 4) | etiket_hiz, tohum=3, dokulu=False)

# ---------------------------------------------------------------- acil stop mantarı
R, G, B = FOTO[..., 0], FOTO[..., 1], FOTO[..., 2]
kirmizi = (R > 95) & (R > G * 1.55) & (R > B * 1.45)
sapka = kirmizi & elips(2220, 1240, 66, 44)
sapka = daralt(delikleri_doldur(daralt(genislet(sapka, 2), 2)), 1)
yer["stop"] = sprite("stop", sapka, yumusak=0.8) | {"px": 2220, "py": 1240}
sap = kirmizi & kutu(2150, 1262, 2295, 1320) & ~elips(2220, 1240, 66, 44)
sil(genislet(sapka | sap, 3), tohum=4)
sap_alan = genislet(sap, 1) & ~sapka
ZEMIN[sap_alan] = FOTO[sap_alan]

# ---------------------------------------------------------------- ışık anahtarı kolu
anahtar = cokgen([(1876, 969), (1904, 969), (1912, 999), (1880, 999)])
yer["anahtar"] = sprite("anahtar", anahtar, yumusak=0.6, pay=2) | {"dx": -7, "dy": -36}
sil(genislet(anahtar, 1), tohum=5)
# Yuva: kol yukarı kalkınca altında görünen oyuk. Çevreden doldurulunca puslu gri kalıyordu;
# gerçek anahtarda burası kapkaranlıktır (22 Kasım).
yuva = cokgen([(1870, 954), (1903, 954), (1911, 997), (1878, 997)])
_x0, _y0, _x1, _y1 = bbox(yuva, 4)
_alfa = np.asarray(
    Image.fromarray(yuva[_y0:_y1, _x0:_x1].astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(0.8))
).astype(np.float32)[..., None] / 255
_dikey = np.linspace(0, 1, _y1 - _y0, dtype=np.float32)[:, None, None]
_koyu = np.array([17, 17, 19], np.float32) + 5 * (1 - _dikey)  # üst kenar az daha açık
_koyu = _koyu + np.random.default_rng(6).normal(0, 1.2, (_y1 - _y0, _x1 - _x0, 1)).astype(np.float32)
ZEMIN[_y0:_y1, _x0:_x1] = ZEMIN[_y0:_y1, _x0:_x1] * (1 - _alfa) + _koyu * _alfa
yer["anahtar_isik"] = {"x": 1879, "y": 926, "w": 11, "h": 32}

# ---------------------------------------------------------------- lambalar (yanık hâlleri ayrı katman)
LAMBALAR = [(1593, 950), (1675, 950), (1600, 1023), (1682, 1023), (1606, 1105), (1691, 1105)]
yer["lambalar"] = []
for i, (cx, cy) in enumerate(LAMBALAR):
    m = elips(cx, cy, 30, 30)
    yer["lambalar"].append(sprite(f"lamba-{i}", m, yumusak=2.0, pay=2) | {"cx": cx, "cy": cy, "r": 30})
    # sönük hâl: rengi büyük ölçüde al, karart, camın parlamasını biraz bırak
    x0, y0, x1, y1 = bbox(m, 2)
    parca = ZEMIN[y0:y1, x0:x1]
    gri = parca.mean(axis=2, keepdims=True)
    sonuk = (0.55 * gri + 0.45 * parca) * 0.30 + 6
    yumus = np.asarray(Image.fromarray(m[y0:y1, x0:x1].astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(2))).astype(np.float32)[..., None] / 255
    ZEMIN[y0:y1, x0:x1] = parca * (1 - yumus) + sonuk * yumus

# ---------------------------------------------------------------- ekranlar (cam köşeleri: SÜ, SAÜ, SAA, SA)
yer["ekranlar"] = [
    [[648, 934], [807, 933], [771, 1101], [610, 1099]],
    [[870, 930], [1033, 928], [1012, 1101], [844, 1100]],
    [[1097, 931], [1260, 932], [1254, 1101], [1080, 1100]],
    [[1323, 933], [1492, 933], [1498, 1101], [1320, 1100]],
]
# ekran camlarını kapalı ekran gibi koyulaştır (görüntü üstüne gelecek)
for q in yer["ekranlar"]:
    m = cokgen(q)
    ZEMIN[m] = ZEMIN[m] * 0.35 + 4
yer["ekran_led"] = [[742, 1124], [985, 1124], [1225, 1126], [1471, 1126]]

# ---------------------------------------------------------------- ön cam
yer["oncam"] = [
    [573, 0], [579, 50], [590, 100], [608, 200], [626, 300], [643, 400], [661, 500], [679, 600], [698, 700],
    [709, 760], [716, 800], [724, 830], [733, 846], [748, 855], [770, 858], [1990, 858], [2010, 854],
    [2022, 844], [2029, 830], [2037, 800], [2044, 760], [2055, 700], [2073, 600], [2091, 500], [2109, 400],
    [2127, 300], [2145, 200], [2163, 100], [2171, 50], [2179, 0],
]
yer["kaybolma"] = [1376, 418]
oncam = Image.fromarray(FOTO.astype(np.uint8)).crop((540, 0, 2212, 900))
oncam.save(CIKTI / "oncam.jpg", quality=86)
yer["oncam_kesit"] = {"x": 540, "y": 0, "w": 1672, "h": 900}

# ---------------------------------------------------------------- raf kameraları (temsili kesitler)
KESITLER = [(30, 20, 420, 410), (20, 300, 400, 680), (2330, 30, 2720, 420), (2350, 300, 2730, 680)]
for i, k in enumerate(KESITLER):
    p = Image.fromarray(FOTO.astype(np.uint8)).crop(k).resize((400, 400), Image.LANCZOS)
    # yatayda kesintisiz kaydırılabilsin diye görüntü ile aynasını yan yana koy
    serit = Image.new("RGB", (800, 400))
    serit.paste(p, (0, 0))
    serit.paste(p.transpose(Image.FLIP_LEFT_RIGHT), (400, 0))
    serit.save(CIKTI / f"kam-{i}.jpg", quality=84)

# ---------------------------------------------------------------- yan camlar: koyu film
# Yanlara bakan canlı görüntü yok; camlar dışarısı seçilmeyecek kadar karartılır. Yalnız cam
# alanı işlenir (sınırlar orijinal fotoğraftaki cam kenarından ölçüldü); çerçeve ve panele taşmaz.
YAN_CAMLAR = [
    # direk iç kenarı → panelin sol köşesi → ray çizgisinin üst kenarı (camın gerçek alt kenarı)
    [(0, 0), (375, 0), (570, 866), (576, 904), (546, 941), (0, 1326)],
    # direk iç kenarı → panelin sağ kenarı boyunca → ray çizgisinin üst kenarı
    [(2302, 0), (2752, 0), (2752, 1333), (2236, 953), (2227, 944), (2215, 925), (2205, 901), (2192, 884), (2183, 840)],
]
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
for i, cam in enumerate(YAN_CAMLAR):
    m = cokgen(cam)
    yum = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32)[..., None] / 255
    x0, y0, x1, y1 = bbox(m, 40)
    parca = ZEMIN[y0:y1, x0:x1]
    # Dışarısı güçlü bulanıklaştırılıp karartılır: raflar seçilmez ama cam simsiyah değil,
    # hafif ışık geçiren koyu film gibi durur. Üstte hafif yansıma, köşegende ince parıltı.
    bulanik = np.asarray(Image.fromarray(np.clip(parca, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(26))).astype(np.float32)
    ust = (1 - (yy[y0:y1, x0:x1] / 1400)).clip(0, 1)[..., None] * 8
    kosegen = xx[y0:y1, x0:x1] * (1 if i == 0 else -1) + yy[y0:y1, x0:x1] * 0.45
    parilti = np.exp(-(((kosegen - kosegen.mean()) / 60) ** 2))[..., None] * 5
    koyu = bulanik * 0.13 + np.array([6, 8, 8], dtype=np.float32) + ust + parilti
    ZEMIN[y0:y1, x0:x1] = parca * (1 - yum[y0:y1, x0:x1]) + koyu * yum[y0:y1, x0:x1]

Image.fromarray(np.clip(ZEMIN, 0, 255).astype(np.uint8)).save(CIKTI / "zemin.jpg", quality=84, optimize=True, progressive=True)
(CIKTI / "yerlesim.json").write_text(json.dumps(yer, ensure_ascii=False, indent=1))
print("tamam:", ", ".join(sorted(p.name for p in CIKTI.iterdir())))

# ---------------------------------------------------------------- canlı arayüze aktar (web/)
# 23 Kasım'dan beri canlı kabin ikinci fotoğraftan (katmanlar2.py) üretilir; bu araç yalnız
# prototipi (kokpit.html) besler. Eski kabine dönmek için WEB_AKTAR = True yapmak yetmez,
# Kabin.tsx de 4 ekranlı düzene dönmeli: git'te 3cbbd20'deki hâli.
WEB_AKTAR = False
if not WEB_AKTAR:
    raise SystemExit(0)
# Sürüş sayfasındaki kabin aynı katmanları kullanır: görseller web/public/kabin/, yerleşim
# web/src/pages/drive/kabin-yerlesim.json.
WEB = BURASI.parents[1] / "web"
HEDEF = WEB / "public" / "kabin"
HEDEF.mkdir(parents=True, exist_ok=True)
import hashlib  # noqa: E402

ozet = hashlib.sha256()
for ad in ["zemin.jpg", "joystick.png", "yon.png", "hiz.png", "stop.png", "anahtar.png"] + [f"lamba-{i}.png" for i in range(6)]:
    veri = (CIKTI / ad).read_bytes()
    (HEDEF / ad).write_bytes(veri)
    ozet.update(veri)
web_yer = {k: yer[k] for k in ["foto", "joystick", "yon", "hiz", "stop", "anahtar", "anahtar_isik", "lambalar", "ekranlar", "ekran_led", "oncam"]}
# Görsellerin adı hiç değişmiyor; tarayıcı eskisini önbellekten göstermesin diye adreslerine
# içerik özeti eklenir (?v=...). Özet derlenen JS'e girer, görsel değişince adres de değişir.
web_yer["surum"] = ozet.hexdigest()[:10]
(WEB / "src" / "pages" / "drive" / "kabin-yerlesim.json").write_text(json.dumps(web_yer, ensure_ascii=False, indent=1) + "\n")
print("web'e aktarıldı:", HEDEF)
