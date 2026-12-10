"""Canlı sürüş kabininin katmanlarını dördüncü kabin görselinden üretir ve arayüze aktarır.

Kullanım:  backend/.venv/bin/python prototipler/kokpit/katmanlar4.py

Girdi (üretilmiş görseller, 2720x1530; altısı da piksel piksel üst üste oturur):
        kaynak-kabin-5.jpg           kabin: lambalar ve LED sönük, döner düğmeler ortada
        kaynak-kabin-5-parcasiz.jpg  joystick kolu ve acil stop mantarı yok
        kaynak-kabin-5-lamba.jpg     altı lamba yanık
        kaynak-kabin-5-led.jpg       LED şerit beyaz yanık
        kaynak-kabin-5-sol.jpg       döner düğmeler solda
        kaynak-kabin-5-sag.jpg       döner düğmeler sağda
        Bu kez boyalı (yeşil/mavi) alan yok: kabinin ışığını bozuyordu. Cam, ekran ve tuşların
        yeri elle ölçüldü; ölçüler 2752x1548'lik çalışma boyutunun pikselleridir.
Çıktı:  web/public/kabin/ ve web/src/pages/drive/kabin-yerlesim.json.
        led.png ve led-cekirdek.png yalnız ışığın nerede ne kadar olduğunu tutar (yanık − sönük
        görsel); rengini arayüz verir, böylece metale vuran parıltı da renk değiştirir.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import katmanlar_ortak as K

BURASI = Path(__file__).resolve().parent
CIKTI = BURASI / "katman4"
W, H = 2752, 1548


def oku(ek: str = "") -> np.ndarray:
    im = Image.open(BURASI / f"kaynak-kabin-5{ek}.jpg").convert("RGB").resize((W, H), Image.LANCZOS)
    return np.asarray(im).astype(np.float32)


FOTO, BOS, LAMBA, LED, SOL, SAG = (oku(e) for e in ("", "-parcasiz", "-lamba", "-led", "-sol", "-sag"))
K.baslat(FOTO, CIKTI)
ZEMIN = K.ZEMIN
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)


def yumusat(a: np.ndarray, r: float) -> np.ndarray:
    """Bulanıklaştırma (0..1); 8 bit yerine kayan noktalı, zayıf ışıkta basamak olmasın."""
    n = int(3 * r) + 1
    k = np.exp(-0.5 * (np.arange(-n, n + 1) / r) ** 2).astype(np.float32)
    k /= k.sum()
    a = np.asarray(a, np.float32)
    for eksen in (0, 1):
        pay = [(n, n) if e == eksen else (0, 0) for e in (0, 1)]
        g = np.pad(a, pay, mode="edge")
        a = sum(k[i] * np.take(g, range(i, i + a.shape[eksen]), axis=eksen) for i in range(2 * n + 1))
    return a


def cokgen(pts, kat: int = 4) -> np.ndarray:
    """Kenarı yumuşak çokgen (0..1): büyük çizilip küçültülür."""
    t = Image.new("L", (W * kat, H * kat), 0)
    ImageDraw.Draw(t).polygon([(x * kat, y * kat) for x, y in pts], fill=255)
    return np.asarray(t.resize((W, H), Image.BOX)).astype(np.float32) / 255


def egri(pts, n: int = 8) -> list[tuple[float, float]]:
    """Kapalı noktalar dizisinden yumuşak eğri (Catmull-Rom)."""
    p = np.array(pts, float)
    out = []
    for i in range(len(p)):
        a, b, c, d = p[i - 1], p[i], p[(i + 1) % len(p)], p[(i + 2) % len(p)]
        for t in np.arange(n) / n:
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)))
    return out


def kaydet(ad: str, rgb: np.ndarray, a: np.ndarray, kutu) -> dict:
    x0, y0, x1, y1 = kutu
    im = Image.fromarray(np.clip(rgb[y0:y1, x0:x1], 0, 255).astype(np.uint8))
    im.putalpha(Image.fromarray((np.clip(a[y0:y1, x0:x1], 0, 1) * 255).astype(np.uint8)))
    im.save(CIKTI / f"{ad}.png", optimize=True)
    return {"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}


def kutula(m: np.ndarray, pay: int = 2) -> tuple[int, int, int, int]:
    return tuple(int(v) for v in K.bbox(m > 0, pay))


yer: dict = {"foto": {"w": W, "h": H}}

# ---------------------------------------------------------------- ön cam
SOL_K = [(637, 0), (631, 20), (630, 50), (634, 80), (639, 100), (647, 140), (661, 200), (684, 300), (718.5, 460), (741, 560), (754.5, 620),
         (767, 680), (773.5, 720), (779, 739), (787, 750), (798, 760), (813, 767), (830, 770.5), (856, 772)]
SAG_K = [(1900, 772), (1923, 770.5), (1940, 767), (1956, 760), (1968, 750), (1976, 740), (1983, 720), (1989, 680), (1998.5, 620),
         (2033, 460), (2067, 300), (2087, 200), (2102, 140), (2111, 100), (2117, 80), (2120, 50), (2119, 20), (2114, 0)]
# Alt kenarın ortasını panonun sırtı örter.
PANO = [(982, 771.5), (990, 766), (1000, 760), (1010, 754), (1020, 748.7), (1030, 744), (1040, 740.5), (1050, 738.2), (1060, 736.5),
        (1080, 734), (1100, 732), (1120, 730.5), (1160, 728.7), (1200, 727.5), (1250, 726), (1300, 725), (1350, 724.5), (1400, 725),
        (1440, 726), (1480, 728), (1520, 730.3), (1560, 733), (1600, 736), (1620, 737.8), (1640, 740.3), (1650, 742.7), (1660, 746),
        (1670, 750), (1680, 755), (1690, 760.5), (1700, 767), (1707, 771.5)]
# Camın noktalı kenar bandı da görüntünün altında kalsın diye yanlar 2,5 px dışarı alınır.
CAM = [(x - 2.5, y + (1 if y > 745 else 0)) for x, y in SOL_K] + PANO + [(x + 2.5, y + (1 if y > 745 else 0)) for x, y in SAG_K]
cam = cokgen(CAM)
x0, y0, x1, y1 = kutula(cam, 1)
maske = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
maske[..., 3] = (cam[y0:y1, x0:x1] * 255).astype(np.uint8)
Image.fromarray(maske, "RGBA").save(CIKTI / "oncam-maske.png", optimize=True)
yer["oncam"] = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
yer["oncam_yol"] = "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in CAM) + "Z"

# ---------------------------------------------------------------- acil stop: yalnız kırmızı başlık oynar
BASLIK = [(2229, 1292), (2230.5, 1284), (2238, 1277.5), (2250, 1273.5), (2268, 1272), (2288, 1275), (2303, 1281), (2313, 1289.5),
          (2318, 1300), (2318, 1310), (2314, 1318), (2309, 1323), (2308, 1331), (2307, 1337), (2303, 1342), (2293, 1344.5),
          (2280, 1344.5), (2264, 1341.5), (2248, 1335), (2237, 1327.5), (2235, 1318), (2234, 1308), (2231, 1301)]
bm = cokgen(egri(BASLIK))
yer["stop"] = kaydet("stop", FOTO, bm, kutula(bm))
a = yumusat(K.genislet(bm > 0, 3).astype(np.float32), 1.2)[..., None]
ZEMIN[:] = ZEMIN * (1 - a) + BOS * a

# ---------------------------------------------------------------- joystick kolu
KOL = [(1904, 1076), (1916, 1076.5), (1927, 1080.5), (1935.5, 1088.5), (1942, 1098.5), (1946, 1111), (1948.5, 1130), (1950.5, 1160),
       (1952, 1195), (1953, 1230), (1954, 1256), (1951, 1266), (1941, 1272), (1925, 1274.5), (1909, 1272), (1898, 1266),
       (1895, 1256), (1894, 1230), (1892, 1208), (1888, 1185), (1884, 1166), (1880, 1156), (1874, 1153), (1870, 1143),
       (1868.5, 1131), (1868, 1115), (1865.5, 1100), (1867, 1086), (1877, 1079), (1890, 1076.5)]
km = cokgen(egri(KOL))
yer["joystick"] = kaydet("joystick", FOTO, km, kutula(km)) | {"px": 1924, "py": 1268}
a = yumusat(K.genislet(km > 0, 5).astype(np.float32), 1.5)[..., None]
ZEMIN[:] = ZEMIN * (1 - a) + BOS * a

# ---------------------------------------------------------------- döner düğmeler
# Çentikler üç görselde farklı çizilmiş; üçü de tam olan "sag" plakası esas alınır, konuma
# göre yalnız düğmenin kendisi ve gölgesi değişir.
PLAKA = [[(1794, 944), (1934, 954), (1928, 1088), (1784, 1076)], [(1968, 959), (2117, 970), (2113, 1109), (1962, 1094)]]
MERKEZ = [(1860, 1014), (2041, 1030)]


def halka(cx, cy, r, pay=1.5):
    return np.clip((r - np.hypot(XX - cx, YY - cy)) / pay + 0.5, 0, 1)


yer["dugme"] = []
for i, (pl, (cx, cy)) in enumerate(zip(PLAKA, MERKEZ)):
    pm = yumusat(cokgen(pl), 1.2)
    durum = []
    for kaynak in (SOL, BOS, SAG):
        if kaynak is SAG:
            durum.append(SAG)
            continue
        m = np.maximum(halka(cx, cy + 1, 35.5 if kaynak is SOL else 37), np.clip((YY - (cy + 33)) / 4, 0, 1))[..., None]
        durum.append(SAG * (1 - m) + kaynak * m)
    kutu = kutula(pm > 0.01, 1)
    a = pm[..., None]
    ZEMIN[:] = ZEMIN * (1 - a) + durum[1] * a
    for ad, d in (("sol", durum[0]), ("sag", durum[2])):
        yer_d = kaydet(f"dugme{i + 1}-{ad}", d, pm, kutu)
    yer["dugme"].append(yer_d | {"cx": cx, "cy": cy})

# ---------------------------------------------------------------- lambalar
MERKEZLER = [(1560.5, 920), (1614.5, 920), (1563, 972.5), (1616.5, 972.5), (1565, 1027), (1620, 1027)]
yer["lambalar"] = []
for i, (cx, cy) in enumerate(MERKEZLER):
    d = np.hypot(XX - cx, YY - cy)
    m = np.clip((27 - d) / 8, 0, 1)
    k = (int(cx) - 28, int(cy) - 28, int(cx) + 29, int(cy) + 29)
    yer["lambalar"].append({"cx": cx, "cy": cy, "r": 18} | kaydet(f"lamba-{i}", LAMBA, m, k))

# ---------------------------------------------------------------- LED şerit
# Işık = yanık − sönük. Görseller arasındaki genel ton farkı (birkaç seviye) atılır; ışık
# yalnız şeridin çevresinde aranır.
fark = LED.mean(axis=2) - FOTO.mean(axis=2)
cekirdek = (LED.min(axis=2) > 190) & (fark > 55)
cekirdek[:770] = cekirdek[1290:] = False
cekirdek[:, :150] = cekirdek[:, 2600:] = False
# Şeridin metalin üstüne geldiği yerde fark küçük kalır; orada parlaklık tek başına yeter.
cekirdek = K.genislet(K.genislet(K.daralt(cekirdek, 1), 6), 6) & (LED.min(axis=2) > 205)
etiket = K.daralt(K.genislet(cekirdek, 3), 3)
yakin = yumusat(K.genislet(etiket, 34).astype(np.float32), 14)
isik = np.clip((yumusat(fark, 1.2) - 7) / 150, 0, 1) * yakin
kutu = kutula(isik > 0.02, 6)
bosluk = np.zeros_like(FOTO) + 255
yer["led"] = kaydet("led", bosluk, isik, kutu)
kaydet("led-cekirdek", bosluk, np.clip(yumusat(etiket.astype(np.float32), 1.6) * 1.5 - 0.2, 0, 1), kutu)

# ---------------------------------------------------------------- zemin: cam, ekranlar, perdeler
a = cam[..., None]
ZEMIN[:] = ZEMIN * (1 - a) + np.array([8, 10, 10], np.float32) * a
yer["radar"] = [[1076, 827], [1470, 827], [1475, 1070], [1064, 1070]]
yer["qr"] = [[617, 966], [899, 922], [933, 1085], [651, 1149]]
for q in (yer["radar"], yer["qr"]):
    m = yumusat(cokgen(q), 1.0)[..., None]
    ZEMIN[:] = ZEMIN * (1 - m) + np.array([7, 9, 11], np.float32) * m
# Perdelerin arkasında kalan depo, robot gezerken sabit duracağı için griye çekilir.
for p in ([(0, 0), (500, 0), (560, 180), (640, 800), (0, 1100)], [(W, 0), (2250, 0), (2190, 180), (2110, 780), (2752, 1100)]):
    m = yumusat(cokgen(p, 1), 12)[..., None] * 0.85
    gri = ZEMIN.mean(axis=2, keepdims=True)
    ZEMIN[:] = ZEMIN * (1 - m) + (gri * 0.82 + np.array([0, 1, 3], np.float32)) * m

# Ekran altındaki tuşların üst yüzleri (SÜ, SAÜ, SAA, SA).
yer["radar_tus"] = [[[x, 1103], [x + 54, 1103], [x + 54, 1134], [x, 1134]] for x in (1141, 1209, 1277, 1346)]
yer["qr_tus"] = [
    [[682, 1172], [734, 1161], [739, 1190], [688, 1202]],
    [[747, 1159], [798, 1148], [803, 1177], [752, 1188]],
    [[810, 1145], [858, 1135], [863, 1163], [815, 1174]],
    [[871, 1132], [918, 1122], [923, 1150], [876, 1160]],
]
# Acil stopun üstündeki üç anahtar (üst yüzleri). İlki DERİNLİK, öbür ikisinin henüz işi yok.
yer["anahtar_tus"] = [[[x, y], [x + 38, y - 1], [x + 64, y + 35], [x + 23, y + 36]] for x, y in ((2036, 1203), (2105, 1201), (2172, 1199))]
# İlk anahtarın basılı hâli: ayrı görsel gerekmez. Kapağın kendisi gövdedeki yuvaya DUS piksel
# indirilir, yuvadan taşan altı kesilir; arkada açılan yere gövdenin kenarı ve yuvanın karanlığı gelir.
DUS = 7
KAPAK = [(2036.4, 1202.9), (2040, 1202), (2073.9, 1201.9), (2080, 1210), (2099.3, 1236.7), (2101, 1247), (2059.6, 1248.3),
         (2058.6, 1237.9), (2045.7, 1222.9), (2041, 1213)]
YUVA = [(2032.5, 1209), (2075, 1207.5), (2101.4, 1246.6), (2059.4, 1248)]
KENAR = [(2026, 1206), (2030, 1205.2), (2075, 1203.6), (2077.5, 1204.5), (2105, 1243), (2105, 1248.5), (2058, 1249.5)]
basili = ZEMIN.copy()
km = cokgen(KAPAK)
# Kapağın arkadaki ucu gövdenin gerisine taşıyordu: oraya üstündeki metal, sonra gövdenin kenarı.
m = np.clip(yumusat(K.genislet(km > 0, 2).astype(np.float32), 0.6), 0, 1)[..., None]
metal = m * cokgen([(2026, 1196), (2084, 1196), (2084, 1206), (2026, 1208)])[..., None]
basili = basili * (1 - metal) + np.roll(ZEMIN, 10, axis=0) * metal
kenar = cokgen(KENAR)[..., None] * m
basili = basili * (1 - kenar) + np.array([56, 59, 64], np.float32) * kenar
y = yumusat(cokgen(YUVA), 0.5)[..., None]
basili = basili * (1 - y) + np.array([8, 9, 11], np.float32) * y
in_ = (yumusat(np.roll(km, DUS, axis=0), 0.4) * cokgen([(2033.5, 1209), (2075, 1207.5), (2101, 1246.2), (2060, 1247.6)]))[..., None]
basili = basili * (1 - in_) + np.roll(ZEMIN, DUS, axis=0) * 0.86 * in_
kutu = (2018, 1194, 2116, 1264)
yer["anahtar"] = kaydet("anahtar-basili", basili, np.clip(yumusat(K.genislet(km > 0, 4).astype(np.float32), 1.0), 0, 1), kutu)

# ---------------------------------------------------------------- yaz
Image.fromarray(np.clip(ZEMIN, 0, 255).astype(np.uint8)).save(CIKTI / "zemin.jpg", quality=90, optimize=True, progressive=True)
WEB = BURASI.parents[1] / "web"
HEDEF = WEB / "public" / "kabin"
ozet = hashlib.sha256()
adlar = ["zemin.jpg", "oncam-maske.png", "joystick.png", "stop.png", "led.png", "led-cekirdek.png"]
adlar += [f"dugme{i}-{y}.png" for i in (1, 2) for y in ("sol", "sag")] + [f"lamba-{i}.png" for i in range(6)] + ["anahtar-basili.png"]
for eski in HEDEF.glob("*"):
    if eski.name not in adlar:
        eski.unlink()
for ad in adlar:
    veri = (CIKTI / ad).read_bytes()
    (HEDEF / ad).write_bytes(veri)
    ozet.update(veri)
yer["surum"] = ozet.hexdigest()[:10]
(WEB / "src" / "pages" / "drive" / "kabin-yerlesim.json").write_text(json.dumps(yer, ensure_ascii=False, indent=1) + "\n")
print("tamam:", {k: yer[k] for k in ("oncam", "joystick", "stop", "led", "dugme")})
