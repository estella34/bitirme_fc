"""Video çekimi: tanıtım filmi için ham kayıt.

Arayüzün kendisi tarayıcıda mp4'e kaydedilir (web/src/cekim.ts). Burada, aynı anda, kurguda temiz
görüntü olarak kullanılacak kaynaklar sıkıştırma kaybı en aza indirilerek saklanır:

  <veri>/cekimler/<kimlik>/
    on_kamera.mjpeg + .csv    ön kamera (RealSense renkli), yüksek kaliteli JPEG kareleri
    derinlik.mjpeg + .csv     derinlik haritası
    <kamera>.mjpeg + .csv     raf kameraları (Pi)
    derinlik_ham.png16 + .csv derinliğin kendisi: 16 bit PNG, mm (3B nokta bulutu için)
    veri.jsonl                konum, hız, kumanda, direk, engel, haritadaki yer ve her LiDAR turu
    olaylar.jsonl             okunan kodlar ve karedeki köşeleri
    canli.jsonl               arayüze giden canlı yayının tamamı (dijital ikizi yeniden oynatır)
    harita.jsonl + harita/    haritalama durumu (5 Hz) ve büyüyen haritanın her sürümü
    sayfalar/                 kayıt başında arayüzün okuduğu veriler: raflar, stok, haritalar…
    bilgi.json                robotun ölçüleri, kalibrasyonu ve sürümler
    ozet.json                 süre ve kare sayıları (kayıt bitince)

CSV satırı: `t,konum,boy` (sn, dosyadaki yer, bayt). mp4'e çevirme Mac'te: araclar/cekim_indir.py.
Arayüzde yeniden oynatma: `depogoz oynat <klasör>` (oynatici.py).
Kayıt ne olduysa onu yazar: `mode` ve `source` alanları robotu kimin sürdüğünü gösterir.
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
import re
import shutil
import time
from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import numpy as np
from fastapi.concurrency import run_in_threadpool
from PIL import Image

from ..config import get_settings
from ..robot.cameras.hub import CameraDevice, CameraUnavailable
from .live import broker
from .settings_store import store

log = logging.getLogger("depogoz.cekim")

MIN_BOS_GB = 5.0  # diskte bundan az yer kalırsa kayıt başlamaz / biter
EN_UZUN_S = 3600.0
ON_FPS, DERINLIK_FPS, RAF_FPS = 30, 15, 15
KALITE = 95
# Raf kamerası kayıtta daha geniş istenir; ağ yetişmezse bir basamak iner (sürüş gecikmesin).
RAF_GENISLIK = (1920, 1280)
YAVAS_S = 0.35


# Sunucunun kendi uçlarını, kaydı başlatan kullanıcının yetkisiyle okur.
Oku = Callable[[str], Awaitable[httpx.Response]]


def sayfa_dosyasi(yol: str) -> str:
    return re.sub(r"[^A-Za-z0-9.=-]+", "_", yol).strip("_")


def _klasor() -> Path:
    return get_settings().data_dir / "cekimler"


class CekimHatasi(RuntimeError):
    pass


class _Akis:
    """Bir kaynağın kareleri: arka arkaya JPEG ve zaman dizini."""

    def __init__(self, yol: Path, ad: str, t0: float, uzanti: str = "mjpeg") -> None:
        self.ad, self.t0 = ad, t0
        self._f = open(yol / f"{ad}.{uzanti}", "wb")
        self._csv = open(yol / f"{ad}.csv", "w", encoding="utf-8")
        self._csv.write("t,konum,boy\n")
        self.kare = 0
        self.bayt = 0

    def yaz(self, data: bytes) -> None:
        self._csv.write(f"{time.monotonic() - self.t0:.4f},{self.bayt},{len(data)}\n")
        self._f.write(data)
        self.bayt += len(data)
        self.kare += 1

    def kapat(self) -> None:
        self._f.close()
        self._csv.close()


class Cekim:
    """Tek kayıt. Bütün görevler sunucunun olay döngüsünde; dosya ve JPEG işi iş parçacığında."""

    def __init__(
        self, hub, rt_al: Callable[[], Any], ad: str, kisi: str, oku: Oku | None = None
    ) -> None:
        self.hub, self.rt_al, self.ad, self.kisi, self.oku = hub, rt_al, ad, kisi, oku
        self.baslangic = datetime.now().astimezone()
        self.t0 = time.monotonic()
        slug = re.sub(r"[^a-z0-9]+", "-", ad.lower().translate(_TR)).strip("-")[:40]
        self.id = self.baslangic.strftime("%Y%m%d-%H%M%S") + (f"-{slug}" if slug else "")
        self.yol = _klasor() / self.id
        self.akislar: dict[str, _Akis] = {}
        self.gorevler: list[asyncio.Task] = []
        self.son_hata: str | None = None
        self.bitti = asyncio.Event()
        self._bitiyor = False
        self._veri = self._olay = self._canli = self._harita = None
        self._kuyruk: tuple[int, asyncio.Queue] | None = None
        self._olay_sayisi = 0

    async def basla(self) -> None:
        self.yol.mkdir(parents=True)
        bilgi = await robot_bilgisi(self.hub, self.rt_al())
        (self.yol / "bilgi.json").write_text(
            json.dumps(bilgi, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        depo = await self._sayfalar()
        self._canli = open(self.yol / "canli.jsonl", "w", encoding="utf-8")
        self._harita = open(self.yol / "harita.jsonl", "w", encoding="utf-8")
        (self.yol / "harita").mkdir()
        self._veri = open(self.yol / "veri.jsonl", "w", encoding="utf-8")
        self._olay = open(self.yol / "olaylar.jsonl", "w", encoding="utf-8")
        self.t0 = time.monotonic()
        if depo is not None:
            self._kuyruk = (depo, broker.subscribe(depo))
            self._satir_yaz(
                self._canli,
                {"m": {"type": "baslangic"}, "harita_uc": f"/api/warehouses/{depo}/map"},
            )
            self._ekle(self._canli_dongusu(self._kuyruk[1]))
        self._ekle(self._veri_dongusu())
        self._ekle(self._harita_dongusu())
        self._ekle(self._ham_derinlik_dongusu())
        self._ekle(self._on_dongusu("on_kamera", "color", 1920, ON_FPS))
        self._ekle(self._on_dongusu("derinlik", "depth", 1280, DERINLIK_FPS))
        for dev in list(self.hub.devices.values()):
            self._ekle(self._raf_dongusu(dev))

    def _ekle(self, is_: Awaitable[None]) -> None:
        self.gorevler.append(asyncio.ensure_future(is_))

    @property
    def sure(self) -> float:
        return time.monotonic() - self.t0

    def _satir_yaz(self, f, satir: dict) -> None:
        satir = {"t": round(self.sure, 3), **satir}
        f.write(json.dumps(satir, ensure_ascii=False, separators=(",", ":")) + "\n")

    async def _sayfalar(self) -> int | None:
        """Arayüzün okuduğu verileri saklar; robotun bulunduğu deponun kimliğini döndürür."""
        if self.oku is None:
            return None
        (self.yol / "sayfalar").mkdir()
        r = await self._sayfa("/api/robot/state")
        depolar = await self._sayfa("/api/warehouses") or []
        depo = (r or {}).get("warehouse_id") or (depolar[0]["id"] if depolar else None)
        for yol in ("/api/auth/status", "/api/cameras", "/api/devices", "/api/robot/mast"):
            await self._sayfa(yol)
        for h in (await self._sayfa("/api/mapping/maps") or [])[:20]:
            await self._sayfa(f"/api/mapping/maps/{h['id']}")
            await self._sayfa(f"/api/mapping/maps/{h['id']}/harita.png")
        if depo is not None:
            for ad in ("twin", "map", "summary", "coverage"):
                await self._sayfa(f"/api/warehouses/{depo}/{ad}")
            for ad in ("review", "scans", "missions", "stock"):
                await self._sayfa(f"/api/{ad}", f"?warehouse_id={depo}")
        return depo

    async def _sayfa(self, yol: str, sorgu: str = "", ad: str | None = None) -> Any:
        """Okunamayan sayfa kaydı durdurmaz; oynatırken yalnız o sayfa boş kalır."""
        try:
            r = await self.oku(yol + sorgu)
            if r.status_code != 200:
                return None
            f = self.yol / "sayfalar" / sayfa_dosyasi(ad or yol)
            await run_in_threadpool(f.write_bytes, r.content)
            return r.json() if "json" in r.headers.get("content-type", "") else None
        except Exception as e:
            log.warning("Çekim: %s saklanamadı: %s", yol, e)
            return None

    def _kare(self, ad: str, data: bytes, uzanti: str = "mjpeg") -> None:
        akis = self.akislar.get(ad)
        if akis is None:
            akis = self.akislar[ad] = _Akis(self.yol, ad, self.t0, uzanti)
        akis.yaz(data)

    def olay(self, tur: str, **veri: Any) -> None:
        if self._olay is None or self._bitiyor:
            return
        satir = {"t": round(self.sure, 3), "tur": tur, **veri}
        self._olay.write(json.dumps(satir, ensure_ascii=False) + "\n")
        self._olay.flush()
        self._olay_sayisi += 1

    # --- kaynaklar ---------------------------------------------------------------------

    async def _canli_dongusu(self, kuyruk: asyncio.Queue) -> None:
        while True:
            m = await kuyruk.get()
            self._satir_yaz(self._canli, {"m": m})

    async def _harita_dongusu(self) -> None:
        """Haritalama sayfasının gördüğü durum; harita değiştikçe görüntüsü de."""
        iz, sure, surum, izlenen = 0, -1.0, None, None
        while True:
            rt = self.rt_al()
            if rt is not None:
                h = rt.haritaci
                d = await run_in_threadpool(h.status, iz)
                if d.get("elapsed_s", sure) < sure:  # yeni haritalama başladı
                    iz, surum = 0, None
                    d = await run_in_threadpool(h.status, 0)
                satir: dict[str, Any] = {"d": {**d, "nav": rt.gezgin.status()}}
                sure = d.get("elapsed_s", -1.0)
                iz = d["trail_from"] + len(d["trail"]) if "trail" in d else 0
                if d.get("version") and d["version"] != surum:
                    png = await run_in_threadpool(h.live_png)
                    if png:
                        surum = d["version"]
                        satir["png"] = f"{round(self.sure * 1000):08d}.png"
                        await run_in_threadpool(
                            (self.yol / "harita" / satir["png"]).write_bytes, png
                        )
                m = d.get("map")
                if m and self.oku is not None and (m["id"], m["revision"]) != izlenen:
                    izlenen = (m["id"], m["revision"])
                    yol = f"/api/mapping/maps/{m['id']}"
                    await self._sayfa(yol)
                    png_ad = f"{yol}/harita.png" + (f"?v={m['revision']}" if m["revision"] else "")
                    await self._sayfa(f"{yol}/harita.png", ad=png_ad)
                self._satir_yaz(self._harita, satir)
            await asyncio.sleep(0.2)

    async def _ham_derinlik_dongusu(self) -> None:
        son = -1
        while True:
            rt = self.rt_al()
            depth = rt.depth if rt is not None else None
            if depth is not None and depth.frame_seq("depth") != son:
                got = await run_in_threadpool(depth.record_depth)
                if got is not None:
                    son = got[0]
                    png = await run_in_threadpool(_png16, got[1])
                    await run_in_threadpool(self._kare, "derinlik_ham", png, "png16")
            await asyncio.sleep(0.05)

    async def _on_dongusu(self, ad: str, view: str, genislik: int, fps: int) -> None:
        """Ön kamera: her yeni kare bir kez (sıra numarasına bakılır)."""
        son, aralik = -1, 1 / fps
        while True:
            t = time.monotonic()
            rt = self.rt_al()
            depth = rt.depth if rt is not None else None
            try:
                if depth is not None and depth.frame_seq(view) != son:
                    got = await run_in_threadpool(depth.record_frame, view, genislik, KALITE)
                    if got is not None:
                        son = got[0]
                        await run_in_threadpool(self._kare, ad, got[1])
                    await asyncio.sleep(max(0.0, aralik * 0.8 - (time.monotonic() - t)))
                    continue
            except OSError:
                raise
            except Exception as e:  # kamera yeniden kuruluyor olabilir
                self.son_hata = f"{ad}: {e}"
                await asyncio.sleep(0.5)
            await asyncio.sleep(0.008)

    async def _raf_dongusu(self, dev: CameraDevice) -> None:
        aralik, yavas, basamak = 1 / RAF_FPS, 0, 0
        dev.set_preview_width(RAF_GENISLIK[0])
        try:
            while True:
                t = time.monotonic()
                try:
                    data = await dev.preview(aralik * 0.8)
                except CameraUnavailable:
                    await asyncio.sleep(1.0)
                    continue
                gecen = time.monotonic() - t
                await run_in_threadpool(self._kare, dev.id, data)
                yavas = yavas + 1 if gecen > YAVAS_S else 0
                if yavas >= 5 and basamak < len(RAF_GENISLIK) - 1:
                    basamak, yavas = basamak + 1, 0
                    dev.set_preview_width(RAF_GENISLIK[basamak])
                    self.olay("raf_kalite", kamera=dev.id, genislik=dev.preview_w)
                await asyncio.sleep(max(0.005, aralik - gecen))
        finally:
            dev.set_preview_width(None)

    async def _veri_dongusu(self) -> None:
        n, tur = 0, None
        while True:
            rt = self.rt_al()
            if rt is not None:
                satir, tur = await run_in_threadpool(_ornek, rt, tur)
                self._satir_yaz(self._veri, satir)
            n += 1
            if n % 30 == 0:
                if _bos_gb() < MIN_BOS_GB:
                    self.son_hata = "Disk doluyor, kayıt bitirildi"
                elif self.sure > EN_UZUN_S:
                    self.son_hata = "Bir saat doldu, kayıt bitirildi"
                else:
                    self.son_hata = self._dusen_gorev() or self.son_hata
                    await asyncio.sleep(1 / 15)
                    continue
                asyncio.ensure_future(kayitci.bitir())  # noqa: RUF006
                return
            await asyncio.sleep(1 / 15)

    def _dusen_gorev(self) -> str | None:
        for g in self.gorevler:
            if g.done() and not g.cancelled() and g.exception() is not None:
                return f"Bir kaynak durdu: {g.exception()}"
        return None

    # --- bitiş -------------------------------------------------------------------------

    async def bitir(self) -> dict:
        if self._bitiyor:
            await self.bitti.wait()
            return self.durum()
        self._bitiyor = True
        sure = self.sure
        for g in self.gorevler:
            g.cancel()
        await asyncio.gather(*self.gorevler, return_exceptions=True)
        for a in self.akislar.values():
            a.kapat()
        if self._kuyruk is not None:
            broker.unsubscribe(*self._kuyruk)
        for f in (self._veri, self._olay, self._canli, self._harita):
            if f is not None:
                f.close()
        ozet = {
            "id": self.id,
            "ad": self.ad,
            "kisi": self.kisi,
            "baslangic": self.baslangic.isoformat(timespec="seconds"),
            "sure_s": round(sure, 1),
            "akislar": {
                a.ad: {
                    "kare": a.kare,
                    "fps": round(a.kare / sure, 1) if sure > 0 else 0,
                    "mb": round(a.bayt / 1e6, 1),
                    "donus": self._donus(a.ad),
                }
                for a in self.akislar.values()
            },
            "okuma": self._olay_sayisi,
            "hata": self.son_hata,
        }
        (self.yol / "ozet.json").write_text(
            json.dumps(ozet, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        self.bitti.set()
        log.info("Çekim bitti: %s (%.0f sn)", self.id, sure)
        return ozet

    def _donus(self, ad: str) -> int:
        """Ters takılı kamera: kareler olduğu gibi yazılır, çeviren betik döndürür (kayıpsız)."""
        dev = self.hub.devices.get(ad)
        return dev.node.rotation if dev is not None else 0

    def durum(self) -> dict:
        return {
            "id": self.id,
            "ad": self.ad,
            "sure_s": round(self.sure, 1),
            "akislar": {a.ad: a.kare for a in list(self.akislar.values())},
            "mb": round(sum(a.bayt for a in list(self.akislar.values())) / 1e6, 1),
            "okuma": self._olay_sayisi,
            "hata": self.son_hata,
        }


_TR = str.maketrans("çğıöşüâîûİ", "cgiosuaiui")


def _bos_gb() -> float:
    return shutil.disk_usage(get_settings().data_dir).free / 1e9


def _png16(depth_m: np.ndarray) -> bytes:
    mm = np.clip(np.nan_to_num(depth_m) * 1000, 0, 65535).astype(np.uint16)
    buf = io.BytesIO()
    Image.fromarray(mm).save(buf, "PNG", compress_level=1)
    return buf.getvalue()


def _ornek(rt, son_tur: Any) -> tuple[dict, Any]:
    """Robotun o anki durumu. `son_tur`: en son yazılan LiDAR turu; aynı tur iki kez yazılmaz."""
    s = rt.snapshot()
    satir = {
        k: s.get(k)
        for k in ("mode", "source", "gear", "v", "w", "x", "y", "yaw", "state", "estop",
                  "battery_v", "duty", "current", "front_view", "pose_reliable")
    }  # fmt: skip
    satir["engel"] = (s.get("safety") or {}).get("level")
    if rt.mast is not None:
        m = rt.mast.state()
        satir["direk"] = {"yon": m.direction, "guc": m.power}
    h = rt.haritaci.status(1 << 30)  # iz gönderme: yalnız konum
    satir["harita"] = {
        k: h.get(k) for k in ("state", "pose", "located", "score", "map", "distance_m") if k in h
    }
    tur = rt.lidar.latest() if rt.lidar is not None else None
    if tur is not None and tur is not son_tur:
        xy = rt.lidar_xy()  # robot ekseninde bütün noktalar: x0, y0, x1, y1…
        if xy is not None:
            satir["lidar"] = np.round(xy, 3).ravel().tolist()
    return satir, tur


# --- robotun ölçüleri ve kalibrasyonu ---------------------------------------------------------


async def robot_bilgisi(hub, rt) -> dict:
    """Video ve çizimler için tek dosyada: ayarlar, ölçüler, kameralar, haritalar, sürümler.
    Parola, anahtar ve güvenlik ayarları girmez."""
    kameralar = []
    if hub is not None:
        try:
            kameralar = await hub.statuses()
        except Exception as e:  # kamera listesi kaydı engellemesin
            kameralar = [{"hata": str(e)}]
    return await run_in_threadpool(_bilgi, rt, kameralar)


def _bilgi(rt, kameralar: list[dict]) -> dict:
    from sqlalchemy import select

    from .. import __version__
    from ..db import SessionLocal
    from ..models import Rack, Warehouse

    ayarlar = store.dump()
    ayarlar.pop("security", None)
    ayarlar.get("cameras", {}).pop("shared_key", None)
    with SessionLocal() as session:
        depolar = [
            {
                **_satir(w),
                "raflar": [
                    _satir(r)
                    for r in session.scalars(select(Rack).where(Rack.warehouse_id == w.id))
                ],
            }
            for w in session.scalars(select(Warehouse))
        ]
    out: dict[str, Any] = {
        "tarih": datetime.now().astimezone().isoformat(timespec="seconds"),
        "surum": __version__,
        "simulasyon": store.simulation,
        "olculer": olculer(),
        "ayarlar": ayarlar,
        "kameralar": kameralar,
        "depolar": depolar,
    }
    if rt is not None:
        out["cihazlar"] = rt.devices()
        out["haritalar"] = rt.haritaci.maps()
        if rt.depth is not None:  # fx, fy, cx, cy; görüntü boyutuna bölünmüş
            out["realsense_ic_parametre"] = {v: rt.depth.intrinsics(v) for v in ("color", "depth")}
    return out


def _satir(nesne) -> dict:
    out = {}
    for c in nesne.__table__.columns:
        v = getattr(nesne, c.key)
        out[c.key] = v if isinstance(v, (str, int, float, bool, dict, list, type(None))) else str(v)
    return out


def olculer() -> list[dict]:
    """Videoda gösterilecek başlıca ölçüler. Değerler Ayarlar'da ne yazıyorsa odur."""
    r, s, li, d = store.robot, store.safety, store.lidar, store.depth

    def cm(ad: str, metre: float) -> dict:
        return {"ad": ad, "deger": round(metre * 100, 1), "birim": "cm"}

    satirlar = [
        cm("Gövde uzunluğu", s.robot_length_m),
        cm("Gövde genişliği", s.robot_width_m),
        cm("Üst plakanın yerden yüksekliği", r.deck_height_m),
        cm("Teker çapı", r.wheel_diameter_m),
        cm("Teker genişliği", r.wheel_width_m),
        cm("Sol ve sağ teker arası", r.track_width_m),
        cm("Ön ve arka teker arası", r.wheelbase_m),
        cm("LiDAR yüksekliği", li.z_m),
        cm("Derinlik kamerası yüksekliği", d.z_m),
        cm("Direğin kaldırdığı yol", r.mast_travel_m),
        {"ad": "Elle sürüş hızı", "deger": r.manual_speed_mps, "birim": "m/s"},
        {"ad": "Otonom hız", "deger": r.auto_speed_mps, "birim": "m/s"},
        {"ad": "LiDAR görüş açısı", "deger": li.fov_deg, "birim": "°"},
    ]
    satirlar += [
        cm(f"{n.name} yüksekliği", n.height_mm / 1000) for n in store.cameras.nodes if n.enabled
    ]
    return satirlar


# --- tek kayıt -------------------------------------------------------------------------------


class Kayitci:
    """Aynı anda tek çekim."""

    def __init__(self) -> None:
        self.aktif: Cekim | None = None
        self._kilit = asyncio.Lock()

    async def basla(
        self, hub, rt_al: Callable[[], Any], ad: str, kisi: str, oku: Oku | None = None
    ) -> dict:
        async with self._kilit:
            if self.aktif is not None:
                raise CekimHatasi("Zaten kayıt yapılıyor")
            if _bos_gb() < MIN_BOS_GB:
                raise CekimHatasi(f"Diskte yer az ({_bos_gb():.1f} GB). Eski çekimleri silin.")
            c = Cekim(hub, rt_al, ad, kisi, oku)
            await c.basla()
            self.aktif = c
            log.info("Çekim başladı: %s (%s)", c.id, kisi)
            return c.durum()

    async def bitir(self) -> dict | None:
        async with self._kilit:
            c = self.aktif
            if c is None:
                return None
            try:
                return await c.bitir()
            finally:
                self.aktif = None

    def olay(self, tur: str, **veri: Any) -> None:
        if self.aktif is not None:
            self.aktif.olay(tur, **veri)

    def liste(self) -> list[dict]:
        out = []
        kok = _klasor()
        for d in sorted(kok.iterdir(), reverse=True) if kok.is_dir() else []:
            if self.aktif is not None and d.name == self.aktif.id:
                continue
            try:
                out.append(json.loads((d / "ozet.json").read_text(encoding="utf-8")))
            except (OSError, ValueError):
                if d.is_dir():  # sunucu kayıt sürerken kapandı: ham dosyalar yine çevrilebilir
                    out.append({"id": d.name, "ad": d.name, "yarim": True})
        return out


kayitci = Kayitci()
