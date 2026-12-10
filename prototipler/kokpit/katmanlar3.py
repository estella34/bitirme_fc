"""Canlı sürüş kabininin katmanlarını üçüncü kabin görselinden üretir ve arayüze aktarır.

Kullanım:  backend/.venv/bin/python prototipler/kokpit/katmanlar3.py

Girdi:  kaynak-kabin-4.jpg           kabin (üretilmiş görsel, 2720x1530)
        kaynak-kabin-4-parcasiz.jpg  aynı görsel, joystick kolu ve acil stop mantarı yok
        İkisi piksel piksel üst üste oturur; parça oynayınca arkasında görünen yer ikinciden
        gelir (önceki kabinde çevreden doldurulduğu için lekeliydi).
        Ön cam düz yeşildir, yeri renginden bulunur. Ekran camları, tuşlar ve lambalar elle
        ölçüldü; ölçüler 2752x1548'lik çalışma boyutunun pikselleridir.
Çıktı:  web/public/kabin/ (zemin.jpg, oncam-maske.png, joystick.png, stop.png) ve
        web/src/pages/drive/kabin-yerlesim.json. Tuş yazıları, tuş ışıkları ve lambaların
        yanık hâli görselde yoktur; arayüz çizer.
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
CIKTI = BURASI / "katman3"
W, H = 2752, 1548


def oku(ad: str) -> np.ndarray:
    return np.asarray(Image.open(BURASI / ad).convert("RGB").resize((W, H), Image.LANCZOS)).astype(np.float32)


K.baslat(oku("kaynak-kabin-4.jpg"), CIKTI)
BOS = oku("kaynak-kabin-4-parcasiz.jpg")
FOTO, ZEMIN = K.FOTO, K.ZEMIN
R, G, B = FOTO[..., 0], FOTO[..., 1], FOTO[..., 2]


def yumusat(a: np.ndarray, r: float) -> np.ndarray:
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))
    return np.asarray(im).astype(np.float32) / 255


def cokgen_yumusak(pts, kat: int = 4) -> np.ndarray:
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


yer: dict = {"foto": {"w": W, "h": H}}

# ---------------------------------------------------------------- ön cam (yeşil)
# Maske pikselden değil geometriden: dört kenara uydurulan doğrular ve köşe yarıçapları.
yesillik = np.clip((G - np.maximum(R, B) - 40) / 60, 0, 1)
yesillik[850:, :] = 0
kati = yesillik > 0.5
# yan camlardaki koyu yeşil yansıma ve contadaki taşma değil, yalnız cam
kati[:, :470] = kati[:, 2290:] = False


def dogru(t: np.ndarray, v: np.ndarray) -> tuple[float, float]:
    """v = a*t + b; uymayan noktalar atılarak."""
    ok = np.ones(len(t), bool)
    for _ in range(5):
        a, b = np.polyfit(t[ok], v[ok], 1)
        res = np.abs(v - (a * t + b))
        ok = res < max(1.5, np.percentile(res[ok], 80) * 2)
    return float(a), float(b)


x0, y0, x1, y1 = K.bbox(kati)
satir = np.arange(y0 + 90, y1 - 90)
sol = np.array([np.argmax(kati[y]) for y in satir], float)
sag = np.array([W - np.argmax(kati[y, ::-1]) for y in satir], float)
sutun = np.arange(int(sol.max()) + 60, int(sag.min()) - 60)
ust = np.array([np.argmax(kati[:, x]) for x in sutun], float)
alt = np.array([H - np.argmax(kati[::-1, x]) for x in sutun], float)
k_sol, k_sag, k_ust, k_alt = dogru(satir, sol), dogru(satir, sag), dogru(sutun, ust), dogru(sutun, alt)


def kesis(dik, yatay) -> np.ndarray:
    (a1, b1), (a2, b2) = dik, yatay  # x = a1*y + b1, y = a2*x + b2
    y = (a2 * b1 + b2) / (1 - a1 * a2)
    return np.array([a1 * y + b1, y])


kose = [kesis(k_sol, k_ust), kesis(k_sag, k_ust), kesis(k_sag, k_alt), kesis(k_sol, k_alt)]
sivri = K.cokgen([tuple(k) for k in kose])
yaricap = []
for i, k in enumerate(kose):
    cx, cy = int(k[0]), int(k[1])
    kesit = (slice(max(cy - 90, 0), cy + 90), slice(max(cx - 90, 0), cx + 90))
    eksik = (sivri[kesit] & ~kati[kesit]).sum()
    u1, u2 = kose[i - 1] - k, kose[(i + 1) % 4] - k
    yari = math.acos(float(u1 @ u2 / np.linalg.norm(u1) / np.linalg.norm(u2))) / 2
    # sivri köşeyle yay arasındaki alan = r²·(1/tan(yarı) − (π/2 − yarı))
    yaricap.append(float(np.clip(math.sqrt(eksik / (1 / math.tan(yari) - (math.pi / 2 - yari))), 10, 110)))


def yuvarlak(pts, rr, n: int = 24):
    out = []
    for i, p in enumerate(pts):
        u1, u2 = pts[i - 1] - p, pts[(i + 1) % len(pts)] - p
        u1, u2 = u1 / np.linalg.norm(u1), u2 / np.linalg.norm(u2)
        yari = math.acos(float(np.clip(u1 @ u2, -1, 1))) / 2
        t = rr[i] / math.tan(yari)
        c = p + (u1 + u2) / np.linalg.norm(u1 + u2) * rr[i] / math.sin(yari)
        a1, a2 = (math.atan2(*(p + u * t - c)[::-1]) for u in (u1, u2))
        d = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
        out += [(c[0] + rr[i] * math.cos(a1 + d * j / n), c[1] + rr[i] * math.sin(a1 + d * j / n)) for j in range(n + 1)]
    return out


alfa = cokgen_yumusak(yuvarlak(kose, yaricap))
yer["oncam_geometri"] = {"koseler": [[round(float(v), 1) for v in k] for k in kose], "yaricap": [round(r, 1) for r in yaricap]}
x0, y0, x1, y1 = (int(v) for v in K.bbox(alfa > 0.02, 1))
maske = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
maske[..., 3] = (alfa[y0:y1, x0:x1] * 255).astype(np.uint8)
Image.fromarray(maske, "RGBA").save(CIKTI / "oncam-maske.png", optimize=True)
yer["oncam"] = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]

# ---------------------------------------------------------------- hareketli parçalar
KOL = [(2008, 1133), (2022, 1134.5), (2036, 1139.5), (2048, 1148.5), (2058, 1161), (2063, 1175), (2063.5, 1187),
       (2060, 1201), (2055, 1216), (2048, 1230), (2040, 1241), (2031, 1250.5), (2023, 1260), (2016, 1268), (2010, 1274),
       (1997, 1277), (1984, 1274), (1974, 1266), (1967, 1256), (1963, 1245), (1961.5, 1228), (1960, 1207), (1961, 1191),
       (1964.5, 1175), (1968, 1162), (1973, 1151.5), (1980, 1143.5), (1989, 1137), (1998, 1133.5)]
MANTAR = [(2326, 1216.5), (2338, 1217.5), (2350, 1221.5), (2362, 1228), (2374, 1237), (2384, 1249), (2391, 1261), (2394, 1275),
          (2393, 1286), (2388, 1296), (2380, 1303), (2371, 1307.5), (2362, 1310), (2350, 1310), (2338, 1307.5), (2325, 1302.5),
          (2311, 1294), (2300, 1285), (2291, 1274), (2287, 1264), (2285.5, 1253), (2287, 1242), (2293, 1232), (2303, 1224), (2314, 1218.5)]


def parca(ad: str, pts) -> dict:
    m = cokgen_yumusak(egri(pts))
    x0, y0, x1, y1 = (int(v) for v in K.bbox(m > 0, 2))
    rgb = Image.fromarray(np.clip(FOTO[y0:y1, x0:x1], 0, 255).astype(np.uint8))
    rgb.putalpha(Image.fromarray((m[y0:y1, x0:x1] * 255).astype(np.uint8)))
    rgb.save(CIKTI / f"{ad}.png", optimize=True)
    # Arkası parçasız görselden; pay, kenardaki yarı saydam pikselleri de kapsar. Parçanın
    # panele düşen gölgesi olduğu gibi kalır.
    a = yumusat(K.genislet(m > 0, 5).astype(np.float32), 1.5)[..., None]
    ZEMIN[:] = ZEMIN * (1 - a) + BOS * a
    return {"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}


yer["joystick"] = parca("joystick", KOL) | {"px": 1994, "py": 1270}
# Yalnız başlık hareket eder; boynu yerinde kalır, basılınca başlık üstüne iner.
boyun = ZEMIN.copy()
yer["stop"] = parca("stop", MANTAR)
bm = cokgen_yumusak([(2279, 1262), (2394, 1300), (2394, 1335), (2279, 1335)])[..., None]
ZEMIN[:] = ZEMIN * (1 - bm) + boyun * bm

# ---------------------------------------------------------------- ekran camları ve renk taşması
a3 = np.maximum(alfa, yesillik * K.genislet(kati, 6))[..., None]
ZEMIN[:] = ZEMIN * (1 - a3) + np.array([8, 10, 10], np.float32) * a3
# Yeşil camın çerçeveye, direklere ve yan camlara verdiği yeşil ton alınır (acil stop hariç).
gri = (ZEMIN[..., 0] + ZEMIN[..., 2]) / 2 * 1.01
temiz = np.where(ZEMIN[..., 1] >= ZEMIN[..., 0], np.minimum(ZEMIN[..., 1], gri), ZEMIN[..., 1])
stop_bolge = K.kutu(2230, 1200, 2410, 1380)
ZEMIN[..., 1] = np.where(stop_bolge, ZEMIN[..., 1], temiz)
CAM_RADAR = [(437, 963), (987, 963), (926, 1347), (282, 1347)]
CAM_QR = [(1090, 963), (1661, 963), (1703, 1347), (1049, 1347)]
for cam in (CAM_RADAR, CAM_QR):
    m = yumusat(cokgen_yumusak(cam), 1.0)[..., None]
    ZEMIN[:] = ZEMIN * (1 - m) + (np.array([7, 9, 10], np.float32) + np.minimum(ZEMIN.mean(axis=2, keepdims=True), 60) * 0.12) * m

# Görüntünün oturduğu dörtgenler: camın 9-10 px içi (SÜ, SAÜ, SAA, SA).
yer["radar"] = [[446, 972], [976, 972], [918, 1338], [297, 1338]]
yer["qr"] = [[1099, 972], [1652, 972], [1692, 1338], [1060, 1338]]
# Ekran altı tuş şeritleri: ilk tuşun solundan son tuşun sağına.
yer["radar_tus"] = [[360, 1362], [838, 1362], [832, 1399], [348, 1399]]
yer["qr_tus"] = [[1133, 1362], [1620, 1362], [1622, 1399], [1130, 1399]]
# Sağ paneldeki altı tuşun üst yüzleri.
yer["yon_tus"] = [
    [[1852, 997], [1935, 997], [1951, 1055], [1863, 1055]],
    [[2009, 997], [2093, 997], [2113, 1055], [2023, 1055]],
    [[2167, 997], [2252, 997], [2273, 1055], [2185, 1055]],
]
yer["hiz_tus"] = [
    [[1873, 1100], [1961, 1100], [1976, 1164], [1884, 1164]],
    [[2038, 1100], [2127, 1100], [2146, 1164], [2053, 1164]],
    [[2203, 1100], [2292, 1100], [2316, 1164], [2228, 1164]],
]
yer["lambalar"] = [{"cx": cx, "cy": 861, "r": 16} for cx in (1171, 1253, 1335, 1417, 1499, 1581)]

# Yan camlar: arayüz ön kameranın aynalanmış, sönük yansımasını buraya düşürür.
SOL_CAM = [[0, 34], [140, 62], [196, 92], [236, 160], [398, 800], [0, 972]]
yer["yan_cam"] = [SOL_CAM, [[W - x, y] for x, y in SOL_CAM]]

# ---------------------------------------------------------------- yaz
Image.fromarray(np.clip(ZEMIN, 0, 255).astype(np.uint8)).save(CIKTI / "zemin.jpg", quality=88, optimize=True, progressive=True)
WEB = BURASI.parents[1] / "web"
HEDEF = WEB / "public" / "kabin"
HEDEF.mkdir(parents=True, exist_ok=True)
ozet = hashlib.sha256()
for ad in ["zemin.jpg", "oncam-maske.png", "joystick.png", "stop.png"]:
    veri = (CIKTI / ad).read_bytes()
    (HEDEF / ad).write_bytes(veri)
    ozet.update(veri)
yer["surum"] = ozet.hexdigest()[:10]
(WEB / "src" / "pages" / "drive" / "kabin-yerlesim.json").write_text(json.dumps(yer, ensure_ascii=False, indent=1) + "\n")
print("tamam:", yer["oncam_geometri"], yer["oncam"], yer["joystick"], yer["stop"])
