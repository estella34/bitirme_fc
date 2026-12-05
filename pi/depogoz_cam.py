#!/usr/bin/env python3
"""DepoGöz kamera düğümü: Raspberry Pi'deki CSI kamerayı ağ üzerinden Jetson'a açar.

Her Raspberry Pi 3'e bir Arducam IMX519 (16 MP, otomatik odaklı) bağlıdır. Bu tek dosyalık
ajan kamerayı sürekli açık tutar ve küçük bir HTTP arayüzü sunar. Kod çözme burada
yapılmaz: Jetson kareyi çeker, çözer ve envantere işler.

  GET  /                    tarayıcıdan hızlı bakış (canlı görüntü)
  GET  /api/status          kimlik, sensör, kare hızı, odak, sıcaklık, uyarılar
  GET  /snapshot.jpg        son önizleme karesi            ?w=960&q=80
  GET  /snapshot.jpg?full=1 tam çözünürlüklü yeni çekim    (kod okuma için; ~1–3 sn)
  GET  /stream.mjpg         canlı görüntü (MJPEG)          ?w=960&fps=8
  POST /api/focus           {"position": 2.5}   mercek konumu, diyoptri (0 = sonsuz)
  POST /api/autofocus       bir kez otomatik odakla, bulunan konumu sabitle
  POST /api/controls        {"ExposureTime": 4000, "AnalogueGain": 4.0, ...}
  POST /api/shutdown        Pi'yi kapatır (Jetson kapanırken çağırır; `depogoz pi-kapat`)

Ağda bulunma: birkaç saniyede bir UDP 45454'e duyuru yayınlar; Jetson adresi buradan öğrenir
(DHCP adresi değişse de çalışır). Güvenlik: DEPOGOZ_KEY verilmişse her istekte
`X-DepoGoz-Key` başlığı aranır.

Ayarlar ortam değişkenleridir (/etc/default/depogoz-cam):
  DEPOGOZ_CAM_ID     kamera kimliği (cam1..cam4). Yoksa bilgisayar adından: depogoz-cam3 → cam3
  DEPOGOZ_PORT       8080
  DEPOGOZ_KEY        paylaşılan anahtar (Jetson'da Ayarlar → Kameralar ile aynı)
  DEPOGOZ_PREVIEW    önizleme boyutu, 1152x864
  DEPOGOZ_STILL      tam çekim boyutu, 4656x3496
  DEPOGOZ_FOCUS      açılıştaki mercek konumu (diyoptri); boşsa bir kez otomatik odak
  DEPOGOZ_HFLIP / DEPOGOZ_VFLIP   1: görüntüyü çevir
  DEPOGOZ_HAT_CHANNEL  Kamera Arducam CamArray HAT'e (B0388 dörtlü kit) takılıysa kullanılacak
                     giriş: 0..3 (HAT'teki RX0..RX3). Boş: HAT yok, kamera doğrudan Pi'de
  DEPOGOZ_HAT_BUS    HAT'in I2C hattı, 10 (Pi 3/4). Pi 5'te CAM1 için 4, CAM0 için 6

HAT'te ajan açılışta yalnız seçilen girişi etkinleştirir (tek kanal kipi); kare o kameranın
tam çözünürlüğüdür. Pi her açıldığında HAT dördü-bir-arada kipine döndüğü için seçim her
açılışta yeniden yapılır.

Bağımlılık: yalnız python3-picamera2 (Raspberry Pi OS Bullseye/Bookworm). Python 3.9+.
Kamera olmadan denemek için: `python3 depogoz_cam.py --mock` (Pillow gerekir).
"""

from __future__ import annotations

import argparse
import io
import json
import logging
import os
import re
import signal
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

VERSION = "1.3.0"
AF_TIMEOUT_S = 4.0  # otomatik odaklamada en çok bekleme
DISCOVERY_PORT = 45454
DISCOVERY_PERIOD_S = 3.0
BOUNDARY = "kare"

log = logging.getLogger("depogoz-cam")


def _size(text: str, default: tuple[int, int]) -> tuple[int, int]:
    m = re.fullmatch(r"\s*(\d+)\s*[xX×]\s*(\d+)\s*", text or "")
    return (int(m.group(1)), int(m.group(2))) if m else default


def default_cam_id() -> str:
    m = re.search(r"cam(\d+)", socket.gethostname().lower())
    return f"cam{m.group(1)}" if m else "cam1"


class Config:
    def __init__(self) -> None:
        env = os.environ
        self.cam_id = env.get("DEPOGOZ_CAM_ID") or default_cam_id()
        self.port = int(env.get("DEPOGOZ_PORT", "8080"))
        self.key = env.get("DEPOGOZ_KEY", "")
        self.preview = _size(env.get("DEPOGOZ_PREVIEW", ""), (1152, 864))
        self.still = _size(env.get("DEPOGOZ_STILL", ""), (4656, 3496))
        self.focus = float(env["DEPOGOZ_FOCUS"]) if env.get("DEPOGOZ_FOCUS") else None
        self.hflip = env.get("DEPOGOZ_HFLIP") == "1"
        self.vflip = env.get("DEPOGOZ_VFLIP") == "1"
        self.mock_code = env.get("DEPOGOZ_MOCK_CODE", "")
        hat = env.get("DEPOGOZ_HAT_CHANNEL", "").strip()
        self.hat_channel = int(hat) if hat else None
        if self.hat_channel is not None and not 0 <= self.hat_channel <= 3:
            raise SystemExit(f"DEPOGOZ_HAT_CHANNEL 0..3 olmalı, verilen: {hat}")
        self.hat_bus = int(env.get("DEPOGOZ_HAT_BUS", "10"))


class CameraError(RuntimeError):
    pass


# --------------------------------------------------------------------------- kamera

HAT_I2C_ADDR = 0x24  # CamArray HAT'in kanal seçici yongası
HAT_MODE_REG = 0x24
I2C_SLAVE = 0x0703


def hat_select(bus: int, channel: int) -> None:
    """CamArray HAT'i tek kanal kipine alır: 0x02, 0x12, 0x22, 0x32 → RX0..RX3.

    Arducam'ın `i2cset -y 10 0x24 0x24 0x22` komutunun karşılığı; i2c-tools gerekmez.
    Kullanıcının `i2c` grubunda olması yeter (sudo gerekmez).
    """
    import fcntl

    fd = os.open(f"/dev/i2c-{bus}", os.O_RDWR)
    try:
        fcntl.ioctl(fd, I2C_SLAVE, HAT_I2C_ADDR)
        os.write(fd, bytes([HAT_MODE_REG, (channel << 4) | 0x02]))
    finally:
        os.close(fd)


class BaseCamera:
    """Ortak iskelet: son kareyi tutar, istenen genişlikte JPEG'e çevirip önbelleğe alır."""

    model = "?"
    sensor = (0, 0)

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self._cond = threading.Condition()
        self._frame = None  # son önizleme karesi (PIL.Image ya da numpy RGB dizisi)
        self._seq = 0
        self._jpeg: dict[tuple[int, int], tuple[int, bytes]] = {}
        self._fps = 0.0
        self._error: str | None = None
        self._warning: str | None = None
        self._stop = threading.Event()
        self._io = threading.Lock()  # kamera donanımına tek seferde bir iş
        # Son tam çekimin parçaları (ms): sensör (kip değişimi + pozlama) ve JPEG'e çevirme.
        # Jetson yanıt başlığından okur, okuma süresini parçalarına ayırır.
        self.last_split: dict[str, float] = {}

    # Alt sınıflar doldurur
    def open(self) -> None: ...
    def close(self) -> None: ...
    def grab(self):
        raise NotImplementedError

    def capture_full(self, quality: int) -> bytes:
        raise NotImplementedError

    def focus_info(self) -> dict:
        return {"supported": False}

    def set_focus(self, position: float) -> dict:
        raise CameraError("Bu kamerada odak ayarı yok")

    def autofocus(self) -> dict:
        raise CameraError("Bu kamerada otomatik odak yok")

    def set_controls(self, values: dict) -> dict:
        raise CameraError("Bu kamerada ayar değiştirilemez")

    def extra_status(self) -> dict:
        return {}

    # Ortak
    def run(self) -> None:
        """Kareleri sürekli alır (kendi iş parçacığında)."""
        t0, n = time.monotonic(), 0
        while not self._stop.is_set():
            try:
                with self._io:
                    frame = self.grab()
            except Exception as e:  # kamera koptu / sürücü hatası: bekle, yeniden dene
                self._error = f"{type(e).__name__}: {e}"
                log.warning("Kare alınamadı: %s", self._error)
                self._stop.wait(1.0)
                continue
            with self._cond:
                self._frame = frame
                self._seq += 1
                self._error = None
                self._cond.notify_all()
            n += 1
            now = time.monotonic()
            if now - t0 >= 2.0:
                self._fps, t0, n = n / (now - t0), now, 0

    def stop(self) -> None:
        self._stop.set()

    def wait_frame(self, after: int = 0, timeout: float = 4.0) -> int:
        with self._cond:
            if not self._cond.wait_for(lambda: self._seq > after, timeout):
                raise CameraError(self._error or "Kameradan görüntü gelmiyor")
            return self._seq

    def preview_jpeg(self, width: int, quality: int, after: int = 0) -> tuple[bytes, int]:
        seq = self.wait_frame(after)
        key = (width, quality)
        with self._cond:
            hit = self._jpeg.get(key)
            if hit and hit[0] == seq:
                return hit[1], seq
            frame = self._frame
        data = encode_jpeg(frame, width, quality)
        with self._cond:
            self._jpeg[key] = (seq, data)
            if len(self._jpeg) > 6:
                self._jpeg.pop(next(iter(self._jpeg)))
        return data, seq

    def status(self) -> dict:
        return {
            "id": self.cfg.cam_id,
            "version": VERSION,
            "model": self.model,
            "sensor": list(self.sensor),
            "preview": list(self.cfg.preview),
            "still": list(self.cfg.still),
            "fps": round(self._fps, 1),
            "focus": self.focus_info(),
            "error": self._error,
            "warning": self._warning or system_warning(),
            "temp_c": cpu_temp(),
            "uptime_s": round(time.monotonic() - STARTED),
            "hat_channel": self.cfg.hat_channel,
            **self.extra_status(),
        }


def encode_jpeg(frame, width: int, quality: int) -> bytes:
    from PIL import Image

    img = frame if isinstance(frame, Image.Image) else Image.fromarray(frame)
    if width and img.width > width:
        img = img.resize((width, round(img.height * width / img.width)), Image.BILINEAR)
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


class PiCamera(BaseCamera):
    """picamera2 (libcamera) ile gerçek kamera."""

    def open(self) -> None:
        from picamera2 import Picamera2

        if self.cfg.hat_channel is not None:
            try:
                hat_select(self.cfg.hat_bus, self.cfg.hat_channel)
            except OSError as e:
                raise CameraError(
                    f"CamArray HAT'te RX{self.cfg.hat_channel} seçilemedi "
                    f"(i2c-{self.cfg.hat_bus}, 0x{HAT_I2C_ADDR:02x}): {e}. "
                    "HAT takılı mı, kullanıcı i2c grubunda mı?"
                ) from e
            log.info("CamArray HAT: yalnız RX%s etkin", self.cfg.hat_channel)
            time.sleep(0.2)
        self.cam = Picamera2()
        props = self.cam.camera_properties
        self.model = str(props.get("Model", "kamera"))
        self.sensor = tuple(props.get("PixelArraySize", self.cfg.still))
        self._lens: float | None = None
        self._still_size = self.cfg.still
        self._configure_preview()
        self.cam.start()
        time.sleep(1.0)  # pozlama ve beyaz dengesi otursun
        try:
            self._af_algo = "AfState" in self.cam.capture_metadata()
        except Exception as e:
            log.warning("Kare üst verisi okunamadı: %s", e)
        if self.focus_info()["supported"]:
            try:
                if self.cfg.focus is not None:
                    self.set_focus(self.cfg.focus)
                else:
                    self.autofocus()
            except Exception as e:
                log.warning("Açılışta odak ayarlanamadı: %s", e)
        else:
            self._warning = (
                "Odak denetimi yok: kamera ayar dosyasında odak algoritması (rpi.af) yok, "
                "mercek sabit kalıyor (docs/pi/KAMERA_DUGUMU.md §3)"
            )

    def _transform(self):
        from libcamera import Transform

        return Transform(hflip=self.cfg.hflip, vflip=self.cfg.vflip)

    def _controls(self) -> dict:
        """Kip değişse de (önizleme ↔ tam çekim) aynı odak kalsın."""
        if self._lens is None:
            return {}
        from libcamera import controls

        return {"AfMode": controls.AfModeEnum.Manual, "LensPosition": self._lens}

    def _configure_preview(self) -> None:
        # "BGR888" bellekte R,G,B sırasıdır (libcamera adlandırması); PIL'in beklediği düzen.
        # raw boyutu sensör kipini seçer: tam görüş alanlı 2×2 birleştirilmiş kip.
        half = (self.sensor[0] // 2, self.sensor[1] // 2)
        cfg = self.cam.create_preview_configuration(
            main={"size": self.cfg.preview, "format": "BGR888"},
            raw={"size": half},
            transform=self._transform(),
            controls=self._controls(),
            buffer_count=3,
        )
        self.cam.configure(cfg)

    def close(self) -> None:
        try:
            self.cam.stop()
            self.cam.close()
        except Exception:
            pass

    def grab(self):
        return self.cam.capture_array("main")

    def capture_full(self, quality: int) -> bytes:
        """Tam çözünürlüklü çekim: kısa süreliğine fotoğraf kipine geçer, sonra geri döner."""
        with self._io:
            last: Exception | None = None
            # Pi 3'te bellek (CMA) tam çözünürlüğe yetmeyebilir: yetmezse yarı boyuta düş.
            for size in (self._still_size, (self.sensor[0] // 2, self.sensor[1] // 2)):
                try:
                    cfg = self.cam.create_still_configuration(
                        main={"size": size, "format": "BGR888"},
                        transform=self._transform(),
                        controls=self._controls(),
                        buffer_count=1,
                    )
                    t0 = time.monotonic()
                    array = self.cam.switch_mode_and_capture_array(cfg, "main")
                    t1 = time.monotonic()
                    if size != self.cfg.still:
                        self._still_size = size
                        self._warning = (
                            f"Tam çözünürlük ({self.cfg.still[0]}×{self.cfg.still[1]}) alınamadı, "
                            f"{size[0]}×{size[1]} kullanılıyor. /boot/firmware/config.txt içinde "
                            "dtoverlay=vc4-kms-v3d,cma-320 deneyin."
                        )
                    data = encode_jpeg(array, 0, quality)
                    self.last_split = {
                        "sensor": (t1 - t0) * 1000,
                        "encode": (time.monotonic() - t1) * 1000,
                    }
                    return data
                except Exception as e:
                    last = e
                    log.warning("%s×%s çekim başarısız: %s", size[0], size[1], e)
                    try:  # kamera yarım kalmış kipte kalmasın
                        self.cam.stop()
                        self._configure_preview()
                        self.cam.start()
                    except Exception:
                        pass
            raise CameraError(f"Tam çözünürlüklü çekim başarısız: {last}")

    def focus_info(self) -> dict:
        ctrl = self.cam.camera_controls.get("LensPosition")
        # Ayar dosyasında odak algoritması (rpi.af) yoksa libcamera AfMode ve LensPosition'ı yine
        # listeler ama merceği sürmez (22 Kasım, stok imx519.json). Bunu karelerin üst verisinde
        # AfState olmamasından anlarız (open içinde ölçülür).
        if not ctrl or not getattr(self, "_af_algo", True):
            return {"supported": False}
        lo, hi, _default = ctrl
        return {
            "supported": True,
            "position": None if self._lens is None else round(self._lens, 2),
            "min": float(lo),
            "max": float(hi),
            "step": 0.05,
            "unit": "diyoptri",  # 1 / mesafe(m): 1.0 ≈ 1 m, 2.0 ≈ 0,5 m
        }

    def set_focus(self, position: float) -> dict:
        info = self.focus_info()
        if not info["supported"]:
            raise CameraError("Bu kamerada odak denetimi yok")
        self._lens = max(info["min"], min(info["max"], float(position)))
        self.cam.set_controls(self._controls())
        return {"position": round(self._lens, 2)}

    def autofocus(self) -> dict:
        if not self.focus_info()["supported"]:
            raise CameraError("Bu kamerada odak denetimi yok")
        # `autofocus_cycle()` zaman sınırsız bekler: kamera elle odak kipindeyken tetik reddedilir
        # ("Could not set AF_TRIGGER ... not Auto") ve çağrı kamerayı kilitli tutarak sonsuza dek
        # bekliyordu; önizleme ve çekim donuyordu (30 Kasım). Önce otomatik kipe alınır, tetik
        # verilir, en çok AF_TIMEOUT_S beklenir; olmazsa eski odağa dönülür.
        from libcamera import controls

        ok, position = False, None
        with self._io:
            try:
                self.cam.set_controls({"AfMode": controls.AfModeEnum.Auto})
                self.cam.capture_metadata()  # kip bir karede otursun
                self.cam.set_controls({"AfTrigger": controls.AfTriggerEnum.Start})
                end = time.monotonic() + AF_TIMEOUT_S
                scanned = False
                while time.monotonic() < end:
                    md = self.cam.capture_metadata()
                    state = md.get("AfState")
                    if state == controls.AfStateEnum.Scanning:
                        scanned = True
                    elif scanned and state in (
                        controls.AfStateEnum.Focused,
                        controls.AfStateEnum.Failed,
                    ):
                        ok = state == controls.AfStateEnum.Focused
                        position = md.get("LensPosition")
                        break
                else:
                    log.warning("Otomatik odak %.0f sn'de bitmedi; eski odak korunuyor", AF_TIMEOUT_S)
            finally:
                if ok and position is not None:
                    self._lens = float(position)  # bulunan konumu sabitle
                self.cam.set_controls(self._controls())  # elle odağa dön
        return {"ok": ok, "position": None if self._lens is None else round(self._lens, 2)}

    ALLOWED = {"ExposureTime", "AnalogueGain", "AeEnable", "AwbEnable", "Brightness", "Contrast", "Sharpness", "ExposureValue"}

    def set_controls(self, values: dict) -> dict:
        unknown = set(values) - self.ALLOWED
        if unknown:
            raise CameraError(f"İzin verilmeyen ayar: {', '.join(sorted(unknown))}")
        self.cam.set_controls(values)
        return {"applied": values}

class MockCamera(BaseCamera):
    """Kamerasız deneme: hareketli sentetik görüntü (isteğe bağlı QR koduyla)."""

    model = "mock"

    def open(self) -> None:
        from PIL import Image

        self.sensor = self.cfg.still
        self._lens = 1.0
        self._qr = None
        if self.cfg.mock_code:
            try:
                import numpy as np
                import zxingcpp

                bc = zxingcpp.create_barcode(self.cfg.mock_code, zxingcpp.BarcodeFormat.QRCode)
                self._qr = Image.fromarray(np.asarray(bc.to_image(scale=8))).convert("RGB")
            except Exception as e:
                log.warning("Sahte QR üretilemedi: %s", e)

    def _draw(self, size: tuple[int, int]):
        from PIL import Image, ImageDraw

        w, h = size
        img = Image.new("RGB", size, (46, 52, 60))
        d = ImageDraw.Draw(img)
        t = time.monotonic()
        x = int((t * 0.15 % 1.0) * w)
        d.rectangle([x, 0, x + max(4, w // 80), h], fill=(242, 121, 28))
        d.rectangle([0, h - h // 10, w, h - h // 14], fill=(47, 107, 228))
        d.text((20, 20), f"{self.cfg.cam_id} · sahte kamera · {time.strftime('%H:%M:%S')}", fill=(230, 236, 245))
        if self._qr is not None:
            side = min(h // 2, w // 3)
            qr = self._qr.resize((side, side), Image.NEAREST)
            px, py = (w - side) // 2, (h - side) // 2
            d.rectangle([px - side // 8, py - side // 8, px + side + side // 8, py + side + side // 8], fill=(250, 250, 246))
            img.paste(qr, (px, py))
        return img

    def grab(self):
        time.sleep(0.1)
        return self._draw(self.cfg.preview)

    def capture_full(self, quality: int) -> bytes:
        time.sleep(0.2)
        return encode_jpeg(self._draw(self.cfg.still), 0, quality)

    def focus_info(self) -> dict:
        return {"supported": True, "position": self._lens, "min": 0.0, "max": 15.0, "step": 0.05, "unit": "diyoptri"}

    def set_focus(self, position: float) -> dict:
        self._lens = max(0.0, min(15.0, float(position)))
        return {"position": self._lens}

    def autofocus(self) -> dict:
        time.sleep(0.3)
        self._lens = 1.2
        return {"ok": True, "position": self._lens}

    def set_controls(self, values: dict) -> dict:
        return {"applied": values}


# --------------------------------------------------------------------------- sistem

STARTED = time.monotonic()
_warn_cache: tuple[float, str | None] = (0.0, None)


def cpu_temp() -> float | None:
    try:
        with open("/sys/class/thermal/thermal_zone0/temp") as f:
            return round(int(f.read().strip()) / 1000, 1)
    except (OSError, ValueError):
        return None


def system_warning() -> str | None:
    """Besleme sorunu: Pi 3'te zayıf adaptör/kablo en sık görülen arıza nedenidir."""
    global _warn_cache
    now = time.monotonic()
    if now - _warn_cache[0] < 10:
        return _warn_cache[1]
    text = None
    try:
        out = subprocess.run(
            ["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=2, check=False
        ).stdout
        flags = int(out.strip().split("=")[1], 16)
        if flags & 0x1:
            text = "Düşük voltaj: güç adaptörünü / kabloyu değiştirin (5 V 2,5 A)"
        elif flags & 0x4:
            text = "İşlemci ısındığı için yavaşlatıldı"
        elif flags & 0x10000:
            text = "Açılıştan beri düşük voltaj görüldü"
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        pass
    _warn_cache = (now, text)
    return text


def broadcast_addresses() -> list[str]:
    """Her ağ arayüzünün yayın adresi (Ethernet ve Wi-Fi ikisi de açıksa ikisine de duyur)."""
    found = []
    try:
        out = subprocess.run(
            ["ip", "-4", "-o", "addr", "show"], capture_output=True, text=True, timeout=2, check=False
        ).stdout
        found = re.findall(r"\bbrd (\d+\.\d+\.\d+\.\d+)", out)
    except (OSError, subprocess.SubprocessError):
        pass
    return found or ["255.255.255.255"]


def announce(cfg: Config, camera: BaseCamera, stop: threading.Event) -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    while not stop.is_set():
        msg = json.dumps(
            {"svc": "depogoz-cam", "id": cfg.cam_id, "port": cfg.port, "v": VERSION, "model": camera.model}
        ).encode()
        for addr in broadcast_addresses():
            try:
                sock.sendto(msg, (addr, DISCOVERY_PORT))
            except OSError:
                pass
        stop.wait(DISCOVERY_PERIOD_S)
    sock.close()


# --------------------------------------------------------------------------- kapatma

# Jetson kapanırken Pi'ler de kapansın diye (Jetson'da depogoz-pi-kapat birimi). Servis kullanıcısı
# root değildir; kur.sh yalnız bu komut için parolasız sudo izni verir (/etc/sudoers.d/depogoz-cam).
# Pi'nin gücü çalışırken çekilince SD kart bozuluyordu (22 Kasım); kapatma düzgün yapılmalı.
POWEROFF_CMD = ["sudo", "-n", "/usr/bin/systemctl", "poweroff"]


def can_poweroff() -> bool:
    """Servis kullanıcısının parolasız kapatma izni var mı?"""
    try:
        r = subprocess.run(["sudo", "-n", "-l", *POWEROFF_CMD[2:]], capture_output=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0


def poweroff() -> None:
    log.warning("Kapatma isteği: Pi kapatılıyor")
    try:
        subprocess.run(POWEROFF_CMD, check=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        log.error("Pi kapatılamadı: %s", e)


# --------------------------------------------------------------------------- HTTP

PAGE = """<!doctype html><meta charset="utf-8"><title>DepoGöz {id}</title>
<style>body{{margin:0;background:#0a111b;color:#e4ecf5;font:14px system-ui}}
h1{{font-size:16px;margin:12px 16px}}img{{display:block;width:100%;max-width:1152px}}
p{{margin:8px 16px;color:#8ea3bb}}</style>
<h1>DepoGöz kamera düğümü · {id}</h1><img src="stream.mjpg?w=960&fps=8" alt="canlı görüntü">
<p>Bu sayfa yalnız hızlı denetim içindir. Kameralar DepoGöz arayüzünden yönetilir.</p>"""


def make_handler(cfg: Config, camera: BaseCamera):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = f"depogoz-cam/{VERSION}"

        def log_message(self, fmt, *args) -> None:  # istek başına satır yazma (journal dolmasın)
            pass

        # -- yardımcılar --
        def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, data, code: int = 200) -> None:
            self._send(code, json.dumps(data).encode(), "application/json")

        def _error(self, code: int, text: str) -> None:
            self._send(code, text.encode(), "text/plain; charset=utf-8")

        def _authorized(self) -> bool:
            if not cfg.key or self.headers.get("X-DepoGoz-Key") == cfg.key:
                return True
            self._error(401, "Anahtar gerekli (X-DepoGoz-Key)")
            return False

        def _body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            if length > 65536:
                raise ValueError("gövde çok büyük")
            data = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(data, dict):
                raise ValueError("JSON nesnesi bekleniyor")
            return data

        # -- uçlar --
        def do_GET(self) -> None:
            url = urlsplit(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            if not self._authorized():
                return
            try:
                if url.path == "/":
                    self._send(200, PAGE.format(id=cfg.cam_id).encode(), "text/html; charset=utf-8")
                elif url.path == "/api/status":
                    self._json(camera.status())
                elif url.path == "/snapshot.jpg":
                    quality = max(30, min(95, int(q.get("q", "90" if q.get("full") else "80"))))
                    extra = {}
                    if q.get("full") in ("1", "true"):
                        t0 = time.monotonic()
                        camera.last_split = {}
                        data = camera.capture_full(quality)
                        # Süre başlıkları (ms): Jetson aktarım süresini bunlardan ayırır.
                        extra["X-Capture-Ms"] = f"{(time.monotonic() - t0) * 1000:.0f}"
                        for part, ms in camera.last_split.items():
                            extra[f"X-{part.capitalize()}-Ms"] = f"{ms:.0f}"
                    else:
                        data, _ = camera.preview_jpeg(int(q.get("w", "960")), quality)
                    self._send(200, data, "image/jpeg", extra)
                elif url.path == "/stream.mjpg":
                    self._stream(int(q.get("w", "960")), float(q.get("fps", "8")))
                else:
                    self._error(404, "Bulunamadı")
            except CameraError as e:
                self._error(503, str(e))
            except (ValueError, KeyError) as e:
                self._error(400, f"Geçersiz istek: {e}")
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _stream(self, width: int, fps: float) -> None:
            self.send_response(200)
            self.send_header("Content-Type", f"multipart/x-mixed-replace; boundary={BOUNDARY}")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            period = 1.0 / max(0.5, min(fps, 30.0))
            seq = 0
            try:
                while True:
                    t0 = time.monotonic()
                    data, seq = camera.preview_jpeg(width, 75, seq)
                    self.wfile.write(
                        f"--{BOUNDARY}\r\nContent-Type: image/jpeg\r\nContent-Length: {len(data)}\r\n\r\n".encode()
                    )
                    self.wfile.write(data + b"\r\n")
                    wait = period - (time.monotonic() - t0)
                    if wait > 0:
                        time.sleep(wait)
            except (BrokenPipeError, ConnectionResetError, CameraError):
                pass
            self.close_connection = True

        def _shutdown(self) -> None:
            if camera.model == "mock":
                # Sahte kamerayla (geliştirme bilgisayarı) asla gerçekten kapatma
                log.info("Kapatma isteği (deneme kipi: kapatılmadı)")
                self._json({"ok": True, "dry_run": True, "message": f"{cfg.cam_id}: deneme, kapatılmadı"})
                return
            if not can_poweroff():
                self._error(503, "Pi kendini kapatamıyor: kapatma izni yok (Pi'de sudo ./kur.sh'yi yeniden çalıştırın)")
                return
            self._json({"ok": True, "message": f"{cfg.cam_id} kapanıyor"})
            # yanıt gittikten sonra kapat
            threading.Timer(1.0, poweroff).start()

        def do_POST(self) -> None:
            if not self._authorized():
                return
            path = urlsplit(self.path).path
            try:
                body = self._body()
                if path == "/api/focus":
                    self._json(camera.set_focus(float(body["position"])))
                elif path == "/api/autofocus":
                    self._json(camera.autofocus())
                elif path == "/api/controls":
                    self._json(camera.set_controls(body))
                elif path == "/api/shutdown":
                    self._shutdown()
                else:
                    self._error(404, "Bulunamadı")
            except CameraError as e:
                self._error(503, str(e))
            except (ValueError, KeyError, TypeError) as e:
                self._error(400, f"Geçersiz istek: {e}")

    return Handler


def serve(cfg: Config, mock: bool = False, announce_enabled: bool = True) -> tuple[ThreadingHTTPServer, BaseCamera, threading.Event]:
    """Kamerayı ve sunucuyu kurar (başlatmaz). Dönüş: (sunucu, kamera, durdurma olayı)."""
    camera: BaseCamera = MockCamera(cfg) if mock else PiCamera(cfg)
    camera.open()
    stop = threading.Event()
    threading.Thread(target=camera.run, name="kamera", daemon=True).start()
    if announce_enabled:
        threading.Thread(target=announce, args=(cfg, camera, stop), name="duyuru", daemon=True).start()
    server = ThreadingHTTPServer(("0.0.0.0", cfg.port), make_handler(cfg, camera))
    server.daemon_threads = True
    return server, camera, stop


def main() -> None:
    parser = argparse.ArgumentParser(description="DepoGöz kamera düğümü")
    parser.add_argument("--mock", action="store_true", help="kamera yerine sentetik görüntü")
    parser.add_argument("--port", type=int, help="DEPOGOZ_PORT yerine")
    parser.add_argument("--id", help="DEPOGOZ_CAM_ID yerine")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    cfg = Config()
    if args.port:
        cfg.port = args.port
    if args.id:
        cfg.cam_id = args.id
    server, camera, stop = serve(cfg, mock=args.mock or os.environ.get("DEPOGOZ_MOCK") == "1")
    log.info(
        "Kamera düğümü %s hazır: http://0.0.0.0:%s · %s %sx%s%s",
        cfg.cam_id, cfg.port, camera.model, *camera.sensor, " · anahtar korumalı" if cfg.key else "",
    )

    def shutdown(*_):
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    try:
        server.serve_forever()
    finally:
        stop.set()
        camera.stop()
        camera.close()


if __name__ == "__main__":
    main()
