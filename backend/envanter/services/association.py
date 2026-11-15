"""Okunan kodu raf gözüne bağlama.

Robot bir kare çektiğinde içindeki koli kodlarının *hangi göze* ait olduğu bilinmelidir.
Üç kaynak vardır, güvenilirlik sırasıyla:

  1. Açık bilgi: görev, kameranın hangi göze baktığını zaten biliyor (konuma dayalı tur,
     elle "bu göze işle").
  2. Raf adres etiketi: gerçek depolarda her gözün kirişinde adres etiketi bulunur. Aynı
     karede okunan adres etiketi, üstündeki kolileri o göze bağlar. Robotun konumunu bilmesi
     gerekmez ve yanlış göze konmuş koliyi de yakalar.
  3. Stok listesi: kod, stok kaydında yazdığı göze bağlanır. Etiket yokken de çalışır ama
     kolinin kayıtlı yerinde durduğunu varsayar; başka göze taşınmış koliyi yakalayamaz.

Hiçbiri sonuç vermezse okuma "konumsuz" kalır: görüntü ve kodlar saklanır, stok kaydına
kesin bilgi olarak yazılmaz (brifing §1 ilkesi).
"""

from __future__ import annotations

from collections import Counter

from sqlalchemy import select

from ..db import SessionLocal
from ..models import ExpectedItem, Location, Rack
from .decoder import DecodedCode
from .inventory import Assignment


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
    return list(groups.values())


def _by_stock(items: list[DecodedCode], warehouse_id: int) -> list[Assignment]:
    if not items:
        return []
    with SessionLocal() as session:
        home = dict(
            session.execute(
                select(ExpectedItem.code, Location.code)
                .join(Location, ExpectedItem.location_id == Location.id)
                .join(Rack, Location.rack_id == Rack.id)
                .where(
                    Rack.warehouse_id == warehouse_id,
                    ExpectedItem.code.in_({c.text for c in items}),
                )
            ).all()
        )
    groups: dict[str, Assignment] = {}
    unknown: list[DecodedCode] = []
    for c in items:
        loc = home.get(c.text)
        if loc is None:
            unknown.append(c)
        else:
            groups.setdefault(loc, Assignment(loc, [])).codes.append(c)
    if unknown:
        if groups:
            # Kayıtsız kod, karedeki kolilerin çoğunun bulunduğu göze yazılır: orada
            # "beklenmeyen koli" olarak çelişki üretir ve incelemeye düşer.
            votes = Counter({loc: len(a.codes) for loc, a in groups.items()})
            groups[votes.most_common(1)[0][0]].codes.extend(unknown)
        else:
            return [Assignment(None, unknown)]
    return list(groups.values())


def associate(
    codes: list[DecodedCode],
    *,
    warehouse_id: int,
    mode: str = "auto",
    prefix: str = "",
    explicit: str | None = None,
    box_count: int | None = None,
) -> list[Assignment]:
    """Bir karedeki kodları gözlere dağıtır. Boş liste: işlenecek bir şey yok."""
    labels, items = split_labels(codes, warehouse_id, prefix)
    if explicit:
        label = next((lab for lab, loc in labels if loc == explicit), None)
        return [Assignment(explicit, items, label=label, box_count=box_count)]
    if labels and mode in ("auto", "labels"):
        out = _by_labels(labels, items)
        if box_count is not None and len(out) == 1:
            out[0].box_count = box_count
        return out
    if mode in ("auto", "stock"):
        return _by_stock(items, warehouse_id)
    return [Assignment(None, items)] if items else []
