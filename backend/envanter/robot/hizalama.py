"""Depo düzeni ile LiDAR haritası arasındaki dönüşüm.

Raflar depo düzeninde kendi ekseninde tanımlıdır (köşesi sıfır, x doğu, y kuzey). LiDAR haritası ise
robotun haritalamaya başladığı yere göredir. İkisi bir dönme ve kaydırmayla bağlanır (ölçek yok):

    harita = R(yaw) · depo + (x, y)

Bu üçlü (`x`, `y`, `yaw`) haritanın `bilgi.json`'unda `depo` alanında, hangi depoya ait olduğuyla
birlikte saklanır. Operatör arayüzde iki raf köşesinin haritadaki yerini gösterir; dönüşüm bu iki
noktadan bulunur (`two_point`).
"""

from __future__ import annotations

import math

import numpy as np

from .kinematics import wrap_angle

Transform = tuple[float, float, float]  # (x, y, yaw): depo → harita


def to_map(t: Transform, x: float, y: float) -> tuple[float, float]:
    c, s = math.cos(t[2]), math.sin(t[2])
    return t[0] + c * x - s * y, t[1] + s * x + c * y


def to_depo(t: Transform, x: float, y: float) -> tuple[float, float]:
    c, s = math.cos(t[2]), math.sin(t[2])
    dx, dy = x - t[0], y - t[1]
    return c * dx + s * dy, -s * dx + c * dy


def pose_to_map(t: Transform, pose) -> tuple[float, float, float]:
    return (*to_map(t, pose[0], pose[1]), wrap_angle(pose[2] + t[2]))


def pose_to_depo(t: Transform, pose) -> tuple[float, float, float]:
    return (*to_depo(t, pose[0], pose[1]), wrap_angle(pose[2] - t[2]))


def two_point(depo_a, depo_b, map_a, map_b) -> tuple[Transform, float]:
    """İki noktanın depo ve harita konumlarından dönüşüm ve ölçek oranı (harita / depo).

    Oran 1'den uzaksa depo düzenindeki ölçüler ya da gösterilen noktalar yanlıştır. Dönüşüm
    iki noktanın ortası tam oturacak şekilde seçilir (ölçek hatası iki uca paylaştırılır)."""
    dax, day = depo_b[0] - depo_a[0], depo_b[1] - depo_a[1]
    max_, may = map_b[0] - map_a[0], map_b[1] - map_a[1]
    ld, lm = math.hypot(dax, day), math.hypot(max_, may)
    if ld < 0.2 or lm < 0.2:
        raise ValueError("İki nokta birbirine çok yakın (en az 20 cm ayrı olmalı)")
    yaw = wrap_angle(math.atan2(may, max_) - math.atan2(day, dax))
    cd = ((depo_a[0] + depo_b[0]) / 2, (depo_a[1] + depo_b[1]) / 2)
    cm = ((map_a[0] + map_b[0]) / 2, (map_a[1] + map_b[1]) / 2)
    c, s = math.cos(yaw), math.sin(yaw)
    x = cm[0] - (c * cd[0] - s * cd[1])
    y = cm[1] - (s * cd[0] + c * cd[1])
    return (x, y, yaw), lm / ld


def parse(info: dict, warehouse_id: int | None) -> Transform | None:
    """Haritanın bu depoya ait dönüşümü (yoksa ya da başka depoya aitse None)."""
    d = info.get("depo")
    if not d or warehouse_id is None or d.get("warehouse_id") != warehouse_id:
        return None
    return (float(d["x"]), float(d["y"]), float(d["yaw"]))


def box_mask(shape, origin, cell: float, boxes, margin: float) -> np.ndarray:
    """Raf kutularını ızgaraya işler (satır 0 en küçük y). Her kutu (ön sol köşe x, y, yön, boy,
    derinlik): ön yüz yerel y = 0, gövde +y tarafında. Kutu her yönden `margin` büyütülür."""
    h, w = shape
    out = np.zeros((h, w), dtype=bool)
    m = margin
    for ox, oy, yaw, length, depth in boxes:
        c, s = math.cos(yaw), math.sin(yaw)
        corners = np.array([(lx, ly) for lx in (-m, length + m) for ly in (-m, depth + m)])
        wx = ox + c * corners[:, 0] - s * corners[:, 1]
        wy = oy + s * corners[:, 0] + c * corners[:, 1]
        c0 = max(0, int((wx.min() - origin[0]) // cell))
        c1 = min(w, int((wx.max() - origin[0]) // cell) + 1)
        r0 = max(0, int((wy.min() - origin[1]) // cell))
        r1 = min(h, int((wy.max() - origin[1]) // cell) + 1)
        if c0 >= c1 or r0 >= r1:
            continue
        xs = origin[0] + (np.arange(c0, c1) + 0.5) * cell - ox
        ys = origin[1] + (np.arange(r0, r1) + 0.5) * cell - oy
        dx, dy = np.meshgrid(xs, ys)
        lx, ly = c * dx + s * dy, -s * dx + c * dy
        inside = (lx >= -m) & (lx <= length + m) & (ly >= -m) & (ly <= depth + m)
        out[r0:r1, c0:c1] |= inside
    return out
