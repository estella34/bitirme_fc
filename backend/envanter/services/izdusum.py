"""İzdüşüm: görüntüdeki bir kodun rafın ön yüzünde nereye düştüğü ve hangi göze ait olduğu.

Robotun depodaki yeri, kameranın robot üstündeki yeri ve baktığı yön biliniyorsa her piksel
kameradan çıkan bir ışındır. Işın rafın ön yüzüyle (etiket derinliği kadar içeride) kesiştirilir:
kesişme noktasının rafın başından uzaklığı (`along`) ve yerden yüksekliği (`height`) gözü verir.

Kamera iğne deliği modeliyle düşünülür (bozulmasız, yatay bakan): görüntünün ortası optik eksen,
kenarları yatay ve dikey görüş açısının yarısı. Merceğin bozulması ve eğimi hesaba girmez;
koliler 20 cm'den geniş olduğu için birkaç santimlik hata iki koliyi karıştırmaz.

Aynı kod iki karede aynı noktaya düşerse aynı kolidir; farklı noktalara düşerse aynı üründen iki
koli (K-026). Sayım bu noktaları kümeleyerek yapılır (bkz. `adet_say`).
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass

from .layout import location_code

# Rafın kenarından bu kadar dışarı düşen nokta yine rafa sayılır (konum ve açı hatası payı).
PAY_M = 0.10


@dataclass(frozen=True)
class Gorus:
    """Kameranın çekim anındaki geometrisi, depo ekseninde."""

    x: float  # merceğin yeri (m)
    y: float
    z: float  # merceğin yerden yüksekliği (m)
    yaw: float  # optik eksenin yönü (rad)
    hfov: float  # yatay ve dikey görüş açısı (rad)
    vfov: float
    width: int  # görüntü (döndürme uygulandıktan sonra, piksel)
    height: int

    def as_dict(self) -> dict:
        return {
            "x": round(self.x, 3),
            "y": round(self.y, 3),
            "z": round(self.z, 3),
            "yaw_deg": round(math.degrees(self.yaw), 2),
            "hfov_deg": round(math.degrees(self.hfov), 2),
            "vfov_deg": round(math.degrees(self.vfov), 2),
        }


@dataclass(frozen=True)
class RafYuzu:
    """İzdüşüm için rafın gereken ölçüleri (veritabanı nesnesinden bağımsız)."""

    code: str
    x: float
    y: float
    yaw: float  # rad
    positions: int
    levels: int
    bay_w: float
    level_h: float
    base: float = 0.0

    @property
    def length(self) -> float:
        return self.positions * self.bay_w

    @property
    def top(self) -> float:
        return self.base + self.levels * self.level_h

    @classmethod
    def from_rack(cls, r) -> RafYuzu:
        return cls(
            code=r.code,
            x=r.x,
            y=r.y,
            yaw=math.radians(r.yaw_deg),
            positions=r.positions,
            levels=r.levels,
            bay_w=r.bay_width_m,
            level_h=r.level_height_m,
            base=r.base_height_m or 0.0,
        )


@dataclass(frozen=True)
class Nokta:
    """Bir pikselin raf yüzündeki karşılığı."""

    rack: str
    along: float  # rafın başından (yerel x, m)
    height: float  # yerden (m)
    location: str  # göz kodu
    distance: float  # mercekten raf yüzüne (m, optik eksen boyunca)


def gorus_hesapla(
    pose: tuple[float, float, float],
    *,
    side: str,
    height_m: float,
    vfov_deg: float,
    width: int,
    height: int,
    lateral_m: float,
    forward_m: float = 0.0,
    yaw_offset_deg: float = 0.0,
) -> Gorus:
    """Robotun depodaki yeri ve kameranın takılışından çekim geometrisi.

    pose       robotun dönme merkezi ve yönü (depo ekseni)
    side       kameranın baktığı yan: left | right | front
    lateral_m  merceğin robot ortasından baktığı yana uzaklığı (yana bakan kamerada)
    forward_m  merceğin dönme merkezinden ileri uzaklığı (direk)
    """
    x, y, yaw = pose
    look = yaw + {"left": math.pi / 2, "right": -math.pi / 2}.get(side, 0.0)
    side_off = lateral_m if side in ("left", "right") else 0.0
    lx = x + forward_m * math.cos(yaw) + side_off * math.cos(look)
    ly = y + forward_m * math.sin(yaw) + side_off * math.sin(look)
    vfov = math.radians(vfov_deg)
    aspect = width / height if height else 4 / 3
    hfov = 2 * math.atan(math.tan(vfov / 2) * aspect)
    return Gorus(
        lx, ly, height_m, look + math.radians(yaw_offset_deg), hfov, vfov, width, height
    )


def merkez(polygon: list[list[float]]) -> tuple[float, float]:
    """Kodun görüntüdeki ortası (köşelerin ortalaması)."""
    if not polygon:
        return 0.0, 0.0
    return (
        sum(p[0] for p in polygon) / len(polygon),
        sum(p[1] for p in polygon) / len(polygon),
    )


def izdusur(
    g: Gorus,
    u: float,
    v: float,
    racks: Iterable[RafYuzu],
    *,
    depth_m: float = 0.0,
    pay_m: float = PAY_M,
) -> Nokta | None:
    """(u, v) pikselinin düştüğü raf gözü. Işın hiçbir rafın ön yüzüne (pay dahil) düşmüyorsa
    None. `depth_m`: etiketlerin raf ön yüzünden ortalama içeride olduğu uzaklık."""
    if g.width <= 0 or g.height <= 0:
        return None
    xn = (u - g.width / 2) / (g.width / 2) * math.tan(g.hfov / 2)
    yn = (g.height / 2 - v) / (g.height / 2) * math.tan(g.vfov / 2)
    # Işın: eksen + xn · sağ + yn · yukarı. Görüntünün sağı, bakış yönünün 90° sağıdır.
    ax, ay = math.cos(g.yaw), math.sin(g.yaw)
    dx, dy = ax + xn * ay, ay - xn * ax
    best: Nokta | None = None
    best_inside = False
    for r in racks:
        c, s = math.cos(r.yaw), math.sin(r.yaw)
        ox, oy = g.x - r.x, g.y - r.y
        cx, cy = c * ox + s * oy, -s * ox + c * oy  # mercek, rafın yerel ekseninde
        dlx, dly = c * dx + s * dy, -s * dx + c * dy
        if cy >= depth_m or dly <= 1e-6:  # kamera rafın arkasında ya da rafa bakmıyor
            continue
        t = (depth_m - cy) / dly
        along = cx + t * dlx
        z = g.z + t * yn
        if not (-pay_m <= along <= r.length + pay_m and r.base - pay_m <= z <= r.top + pay_m):
            continue
        inside = 0 <= along <= r.length and r.base <= z < r.top
        # Üst üste raflar aynı uzaklıkta: yüksekliği içine düşen seçilir.
        if best is not None and (
            t > best.distance + 0.02 or (t >= best.distance - 0.02 and (best_inside or not inside))
        ):
            continue
        pos = min(r.positions, max(1, int(along // r.bay_w) + 1))
        level = min(r.levels, max(1, int((z - r.base) // r.level_h) + 1))
        best = Nokta(r.code, along, z, location_code(r.code, level, pos), t)
        best_inside = inside
    return best


def adet_say(
    noktalar: list[tuple[float, float]], sayisiz: list[int], ayni_m: float
) -> int:
    """Bir gözde bir koddan kaç koli var.

    noktalar  kodun her okumasının raf yüzündeki yeri (along, height)
    sayisiz   konumu bilinmeyen okumalar: her karede kaç kez görüldüğü
    ayni_m    bundan yakın iki okuma aynı koli sayılır

    Konumlu okumalar kümelenir (aynı koli farklı karelerde birkaç santim kayık düşer); konumsuz
    okumalarda karelerin en büyüğü alınır (aynı göz iki kez çekilince adet ikiye katlanmasın).
    İkisi birden varsa büyüğü: aynı koliler iki yoldan da görülmüş olabilir.
    """
    kumeler: list[list[float]] = []  # [toplam_x, toplam_z, adet]
    for ax, az in sorted(noktalar):
        for k in kumeler:
            if math.hypot(k[0] / k[2] - ax, k[1] / k[2] - az) <= ayni_m:
                k[0] += ax
                k[1] += az
                k[2] += 1
                break
        else:
            kumeler.append([ax, az, 1])
    return max(len(kumeler), max(sayisiz, default=0))
