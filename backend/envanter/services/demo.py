"""Demo dünyası: donanım olmadan uçtan uca sistemi göstermek için sanal depo.

Burada yalnız *dünya* tanımlanır: demo deposunun raf düzeni ve stok kaydı, sabit engeller,
anomali senaryosu (kayıp / hasarlı / yanlış yere konmuş / kayıt dışı koli) ve bir raf gözünün
kamera görüntüsünün sentezi. Sanal robotun hareketi, LiDAR'ı ve kameraları robot çalışma
zamanının simülasyonundadır (`robot/world.py`); orada gerçek donanımla aynı denetim, görev,
kod çözme ve mutabakat kodu çalışır. Yani simülasyon yazılımın kendisini çalıştırır.

`box_count` (görünen koli sayısı) ileride koli tespit modülünün (veya derinlik verisinin)
vereceği değerdir; simülasyonda sanal dünyanın gerçek değeri kullanılır.
"""

from __future__ import annotations

import io
import math
import random
from dataclasses import dataclass, field

import numpy as np
import zxingcpp
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from sqlalchemy import select

from ..db import SessionLocal
from ..models import ExpectedItem, Warehouse
from .layout import create_rack

DEMO_CODE = "DEMO"
WIDTH, LENGTH, WALL_H = 24.0, 14.0, 3.2
LEVELS, POSITIONS, BAY_W, DEPTH, LEVEL_H = 3, 4, 1.2, 0.8, 0.5

# (kod, x, y, yaw) — A sırası kuzeyde koridora (−y) bakar, B sırası güneyde (+y) bakar.
DEMO_RACKS = [
    ("A01", 4.0, 9.6, 0.0),
    ("A02", 9.6, 9.6, 0.0),
    ("A03", 15.2, 9.6, 0.0),
    ("B01", 8.8, 5.4, 180.0),
    ("B02", 14.4, 5.4, 180.0),
    ("B03", 20.0, 5.4, 180.0),
]

# Sabit engeller: (xmin, ymin, zmin, xmax, ymax, zmax). Arayüz bunları göstermez; yalnız
# LiDAR onları "görür". Haritada beliren her şey sensörden gelir.
OBSTACLES = np.array(
    [
        (-0.2, -0.2, 0, 1.0, 0.0, WALL_H),  # güney duvar (kapının batısı)
        (3.0, -0.2, 0, WIDTH + 0.2, 0.0, WALL_H),  # güney duvar (kapının doğusu)
        (1.0, -0.2, 2.2, 3.0, 0.0, WALL_H),  # kapı lentosu
        (-0.2, LENGTH, 0, WIDTH + 0.2, LENGTH + 0.2, WALL_H),  # kuzey duvar
        (-0.2, 0, 0, 0.0, LENGTH, WALL_H),  # batı duvar
        (WIDTH, 0, 0, WIDTH + 0.2, LENGTH, WALL_H),  # doğu duvar
        (11.0, 13.6, 2.3, 12.4, LENGTH, 2.9),  # klima iç ünitesi (kuzey duvar)
        (0.0, 6.0, 0.9, 0.25, 7.0, 1.9),  # elektrik panosu (batı duvar)
        (WIDTH - 0.3, 3.0, 0.8, WIDTH, 3.8, 1.6),  # yangın dolabı (doğu duvar)
        (21.8, 9.8, 0, 22.2, 10.2, WALL_H),  # taşıyıcı kolon
        (18.0, 1.0, 0, 19.2, 2.2, 1.1),  # zeminde palet yığını
        (6.0, 12.6, 0, 8.4, 13.8, 0.9),  # zeminde bekleyen sevkiyat
    ],
    dtype=np.float64,
)

PRODUCTS = [
    "Ayçiçek Yağı 5 L ×4",
    "Makarna 500 g ×20",
    "Toz Deterjan 6 kg ×3",
    "Su 1,5 L ×6",
    "Siyah Çay 1 kg ×12",
    "Un 5 kg ×4",
    "Domates Salçası 830 g ×12",
    "Pirinç 2,5 kg ×8",
    "Bulaşık Tableti ×40",
    "Kağıt Havlu ×12",
    "Zeytin 1 kg ×6",
    "Mercimek 1 kg ×10",
]

DOCK = (1.6, 7.5)  # sanal robotun başlangıç / bekleme noktası


# --- dünya kurulumu ------------------------------------------------------------


def ensure_demo_world() -> int:
    """Demo deposunu (yoksa) oluşturur ve kimliğini döndürür."""
    with SessionLocal() as session:
        wh = session.scalar(select(Warehouse).where(Warehouse.code == DEMO_CODE))
        if wh is not None:
            return wh.id
        wh = Warehouse(code=DEMO_CODE, name="Demo Deposu", width_m=WIDTH, length_m=LENGTH)
        session.add(wh)
        rng = random.Random(42)
        serial = 100000
        for code, x, y, yaw in DEMO_RACKS:
            rack = create_rack(
                session,
                wh,
                code,
                x=x,
                y=y,
                yaw_deg=yaw,
                levels=LEVELS,
                positions=POSITIONS,
                bay_width_m=BAY_W,
                depth_m=DEPTH,
                level_height_m=LEVEL_H,
                aisle="K1",
            )
            for loc in rack.locations:
                n = rng.choices([0, 1, 2, 3], weights=[1, 2, 4, 3])[0]
                product = rng.choice(PRODUCTS)
                for _ in range(n):
                    serial += rng.randint(1, 40)
                    loc.expected_items.append(
                        ExpectedItem(code=f"KL-{serial}", description=product, source="demo")
                    )
        session.commit()
        return wh.id


# --- gerçeklik ve senaryo ------------------------------------------------------


@dataclass
class BoxTruth:
    code: str
    product: str
    damaged: bool = False


@dataclass
class Scenario:
    truth: dict[str, list[BoxTruth]]
    anomalies: dict[str, str]  # göz kodu → açıklama
    summary: list[str] = field(default_factory=list)


def build_scenario(expected: dict[str, list[tuple[str, str]]], seed: int) -> Scenario:
    rng = random.Random(seed)
    truth = {loc: [BoxTruth(c, p) for c, p in items] for loc, items in expected.items()}
    anomalies: dict[str, str] = {}
    used: set[str] = set()

    def pick(min_boxes: int) -> str:
        cands = sorted(k for k, v in truth.items() if len(v) >= min_boxes and k not in used)
        k = rng.choice(cands)
        used.add(k)
        return k

    for _ in range(2):  # kayıp koli
        loc = pick(2)
        lost = truth[loc].pop(rng.randrange(len(truth[loc])))
        anomalies[loc] = f"Kayıp koli: {lost.code}"
    for _ in range(2):  # etiketi hasarlı koli
        loc = pick(2)
        rng.choice(truth[loc]).damaged = True
        anomalies[loc] = "Etiketi hasarlı koli"
    src, dst = pick(1), pick(1)  # yanlış göze konmuş koli
    moved = truth[src].pop(rng.randrange(len(truth[src])))
    truth[dst].append(moved)
    anomalies[src] = f"{moved.code} başka göze taşınmış"
    anomalies[dst] = f"{moved.code} yanlış göze konmuş"
    cands = sorted(k for k, v in truth.items() if 1 <= len(v) <= 2 and k not in used)
    loc = rng.choice(cands)
    used.add(loc)
    truth[loc].append(BoxTruth("KL-999" + str(rng.randint(100, 999)), "Kayıt dışı koli"))
    anomalies[loc] = "Sistemde kaydı olmayan koli"

    summary = ["2 kayıp koli", "2 hasarlı etiket", "1 yanlış yere konmuş koli", "1 kayıt dışı koli"]
    return Scenario(truth, anomalies, summary)


# --- kamera görüntüsü sentezi ----------------------------------------------------


def _font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # eski Pillow
        return ImageFont.load_default()


def render_location_image(
    boxes: list[BoxTruth], rng: random.Random, location_label: str | None = None
) -> bytes:
    """Kameranın bir raf gözünde göreceği sahneyi çizer (koliler + QR etiketler).

    `location_label` verilirse alt kirişe, gerçek depolardaki gibi, gözün adres etiketi
    (QR + yazı) asılır; tarama hattı kolileri bu etikete göre göze bağlayabilir.
    """
    w, h = 1280, 800
    img = Image.new("RGB", (w, h), (52, 56, 62))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 56, h], fill=(28, 72, 150))  # dikmeler
    d.rectangle([w - 56, 0, w, h], fill=(28, 72, 150))
    d.rectangle([0, h - 92, w, h - 44], fill=(232, 122, 28))  # turuncu kiriş
    d.rectangle([0, 0, w, 40], fill=(232, 122, 28))
    f_code, f_text = _font(22), _font(16)

    n = len(boxes)
    if n:
        slot = (w - 150) / n
        for i, b in enumerate(boxes):
            bw = slot * rng.uniform(0.8, 0.92)
            bh = rng.uniform(470, 600)
            x0 = 75 + i * slot + (slot - bw) / 2
            y1 = h - 92
            y0 = y1 - bh
            tone = rng.randint(-14, 14)
            d.rectangle(
                [x0, y0, x0 + bw, y1],
                fill=(196 + tone, 152 + tone, 104 + tone),
                outline=(128, 94, 60),
                width=3,
            )
            d.rectangle([x0 + bw * 0.42, y0, x0 + bw * 0.58, y0 + 70], fill=(214, 182, 130))

            scale = 6 if bw > 300 else 5 if bw > 240 else 4
            qr = zxingcpp.create_barcode(b.code, zxingcpp.BarcodeFormat.QRCode).to_image(
                scale=scale
            )
            qr_img = Image.fromarray(np.asarray(qr)).convert("RGB")
            lw = min(bw - 20, qr_img.width + 60)
            lh = qr_img.height + 80
            lx = x0 + (bw - lw) / 2 + rng.uniform(-8, 8)
            ly = y0 + rng.uniform(80, max(90, bh - lh - 30))
            d.rectangle([lx, ly, lx + lw, ly + lh], fill=(248, 248, 244), outline=(190, 190, 190))
            qx, qy = int(lx + (lw - qr_img.width) / 2), int(ly + 8)
            img.paste(qr_img, (qx, qy))
            d.text((lx + 10, qy + qr_img.height + 6), b.code, fill=(20, 20, 20), font=f_code)
            d.text(
                (lx + 10, qy + qr_img.height + 36), b.product[:24], fill=(70, 70, 70), font=f_text
            )
            if b.damaged:  # koli bandı QR'ın sol yarısını kapatmış (iki bulucu desen gider)
                d.rectangle(
                    [qx - 6, qy - 6, qx + qr_img.width * 0.56, qy + qr_img.height + 6],
                    fill=(206, 172, 118),
                )
                d.line([lx, ly + lh * 0.3, lx + lw, ly + lh * 0.75], fill=(150, 120, 90), width=4)

    if location_label:
        tag = zxingcpp.create_barcode(location_label, zxingcpp.BarcodeFormat.QRCode).to_image(
            scale=4
        )
        tag_img = Image.fromarray(np.asarray(tag)).convert("RGB")
        px, py = 62, h - tag_img.height - 30
        d.rectangle(
            [px - 6, py - 6, px + tag_img.width + 6, py + tag_img.height + 24],
            fill=(250, 214, 40),
            outline=(60, 60, 60),
        )
        img.paste(tag_img, (px, py))
        d.text((px, py + tag_img.height + 2), location_label, fill=(20, 20, 20), font=f_text)

    # optik kusurlar: hafif bulanıklık, ışık farkı, sensör gürültüsü
    img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.4, 0.9)))
    a = np.asarray(img, dtype=np.float32) * rng.uniform(0.85, 1.08)
    a += np.random.default_rng(rng.randint(0, 1 << 30)).normal(0, 4.0, a.shape)
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    buf = io.BytesIO()
    out.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


# --- LiDAR simülasyonu -------------------------------------------------------------


class LidarSim:
    """Kutulara karşı ışın izleme. Görüş alanı Livox Mid-360 benzeri: 360° × (−7°…52°)."""

    RANGE_M = 14.0
    SENSOR = (0.12, 0.0, 0.55)  # robot ekseninde konum (m)

    def __init__(self, boxes: np.ndarray, rng: np.random.Generator) -> None:
        self.bmin = boxes[:, :3]
        self.bmax = boxes[:, 3:]
        self.rng = rng
        self.az_step = math.radians(2.0)
        self.elev = np.radians(np.linspace(-7.0, 52.0, 20))

    def scan(self, x: float, y: float, yaw: float) -> np.ndarray:
        rng = self.rng
        az = np.arange(0.0, 2 * math.pi, self.az_step) + rng.uniform(0, self.az_step)
        el = self.elev + rng.uniform(0, self.elev[1] - self.elev[0])
        A, E = np.meshgrid(az + yaw, el)
        dirs = np.stack([np.cos(E) * np.cos(A), np.cos(E) * np.sin(A), np.sin(E)], axis=-1).reshape(
            -1, 3
        )
        dirs[np.abs(dirs) < 1e-9] = 1e-9

        c, s = math.cos(yaw), math.sin(yaw)
        sx, sy, sz = self.SENSOR
        o = np.array([x + c * sx - s * sy, y + s * sx + c * sy, sz])

        inv = 1.0 / dirs
        t1 = (self.bmin[None] - o) * inv[:, None]
        t2 = (self.bmax[None] - o) * inv[:, None]
        tmin = np.minimum(t1, t2).max(axis=2)
        tmax = np.maximum(t1, t2).min(axis=2)
        hit = (tmax >= tmin) & (tmin > 0.05)
        t_box = np.where(hit, tmin, np.inf).min(axis=1)
        t_floor = np.where(dirs[:, 2] < 0, -o[2] / dirs[:, 2], np.inf)
        t = np.minimum(t_box, t_floor)
        ok = t < self.RANGE_M
        pts = o + dirs[ok] * t[ok, None]
        pts += rng.normal(0, 0.01, pts.shape)

        rel = pts[:, :2] - (x, y)  # dünya → robot ekseni
        return np.column_stack(
            [c * rel[:, 0] + s * rel[:, 1], -s * rel[:, 0] + c * rel[:, 1], pts[:, 2]]
        )


def lidar_obstacles() -> np.ndarray:
    """LiDAR için raflar da engeldir (dolu kutu olarak yaklaşıklanır)."""
    rows = [OBSTACLES]
    for _, x, y, yaw in DEMO_RACKS:
        length, height = POSITIONS * BAY_W, LEVELS * LEVEL_H + 0.05
        if yaw == 0:
            rows.append(np.array([[x, y, 0, x + length, y + DEPTH, height]]))
        else:  # 180°
            rows.append(np.array([[x - length, y - DEPTH, 0, x, y, height]]))
    return np.vstack(rows)
