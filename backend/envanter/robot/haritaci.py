"""Haritalama oturumu: robot elle sürülürken LiDAR turlarından harita çıkarır ve kaydeder.

Hesap ayrı bir iş parçacığındadır; robot denetim döngüsü yalnız son turu bırakır (`offer`) ve
hiç beklemez. Haritalama robotu hareket ettirmez, yalnız dinler.

Kayıt: `<veri>/haritalar/<kimlik>/` içinde ROS map_server ile aynı biçim (`harita.pgm`,
`harita.yaml`), arayüz için `harita.png` ve `bilgi.json`.
"""

from __future__ import annotations

import io
import json
import logging
import math
import re
import shutil
import threading
import time
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .slam import RES, ScanSlam, SlamState, rot

log = logging.getLogger("depogoz.harita")

SOURCES = ("lidar", "birlikte", "enkoder")
IMAGE_PERIOD_S = 0.8
RETURN_PERIOD_S = 2.0
FAST_V, FAST_W = 0.35, 0.9  # bundan hızlısı haritayı bulandırır
NO_SCAN_S = 1.0
ID_RE = re.compile(r"^[0-9]{8}-[0-9]{6}(-[0-9]+)?$")


class HaritaError(RuntimeError):
    """İstek şu an yerine getirilemiyor (API 409 döner)."""


def png_bytes(img: np.ndarray) -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.fromarray(img, "L").save(buf, "PNG", compress_level=3)
    return buf.getvalue()


@dataclass
class _Session:
    source: str
    name: str
    started: float
    slam: ScanSlam
    trail: list[tuple[float, float]] = field(default_factory=list)
    scan: list[float] = field(default_factory=list)
    odom_kind: str = "yok"
    speed: tuple[float, float] = (0.0, 0.0)
    last_scan: float = 0.0
    return_error: tuple[float, float] | None = None
    version: int = 0
    png: bytes | None = None
    frame: dict = field(default_factory=dict)  # görüntünün boyu ve sol alt köşesi
    progress: float = 0.0


class Haritaci:
    def __init__(self, root: Path) -> None:
        self.root = root
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        self._inbox: tuple | None = None
        self._last_stamp: float | None = None
        self._s: _Session | None = None
        self._state = "bos"  # bos | calisiyor | bitiriliyor
        self._command: str | None = None
        self._error: str | None = None
        self._last_saved: str | None = None

    # --- robot denetim döngüsünden -----------------------------------------------------------

    @property
    def active(self) -> bool:
        return self._state == "calisiyor"

    def offer(self, stamp: float, pts: np.ndarray, odom, kind: str, v: float, w: float) -> None:
        """Yeni LiDAR turu (robot ekseninde). Beklemez; önceki işlenmediyse üzerine yazılır."""
        if self._state != "calisiyor" or stamp == self._last_stamp:
            return
        self._last_stamp = stamp
        with self._lock:
            self._inbox = (stamp, pts, odom, kind, v, w)
        self._wake.set()

    # --- komutlar ------------------------------------------------------------------------------

    def start(self, source: str, name: str = "") -> None:
        if source not in SOURCES:
            raise HaritaError("Bilinmeyen kaynak")
        with self._lock:
            if self._state != "bos":
                raise HaritaError("Haritalama zaten sürüyor")
            self._s = _Session(source, name.strip()[:48], time.monotonic(), ScanSlam(source))
            self._s.last_scan = time.monotonic()
            self._inbox = None
            self._command = None
            self._error = None
            self._state = "calisiyor"
        self._thread = threading.Thread(target=self._run, name="haritaci", daemon=True)
        self._thread.start()
        log.info("Haritalama başladı (%s)", source)

    def finish(self, name: str | None = None) -> None:
        with self._lock:
            if self._state != "calisiyor" or self._s is None:
                raise HaritaError("Haritalama çalışmıyor")
            if len(self._s.slam.frames) < 5:
                raise HaritaError("Kaydedecek kadar yol alınmadı; robotu biraz gezdirin")
            if name and name.strip():
                self._s.name = name.strip()[:48]
            self._state = "bitiriliyor"
            self._command = "kaydet"
        self._wake.set()

    def cancel(self) -> None:
        with self._lock:
            if self._state != "calisiyor":
                raise HaritaError("Haritalama çalışmıyor")
            self._command = "iptal"
            self._state = "bitiriliyor"
        self._wake.set()

    def close(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            with self._lock:
                self._command = "iptal"
                self._state = "bitiriliyor"
            self._wake.set()
            self._thread.join(timeout=5)

    # --- iş parçacığı --------------------------------------------------------------------------

    def _run(self) -> None:
        s = self._s
        assert s is not None
        next_image = next_return = 0.0
        try:
            while True:
                self._wake.wait(0.25)
                self._wake.clear()
                with self._lock:
                    item, self._inbox = self._inbox, None
                    command = self._command
                if command:
                    break
                if item is None:
                    continue
                stamp, pts, odom, kind, v, w = item
                use = odom if kind == "enkoder" or kind == "sim" else None
                st = s.slam.feed(pts, use, stamp)
                s.odom_kind, s.speed, s.last_scan = kind, (v, w), time.monotonic()
                self._note(s, st, pts)
                now = time.monotonic()
                if now >= next_return:
                    next_return = now + RETURN_PERIOD_S
                    s.return_error = s.slam.return_error()
                if now >= next_image:
                    next_image = now + IMAGE_PERIOD_S
                    self._draw(s)
            if command == "kaydet":

                def progress(x: float) -> None:
                    s.progress = x

                s.slam.finish(progress)
                self._draw(s)
                self._last_saved = self._save(s)
                log.info("Harita kaydedildi: %s", self._last_saved)
        except Exception as e:
            log.exception("Haritalama durdu")
            self._error = f"Haritalama durdu: {e}"
        finally:
            with self._lock:
                self._state = "bos"
                self._s = None
                self._inbox = None

    def _note(self, s: _Session, st: SlamState, pts: np.ndarray) -> None:
        x, y, yaw = st.pose
        if not s.trail or math.hypot(x - s.trail[-1][0], y - s.trail[-1][1]) > 0.08:
            s.trail.append((round(x, 3), round(y, 3)))
        near = pts[:: max(1, len(pts) // 180)]
        world = near @ rot(yaw).T + np.array([x, y])
        s.scan = np.round(world, 2).reshape(-1).tolist()

    def _draw(self, s: _Session) -> None:
        out = s.slam.grid.image()
        if out is None:
            return
        img, origin = out
        s.png = png_bytes(img)
        s.frame = {"w": img.shape[1], "h": img.shape[0], "x": origin[0], "y": origin[1], "res": RES}
        s.version += 1

    # --- durum -----------------------------------------------------------------------------------

    def status(self, trail_from: int = 0) -> dict:
        with self._lock:
            s, state = self._s, self._state
        out: dict = {
            "state": state,
            "error": self._error,
            "last_saved": self._last_saved,
        }
        if s is None:
            return out
        st = s.slam.state
        warn = []
        now = time.monotonic()
        if state == "calisiyor":
            if now - s.last_scan > NO_SCAN_S:
                warn.append({"kod": "lidar", "ton": "bad", "metin": "LiDAR verisi gelmiyor"})
            if st.lost:
                warn.append(
                    {
                        "kod": "kayip",
                        "ton": "bad",
                        "metin": "Konum kayboldu: durun, yavaşça geri dönün",
                    }
                )
            if abs(s.speed[0]) > FAST_V or abs(s.speed[1]) > FAST_W:
                warn.append({"kod": "hiz", "ton": "warn", "metin": "Yavaşlayın: harita bulanır"})
            if st.degenerate:
                warn.append(
                    {
                        "kod": "duz",
                        "ton": "warn",
                        "metin": "Düz koridor: LiDAR ilerlemeyi ayırt edemiyor"
                        + ("" if s.odom_kind == "enkoder" else " (enkoder yok)"),
                    }
                )
        trail_from = max(0, min(trail_from, len(s.trail)))
        out.update(
            {
                "source": s.source,
                "name": s.name,
                "elapsed_s": round(now - s.started, 1),
                "pose": [round(v, 4) for v in st.pose],
                "score": round(st.score, 3),
                "degenerate": st.degenerate,
                "lost": st.lost,
                "distance_m": round(st.distance, 2),
                "keyframes": st.keyframes,
                "odom": s.odom_kind,
                "return_error": None
                if s.return_error is None
                else [round(s.return_error[0], 3), round(math.degrees(s.return_error[1]), 2)],
                "home_m": round(math.hypot(st.pose[0], st.pose[1]), 2),
                "trail_from": trail_from,
                "trail": s.trail[trail_from:],
                "scan": s.scan,
                "version": s.version,
                "frame": s.frame,
                "warnings": warn,
                "progress": round(s.progress, 2),
            }
        )
        return out

    def live_png(self) -> bytes | None:
        s = self._s
        return s.png if s is not None else None

    # --- kayıtlı haritalar -----------------------------------------------------------------------

    def _save(self, s: _Session) -> str:
        out = s.slam.grid.image()
        if out is None:
            raise HaritaError("Harita boş")
        img, origin = out
        base = datetime.now(timezone.utc).astimezone().strftime("%Y%m%d-%H%M%S")
        map_id, k = base, 1
        while (self.root / map_id).exists():
            k += 1
            map_id = f"{base}-{k}"
        tmp = self.root / f".{map_id}"
        tmp.mkdir(parents=True)
        pgm = f"P5\n{img.shape[1]} {img.shape[0]}\n255\n".encode() + img.tobytes()
        (tmp / "harita.pgm").write_bytes(pgm)
        (tmp / "harita.png").write_bytes(png_bytes(img))
        (tmp / "harita.yaml").write_text(
            "image: harita.pgm\n"
            f"resolution: {RES}\n"
            f"origin: [{origin[0]:.3f}, {origin[1]:.3f}, 0.0]\n"
            "negate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.196\n",
            encoding="utf-8",
        )
        st = s.slam.state
        err = st.loop_error
        info = {
            "id": map_id,
            "name": s.name or f"Harita {base[6:8]}.{base[4:6]} {base[9:11]}:{base[11:13]}",
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source": s.source,
            "odom": s.odom_kind,
            "duration_s": round(time.monotonic() - s.started, 1),
            "distance_m": round(st.distance, 2),
            "keyframes": len(s.slam.frames),
            "loops": st.loops,
            "return_error": None
            if err is None
            else [round(err[0], 3), round(math.degrees(err[1]), 2)],
            "frame": {
                "w": img.shape[1],
                "h": img.shape[0],
                "x": origin[0],
                "y": origin[1],
                "res": RES,
            },
            "trail": [[round(f.pose[0], 3), round(f.pose[1], 3)] for f in s.slam.frames],
        }
        (tmp / "bilgi.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        tmp.rename(self.root / map_id)
        return map_id

    def _dir(self, map_id: str) -> Path:
        if not ID_RE.match(map_id):
            raise KeyError(map_id)
        d = self.root / map_id
        if not (d / "bilgi.json").is_file():
            raise KeyError(map_id)
        return d

    def maps(self) -> list[dict]:
        out = []
        if not self.root.is_dir():
            return out
        for d in self.root.iterdir():
            try:
                info = json.loads((d / "bilgi.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            info.pop("trail", None)
            out.append(info)
        return sorted(out, key=lambda i: i["id"], reverse=True)

    def info(self, map_id: str) -> dict:
        return json.loads((self._dir(map_id) / "bilgi.json").read_text(encoding="utf-8"))

    def rename(self, map_id: str, name: str) -> dict:
        d = self._dir(map_id)
        info = json.loads((d / "bilgi.json").read_text(encoding="utf-8"))
        info["name"] = name.strip()[:48] or info["name"]
        (d / "bilgi.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        return info

    def png(self, map_id: str) -> bytes:
        return (self._dir(map_id) / "harita.png").read_bytes()

    def archive(self, map_id: str) -> bytes:
        d = self._dir(map_id)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for name in ("harita.pgm", "harita.yaml", "harita.png", "bilgi.json"):
                z.write(d / name, name)
        return buf.getvalue()

    def delete(self, map_id: str) -> None:
        shutil.rmtree(self._dir(map_id))
