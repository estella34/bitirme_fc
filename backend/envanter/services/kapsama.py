"""Kapsama planı: robot rafın önünde dururken hangi kamera rafın hangi yüksekliğini görüyor,
hangi kat hiç görülmüyor, direk takılınca hangi yüksekliklerde durmalı.

Basit geometri: kamera rafın ön yüzüne `mesafe` kadar uzakta, yatay bakıyor. Dikey görüş açısı
`vfov` ise kamera yüksekliği h iken gördüğü bant [h − m·tan(vfov/2), h + m·tan(vfov/2)]'dir.
Etiket karenin tam kenarındaysa okunmaz: bant iki uçtan `KENAR_M` kadar daraltılır.

Direk: kameralar birlikte 0 … `mast_travel_m` kadar yükselir. Etiket bölgesini en az durakla
örtmek için açgözlü seçim yapılır (her adımda en çok yeni yükseklik örten direk konumu).
Direği süren kod henüz yok (direk takılmadı); plan şimdilik gösterilir ve tam tur ipuçlarında
kullanılır.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .layout import label_zone, rack_base

KENAR_M = 0.04  # etiket karenin kenarına bundan yakınsa okunmuş sayılmaz (etiketin yarısı)
ADIM_M = 0.01  # yükseklik ızgarası
EN_COK_DURAK = 20


@dataclass(frozen=True)
class Kamera:
    id: str
    name: str
    height_m: float
    vfov_deg: float


def bant(cam: Kamera, mesafe: float, direk: float = 0.0) -> tuple[float, float]:
    """Kameranın rafın ön yüzünde okuyabildiği yükseklik aralığı (m)."""
    yari = max(0.0, mesafe * math.tan(math.radians(cam.vfov_deg) / 2) - KENAR_M)
    h = cam.height_m + direk
    return h - yari, h + yari


def kat_araligi(rack, level: int) -> tuple[float, float]:
    lo = rack_base(rack) + (level - 1) * rack.level_height_m
    return lo, lo + rack.level_height_m


def kat_etiket_araligi(rack, level: int) -> tuple[float, float] | None:
    """Katın etiket bölgesine düşen kısmı; düşmüyorsa None (o katta etiket aranmaz)."""
    lo, hi = kat_araligi(rack, level)
    zlo, zhi = label_zone(rack)
    a, b = max(lo, zlo), min(hi, zhi)
    return (a, b) if b > a else None


def gorulen_kat(rack, cam: Kamera, mesafe: float, direk: float = 0.0) -> int | None:
    """Kameranın bu raftan gördüğü kat (tam tur ipucu için tek kat). Merceğin hizasındaki kat
    görülüyorsa o; değilse bandın en çok örttüğü kat; hiçbir katı görmüyorsa None."""
    lo, hi = bant(cam, mesafe, direk)
    h = cam.height_m + direk
    best, best_len = None, 0.0
    for level in range(1, rack.levels + 1):
        z = kat_etiket_araligi(rack, level)
        if z is None:
            continue
        ust = min(hi, z[1]) - max(lo, z[0])
        if ust <= 0:
            continue
        a, b = kat_araligi(rack, level)
        if a <= h < b:
            return level
        if ust > best_len:
            best, best_len = level, ust
    return best


def _izgara(lo: float, hi: float) -> np.ndarray:
    n = max(1, round((hi - lo) / ADIM_M))
    return lo + (np.arange(n) + 0.5) * (hi - lo) / n


def _ortulen(z: np.ndarray, kameralar: list[Kamera], mesafe: float, direk: float) -> np.ndarray:
    out = np.zeros(len(z), dtype=bool)
    for cam in kameralar:
        lo, hi = bant(cam, mesafe, direk)
        out |= (z >= lo) & (z <= hi)
    return out


def direk_duraklari(
    zlo: float, zhi: float, kameralar: list[Kamera], mesafe: float, boy: float
) -> list[float]:
    """Etiket bölgesini örtmek için direk yükseklikleri (m, artan). Direk yoksa [0]."""
    if not kameralar or zhi <= zlo:
        return []
    if boy <= 0:
        return [0.0]
    z = _izgara(zlo, zhi)
    adaylar = np.round(np.arange(0.0, boy + 1e-9, ADIM_M * 2), 3)
    maskeler = [_ortulen(z, kameralar, mesafe, float(m)) for m in adaylar]
    kalan = np.ones(len(z), dtype=bool)
    secilen: list[float] = []
    while kalan.any() and len(secilen) < EN_COK_DURAK:
        kazanc = [int((mk & kalan).sum()) for mk in maskeler]
        i = int(np.argmax(kazanc))  # eşitlikte en alçak konum
        if kazanc[i] == 0:
            break
        secilen.append(float(adaylar[i]))
        kalan &= ~maskeler[i]
    return sorted(secilen) or [0.0]


def _bosluklar(z: np.ndarray, ortulu: np.ndarray) -> list[list[float]]:
    out: list[list[float]] = []
    start = None
    for i, ok in enumerate(ortulu):
        if not ok and start is None:
            start = i
        if (ok or i == len(z) - 1) and start is not None:
            end = i if ok else i + 1
            out.append([round(z[start] - ADIM_M / 2, 2), round(z[end - 1] + ADIM_M / 2, 2)])
            start = None
    return out


def raf_kapsama(rack, kameralar: list[Kamera], mesafe: float, boy: float) -> dict:
    """Bir rafın kapsama özeti: etiket bölgesi, direk durakları, kat kat kim görüyor, boşluklar."""
    zlo, zhi = label_zone(rack)
    duraklar = direk_duraklari(zlo, zhi, kameralar, mesafe, boy)
    z = _izgara(zlo, zhi) if zhi > zlo else np.zeros(0)
    ortulu = np.zeros(len(z), dtype=bool)
    for m in duraklar:
        ortulu |= _ortulen(z, kameralar, mesafe, m)

    katlar = []
    for level in range(1, rack.levels + 1):
        a, b = kat_araligi(rack, level)
        ez = kat_etiket_araligi(rack, level)
        if ez is None:
            katlar.append(
                {"level": level, "lo": round(a, 3), "hi": round(b, 3), "state": "etiketsiz"}
            )
            continue
        sec = (z >= ez[0]) & (z <= ez[1])
        oran = float(ortulu[sec].mean()) if sec.any() else 0.0
        gorenler = []
        for m in duraklar:
            for cam in kameralar:
                lo, hi = bant(cam, mesafe, m)
                if min(hi, ez[1]) - max(lo, ez[0]) > 0:
                    gorenler.append({"camera": cam.id, "mast_m": m})
        katlar.append(
            {
                "level": level,
                "lo": round(a, 3),
                "hi": round(b, 3),
                "covered": round(oran, 3),
                "state": "tam" if oran >= 0.999 else "kismi" if oran > 0 else "yok",
                "seen_by": gorenler,
            }
        )
    durak_listesi = []
    for m in duraklar:
        okunan = sorted(
            {lv for cam in kameralar if (lv := gorulen_kat(rack, cam, mesafe, m)) is not None}
        )
        durak_listesi.append({"mast_m": m, "levels": okunan})
    return {
        "rack_id": rack.id,
        "code": rack.code,
        "zone": [round(zlo, 3), round(zhi, 3)],
        "mast_stops": durak_listesi,
        "levels": katlar,
        "gaps": _bosluklar(z, ortulu),
    }


def tarama_kameralari() -> tuple[str, list[Kamera], dict[str, int]]:
    """(tarama yanı, o yana bakan etkin kameralar, yan başına kamera sayısı). Robot rafa
    kameraların çoğunun baktığı yanını döner (eşitlikte sol)."""
    from .settings_store import store

    nodes = [n for n in store.cameras.nodes if n.enabled]
    sayim = {s: sum(n.side == s for n in nodes) for s in ("left", "right")}
    side = "right" if sayim["right"] > sayim["left"] else "left"
    cams = [Kamera(n.id, n.name, n.height_mm / 1000, n.vfov_deg) for n in nodes if n.side == side]
    return side, cams, sayim


def depo_kapsama(racks) -> dict:
    """Bütün raflar için kapsama (API ve arayüz)."""
    from .settings_store import store

    side, cams, sayim = tarama_kameralari()
    mesafe = store.scan.rack_distance_m
    boy = store.robot.mast_travel_m
    return {
        "side": side,
        "sides": sayim,
        "distance_m": mesafe,
        "mast_travel_m": boy,
        "cameras": [
            {
                "id": c.id,
                "name": c.name,
                "height_m": c.height_m,
                "vfov_deg": c.vfov_deg,
                "band": [round(max(0.0, v), 3) for v in bant(c, mesafe)],  # yerin altı yok
            }
            for c in cams
        ],
        "racks": [raf_kapsama(r, cams, mesafe, boy) for r in racks],
    }
