#!/usr/bin/env python3
"""DEPOGÖZ ağ testi: 4 Raspberry Pi + Orin Nano, TP-Link router üzerinden.

Yalnız Python standart kütüphanesi gerekir. Her cihazda ajan çalışır, testi Orin yönetir:

    python3 depogoz_ag.py ajan --ad pi1 --profil tek_ag [--sahte-kamera]
    python3 depogoz_ag.py test --profil tek_ag

Ajan, eşlerine sürekli bağlanmayı dener ve gördüğünü diğerlerine iletir. Böylece tek
yönlü erişimde (NAT) bile iki yönün sonucu Orin'de toplanır. Karşı tarafın gördüğü
kaynak IP, yapılandırılan IP'den farklıysa arada NAT var demektir.
"""
from __future__ import annotations

import argparse
import concurrent.futures as futures
import hashlib
import json
import os
import platform
import re
import shutil
import socket
import socketserver
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

BURADA = Path(__file__).resolve().parent
TARAMA_ARALIGI_S = 3.0
BAGLANTI_ZAMAN_ASIMI_S = 2.0
SATIR_EN_ESKI_S = 12.0  # kablo sökülünce eski "açık" raporu sonucu bozmasın
SAHTE_KARE_BAYT = 5 * 1024 * 1024
TAMPON = os.urandom(1024 * 1024)
MIB = 1024 * 1024
ADIMLAR = ("bilgi", "matris", "gecikme", "hiz", "cek")

KARAR_ACIKLAMA = {
    "TEK_AG": "WAN portu LAN gibi çalışıyor: 5 cihaz da aynı ağda, her yön açık. Bu düzen kullanılabilir.",
    "NAT_CEKME": "WAN portu NAT arkasında çalışıyor: LAN'dan WAN'daki cihaza bağlanılır, tersi olmaz. "
                 "Orin Pi'den veri çekerse çalışır; Pi'nin bağlantı başlatması ve ROS 2 keşfi (DDS) beklenmemeli.",
    "YALITILMIS": "WAN'daki cihaza ulaşılamıyor: bu modda WAN portu kullanılamaz (ya da kablo/ajan sorunu). "
                  "O cihazda ajan çıktısını ve port ışığını kontrol edin, sonra nat profiline geçin.",
    "LAN_SORUNU": "LAN portlarındaki cihazlar arasında bile erişim eksik. Önce kablo, IP ve ajanları düzeltin; "
                  "WAN sonucu şimdilik geçersiz.",
    "KISMI": "Erişim tutarsız. Matrisi inceleyin; router güvenlik duvarı, kablo veya IP ayarı olabilir.",
}


def yukle_ayar(yol=None) -> dict:
    with open(yol or BURADA / "ag_ayar.json", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------- protokol
def istek_gonder(ip, port, govde, kaynak_ip=None, zaman_asimi=BAGLANTI_ZAMAN_ASIMI_S, sakla=False):
    """JSON satırı gönderir. Dönüş: (yanıt, veri ya da None, alınan bayt, aktarım süresi)."""
    kaynak = (kaynak_ip, 0) if kaynak_ip else None
    with socket.create_connection((ip, port), timeout=zaman_asimi, source_address=kaynak) as s:
        s.sendall((json.dumps(govde) + "\n").encode())
        with s.makefile("rb") as f:
            satir = f.readline(1024 * 1024)
            if not satir:
                raise ConnectionError("karşı taraf yanıt vermeden kapattı")
            yanit = json.loads(satir)
            kalan = int(yanit.get("boyut", 0))
            parcalar, alinan = [], 0
            t0 = time.perf_counter()
            while kalan > 0:
                parca = f.read(min(kalan, MIB))
                if not parca:
                    raise ConnectionError(f"veri eksik: {kalan} bayt gelmedi")
                alinan += len(parca)
                kalan -= len(parca)
                if sakla:
                    parcalar.append(parca)
            sure = time.perf_counter() - t0
    return yanit, (b"".join(parcalar) if sakla else None), alinan, sure


class _Sunucu(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class _Isleyici(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            self.server.ajan.isle(json.loads(self.rfile.readline(1024 * 1024)),
                                  self.client_address[0], self.wfile)
        except (OSError, ValueError):
            pass


def _yanit(wfile, yanit):
    wfile.write((json.dumps(yanit) + "\n").encode())
    wfile.flush()


# ---------------------------------------------------------------- ajan
def arayuz_bilgisi(ip):
    """IP'nin bulunduğu arayüzün adı, bağlantı hızı ve bağlantı durumu (Linux)."""
    bilgi = {"arayuz": None, "hiz_mbps": None, "bagli": None}
    try:
        cikti = subprocess.run(["ip", "-o", "-4", "addr", "show"], capture_output=True,
                               text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return bilgi
    for satir in cikti.splitlines():
        p = satir.split()
        if len(p) >= 4 and p[3].split("/")[0] == ip:
            bilgi["arayuz"] = p[1]
            kok = Path("/sys/class/net") / p[1]
            for ad, dosya in (("hiz_mbps", "speed"), ("bagli", "carrier")):
                try:
                    bilgi[ad] = int((kok / dosya).read_text().strip())
                except (OSError, ValueError):
                    pass
    return bilgi


def cihaz_modeli():
    try:
        return Path("/proc/device-tree/model").read_text(errors="ignore").strip("\x00\n ")
    except OSError:
        return platform.platform()


class Ajan:
    def __init__(self, ayar, profil, ad, sahte_kamera=False, kaynak_ip=None, sessiz=False):
        p = ayar["profiller"][profil]
        if ad not in p["cihazlar"]:
            raise SystemExit(f"'{ad}' bu profilde yok: {', '.join(p['cihazlar'])}")
        self.ad, self.profil, self.ayar = ad, profil, ayar
        self.cihazlar = p["cihazlar"]
        self.ip = self.cihazlar[ad]
        self.port = ayar["port"]
        self.kaynak_ip = kaynak_ip or self.ip
        self.sahte_kamera = sahte_kamera
        self.sessiz = sessiz
        self.satirlar = {}
        self.kilit = threading.Lock()
        self.kamera_kilit = threading.Lock()
        self.dur = threading.Event()
        self.sunucu = None
        self._tarayici = None
        self._onceki = {}

    def log(self, metin):
        if not self.sessiz:
            print(f"[{time.strftime('%H:%M:%S')} {self.ad}] {metin}", flush=True)

    def baslat(self):
        try:
            self.sunucu = _Sunucu((self.ip, self.port), _Isleyici)
        except OSError as e:
            raise SystemExit(
                f"{self.ip}:{self.port} dinlenemedi ({e}). Bu cihazda IP ayarlı mı? "
                f"Önce: sudo bash ag_kur.sh {self.ad} {self.profil}") from e
        self.sunucu.ajan = self
        threading.Thread(target=self.sunucu.serve_forever, daemon=True).start()
        self._tarayici = threading.Thread(target=self._tarama_dongusu, daemon=True)
        self._tarayici.start()
        b = arayuz_bilgisi(self.ip)
        self.log(f"dinliyor {self.ip}:{self.port} profil={self.profil} arayüz={b['arayuz']} "
                 f"hız={b['hiz_mbps']} Mbps kamera={'SAHTE' if self.sahte_kamera else 'gerçek'}")

    def durdur(self):
        self.dur.set()
        if self._tarayici:
            self._tarayici.join()
        if self.sunucu:
            self.sunucu.shutdown()
            self.sunucu.server_close()

    def _yokla(self, hedef):
        t0 = time.perf_counter()
        try:
            y, _, _, _ = istek_gonder(self.cihazlar[hedef], self.port, {"komut": "KIM"}, self.kaynak_ip)
            if y.get("ad") != hedef:
                return {"ok": False, "hata": f"beklenen {hedef}, yanıt veren {y.get('ad')}"}
            gorulen = y.get("gorulen_ip")
            return {"ok": True, "gorulen_ip": gorulen, "nat": gorulen != self.ip,
                    "rtt_ms": round((time.perf_counter() - t0) * 1000, 2)}
        except (OSError, ValueError) as e:
            return {"ok": False, "hata": str(e)[:120]}

    def tara(self):
        hedefler = [c for c in self.cihazlar if c != self.ad]
        with futures.ThreadPoolExecutor(len(hedefler)) as h:
            satir = dict(zip(hedefler, h.map(self._yokla, hedefler)))
        with self.kilit:
            self.satirlar[self.ad] = (satir, time.monotonic())
        for c, hucre in satir.items():
            durum = ("NAT" if hucre.get("nat") else "açık") if hucre["ok"] else "kapalı"
            if self._onceki.get(c) != durum:
                ek = f" (görülen kaynak {hucre['gorulen_ip']})" if hucre.get("nat") else ""
                self.log(f"{self.ad} -> {c}: {durum}{ek}")
                self._onceki[c] = durum
        for c, hucre in satir.items():
            if hucre["ok"]:
                try:
                    istek_gonder(self.cihazlar[c], self.port,
                                 {"komut": "RAPOR", "ad": self.ad, "satir": satir}, self.kaynak_ip)
                except (OSError, ValueError):
                    pass

    def _tarama_dongusu(self):
        while not self.dur.is_set():
            self.tara()
            self.dur.wait(TARAMA_ARALIGI_S)

    def isle(self, istek, istemci_ip, wfile):
        komut = istek.get("komut")
        if komut == "KIM":
            _yanit(wfile, {"ok": True, "ad": self.ad, "gorulen_ip": istemci_ip, "saat": time.time()})
        elif komut == "RAPOR":
            with self.kilit:
                self.satirlar[istek["ad"]] = (istek["satir"], time.monotonic())
            _yanit(wfile, {"ok": True})
        elif komut == "SATIRLAR":
            simdi = time.monotonic()
            with self.kilit:
                veri = {a: {"satir": s, "yas_s": simdi - t} for a, (s, t) in self.satirlar.items()}
            _yanit(wfile, {"ok": True, "satirlar": veri})
        elif komut == "BILGI":
            _yanit(wfile, {"ok": True, "ad": self.ad, "model": cihaz_modeli(),
                           "sahte_kamera": self.sahte_kamera, "kamera": self._kamera_listesi(),
                           **arayuz_bilgisi(self.ip)})
        elif komut == "VERI":
            self._veri_gonder(int(istek["mib"]), wfile)
        elif komut == "CEK":
            self._cek(istek, wfile)
        else:
            _yanit(wfile, {"ok": False, "hata": f"bilinmeyen komut: {komut}"})

    def _veri_gonder(self, mib, wfile):
        if not 0 < mib <= 4096:
            _yanit(wfile, {"ok": False, "hata": "mib 1-4096 olmalı"})
            return
        _yanit(wfile, {"ok": True, "boyut": mib * MIB})
        for _ in range(mib):
            wfile.write(TAMPON)
        wfile.flush()

    def _kamera_programi(self):
        ilk = self.ayar["kamera"]["komut"][0]
        for ad in (ilk, ilk.replace("rpicam", "libcamera")):
            if shutil.which(ad):
                return ad
        return None

    def _kamera_listesi(self):
        if self.sahte_kamera:
            return "sahte kamera"
        program = self._kamera_programi()
        if not program:
            return "kamera programı yok (rpicam-still / libcamera-still)"
        try:
            s = subprocess.run([program.replace("still", "hello"), "--list-cameras"],
                               capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.SubprocessError) as e:
            return f"okunamadı: {e}"
        return (s.stdout + s.stderr).strip()[-600:]

    def _cek(self, istek, wfile):
        if not self.kamera_kilit.acquire(blocking=False):
            _yanit(wfile, {"ok": False, "hata": "kamera meşgul"})
            return
        try:
            hedef = istek.get("hedef_saat")
            if hedef:
                time.sleep(min(max(0.0, hedef - time.time()), 5.0))
            basla = time.time()
            t0 = time.perf_counter()
            veri, hata = self._kare_al(int(istek["genislik"]), int(istek["yukseklik"]), int(istek["kalite"]))
            cekim = time.perf_counter() - t0
        except (KeyError, ValueError) as e:
            veri, hata, basla, cekim = None, f"geçersiz istek: {e}", 0, 0
        finally:
            self.kamera_kilit.release()
        if hata:
            _yanit(wfile, {"ok": False, "hata": hata})
            return
        _yanit(wfile, {"ok": True, "boyut": len(veri), "sha256": hashlib.sha256(veri).hexdigest(),
                       "cekim_baslangic": basla, "cekim_s": cekim, "sahte": self.sahte_kamera})
        wfile.write(veri)
        wfile.flush()

    def _kare_al(self, genislik, yukseklik, kalite):
        if self.sahte_kamera:
            time.sleep(1.5)
            return b"SAHTE" + os.urandom(SAHTE_KARE_BAYT - 5), None
        program = self._kamera_programi()
        if not program:
            return None, "kamera programı yok (rpicam-still / libcamera-still)"
        klasor = "/dev/shm" if os.path.isdir("/dev/shm") else tempfile.gettempdir()
        dosya = os.path.join(klasor, f"depogoz_{self.ad}_{os.getpid()}.jpg")
        degerler = {"genislik": genislik, "yukseklik": yukseklik, "kalite": kalite, "dosya": dosya}
        komut = [program] + [p.format(**degerler) for p in self.ayar["kamera"]["komut"][1:]]
        try:
            s = subprocess.run(komut, capture_output=True, text=True, timeout=45)
            if s.returncode != 0:
                return None, f"çıkış kodu {s.returncode}: {s.stderr.strip()[-400:]}"
            with open(dosya, "rb") as f:
                return f.read(), None
        except (OSError, subprocess.SubprocessError) as e:
            return None, f"{program} çalışmadı: {e}"
        finally:
            try:
                os.remove(dosya)
            except OSError:
                pass


# ---------------------------------------------------------------- karar
def karar_ver(matris, cihazlar, wan):
    """Erişim matrisinden WAN portunun durumunu çıkarır. matris[a][b]: a'dan b'ye sonuç."""
    def hucre(a, b):
        return (matris.get(a) or {}).get(b) or {"ok": False}

    lan = [c for c in cihazlar if c != wan]
    if not all(hucre(a, b)["ok"] for a in lan for b in lan if a != b):
        return "LAN_SORUNU"
    gelen = [hucre(c, wan) for c in lan]
    giden = [hucre(wan, c) for c in lan]
    tum_gelen, tum_giden = all(h["ok"] for h in gelen), all(h["ok"] for h in giden)
    if not any(h["ok"] for h in gelen + giden):
        return "YALITILMIS"
    nat = any(h.get("nat") for h in gelen + giden)
    if tum_gelen and tum_giden and not nat:
        return "TEK_AG"
    if tum_gelen and (nat or not any(h["ok"] for h in giden)):
        return "NAT_CEKME"
    return "KISMI"


# ---------------------------------------------------------------- test yöneticisi
def ping_var_mi(ip):
    sayi = ["-n", "1", "-w", "1000"] if os.name == "nt" else ["-c", "1", "-W", "1"]
    try:
        return subprocess.run(["ping", *sayi, ip], capture_output=True, timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def mb_s(bayt, sure):
    return bayt / MIB / sure if sure > 0 else 0.0


class Test:
    def __init__(self, ayar, profil, ad="orin", mib=50, tur=3, cozunurluk=None, cikti=None,
                 bekle=TARAMA_ARALIGI_S * 2 + 2.5, sessiz=False):
        p = ayar["profiller"][profil]
        self.ayar, self.profil, self.ad = ayar, profil, ad
        self.cihazlar = p["cihazlar"]
        self.ip = self.cihazlar[ad]
        self.port = ayar["port"]
        self.wan = ayar["wan_cihazi"]
        self.mib, self.tur, self.bekle = mib, tur, bekle
        k = ayar["kamera"]
        self.genislik, self.yukseklik = cozunurluk or (k["genislik"], k["yukseklik"])
        self.kalite = k["kalite"]
        self.damga = time.strftime("%Y%m%d_%H%M%S")
        self.cikti = Path(cikti or BURADA / "ciktilar") / f"{profil}_{self.damga}"
        self.satirlar, self.sorunlar, self.sonuc = [], [], {"profil": profil, "zaman": self.damga}
        self.saat_farki = {}
        self.sessiz = sessiz

    def yaz(self, metin=""):
        self.satirlar.append(metin)
        if not self.sessiz:
            print(metin, flush=True)

    def sorun(self, metin):
        self.sorunlar.append(metin)
        self.yaz(f"  ! {metin}")

    def istek(self, cihaz, govde, zaman_asimi=5.0, sakla=False):
        return istek_gonder(self.cihazlar[cihaz], self.port, govde, self.ip, zaman_asimi, sakla)

    def hepsine(self, is_fn, cihazlar=None):
        """is_fn'i cihazlara aynı anda uygular; dönüş {cihaz: (sonuç, hata)}."""
        cihazlar = list(self.cihazlar) if cihazlar is None else cihazlar

        def sar(c):
            try:
                return is_fn(c), None
            except (OSError, ValueError, KeyError) as e:
                return None, str(e)[:400]
        if not cihazlar:
            return {}
        with futures.ThreadPoolExecutor(len(cihazlar)) as h:
            return dict(zip(cihazlar, h.map(sar, cihazlar)))

    def ulasilanlar(self):
        return [c for c, (s, _) in self.hepsine(lambda c: self.istek(c, {"komut": "KIM"})).items() if s]

    def adim_bilgi(self):
        self.yaz("\n== 1. Cihaz bilgisi ==")
        sonuc = self.hepsine(lambda c: self.istek(c, {"komut": "BILGI"}, 30)[0])
        kayit = {}
        for c, (y, _) in sonuc.items():
            if not y:
                durum = "ping yanıtlıyor, ajan çalışmıyor olabilir" if ping_var_mi(self.cihazlar[c]) else "ping de yok"
                self.yaz(f"  {c:5} {self.cihazlar[c]:15} ERİŞİLEMEDİ ({durum})")
                self.sorun(f"{c}: erişilemedi")
                continue
            kayit[c] = y
            self.yaz(f"  {c:5} {self.cihazlar[c]:15} {y.get('arayuz')} {y.get('hiz_mbps')} Mbps | {y.get('model')}")
            if str(y.get("arayuz") or "").startswith("wl"):
                self.sorun(f"{c}: test IP'si Wi-Fi üzerinde, Ethernet sınanmıyor")
            if y.get("bagli") == 0:
                self.sorun(f"{c}: Ethernet bağlantısı yok (carrier=0)")
            if c != self.ad and not y.get("sahte_kamera"):
                self.yaz(f"        kamera: {' '.join(str(y.get('kamera')).split())[:200]}")
        hiz = (kayit.get(self.ad) or {}).get("hiz_mbps")
        if hiz is not None and 0 < hiz < 1000:
            self.sorun(f"{self.ad} bağlantısı {hiz} Mbps: tüm Pi'ler bu hızı paylaşır (router portu ya da kablo)")
        self.sonuc["bilgi"] = kayit

    def matrisi_topla(self):
        en_taze = {}
        for _, (y, _h) in self.hepsine(lambda c: self.istek(c, {"komut": "SATIRLAR"})[0]).items():
            for a, v in ((y or {}).get("satirlar") or {}).items():
                if v["yas_s"] <= SATIR_EN_ESKI_S and (a not in en_taze or v["yas_s"] < en_taze[a]["yas_s"]):
                    en_taze[a] = v
        return {a: v["satir"] for a, v in en_taze.items()}

    def adim_matris(self):
        self.yaz("\n== 2. Erişim matrisi (satır -> sütun) ==")
        self.yaz(f"  Ajanların taraması bekleniyor ({self.bekle:.0f} sn)...")
        time.sleep(self.bekle)
        m = self.matrisi_topla()
        adlar = list(self.cihazlar)
        self.yaz("        " + "".join(f"{a:>7}" for a in adlar))
        for a in adlar:
            hucreler = []
            for b in adlar:
                h = (m.get(a) or {}).get(b)
                hucreler.append("-" if a == b else "?" if h is None else
                                ("NAT" if h.get("nat") else "OK") if h["ok"] else "YOK")
            self.yaz(f"  {a:6}" + "".join(f"{x:>7}" for x in hucreler))
        self.yaz("  OK: doğrudan  NAT: kaynak adresi değişiyor  YOK: bağlanamadı  ?: rapor gelmedi")
        karar = karar_ver(m, adlar, self.wan)
        self.yaz(f"\n  KARAR: {karar}\n  {KARAR_ACIKLAMA[karar]}")
        self.sonuc["matris"], self.sonuc["karar"] = m, karar
        if karar not in ("TEK_AG", "NAT_CEKME"):
            self.sorunlar.append(f"erişim kararı: {karar}")

    def adim_gecikme(self):
        self.yaz("\n== 3. Gecikme (bağlantı kurma dahil, 20 ölçüm) ==")

        def olc(c):
            rtt = []
            en_iyi = None
            for _ in range(20):
                t0 = time.time()
                y = self.istek(c, {"komut": "KIM"})[0]
                t1 = time.time()
                rtt.append((t1 - t0) * 1000)
                if en_iyi is None or rtt[-1] < en_iyi[0]:
                    en_iyi = (rtt[-1], y["saat"] - (t0 + t1) / 2)
            return {"medyan_ms": statistics.median(rtt), "en_cok_ms": max(rtt), "saat_farki_s": en_iyi[1]}
        kayit = {}
        for c, (s, hata) in self.hepsine(olc, self._hedefler()).items():
            if not s:
                self.sorun(f"{c}: gecikme ölçülemedi ({hata})")
                continue
            kayit[c] = s
            self.saat_farki[c] = s["saat_farki_s"]
            self.yaz(f"  {c:5} medyan {s['medyan_ms']:6.1f} ms  en çok {s['en_cok_ms']:6.1f} ms  "
                     f"saat farkı {s['saat_farki_s']*1000:+9.1f} ms")
        self.sonuc["gecikme"] = kayit

    def _hedefler(self):
        return [c for c in self.ulasilanlar() if c != self.ad]

    def adim_hiz(self):
        self.yaz(f"\n== 4. Hız (cihazdan Orin'e {self.mib} MiB, kamerasız) ==")
        hedefler = self._hedefler()

        def cek(c):
            y, _, alinan, sure = self.istek(c, {"komut": "VERI", "mib": self.mib}, 180)
            if not y.get("ok") or alinan != self.mib * MIB:
                raise ValueError(y.get("hata") or f"eksik veri: {alinan}")
            return mb_s(alinan, sure)
        tekli = {}
        for c in hedefler:
            s, hata = self.hepsine(cek, [c])[c]
            if s is None:
                self.sorun(f"{c}: hız ölçülemedi ({hata})")
                continue
            tekli[c] = s
            self.yaz(f"  tek tek   {c:5} {s:7.1f} MiB/s")
        baslangic = time.perf_counter()
        toplu = self.hepsine(cek, hedefler)
        gecen = time.perf_counter() - baslangic
        for c, (s, hata) in toplu.items():
            if s is None:
                self.sorun(f"{c}: toplu hız ölçülemedi ({hata})")
            else:
                self.yaz(f"  aynı anda {c:5} {s:7.1f} MiB/s")
        tamam = sum(1 for s, _ in toplu.values() if s is not None)
        toplam = tamam * self.mib / gecen if gecen > 0 and tamam else 0.0
        self.yaz(f"  aynı anda TOPLAM {toplam:.1f} MiB/s")
        if toplam:
            self.yaz(f"  Kare başına 5 MiB varsayımıyla {tamam} kameranın aktarımı ≈ {tamam * 5 / toplam:.1f} sn")
        if tamam >= 2 and toplam < 15:
            self.sorun("toplam hız ~100 Mbps düzeyinde: Orin'in portu veya router darboğaz olabilir")
        self.sonuc["hiz"] = {"tekli_mib_s": tekli, "toplam_mib_s": toplam}

    def adim_cek(self):
        self.yaz(f"\n== 5. Eşzamanlı kare ({self.genislik}x{self.yukseklik}, {self.tur} tur) ==")
        hedefler = [c for c in self._hedefler() if c.startswith("pi")]
        self.cikti.mkdir(parents=True, exist_ok=True)
        turlar, sahte = [], False
        for tur in range(1, self.tur + 1):
            t = time.time() + 0.5

            def cek(c):
                y, veri, _, sure = self.istek(c, {
                    "komut": "CEK", "genislik": self.genislik, "yukseklik": self.yukseklik,
                    "kalite": self.kalite, "hedef_saat": t + self.saat_farki.get(c, 0.0)}, 90, True)
                if not y.get("ok"):
                    raise ValueError(y.get("hata"))
                if hashlib.sha256(veri).hexdigest() != y["sha256"]:
                    raise ValueError("SHA-256 tutmuyor: veri bozuk geldi")
                if not y["sahte"] and veri[:2] != b"\xff\xd8":
                    raise ValueError("gelen dosya JPEG değil")
                return {"y": y, "veri": veri, "sure": sure, "bitis": time.time()}
            sonuc = self.hepsine(cek, hedefler)
            tamam = {c: s for c, (s, _) in sonuc.items() if s}
            for c, (s, hata) in sonuc.items():
                if not s:
                    self.sorun(f"tur {tur} {c}: {hata}")
            if not tamam:
                turlar.append(None)
                continue
            sahte = sahte or any(s["y"]["sahte"] for s in tamam.values())
            baslar = [s["y"]["cekim_baslangic"] - self.saat_farki.get(c, 0.0) for c, s in tamam.items()]
            kayit = {"sure_s": max(s["bitis"] for s in tamam.values()) - t,
                     "baslama_farki_ms": (max(baslar) - min(baslar)) * 1000, "tamam": len(tamam)}
            turlar.append(kayit)
            self.yaz(f"  tur {tur}: {len(tamam)}/{len(hedefler)} kare, toplam {kayit['sure_s']:.1f} sn, "
                     f"komut başlama farkı {kayit['baslama_farki_ms']:.0f} ms")
            for c, s in sorted(tamam.items()):
                self.yaz(f"    {c:5} çekim {s['y']['cekim_s']:5.1f} sn  aktarım {s['sure']:5.2f} sn  "
                         f"{len(s['veri']) / MIB:5.1f} MiB")
                if tur == 1:
                    (self.cikti / f"{c}.{'bin' if s['y']['sahte'] else 'jpg'}").write_bytes(s["veri"])
        iyi = [k for k in turlar if k]
        alinan = sum(k["tamam"] for k in iyi)
        self.yaz(f"  Sonuç: {alinan}/{len(hedefler) * self.tur} kare alındı" +
                 (f", tur başına ortalama {statistics.mean(k['sure_s'] for k in iyi):.1f} sn" if iyi else ""))
        self.yaz(f"  İlk tur kareleri: {self.cikti}")
        if len(hedefler) < 4:
            self.sorun(f"yalnız {len(hedefler)} Pi'ye ulaşıldı")
        if sahte:
            self.yaz("  NOT: SAHTE KAMERA ile çalıştı. Ağ sınandı, kamera SINANMADI.")
        self.sonuc["cek"] = {"turlar": turlar, "eksik": len(hedefler) * self.tur - alinan, "sahte": sahte}

    def calistir(self, adimlar=ADIMLAR):
        self.yaz(f"DEPOGÖZ ağ testi | profil={self.profil} | {self.damga}")
        self.yaz(self.ayar["profiller"][self.profil]["aciklama"])
        for adim in ADIMLAR:
            if adim in adimlar:
                getattr(self, f"adim_{adim}")()
        self.yaz("\n== Özet ==")
        if self.sorunlar:
            self.yaz(f"KALDI: {len(self.sorunlar)} sorun")
            for s in self.sorunlar:
                self.yaz(f"  - {s}")
        else:
            self.yaz("GEÇTİ: sorun bulunmadı")
        self.sonuc["sorunlar"] = self.sorunlar
        self.cikti.mkdir(parents=True, exist_ok=True)
        (self.cikti / "rapor.md").write_text(
            f"# Ağ testi {self.damga}\n\n```text\n" + "\n".join(self.satirlar) + "\n```\n", encoding="utf-8")
        (self.cikti / "sonuc.json").write_text(json.dumps(self.sonuc, ensure_ascii=False, indent=2), encoding="utf-8")
        self.yaz(f"Rapor: {self.cikti / 'rapor.md'}")
        return 1 if self.sorunlar else 0


def cozunurluk_oku(metin):
    m = re.fullmatch(r"(\d+)x(\d+)", metin)
    if not m:
        raise argparse.ArgumentTypeError("biçim: 4656x3496")
    return int(m[1]), int(m[2])


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ayar", help="ayar dosyası (varsayılan: ag_ayar.json)")
    alt = ap.add_subparsers(dest="komut", required=True)
    a = alt.add_parser("ajan", help="cihazda sürekli çalışır")
    a.add_argument("--ad", required=True)
    a.add_argument("--profil", required=True)
    a.add_argument("--sahte-kamera", action="store_true", help="kamerasız ağ testi için rastgele 5 MiB üretir")
    t = alt.add_parser("test", help="Orin'de çalıştırılır")
    t.add_argument("--profil", required=True)
    t.add_argument("--ad", default="orin")
    t.add_argument("--adim", default=",".join(ADIMLAR), help=f"virgülle: {','.join(ADIMLAR)}")
    t.add_argument("--mib", type=int, default=50, help="hız testi boyutu")
    t.add_argument("--tur", type=int, default=3, help="kare çekim turu")
    t.add_argument("--cozunurluk", type=cozunurluk_oku, help="ör. 2328x1748")
    x = ap.parse_args(argv)
    ayar = yukle_ayar(x.ayar)
    if x.komut == "ajan":
        ajan = Ajan(ayar, x.profil, x.ad, x.sahte_kamera)
        ajan.baslat()
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            ajan.durdur()
        return 0
    adimlar = [s.strip() for s in x.adim.split(",") if s.strip()]
    gecersiz = set(adimlar) - set(ADIMLAR)
    if gecersiz:
        ap.error(f"bilinmeyen adım: {', '.join(gecersiz)}")
    return Test(ayar, x.profil, x.ad, x.mib, x.tur, x.cozunurluk).calistir(adimlar)


if __name__ == "__main__":
    sys.exit(main())
