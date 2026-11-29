"""Okunacak kod türleri (K-022): tür listesi verilince yalnız o türler okunur."""

import io

import numpy as np
import pytest
import zxingcpp
from PIL import Image

from envanter.services.decoder import decode_image, quick_texts
from envanter.services.settings_store import BARCODE_FORMATS, store

KOLI = "86901234567890"  # bizim Code 128 etiketimiz (14 hane)
URETICI = "8690000123452"  # kolinin üstündeki üretici barkodu (EAN-13)


def _kod(text: str, fmt, scale: int = 3) -> Image.Image:
    img = zxingcpp.create_barcode(text, fmt).to_image(scale=scale)
    return Image.fromarray(np.asarray(img)).convert("RGB")


def _koli_yuzu() -> Image.Image:
    """Bir koli yüzü: üstte bizim Code 128 etiketimiz, altta üreticinin EAN-13'ü, yanda bir QR."""
    canvas = Image.new("RGB", (1400, 900), "white")
    canvas.paste(_kod(KOLI, zxingcpp.BarcodeFormat.Code128), (150, 100))
    canvas.paste(_kod(URETICI, zxingcpp.BarcodeFormat.EAN13), (150, 500))
    canvas.paste(_kod("A01-2-3", zxingcpp.BarcodeFormat.QRCode, scale=6), (1000, 450))
    return canvas


def _metinler(out) -> set[str]:
    return {c.text for c in out.codes}


def test_bos_liste_butun_turleri_okur():
    out = decode_image(_koli_yuzu())
    assert _metinler(out) == {KOLI, URETICI, "A01-2-3"}
    assert decode_image(_koli_yuzu(), formats=[]).codes == decode_image(_koli_yuzu(), formats=None).codes


def test_yalniz_code128_uretici_barkodunu_ve_qr_yi_gormez():
    out = decode_image(_koli_yuzu(), formats=["Code128"])
    assert _metinler(out) == {KOLI}
    assert "128" in out.codes[0].symbology


def test_adres_etiketi_turu_de_acilabilir():
    out = decode_image(_koli_yuzu(), formats=["Code128", "QRCode"])
    assert _metinler(out) == {KOLI, "A01-2-3"}


def test_tur_listesi_on_islemede_de_gecerli():
    """B0 bir şey bulamayınca çalışan B1–B3 de aynı türlerle sınırlı kalır."""
    yalniz_ean = Image.new("RGB", (900, 500), "white")
    yalniz_ean.paste(_kod(URETICI, zxingcpp.BarcodeFormat.EAN13), (200, 150))
    out = decode_image(yalniz_ean, formats=["Code128"], robust_fallback=True)
    assert out.codes == []
    assert out.methods_tried == ["B0", "B1", "B2_GLARE", "B3_REPAIR"]


def test_onizleme_aramasi_tur_listesine_uyar():
    buf = io.BytesIO()
    _koli_yuzu().save(buf, format="JPEG", quality=95)
    assert quick_texts(buf.getvalue(), ["Code128"]) == {KOLI}
    assert URETICI in quick_texts(buf.getvalue())


def test_listedeki_her_tur_zxing_de_var():
    for name in BARCODE_FORMATS:
        assert getattr(zxingcpp.BarcodeFormat, name, None) is not None, name


def test_bilinmeyen_tur_reddedilir():
    with pytest.raises(ValueError, match="tanımıyor"):
        decode_image(_koli_yuzu(), formats=["Yok128"])


def test_ayar_dogrulanir_ve_okuma_testine_uygulanir(client):
    try:
        bad = client.put("/api/settings/scan", json={"barcode_formats": ["Code128", "Yok128"]})
        assert bad.status_code == 422 and "Yok128" in bad.text

        r = client.put("/api/settings/scan", json={"barcode_formats": ["Code128", "Code128"]})
        assert r.status_code == 200
        assert store.scan.barcode_formats == ["Code128"]  # tekrar atılır

        buf = io.BytesIO()
        _koli_yuzu().save(buf, format="PNG")
        res = client.post("/api/decode", files={"image": ("koli.png", buf.getvalue(), "image/png")})
        assert res.status_code == 200, res.text
        assert {c["text"] for c in res.json()["codes"]} == {KOLI}
    finally:
        client.post("/api/settings/scan/reset")
    assert store.scan.barcode_formats == []
