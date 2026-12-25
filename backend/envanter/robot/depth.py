"""Öndeki derinlik kamerası (Intel RealSense D435): gerçek ve sanal.

İki işe yarar:
  - Engel koruması: 2B LiDAR'ın dilimine girmeyen alçak ve yüksek engelleri yakalar.
  - 3B harita: derinlik noktaları dijital ikizdeki nokta bulutuna eklenir.
Renkli akış (varsa) sürüş ekranındaki "ön görüş" içindir.

`pyrealsense2` isteğe bağlıdır; kurulu değilse ya da kamera takılı değilse cihaz
"çevrimdışı" görünür, sistemin geri kalanı çalışır.

Dikkat: pyrealsense2'nin çağrıları Python'un genel kilidini (GIL) bırakmaz. Kamera takılı
değilken `pipeline.start()` ~15 sn, `wait_for_frames()` zaman aşımı kadar bütün süreci
dondurur (19 Kasım 2026'da Jetson'da görüldü: sürüş kartı bağlantısı 15 sn'de bir koptu,
arayüz dondu). Bu yüzden kamera önce USB'de aranır (sysfs, kilitsiz) ve kareler
bekleyerek değil `poll_for_frames()` ile alınır.
"""

from __future__ import annotations

import logging
import math
import sys
import threading
import time
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from ..services.camera import encode_jpeg
from ..services.settings_store import DepthSettings
from .world import SimWorld

log = logging.getLogger("depogoz.derinlik")

PROCESS_PERIOD_S = 0.16  # nokta bulutu en çok ~6 Hz üretilir
FRAME_STALL_S = 3.0  # bu kadar süre kare gelmezse akış yeniden kurulur
INTEL_VID = "8086"
_USB_ROOT = "/sys/bus/usb/devices"


def realsense_on_usb(root: str = _USB_ROOT) -> bool | None:
    """USB'de Intel RealSense takılı mı? Linux dışında bilinemez: None."""
    import glob
    import os

    if not sys.platform.startswith("linux") or not os.path.isdir(root):
        return None
    for dev in glob.glob(os.path.join(root, "*")):
        try:
            with open(os.path.join(dev, "idVendor")) as f:
                if f.read().strip() != INTEL_VID:
                    continue
            with open(os.path.join(dev, "product")) as f:
                if "realsense" in f.read().lower():
                    return True
        except OSError:
            continue
    return False


TARGET_POINTS = 2500


@dataclass
class DepthFrame:
    stamp: float
    points: np.ndarray  # (N, 3) robot ekseni: ileri, sol, yukarı (m)


class DepthCamera(Protocol):
    kind: str

    def start(self) -> None: ...
    def stop(self) -> None: ...
    def latest(self) -> DepthFrame | None: ...
    def status(self) -> dict: ...
    def jpeg(self, view: str = "color", max_w: int = 640) -> bytes | None: ...
    def jpeg_frame(self, view: str = "color", max_w: int = 640) -> tuple[int, bytes] | None: ...
    def frame_seq(self, view: str = "color") -> int: ...
    def intrinsics(self, view: str = "color") -> tuple[float, float, float, float] | None: ...


def project(
    depth_m: np.ndarray, fx: float, fy: float, cx: float, cy: float, cfg: DepthSettings
) -> np.ndarray:
    """Derinlik görüntüsünü (m; 0 = geçersiz) robot eksenindeki noktalara çevirir."""
    h, w = depth_m.shape
    stride = max(1, round(math.sqrt(h * w / TARGET_POINTS)))
    z = depth_m[::stride, ::stride]
    vs, us = np.mgrid[0:h:stride, 0:w:stride]
    ok = (z > 0.05) & (z < cfg.max_range_m)
    z = z[ok].astype(np.float64)
    xc = (us[ok] + 0.5 - cx) / fx * z  # kamera ekseni: x sağ, y aşağı, z ileri
    yc = (vs[ok] + 0.5 - cy) / fy * z
    pitch = math.radians(cfg.pitch_deg)
    cp, sp = math.cos(pitch), math.sin(pitch)
    return np.column_stack([cp * z - sp * yc + cfg.x_m, -xc + cfg.y_m, -sp * z - cp * yc + cfg.z_m])


def _colormap() -> np.ndarray:
    """Yakın = turuncu, uzak = lacivert; BGR, 256 kademe."""
    stops = np.array(
        [[255, 241, 220], [242, 121, 28], [196, 60, 90], [47, 107, 228], [14, 23, 37]],
        dtype=np.float64,
    )
    t = np.linspace(0, len(stops) - 1, 256)
    i = np.minimum(t.astype(int), len(stops) - 2)
    f = (t - i)[:, None]
    rgb = stops[i] * (1 - f) + stops[i + 1] * f
    return rgb[:, ::-1].astype(np.uint8)


_LUT = _colormap()


def colorize(depth_m: np.ndarray, max_range: float) -> np.ndarray:
    idx = np.clip(depth_m / max_range * 255, 0, 255).astype(np.uint8)
    img = _LUT[idx]
    img[depth_m <= 0] = (8, 8, 8)
    return img


def _norm_intr(i) -> tuple[float, float, float, float]:
    """pyrealsense2 iç parametrelerini görüntü boyutuna böler."""
    return (i.fx / i.width, i.fy / i.height, i.ppx / i.width, i.ppy / i.height)


class _Base:
    kind = "?"

    def __init__(self, cfg: DepthSettings) -> None:
        self.cfg = cfg
        self._lock = threading.Lock()
        self._frame: DepthFrame | None = None
        self._depth: np.ndarray | None = None
        self._color: np.ndarray | None = None
        self._error: str | None = None
        self._connected = False
        self._info: dict = {}
        self._fps = 0.0
        self._jpeg_cache: tuple | None = None
        # Her yeni karede artan sıra numarası: sürüş ekranı "şundan yenisi" diye bekler, aynı
        # kareyi iki kez almaz, kameranın kendi temposunda akar.
        self._seq = {"color": 0, "depth": 0}
        # Görüntü genişliğine/yüksekliğine bölünmüş iç parametreler (fx, fy, cx, cy): sürüş
        # ekranı yerdeki mesafe çizgilerini bunlarla görüntüye izdüşürür. Ölçeklemeden bağımsız.
        self._intr: dict[str, tuple[float, float, float, float] | None] = {
            "color": None,
            "depth": None,
        }

    def latest(self) -> DepthFrame | None:
        with self._lock:
            return self._frame

    def _source(self, view: str) -> str:
        """jpeg(view) hangi görüntüyü verir: renkli yoksa derinlik haritası."""
        return "color" if view == "color" and self._color is not None else "depth"

    def intrinsics(self, view: str = "color") -> tuple[float, float, float, float] | None:
        with self._lock:
            return self._intr[self._source(view)]

    def frame_seq(self, view: str = "color") -> int:
        with self._lock:
            return self._seq[self._source(view)]

    def status(self) -> dict:
        with self._lock:
            age = time.monotonic() - self._frame.stamp if self._frame else None
            return {
                "kind": self.kind,
                "connected": self._connected,
                "fps": round(self._fps, 1),
                "age_s": round(age, 2) if age is not None else None,
                "points": len(self._frame.points) if self._frame else 0,
                "color": self._color is not None,
                "error": self._error,
                **self._info,
            }

    def jpeg(self, view: str = "color", max_w: int = 640) -> bytes | None:
        got = self.jpeg_frame(view, max_w)
        return got[1] if got else None

    def jpeg_frame(self, view: str = "color", max_w: int = 640) -> tuple[int, bytes] | None:
        """Son karenin JPEG'i ve sıra numarası."""
        with self._lock:
            source = self._source(view)
            src = self._color if source == "color" else self._depth
            seq = self._seq[source]
        if src is None:
            return None
        # Aynı kare birden çok sekmeye / istemciye gidiyorsa bir kez sıkıştır.
        key = (source, seq, view, max_w)
        cached = self._jpeg_cache
        if cached is not None and cached[0] == key:
            return seq, cached[1]
        if source == "color":
            data = encode_jpeg(src, max_w, 82)
        else:
            img = colorize(src, self.cfg.max_range_m)
            if img.shape[1] < max_w:  # küçük sanal görüntüyü bloklu büyüt
                k = max(1, max_w // img.shape[1])
                img = np.repeat(np.repeat(img, k, axis=0), k, axis=1)
            data = encode_jpeg(img, max_w, 80)
        self._jpeg_cache = (key, data)
        return seq, data


    def record_depth(self) -> tuple[int, np.ndarray] | None:
        """Video çekimi için son derinlik görüntüsü (m)."""
        with self._lock:
            return None if self._depth is None else (self._seq["depth"], self._depth)

    def record_frame(self, view: str, max_w: int, quality: int) -> tuple[int, bytes] | None:
        """Video çekimi için son kare: yüksek kaliteli, canlı görüntünün önbelleğine dokunmaz."""
        with self._lock:
            source = self._source(view)
            src = self._color if source == "color" else self._depth
            seq = self._seq[source]
        if src is None:
            return None
        img = src if source == "color" else colorize(src, self.cfg.max_range_m)
        return seq, encode_jpeg(img, max_w, quality)


class SimDepth(_Base):
    kind = "sim"

    def __init__(self, world: SimWorld, cfg: DepthSettings) -> None:
        super().__init__(cfg)
        self.world = world
        self._running = False
        self._made_at = -1.0  # son karenin sanal zamanı
        self._info = {"model": "Sanal derinlik kamerası"}
        fx, fy, cx, cy = world.depth_intrinsics()
        w, h = 2 * cx, 2 * cy
        self._intr["depth"] = (fx / w, fy / h, cx / w, cy / h)

    def start(self) -> None:
        self._running = self._connected = True

    def stop(self) -> None:
        self._running = self._connected = False

    def latest(self) -> DepthFrame | None:
        if not self._running:
            return None
        with self._lock:
            if self._frame is None or self.world.t - self._made_at >= PROCESS_PERIOD_S:
                self._made_at = self.world.t
                depth = self.world.depth_image(
                    (self.cfg.x_m, self.cfg.y_m, self.cfg.z_m),
                    math.radians(self.cfg.pitch_deg),
                    self.cfg.max_range_m,
                )
                self._depth = depth
                self._seq["depth"] += 1
                self._frame = DepthFrame(
                    time.monotonic(), project(depth, *self.world.depth_intrinsics(), self.cfg)
                )
                self._fps = 1 / PROCESS_PERIOD_S
            return self._frame


class RealSenseDepth(_Base):
    kind = "realsense"

    def __init__(self, cfg: DepthSettings) -> None:
        super().__init__(cfg)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="realsense", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=4)

    def _run(self) -> None:
        try:
            import pyrealsense2 as rs
        except ImportError:
            with self._lock:
                self._error = "pyrealsense2 kurulu değil (pip install pyrealsense2)"
            return
        while not self._stop.is_set():
            if realsense_on_usb() is False:  # takılı değil: kütüphaneyi hiç çağırma
                with self._lock:
                    self._connected, self._frame = False, None
                    self._error = "RealSense USB'de görünmüyor (takılı mı?)"
                self._stop.wait(2.0)
                continue
            pipeline = rs.pipeline()
            started = False
            try:
                config = rs.config()
                if self.cfg.serial:
                    config.enable_device(self.cfg.serial)
                config.enable_stream(
                    rs.stream.depth, self.cfg.width, self.cfg.height, rs.format.z16, self.cfg.fps
                )
                if self.cfg.color:
                    cw, ch = (int(v) for v in self.cfg.color_res.split("x"))
                    config.enable_stream(rs.stream.color, cw, ch, rs.format.bgr8, self.cfg.fps)
                profile = pipeline.start(config)
                started = True
                device = profile.get_device()
                scale = device.first_depth_sensor().get_depth_scale()
                intr = (
                    profile.get_stream(rs.stream.depth).as_video_stream_profile().get_intrinsics()
                )
                norm = {"depth": _norm_intr(intr), "color": None}
                if self.cfg.color:
                    norm["color"] = _norm_intr(
                        profile.get_stream(rs.stream.color)
                        .as_video_stream_profile()
                        .get_intrinsics()
                    )
                usb = (
                    device.get_info(rs.camera_info.usb_type_descriptor)
                    if device.supports(rs.camera_info.usb_type_descriptor)
                    else ""
                )
                with self._lock:
                    self._connected, self._error = True, None
                    self._intr = norm
                    self._info = {
                        "model": device.get_info(rs.camera_info.name),
                        "serial": device.get_info(rs.camera_info.serial_number),
                        "usb": usb,
                        # USB 2'de bağlantı yavaş ve kopuyor: Jetson'ın mavi USB-A girişine takın.
                        "warning": "USB 2 bağlantısı: USB 3 girişine takın"
                        if usb.startswith("2")
                        else None,
                    }
                log.info("RealSense bağlandı: %s", self._info)
                last, t0, n = 0.0, time.monotonic(), 0
                got = time.monotonic()
                while not self._stop.is_set():
                    frames = pipeline.poll_for_frames()  # beklemez: süreci dondurmaz
                    now = time.monotonic()
                    if not frames:
                        if now - got > FRAME_STALL_S:
                            raise RuntimeError("RealSense'ten kare gelmiyor")
                        time.sleep(0.01)
                        continue
                    got = now
                    n += 1
                    if now - t0 >= 2.0:
                        self._fps, t0, n = n / (now - t0), now, 0
                    # Renkli kare her gelişte saklanır: sürüş ekranındaki ön görüş kameranın
                    # kare hızında akar. Nokta bulutu (engel koruması) aşağıda ~6 Hz kalır.
                    c = frames.get_color_frame() if self.cfg.color else None
                    if c:
                        color = np.asanyarray(c.get_data()).copy()
                        with self._lock:
                            self._color = color
                            self._seq["color"] += 1
                    if now - last < PROCESS_PERIOD_S:
                        continue
                    last = now
                    d = frames.get_depth_frame()
                    if not d:
                        continue
                    depth = np.asanyarray(d.get_data()).astype(np.float32) * scale
                    frame = DepthFrame(
                        now, project(depth, intr.fx, intr.fy, intr.ppx, intr.ppy, self.cfg)
                    )
                    with self._lock:
                        self._depth, self._frame = depth, frame
                        self._seq["depth"] += 1
                        if not self.cfg.color:
                            self._color = None
            except Exception as e:  # kamera yok, kablo çıktı, akış açılamadı
                with self._lock:
                    self._error = str(e) or type(e).__name__
            finally:
                if started:
                    try:
                        pipeline.stop()
                    except Exception:
                        pass
                with self._lock:
                    self._connected = False
                    self._frame = None
                    # kopunca son kare donmuş görüntü olarak sunulmasın
                    self._color = self._depth = None
            self._stop.wait(3.0)
