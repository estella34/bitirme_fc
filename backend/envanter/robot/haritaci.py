"""Haritalama oturumu: robot elle sürülürken LiDAR turlarından harita çıkarır ve kaydeder.

Hesap ayrı bir iş parçacığındadır; robot denetim döngüsü yalnız son turu bırakır (`offer`) ve
hiç beklemez. Haritalama robotu hareket ettirmez, yalnız dinler.

Kayıt: `<veri>/haritalar/<kimlik>/` içinde ROS map_server ile aynı biçim (`harita.pgm`,
`harita.yaml`), arayüz için `harita.png` ve `bilgi.json`. Kayıtlı haritada dolaşırken biriken
değişiklikler (`degisim`) ayrı dosyadadır; operatör onaylarsa haritaya işlenir, eskisi
`harita_v{N}.pgm` olarak saklanır.
"""

from __future__ import annotations

import hashlib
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

from .degisim import GATE_COOLDOWN, Degisim
from .slam import RES, ScanSlam, SlamState, Tracker, rot

log = logging.getLogger("depogoz.harita")

SOURCES = ("lidar", "birlikte")
IMAGE_PERIOD_S = 0.8
RETURN_PERIOD_S = 2.0
FAST_V, FAST_W = 0.35, 0.9  # bundan hızlısı haritayı bulandırır
NO_SCAN_S = 1.0
MIN_PERIOD_S = 0.07  # tarama işleme aralığı: robot denetim döngüsü işlemcisiz kalmasın
ID_RE = re.compile(r"^[0-9]{8}-[0-9]{6}(-[0-9]+)?$")
DELTA_SAVE_S = 60.0  # değişiklikler en geç bu aralıkla diske yazılır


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


@dataclass
class _Track:
    """Kayıtlı haritada konum izleme."""

    map_id: str
    info: dict
    tracker: Tracker
    located: bool = False
    message: str = "Konum aranıyor"
    guess: tuple[float, float, float] | None = None
    tries: int = 0
    scan: list[float] = field(default_factory=list)
    odom_kind: str = "yok"
    last_scan: float = 0.0
    stamp: float = 0.0  # son konum anı (monotonic)
    stop: bool = False
    delta: Degisim | None = None  # harita değişiklik katmanı
    sha: str = ""  # harita.pgm'nin özeti (değişiklik dosyası bu haritanın mı?)
    located_at: float = 0.0  # konumun son bulunduğu / kayıptan döndüğü an
    saved_at: float = 0.0


class Haritaci:
    def __init__(self, root: Path) -> None:
        self.root = root
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        self._inbox: tuple | None = None
        self._last_stamp: float | None = None
        self._s: _Session | None = None
        self._state = "bos"  # bos | calisiyor | bitiriliyor | izliyor
        self._track: _Track | None = None
        self._track_thread: threading.Thread | None = None
        self._command: str | None = None
        self._error: str | None = None
        self._last_saved: str | None = None
        self._last_pose_at = 0.0
        self._depth: np.ndarray | None = None
        # Çalışma zamanı bağlar: haritaya yerleştirilmiş raf kutuları ({"depo": …} → kutular) ve
        # gövdenin yarı boyu / yarı genişliği.
        self.shelves = lambda info: []
        self.dims = lambda: (0.33, 0.26)

    # --- robot denetim döngüsünden -----------------------------------------------------------

    @property
    def active(self) -> bool:
        return self._state in ("calisiyor", "izliyor")

    def offer(self, stamp: float, pts: np.ndarray, odom, kind: str, v: float, w: float) -> None:
        """Yeni LiDAR turu (robot ekseninde). Beklemez; önceki işlenmediyse üzerine yazılır."""
        if not self.active or stamp == self._last_stamp:
            return
        if self._last_stamp is not None and 0 <= stamp - self._last_stamp < MIN_PERIOD_S:
            return
        self._last_stamp = stamp
        with self._lock:
            self._inbox = (stamp, pts, odom, kind, v, w)
        tr = self._track
        if tr is not None:  # konum aranırken (uzun sürer) "LiDAR gelmiyor" sanılmasın
            tr.last_scan = time.monotonic()
        self._wake.set()

    def offer_depth(self, pts: np.ndarray | None) -> None:
        """Son RealSense noktaları (robot ekseni); harita değişiklik katmanı alçak engeli bundan
        öğrenir. Beklemez."""
        if self._track is not None and pts is not None:
            self._depth = pts

    # --- komutlar ------------------------------------------------------------------------------

    def start(self, source: str, name: str = "") -> None:
        if source not in SOURCES:
            raise HaritaError("Bilinmeyen kaynak")
        self.untrack()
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
        self.untrack()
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
        command = None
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
            saved = self._last_saved if command == "kaydet" and not self._error else None
            pose = s.slam.state.pose
            with self._lock:
                self._state = "bos"
                self._s = None
                self._inbox = None
            if saved:  # kaydedilen haritada, kaldığı yerden konum izlemeye geçer
                try:
                    self.track(saved, pose)
                except (HaritaError, KeyError, OSError):
                    log.exception("Kaydedilen haritada konum izlenemedi")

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

    # --- kayıtlı haritada konum --------------------------------------------------------------------

    def track(self, map_id: str, guess=None) -> None:
        """Haritada konum izlemeyi başlatır. `guess` (x, y, yaw): robotun yaklaşık yeri; yoksa
        bütün haritada aranır."""
        info = self.info(map_id)
        with self._lock:
            if self._state in ("calisiyor", "bitiriliyor"):
                raise HaritaError("Haritalama sürüyor")
        self.untrack()
        img, frame = self._image(map_id), info["frame"]
        origin = (frame["x"], frame["y"])
        tr = _Track(map_id, info, Tracker(img == 0, img == 254, origin))
        tr.guess = None if guess is None else (float(guess[0]), float(guess[1]), float(guess[2]))
        tr.last_scan = time.monotonic()
        tr.delta, tr.sha = self._delta(map_id, img, origin, info)
        tr.saved_at = time.monotonic()
        with self._lock:
            self._track = tr
            self._inbox = None
            self._state = "izliyor"
        self._track_thread = threading.Thread(
            target=self._run_track, args=(tr,), name="konum-izle", daemon=True
        )
        self._track_thread.start()

    def _save_last(self, map_id: str, pose) -> None:
        """Son bilinen yer (harita + konum): "hangi haritada?" önce buraya bakar. Robot çoğu
        zaman kaldığı yerden açılır; bütün haritada aramaktan hem hızlı hem güvenilir."""
        self._last_pose_at = time.monotonic()
        data = {"map_id": map_id, "pose": [round(float(v), 4) for v in pose]}
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            tmp = self.root / ".son_konum.json"
            tmp.write_text(json.dumps(data), encoding="utf-8")
            tmp.replace(self.root / "son_konum.json")
        except OSError:
            log.warning("Son konum yazılamadı", exc_info=True)

    def last_pose(self) -> tuple[str, tuple[float, float, float]] | None:
        try:
            d = json.loads((self.root / "son_konum.json").read_text(encoding="utf-8"))
            self._dir(d["map_id"])
            return d["map_id"], tuple(float(v) for v in d["pose"])  # type: ignore[return-value]
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def find(self, pts: np.ndarray) -> tuple[str, tuple[float, float, float]]:
        """Robot hangi kayıtlı haritada? Önce son bilinen yerin çevresine bakılır (robot
        taşınmadıysa hemen bulunur). Olmazsa her harita baştan aranır: en çok uyan haritanın
        kimliği ve oradaki yer; aynı yerin birden çok haritası varsa en yenisi seçilir."""
        last = self.last_pose()
        if last is not None:
            img, frame = self._image(last[0]), self.info(last[0])["frame"]
            t = Tracker(img == 0, img == 254, (frame["x"], frame["y"]))
            if t.locate(pts, last[1])[0]:
                return last[0], t.state.pose
        found: list[tuple[float, str, tuple[float, float, float]]] = []
        near: tuple[float, str] | None = None  # bulunamasa da en yakın aday
        for m in self.maps()[:8]:  # yeniden eskiye
            img, frame = self._image(m["id"]), m["frame"]
            t = Tracker(img == 0, img == 254, (frame["x"], frame["y"]))
            if t.locate(pts, strict=True)[0]:
                found.append((t.state.score, m["id"], t.state.pose))
            elif near is None or getattr(t, "best_score", 0.0) > near[0]:
                near = (getattr(t, "best_score", 0.0), m["name"])
        if not found:
            hint = (
                f" En yakın: “{near[1]}”, uyum %{near[0] * 100:.0f}. Haritayı açıp robotun "
                "yerini gösterin; ortam çok değiştiyse yeniden haritalayın."
                if near
                else ""
            )
            raise HaritaError("Robot kayıtlı haritalarda kesin bulunamadı." + hint)
        best = max(f[0] for f in found)
        _, map_id, pose = next(f for f in found if f[0] >= best - 0.08)
        return map_id, pose

    def untrack(self) -> None:
        with self._lock:
            tr = self._track
            if tr is None:
                return
            tr.stop = True
            self._track = None
            if self._state == "izliyor":
                self._state = "bos"
        self._wake.set()
        t = self._track_thread
        if t is not None and t is not threading.current_thread():
            t.join(timeout=3)

    def _image(self, map_id: str) -> np.ndarray:
        """Harita ızgarası; satır 0 en küçük y (dosyada üst satır en büyük y)."""
        raw = (self._dir(map_id) / "harita.pgm").read_bytes()
        head = raw.split(b"\n", 3)
        w, h = (int(v) for v in head[1].split())
        return np.frombuffer(head[3], dtype=np.uint8).reshape(h, w)[::-1]

    def _run_track(self, tr: _Track) -> None:
        while not tr.stop:
            self._wake.wait(0.25)
            self._wake.clear()
            with self._lock:
                item, self._inbox = self._inbox, None
            if item is None or tr.stop:
                continue
            stamp, pts, odom, kind, _v, _w = item
            use = odom if kind in ("enkoder", "sim") else None
            now = time.monotonic()
            tr.odom_kind, tr.last_scan = kind, now
            try:
                if not tr.located:
                    # Gösterilen yer bırakılmaz (operatör biliyor); bulunamazsa çevresi genişletilir.
                    reach = 1.0 if tr.tries < 3 else 2.0
                    ok, text = tr.tracker.locate(pts, tr.guess, reach)
                    tr.tries += 1
                    tr.message = text
                    tr.located = ok
                    tr.located_at = now
                    if not ok:
                        time.sleep(0.5)
                        continue
                st = tr.tracker.feed(pts, use, stamp, None if use is not None else (_v, _w))
            except Exception as e:
                log.exception("Konum izleme durdu")
                tr.located, tr.message = False, f"Konum izleme hatası: {e}"
                time.sleep(1.0)
                continue
            tr.stamp = now
            if st.lost:
                if tr.message != "Konum kayboldu":
                    log.warning(
                        "Konum kayboldu (puan %.2f, duvara oturan nokta %%%.0f)",
                        st.score,
                        st.inlier * 100,
                    )
                tr.message = "Konum kayboldu"
                tr.located_at = now  # dönünce bir süre haritaya yazılmaz
            elif now - self._last_pose_at > 2.0:
                self._save_last(tr.map_id, st.pose)
            if not st.lost:
                self._learn(tr, pts, st, now, _w)
            x, y, yaw = st.pose
            near = pts[:: max(1, len(pts) // 160)]
            tr.scan = np.round(near @ rot(yaw).T + np.array([x, y]), 2).reshape(-1).tolist()
        self._save_delta(tr)

    def _learn(self, tr: _Track, pts, st: SlamState, now: float, w: float) -> None:
        """Harita değişiklik katmanını besler (hata konum izlemeyi durdurmaz)."""
        d = tr.delta
        if d is None:
            return
        try:
            settled = now - tr.located_at >= GATE_COOLDOWN
            d.feed_scan(pts, st.pose, now, settled, st.degenerate, w, tr.tracker.field, self.dims())
            depth, self._depth = self._depth, None
            if depth is not None:
                d.feed_depth(depth, st.pose, now)
            if d.dirty and now - tr.saved_at > DELTA_SAVE_S:
                self._save_delta(tr)
        except Exception:
            log.exception("Harita değişiklik katmanı güncellenemedi")
            tr.delta = None

    def _delta(self, map_id: str, img: np.ndarray, origin, info: dict) -> tuple[Degisim, str]:
        d = Degisim(img == 0, img == 254, origin)
        sha = hashlib.sha256((self._dir(map_id) / "harita.pgm").read_bytes()).hexdigest()
        if d.load(self._dir(map_id), sha):
            log.info("Harita değişiklikleri yüklendi: %s %s", map_id, d.counts())
        self._lock_shelves(d, info)
        return d, sha

    def _lock_shelves(self, d: Degisim, info: dict) -> None:
        try:
            d.lock_shelves(self.shelves({"depo": info.get("depo")}))
        except Exception:
            log.exception("Raf gövdeleri değişiklik katmanında kilitlenemedi")

    def _save_delta(self, tr: _Track) -> None:
        d = tr.delta
        tr.saved_at = time.monotonic()
        if d is None or not d.dirty:
            return
        try:
            d.save(self._dir(tr.map_id), tr.sha)
        except (OSError, KeyError):
            log.warning("Harita değişiklikleri yazılamadı", exc_info=True)

    def snapshot(self) -> dict | None:
        """Gezinme için: harita ve robotun yeri. Konum bulunmadıysa None."""
        tr = self._track
        if tr is None or not tr.located:
            return None
        st = tr.tracker.state
        d = tr.delta
        # Yol planlama değişiklik katmanıyla birleşik haritayı görür; konumlama kayıtlı haritayı.
        occ, free = d.effective() if d is not None else (tr.tracker.occ, tr.tracker.free)
        return {
            "map_id": tr.map_id,
            "depo": tr.info.get("depo"),
            "occ": occ,
            "free": free,
            "locked": d.locked if d is not None else tr.tracker.occ,
            "changes_version": d.version if d is not None else 0,
            "origin": tr.tracker.origin,
            "pose": st.pose,
            "lost": st.lost,
            "age": time.monotonic() - tr.stamp,
        }

    def focus(self, a, b, until: float) -> None:
        """Gezgin hedefe bakarken (etkin inceleme) o şeritte boşaltma kolaylaşır."""
        tr = self._track
        if tr is not None and tr.delta is not None:
            tr.delta.focus(a, b, 0.45, until)

    def _track_status(self, tr: _Track) -> dict:
        st = tr.tracker.state
        return {
            "map": {
                **{k: tr.info[k] for k in ("id", "name", "frame")},
                "depo": tr.info.get("depo"),
                "revision": tr.info.get("revision", 0),  # değişiklik işlenince artar
            },
            "located": tr.located,
            "message": tr.message,
            "pose": [round(v, 4) for v in st.pose] if tr.located else None,
            "score": round(st.score, 3),
            "lost": st.lost,
            "odom": tr.odom_kind,
            "scan": tr.scan if tr.located else [],
            "no_scan": time.monotonic() - tr.last_scan > NO_SCAN_S,
            "changes": tr.delta.status() if tr.delta is not None else None,
        }

    # --- durum -----------------------------------------------------------------------------------

    def status(self, trail_from: int = 0) -> dict:
        with self._lock:
            s, state = self._s, self._state
        out: dict = {
            "state": state,
            "error": self._error,
            "last_saved": self._last_saved,
        }
        tr = self._track
        if tr is not None and state == "izliyor":
            out.update(self._track_status(tr))
            return out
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

    def set_depo(self, map_id: str, warehouse_id: int, x: float, y: float, yaw: float) -> dict:
        """Depo düzenini bu haritaya oturtan dönüşümü kaydeder (bkz. `hizalama`)."""
        return self._edit(
            map_id,
            depo={
                "warehouse_id": int(warehouse_id),
                "x": round(float(x), 4),
                "y": round(float(y), 4),
                "yaw": round(float(yaw), 5),
            },
        )

    def clear_depo(self, map_id: str) -> dict:
        return self._edit(map_id, depo=None)

    def _edit(self, map_id: str, **fields) -> dict:
        d = self._dir(map_id)
        info = json.loads((d / "bilgi.json").read_text(encoding="utf-8"))
        for k, v in fields.items():
            if v is None:
                info.pop(k, None)
            else:
                info[k] = v
        (d / "bilgi.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        tr = self._track
        if tr is not None and tr.map_id == map_id:
            tr.info = info  # izlenen haritada hemen geçerli olsun
            if tr.delta is not None and "depo" in fields:
                self._lock_shelves(tr.delta, info)
        return info

    # --- harita değişiklikleri ---------------------------------------------------------------

    def _tracked_delta(self, map_id: str) -> _Track:
        self._dir(map_id)
        tr = self._track
        if tr is None or tr.map_id != map_id or tr.delta is None:
            raise HaritaError("Değişiklikler yalnız açık (konumlanılan) haritada görülür")
        return tr

    def changes(self, map_id: str) -> dict:
        """Açık haritada biriken değişikliklerin hücreleri (arayüzde çizmek için)."""
        tr = self._tracked_delta(map_id)
        return {**tr.delta.status(), "cells": tr.delta.cells()}

    def discard_changes(self, map_id: str) -> dict:
        tr = self._tracked_delta(map_id)
        tr.delta.reset()
        tr.delta.dirty = False
        Degisim.remove_files(self._dir(map_id))
        log.info("Harita değişiklikleri silindi: %s", map_id)
        return tr.delta.status()

    def apply_changes(self, map_id: str) -> dict:
        """Robotun öğrendiklerini kayıtlı haritaya işler; eski harita `harita_v{N}.pgm` olarak
        saklanır. Eklenen ve kalkan engeller yazılır; harita dışında ya da bilinmeyen yerde
        çizilen yeni alan eklenir (harita büyür, sol alt köşesi değişebilir; harita ekseni
        aynı kaldığı için raflar yerinde kalır). Alçak engeller (yalnız RealSense görür)
        haritaya yazılmaz, değişiklik katmanında kalır: LiDAR göremediği için konumlamayı
        şaşırtırdı. Konum izleme yeni haritada kaldığı yerden sürer."""
        tr = self._tracked_delta(map_id)
        d = tr.delta
        c = d.counts()
        if not (c["added"] or c["removed"] or c["opened"] or c["extended"]):
            raise HaritaError("Haritaya işlenecek değişiklik yok")
        pose = tr.tracker.state.pose
        self.untrack()
        folder = self._dir(map_id)
        img = self._image(map_id).copy()
        img[d.state == 1] = 0  # ADDED
        img[d.state == 2] = 254  # REMOVED
        img, origin, (dr, dc) = d.merged(img)
        n = 1
        while (folder / f"harita_v{n}.pgm").exists():
            n += 1
        shutil.copy2(folder / "harita.pgm", folder / f"harita_v{n}.pgm")
        out = img[::-1]
        pgm = f"P5\n{out.shape[1]} {out.shape[0]}\n255\n".encode() + out.tobytes()
        yaml = (
            "image: harita.pgm\n"
            f"resolution: {RES}\n"
            f"origin: [{origin[0]:.3f}, {origin[1]:.3f}, 0.0]\n"
            "negate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.196\n"
        ).encode()
        for name, data in (
            ("harita.pgm", pgm),
            ("harita.png", png_bytes(out)),
            ("harita.yaml", yaml),
        ):
            tmp = folder / f".{name}"
            tmp.write_bytes(data)
            tmp.replace(folder / name)
        frame = {"w": out.shape[1], "h": out.shape[0], "x": origin[0], "y": origin[1], "res": RES}
        info = self._edit(
            map_id,
            revision=n,
            frame=frame,
            updated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
        # Alçak engeller yeni haritanın ızgarasına kaydırılıp saklanır.
        nd = Degisim(img == 0, img == 254, origin)
        for k in ("low", "low_add", "low_hits", "low_clean"):
            getattr(nd, k)[dr : dr + d.h, dc : dc + d.w] = getattr(d, k)
        try:
            nd.save(folder, hashlib.sha256(pgm).hexdigest())
        except OSError:
            log.warning("Alçak engel katmanı yazılamadı", exc_info=True)
        log.info("Harita değişiklikleri işlendi: %s v%d %s", map_id, n, c)
        self.track(map_id, pose)
        return {**info, "applied": c}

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
        d = self._dir(map_id)
        if self._track is not None and self._track.map_id == map_id:
            self.untrack()
        shutil.rmtree(d)
