#!/usr/bin/env python3
"""Donanımsız öz sınama: ajanlar 127.0.0.x üzerinde gerçek TCP ile konuşur.

    python3 test_depogoz_ag.py
"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

import depogoz_ag as ag

CIHAZLAR = {"orin": "127.0.0.10", "pi1": "127.0.0.11", "pi2": "127.0.0.12", "pi3": "127.0.0.13", "pi4": "127.0.0.14"}
AYAR = {"port": 56123, "wan_cihazi": "pi4",
        "profiller": {"yerel": {"aciklama": "öz sınama", "cihazlar": CIHAZLAR, "rotalar": {}}},
        "kamera": {"komut": ["depogoz-olmayan-program", "-o", "{dosya}"],
                   "genislik": 100, "yukseklik": 100, "kalite": 90}}
ADLAR = list(CIHAZLAR)
LAN = [c for c in ADLAR if c != "pi4"]


def matris(iptal=(), nat=()):
    m = {a: {b: {"ok": True} for b in ADLAR if b != a} for a in ADLAR}
    for a, b in iptal:
        m[a][b] = {"ok": False}
    for a, b in nat:
        m[a][b] = {"ok": True, "nat": True}
    return m


class Karar(unittest.TestCase):
    def k(self, m):
        return ag.karar_ver(m, ADLAR, "pi4")

    def test_tek_ag(self):
        self.assertEqual(self.k(matris()), "TEK_AG")

    def test_nat_cekme(self):
        m = matris(iptal=[("pi4", c) for c in LAN], nat=[(c, "pi4") for c in LAN])
        self.assertEqual(self.k(m), "NAT_CEKME")

    def test_yalitilmis(self):
        m = matris(iptal=[(c, "pi4") for c in LAN] + [("pi4", c) for c in LAN])
        self.assertEqual(self.k(m), "YALITILMIS")

    def test_wan_satiri_hic_gelmedi(self):
        m = matris(iptal=[(c, "pi4") for c in LAN])
        del m["pi4"]
        self.assertEqual(self.k(m), "YALITILMIS")

    def test_lan_sorunu(self):
        self.assertEqual(self.k(matris(iptal=[("orin", "pi1")])), "LAN_SORUNU")

    def test_kismi(self):
        self.assertEqual(self.k(matris(iptal=[("pi1", "pi4")])), "KISMI")


class Canli(unittest.TestCase):
    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.addCleanup(self.gecici.cleanup)
        self.ajanlar = {}

    def tearDown(self):
        for a in self.ajanlar.values():
            a.durdur()

    def baslat(self, adlar=ADLAR, ayar=AYAR, sahte=True, **kaynaklar):
        for c in adlar:
            self.ajanlar[c] = ag.Ajan(ayar, "yerel", c, sahte, sessiz=True, kaynak_ip=kaynaklar.get(c))
            self.ajanlar[c].baslat()

    def calistir(self, adimlar=ag.ADIMLAR, ayar=AYAR):
        t = ag.Test(ayar, "yerel", mib=5, tur=2, cikti=self.gecici.name, bekle=3.5, sessiz=True)
        return t, t.calistir(adimlar)

    def test_tam_akis_sahte_kamera(self):
        self.baslat()
        t, kod = self.calistir()
        self.assertEqual(t.sorunlar, [])
        self.assertEqual(kod, 0)
        self.assertEqual(t.sonuc["karar"], "TEK_AG")
        self.assertTrue(t.sonuc["cek"]["sahte"])
        self.assertEqual(t.sonuc["cek"]["eksik"], 0)
        kareler = sorted(p.name for p in t.cikti.glob("*.bin"))
        self.assertEqual(kareler, ["pi1.bin", "pi2.bin", "pi3.bin", "pi4.bin"])
        self.assertEqual((t.cikti / "pi1.bin").stat().st_size, ag.SAHTE_KARE_BAYT)
        self.assertIn("SINANMADI", (t.cikti / "rapor.md").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((t.cikti / "sonuc.json").read_text(encoding="utf-8"))["karar"], "TEK_AG")

    def test_wan_cihazi_kapali(self):
        self.baslat(LAN)
        t, kod = self.calistir(("bilgi", "matris", "cek"))
        self.assertEqual(kod, 1)
        self.assertEqual(t.sonuc["karar"], "YALITILMIS")
        self.assertTrue(any("pi4" in s for s in t.sorunlar))

    def test_nat_kaynak_degisimi_algilanir(self):
        # Orin'in bağlantıları yapılandırılan IP'sinden başka bir adresten çıkıyor: NAT benzetimi.
        self.baslat(orin="127.0.0.77")
        t, _ = self.calistir(("matris",))
        self.assertTrue(t.sonuc["matris"]["orin"]["pi1"]["nat"])
        self.assertEqual(t.sonuc["matris"]["orin"]["pi1"]["gorulen_ip"], "127.0.0.77")
        self.assertFalse(t.sonuc["matris"]["pi1"]["orin"]["nat"])

    def test_kamera_programi_yoksa_kalir(self):
        self.baslat(sahte=False)
        t, kod = self.calistir(("cek",))
        self.assertEqual(kod, 1)
        self.assertTrue(any("kamera programı yok" in s for s in t.sorunlar))

    def test_kamera_hatasi_raporlanir(self):
        ayar = copy.deepcopy(AYAR)
        ayar["kamera"]["komut"] = [sys.executable, "-c",
                                   "import sys; sys.stderr.write('no cameras available'); sys.exit(3)"]
        self.baslat(ayar=ayar, sahte=False)
        t, kod = self.calistir(("cek",), ayar)
        self.assertEqual(kod, 1)
        self.assertTrue(any("no cameras available" in s for s in t.sorunlar))

    def test_gercek_komut_dosya_uretir(self):
        ayar = copy.deepcopy(AYAR)
        kod_metni = "import sys; open(sys.argv[1],'wb').write(bytes([255,216])+bytes(1000))"
        ayar["kamera"]["komut"] = [sys.executable, "-c", kod_metni, "{dosya}"]
        self.baslat(ayar=ayar, sahte=False)
        t, kod = self.calistir(("cek",), ayar)
        self.assertEqual(t.sorunlar, [])
        self.assertEqual(kod, 0)
        self.assertFalse(t.sonuc["cek"]["sahte"])
        self.assertEqual(sorted(p.name for p in Path(t.cikti).glob("*.jpg")),
                         ["pi1.jpg", "pi2.jpg", "pi3.jpg", "pi4.jpg"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
