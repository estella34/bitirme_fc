"""Okunan kodu raf gözüne bağlama.

Robot bir kare çektiğinde içindeki koli kodlarının *hangi göze* ait olduğu bilinmelidir.
Üç kaynak vardır, güvenilirlik sırasıyla:

  1. Açık bilgi: görev, kameranın hangi göze baktığını zaten biliyor (konuma dayalı tur,
     elle "bu göze işle").
  2. Raf adres etiketi: gerçek depolarda her gözün kirişinde adres etiketi bulunur. Aynı
     karede okunan adres etiketi, üstündeki kolileri o göze bağlar. Robotun konumunu bilmesi
     gerekmez ve yanlış göze konmuş koliyi de yakalar.
  3. Stok listesi: kod, stok kaydında yazdığı göze bağlanır. Etiket yokken de çalışır ama
     kolinin kayıtlı yerinde durduğunu varsayar; başka göze taşınmış koliyi yakalayamaz. Bu
     yüzden böyle bağlanan okuma göze "okundu" olarak işlenir, "doğrulandı" olamaz
     (inventory._update_observation). Aynı ürün birden çok gözde kayıtlıysa tahmin yapılmaz:
     aynı karedeki öteki kodlar o gözlerden birini gösteriyorsa ona, yoksa konumsuz kalır.

Koli kodu biçimine (Ayarlar → Tarama; varsayılan "KL-" ve rakamlar) uymayan kodlar (kargo barkodu, üretici
barkodu, başka QR) koli sayılmaz: göze "yok sayıldı" diye ayrı işlenir, stokla karşılaştırılmaz.

Robotun depodaki yeri güvenilirse (kayıtlı haritada konum, simülasyon) bunların önüne izdüşüm
geçer (`associate_by_view`): her kod görüntüdeki yerinden rafın ön yüzüne izdüşürülür ve düştüğü
göze yazılır (services/izdusum.py). Böylece komşu gözün kareye giren kolisi kendi gözüne gider ve
aynı koli iki karede görülse bile raf yüzünde aynı noktaya düştüğü için bir kez sayılır.

Hiçbiri sonuç vermezse okuma "konumsuz" kalır: görüntü ve kodlar saklanır, stok kaydına
kesin bilgi olarak yazılmaz (brifing §1 ilkesi).
"""

from __future__ import annotations

import re
from collections import Counter
from functools import lru_cache

from sqlalchemy import select

from ..db import SessionLocal
from ..models import ExpectedItem, Location, Rack
from .decoder import DecodedCode
from .inventory import Assignment
from .izdusum import Gorus, RafYuzu, izdusur, merkez


def _center(code: DecodedCode) -> tuple[float, float]:
    xs = [p[0] for p in code.polygon]
    ys = [p[1] for p in code.polygon]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def split_labels(
    codes: list[DecodedCode], warehouse_id: int, prefix: str = ""
) -> tuple[list[tuple[DecodedCode, str]], list[DecodedCode]]:
    """Kodları (adres etiketleri, koli kodları) olarak ayırır. Adres etiketi: öneki atılınca
    bu depodaki bir gözün koduna eşit olan metin."""
    if not codes:
        return [], []
    stripped = {}
    for c in codes:
        text = c.text.strip()
        if prefix and not text.startswith(prefix):
            continue
        stripped[id(c)] = text[len(prefix) :]
    known: set[str] = set()
    if stripped:
        with SessionLocal() as session:
            known = set(
                session.scalars(
                    select(Location.code)
                    .join(Rack, Location.rack_id == Rack.id)
                    .where(
                        Rack.warehouse_id == warehouse_id, Location.code.in_(set(stripped.values()))
                    )
                )
            )
    labels, items = [], []
    for c in codes:
        loc = stripped.get(id(c))
        if loc in known:
            labels.append((c, loc))
        else:
            items.append(c)
    return labels, items


def _by_labels(labels: list[tuple[DecodedCode, str]], items: list[DecodedCode]) -> list[Assignment]:
    """Her koliyi, altındaki (oturduğu kirişteki) en yakın adres etiketine bağlar."""
    centers = [(_center(lab), lab, loc) for lab, loc in labels]
    groups: dict[str, Assignment] = {loc: Assignment(loc, [], label=lab) for lab, loc in labels}
    for item in items:
        ix, iy = _center(item)
        below = [c for c in centers if c[0][1] >= iy]  # görüntüde y aşağı doğru artar
        pool = below or centers
        _, _, loc = min(pool, key=lambda c: (abs(c[0][0] - ix), abs(c[0][1] - iy)))
        groups[loc].codes.append(item)
    for g in groups.values():
        g.source = "label"
    return list(groups.values())


def _by_stock(items: list[DecodedCode], warehouse_id: int) -> list[Assignment]:
    if not items:
        return []
    homes = stock_homes(warehouse_id, {c.text for c in items})
    groups: dict[str, Assignment] = {}
    unknown: list[DecodedCode] = []
    ambiguous: list[DecodedCode] = []
    for c in items:
        where = homes.get(c.text, set())
        if not where:
            unknown.append(c)
        elif len(where) > 1:
            ambiguous.append(c)
        else:
            loc = next(iter(where))
            groups.setdefault(loc, Assignment(loc, [], source="stock")).codes.append(c)
    unplaced: list[DecodedCode] = []
    for c in ambiguous:
        # Aynı ürün birden çok gözde kayıtlı: hangisinin önünde olduğumuzu ancak karedeki öteki
        # kodlar gösterebilir. Tek bir aday kalıyorsa ona, yoksa konumsuz (tahmin yok).
        here = homes[c.text] & groups.keys()
        if len(here) == 1:
            groups[next(iter(here))].codes.append(c)
        else:
            unplaced.append(c)
    if unknown:
        if groups:
            # Kayıtsız kod, karedeki kolilerin çoğunun bulunduğu göze yazılır: orada
            # "beklenmeyen koli" olarak çelişki üretir ve incelemeye düşer.
            votes = Counter({loc: len(a.codes) for loc, a in groups.items()})
            groups[votes.most_common(1)[0][0]].codes.extend(unknown)
        else:
            unplaced.extend(unknown)
    out = list(groups.values())
    if unplaced:
        out.append(Assignment(None, unplaced))
    return out


def stock_homes(warehouse_id: int, codes: set[str]) -> dict[str, set[str]]:
    """Her kodun stok listesinde kayıtlı olduğu gözler (aynı ürün birden çok gözde olabilir)."""
    if not codes:
        return {}
    with SessionLocal() as session:
        rows = session.execute(
            select(ExpectedItem.code, Location.code)
            .join(Location, ExpectedItem.location_id == Location.id)
            .join(Rack, Location.rack_id == Rack.id)
            .where(Rack.warehouse_id == warehouse_id, ExpectedItem.code.in_(codes))
        ).all()
    out: dict[str, set[str]] = {}
    for code, loc in rows:
        out.setdefault(code, set()).add(loc)
    return out


def raf_yuzleri(warehouse_id: int) -> list[RafYuzu]:
    with SessionLocal() as session:
        racks = session.scalars(select(Rack).where(Rack.warehouse_id == warehouse_id)).all()
        return [RafYuzu.from_rack(r) for r in racks]


def associate_by_view(
    codes: list[DecodedCode],
    view: Gorus,
    *,
    warehouse_id: int,
    prefix: str = "",
    item_pattern: str | None = None,
    depth_m: float = 0.0,
    main: str | None = None,
    box_count: int | None = None,
    racks: list[RafYuzu] | None = None,
) -> list[Assignment]:
    """Kodları görüntüdeki yerlerine göre gözlere dağıtır (izdüşüm).

    main  karenin asıl gözü (görevin bildirdiği; yoksa görüntünün ortasının düştüğü göz). Hiç
          kod okunmasa da bu göz için atama döner: gözün "okunamadı" ya da "eksik" olduğu da
          bir sonuçtur. Görünen koli sayısı (`box_count`) bu göze yazılır.
    Hiçbir rafa düşmeyen koli kodu konumsuz kalır (raf dışında, ör. duvardaki bir kod).
    """
    racks = raf_yuzleri(warehouse_id) if racks is None else racks
    labels, items = split_labels(codes, warehouse_id, prefix)
    kept, ignored = split_items(items, item_pattern)
    if main is None:
        center = izdusur(view, view.width / 2, view.height / 2, racks, depth_m=depth_m)
        main = center.location if center else None
    groups: dict[str | None, Assignment] = {}

    def group(loc: str | None) -> Assignment:
        if loc not in groups:
            groups[loc] = Assignment(loc, [], source="pose" if loc else None)
        return groups[loc]

    if main is not None:
        group(main).box_count = box_count
    for c in kept + ignored:
        n = izdusur(view, *merkez(c.polygon), racks, depth_m=depth_m)
        a = group(n.location if n else None)
        (a.codes if c in kept else a.ignored).append(c)
        if n is not None:
            a.points[id(c)] = (round(n.along, 3), round(n.height, 3))
    for lab, loc in labels:
        # Adres etiketi kanıt olarak kendi gözüne (o göz karede yoksa düştüğü göze) yazılır.
        n = izdusur(view, *merkez(lab.polygon), racks, depth_m=depth_m)
        a = groups.get(loc) or (groups.get(n.location) if n else None)
        if a is not None and a.label is None:
            a.label = lab
    return [a for a in groups.values() if a.location_code or a.codes or a.ignored]


@lru_cache(maxsize=8)
def _compiled(pattern: str) -> re.Pattern | None:
    return re.compile(pattern) if pattern else None


def is_item_code(text: str, pattern: str | None) -> bool:
    """Kod koli kodu biçimine uyuyor mu? (Kodun tamamı; boş biçim: her kod uyar.)"""
    rx = _compiled(pattern or "")
    return rx is None or rx.fullmatch(text.strip()) is not None


def split_items(
    codes: list[DecodedCode], pattern: str | None
) -> tuple[list[DecodedCode], list[DecodedCode]]:
    """(koli kodları, yok sayılanlar)."""
    kept = [c for c in codes if is_item_code(c.text, pattern)]
    return kept, [c for c in codes if not is_item_code(c.text, pattern)]


def associate(
    codes: list[DecodedCode],
    *,
    warehouse_id: int,
    mode: str = "auto",
    prefix: str = "",
    explicit: str | None = None,
    box_count: int | None = None,
    item_pattern: str | None = None,
) -> list[Assignment]:
    """Bir karedeki kodları gözlere dağıtır. Boş liste: işlenecek bir şey yok.
    `item_pattern`a uymayan kodlar her atamanın `ignored` listesine gider."""
    labels, items = split_labels(codes, warehouse_id, prefix)
    kept, ignored = split_items(items, item_pattern)
    if explicit:
        label = next((lab for lab, loc in labels if loc == explicit), None)
        return [
            Assignment(
                explicit, kept, label=label, box_count=box_count, source="explicit", ignored=ignored
            )
        ]
    if labels and mode in ("auto", "labels"):
        # Yok sayılan kod da konumuna göre üstündeki etiketin gözüne yazılır (kanıt olarak).
        out = _by_labels(labels, items)
        for a in out:
            a.codes, a.ignored = split_items(a.codes, item_pattern)
        if box_count is not None and len(out) == 1:
            out[0].box_count = box_count
        return out
    out = _by_stock(kept, warehouse_id) if mode in ("auto", "stock") else []
    if mode not in ("auto", "stock") and kept:
        out = [Assignment(None, kept)]
    if ignored:
        placed = [a for a in out if a.location_code]
        if len(out) == 1 and placed:
            placed[0].ignored = ignored
        else:
            out.append(Assignment(None, [], ignored=ignored))
    return out
