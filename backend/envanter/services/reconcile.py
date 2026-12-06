"""Envanter mutabakatı: bir gözde okunan kodları beklenen stokla karşılaştırır.

Temel ilke (brifing §1): sistem emin olmadığı sonucu kesin stok kaydı gibi yazmaz.
Şüpheli her durum ya UNREADABLE ya da CONFLICT olur ve inceleme kuyruğuna düşer.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..models import ObservationStatus, ReviewStatus


@dataclass
class Verdict:
    status: ObservationStatus
    reason: str
    missing: list[str] = field(default_factory=list)
    unexpected: list[str] = field(default_factory=list)
    # Stoktaki adetten farklı sayılan kodlar: [{"code", "expected", "seen"}] (K-026)
    count_diff: list[dict] = field(default_factory=list)

    @property
    def review(self) -> ReviewStatus:
        needs = self.status in (ObservationStatus.CONFLICT, ObservationStatus.UNREADABLE)
        return ReviewStatus.PENDING if needs else ReviewStatus.NONE


def _diff_text(diff: list[dict]) -> str:
    return ", ".join(f"{d['code']} {d['seen']}/{d['expected']}" for d in diff)


def reconcile(
    codes: set[str],
    expected: set[str] | None,
    box_count: int | None = None,
    *,
    counts: dict[str, int] | None = None,
    quantities: dict[str, int] | None = None,
) -> Verdict:
    """
    codes:      bu taramada gözde okunan benzersiz kodlar
    expected:   gözde olması beklenen kodlar; None → bu göz için stok bilgisi yok
    box_count:  görünen koli sayısı; None → bilinmiyor (henüz koli tespit modeli yok)
    counts:     her koddan kaç koli sayıldı (KL numarası ürünü gösterir, K-026); yoksa her kod 1
    quantities: stokta her koddan kaç koli beklendiği; yoksa her kod 1
    """
    counts = {c: max(1, (counts or {}).get(c, 1)) for c in codes}
    seen = sum(counts.values())
    if expected is None:
        if codes:
            if box_count is not None and box_count > seen:
                return Verdict(
                    ObservationStatus.UNREADABLE,
                    f"{box_count} koli görüldü, {seen} kimlik okundu",
                )
            return Verdict(ObservationStatus.OBSERVED, "Okundu; bu göz için beklenen stok yok")
        if box_count == 0:
            return Verdict(ObservationStatus.EMPTY, "Göz boş")
        return Verdict(ObservationStatus.UNREADABLE, "Kimlik okunamadı")

    qty = {c: max(1, (quantities or {}).get(c, 1)) for c in expected}
    missing = sorted(expected - codes)
    unexpected = sorted(codes - expected)
    # Okunan ama stoktakinden az ya da çok sayılan kodlar (hiç okunmayanlar `missing`te).
    diff = [
        {"code": c, "expected": qty[c], "seen": counts[c]}
        for c in sorted(expected & codes)
        if counts[c] != qty[c]
    ]
    short = [d for d in diff if d["seen"] < d["expected"]]
    over = [d for d in diff if d["seen"] > d["expected"]]

    if unexpected:
        return Verdict(
            ObservationStatus.CONFLICT,
            "Beklenmeyen kod" + (" ve eksik koli" if missing or short else ""),
            missing,
            unexpected,
            diff,
        )

    if not codes:
        if box_count == 0:
            if expected:
                return Verdict(ObservationStatus.CONFLICT, "Göz boş, koli bekleniyordu", missing)
            return Verdict(ObservationStatus.EMPTY, "Göz boş (beklenen)")
        if not expected and box_count is None:
            # Kod yok, beklenen de yok, koli sayısı bilinmiyor: boş olduğuna kesin diyemeyiz.
            return Verdict(ObservationStatus.UNREADABLE, "Kod bulunamadı; boşluk doğrulanamadı")
        return Verdict(ObservationStatus.UNREADABLE, "Kimlik okunamadı", missing)

    if over:
        return Verdict(
            ObservationStatus.CONFLICT,
            "Stoktakinden fazla koli: " + _diff_text(over),
            missing,
            count_diff=diff,
        )

    if missing or short:
        what = "Beklenen koli eksik" if missing else "Adet eksik: " + _diff_text(short)
        if box_count is not None and box_count <= seen:
            return Verdict(ObservationStatus.CONFLICT, what, missing, count_diff=diff)
        return Verdict(
            ObservationStatus.UNREADABLE,
            "Bazı koliler okunamadı veya eksik" + (f" ({_diff_text(short)})" if short else ""),
            missing,
            count_diff=diff,
        )

    if box_count is not None and box_count > seen:
        return Verdict(
            ObservationStatus.CONFLICT,
            f"{box_count} koli görüldü, {seen} beklenen kod var",
        )
    return Verdict(ObservationStatus.VERIFIED, "Beklenen stokla birebir eşleşti")
