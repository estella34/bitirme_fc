"""Dışa / içe aktarılan veri biçimleri (CSV): tek tanım, arayüz ve belge buradan beslenir.

Depo yönetim sistemleri (WMS) arasında yaygın yaklaşım: lokasyon (bin) bazlı düz CSV, bir başlık
satırı, makinenin okuyacağı sabit İngilizce sütun adları (location_code, sku/code, quantity) ve
durumlar için sabit kodlar. İnsan için Türkçe açıklama bu tanımlardadır; dosyanın içi otomasyon
için değişmez kalır. Ayrıntı ve örnekler: docs/VERI_BICIMLERI.md.

Biçimler:
  stok         Beklenen stok (WMS → DepoGöz, içe ve dışa). Taramanın neyi araması gerektiği.
  goz_durumu   Her gözün son tarama sonucu (DepoGöz → WMS/ERP, dışa).
  sayim_farki  Sayım farkları, "cycle count variance" (DepoGöz → WMS, dışa): beklenen ve sayılan
               adet, fark. WMS'te düzeltme kaydına dönüştürülür.
  tarama       Tek bir taramanın göz sonuçları (dışa; /api/scans/{id}/export.csv).
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import ExpectedItem, Location, Observation, Rack
from .inventory import iso


@dataclass(frozen=True)
class Sutun:
    ad: str
    aciklama: str
    zorunlu: bool = False
    ornek: str = ""


@dataclass(frozen=True)
class Bicim:
    ad: str
    baslik: str
    amac: str
    yon: str  # "içe ve dışa" | "dışa"
    sutunlar: tuple[Sutun, ...]
    adres: str  # indirme adresi (warehouse_id eklenir)
    notlar: tuple[str, ...] = field(default_factory=tuple)

    def sozluk(self) -> dict:
        d = asdict(self)
        d["sutunlar"] = [asdict(s) for s in self.sutunlar]
        return d


DURUM_KODLARI = {
    "verified": "doğrulandı: okunan koliler stok kaydıyla aynı",
    "conflict": "çelişki: eksik ya da fazla koli var",
    "unreadable": "okunamadı: görüntüde kod çözülemedi",
    "empty": "boş: gözde koli görülmedi",
    "observed": "stok bilgisi yok: kod okundu ama beklenen stok kaydı yok",
    "pending": "taranmadı",
}

BICIMLER: dict[str, Bicim] = {
    "stok": Bicim(
        ad="stok",
        baslik="Beklenen stok",
        amac="WMS'teki lokasyon bazlı stok listesi. Robot her gözde bu kolileri arar; okunanlar bununla karşılaştırılır.",
        yon="içe ve dışa",
        sutunlar=(
            Sutun(
                "location_code",
                "Göz (lokasyon) adresi; Ayarlar → Depo düzeni'ndeki kodla aynı",
                True,
                "A01-2-3",
            ),
            Sutun("code", "Koli etiketindeki kod (SKU, LPN ya da barkod)", True, "KOLI-000123"),
            Sutun("quantity", "Adet; yoksa 1", False, "1"),
            Sutun("description", "Ürün açıklaması", False, "Vida M6 kutu"),
        ),
        adres="/api/export/stok.csv",
        notlar=(
            "İçe aktarırken başlıkların yaygın WMS karşılıkları da tanınır: location / bin / loc → location_code, "
            "sku / barcode / item / lpn → code, qty / adet → quantity.",
            "Ayraç ; ya da , olabilir (otomatik bulunur); dosya UTF-8 olmalı (Excel'de “CSV UTF-8”).",
            "Aynı göz + kod iki kez yazılırsa bir kez sayılır.",
        ),
    ),
    "goz_durumu": Bicim(
        ad="goz_durumu",
        baslik="Göz durumu",
        amac="Her gözün son tarama sonucu. WMS/ERP'ye ya da rapora aktarmak için; durumlar sabit kodlardır.",
        yon="dışa",
        sutunlar=(
            Sutun("location_code", "Göz adresi", True, "A01-2-3"),
            Sutun("rack", "Raf kodu", True, "A01"),
            Sutun("level", "Kat (1 = en alt)", True, "2"),
            Sutun("position", "Raf içindeki sıra", True, "3"),
            Sutun("status", "Durum kodu: " + ", ".join(DURUM_KODLARI), True, "conflict"),
            Sutun("expected_count", "Beklenen koli sayısı", True, "2"),
            Sutun("read_count", "Okunan koli kodu sayısı", True, "1"),
            Sutun("missing", "Bulunamayan kodlar (| ile ayrılmış)", False, "KOLI-000124"),
            Sutun("unexpected", "Beklenmeyen kodlar (| ile ayrılmış)", False, ""),
            Sutun(
                "review_status", "İnceleme: none, pending, approved, corrected", False, "pending"
            ),
            Sutun("scan_id", "Sonucu üreten tarama", False, "S-20261123-0001"),
            Sutun(
                "updated_at", "Sonucun zamanı (ISO 8601, UTC)", False, "2026-11-23T10:15:00+00:00"
            ),
        ),
        adres="/api/export/goz_durumu.csv",
    ),
    "sayim_farki": Bicim(
        ad="sayim_farki",
        baslik="Sayım farkları",
        amac="Beklenen ve sayılan adet, fark (WMS'teki “cycle count variance”). Yalnız farkı olan satırlar; WMS'te düzeltme kaydına çevrilir.",
        yon="dışa",
        sutunlar=(
            Sutun("location_code", "Göz adresi", True, "A01-2-3"),
            Sutun("code", "Koli kodu", True, "KOLI-000124"),
            Sutun("expected_qty", "Stok kaydındaki adet (beklenmeyen kolide 0)", True, "1"),
            Sutun("counted_qty", "Robotun saydığı (etiket okunduysa 1)", True, "0"),
            Sutun("variance", "counted_qty − expected_qty", True, "-1"),
            Sutun(
                "result",
                "missing (eksik), unexpected (fazla), unreadable (göz okunamadı)",
                True,
                "missing",
            ),
            Sutun("review_status", "İnceleme durumu", False, "pending"),
            Sutun("scan_id", "Sonucu üreten tarama", False, "S-20261123-0001"),
        ),
        adres="/api/export/sayim_farki.csv",
        notlar=(
            "Okunamayan gözlerdeki koliler ayrı satırda result=unreadable ile gelir; sayılamadıkları için counted_qty boştur.",
        ),
    ),
    "tarama": Bicim(
        ad="tarama",
        baslik="Tarama sonucu",
        amac="Tek bir taramanın göz sonuçları (Taramalar sayfasından indirilir).",
        yon="dışa",
        sutunlar=(
            Sutun("location_code", "Göz adresi", True),
            Sutun("status", "Durum kodu", True),
            Sutun("codes", "Okunan kodlar", False),
        ),
        adres="/api/scans/{scan_id}/export.csv",
    ),
}

# İçe aktarmada tanınan başlık karşılıkları (WMS dışa aktarımlarında sık görülen adlar).
BASLIK_KARSILIK = {
    "location_code": {
        "location_code",
        "location",
        "loc",
        "bin",
        "bin_code",
        "lokasyon",
        "adres",
        "goz",
        "göz",
        "slot",
    },
    "code": {
        "code",
        "sku",
        "barcode",
        "barkod",
        "item",
        "item_code",
        "lpn",
        "koli",
        "koli_kodu",
        "urun_kodu",
        "ürün_kodu",
    },
    "quantity": {"quantity", "qty", "adet", "miktar", "count"},
    "description": {
        "description",
        "desc",
        "aciklama",
        "açıklama",
        "urun",
        "ürün",
        "product",
        "name",
    },
}


def baslik_cevir(ad: str | None) -> str | None:
    """Dosyadaki başlığı biçimdeki sütun adına çevirir (bilinmiyorsa olduğu gibi)."""
    if ad is None:
        return None
    a = ad.strip().lower().replace(" ", "_").replace("-", "_")
    for hedef, adlar in BASLIK_KARSILIK.items():
        if a in adlar:
            return hedef
    return a


def csv_yaz(sutunlar: Iterable[str], satirlar: Iterable[Iterable[object]], ayrac: str = ";") -> str:
    """Excel'in Türkçe ayarında açılabilir CSV (UTF-8 BOM, varsayılan ayraç ;)."""
    buf = io.StringIO()
    buf.write("﻿")
    w = csv.writer(buf, delimiter=ayrac, lineterminator="\r\n")
    w.writerow(list(sutunlar))
    for r in satirlar:
        w.writerow(["" if v is None else v for v in r])
    return buf.getvalue()


def _gozler(session: Session, warehouse_id: int):
    return session.execute(
        select(Location, Rack, Observation)
        .join(Rack, Location.rack_id == Rack.id)
        .outerjoin(Observation, Location.last_observation_id == Observation.id)
        .where(Rack.warehouse_id == warehouse_id)
        .order_by(Location.code)
    ).all()


def _beklenen(session: Session, warehouse_id: int) -> dict[int, list[ExpectedItem]]:
    out: dict[int, list[ExpectedItem]] = {}
    rows = session.scalars(
        select(ExpectedItem).join(Location).join(Rack).where(Rack.warehouse_id == warehouse_id)
    )
    for it in rows:
        out.setdefault(it.location_id, []).append(it)
    return out


def satirlar(session: Session, warehouse_id: int, ad: str) -> tuple[list[str], list[list[object]]]:
    """Biçimin sütunları ve satırları."""
    bicim = BICIMLER[ad]
    sutunlar = [s.ad for s in bicim.sutunlar]
    beklenen = _beklenen(session, warehouse_id)
    out: list[list[object]] = []
    if ad == "stok":
        for loc, _rack, _obs in _gozler(session, warehouse_id):
            for it in sorted(beklenen.get(loc.id, []), key=lambda i: i.code):
                out.append([loc.code, it.code, it.quantity, it.description or ""])
    elif ad == "goz_durumu":
        for loc, rack, obs in _gozler(session, warehouse_id):
            exp = beklenen.get(loc.id, [])
            out.append(
                [
                    loc.code,
                    rack.code,
                    loc.level,
                    loc.position,
                    obs.status if obs else "pending",
                    len(exp),
                    len(obs.codes or []) if obs else 0,
                    "|".join(obs.missing or []) if obs else "",
                    "|".join(obs.unexpected or []) if obs else "",
                    obs.review_status if obs else "",
                    obs.scan_id if obs else "",
                    iso(obs.updated_at) if obs else "",
                ]
            )
    elif ad == "sayim_farki":
        for loc, _rack, obs in _gozler(session, warehouse_id):
            if obs is None:
                continue
            adet = {it.code: it.quantity for it in beklenen.get(loc.id, [])}
            inc = obs.review_status
            if obs.status == "unreadable":
                for code, q in sorted(adet.items()):
                    out.append([loc.code, code, q, "", "", "unreadable", inc, obs.scan_id])
                continue
            for code in sorted(obs.missing or []):
                q = adet.get(code, 1)
                out.append([loc.code, code, q, 0, -q, "missing", inc, obs.scan_id])
            for code in sorted(obs.unexpected or []):
                out.append([loc.code, code, 0, 1, 1, "unexpected", inc, obs.scan_id])
    else:
        raise KeyError(ad)
    return sutunlar, out
