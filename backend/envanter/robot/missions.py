"""Görevler: robotun yürüttüğü taramalar.

  manual  Elle tarama. Robotu operatör sürer (ya da robot durur); kameralar belirli
          aralıklarla çekip okur. Gerçek donanımda ilk denenecek kip budur.
  aisle   Koridor taraması. Robot rafın yanına, ona paralel konur; LiDAR ile rafın ön yüzüne
          sabit mesafede ilerler, adım adım durup çeker, raf bitince durur. Robotun depodaki
          konumunu bilmesi gerekmez: yalnız rafa göre *göreli* ölçüm kullanır.
  speed   Hız ölçümü. Duvara ya da rafa aynı etiketten birkaç tane eşit aralıkla yapıştırılır; robot
          ilkinin önünde durup okur (referans), sonra her etiketi bir öncekinden hızlı geçerek
          hareket hâlinde çeker. Bütün kodları okuduğu en yüksek hız tam turun okuma hızı olur.
  tour    Tam tur. Depodaki bütün rafları sırayla dolaşır, her gözün önünde durur. Dünya
          konumuna dayanır; bu yüzden güvenilir konumlama ister. Konumu ROS 2 (AMCL) verir
          ve gözler arasındaki yolu Nav2 sürer (`_navigate_to`); ROS'suz yedek kipte robot
          hedefe düz çizgide gider (`_drive_to`). Konum güvenilmez olursa görev durur;
          operatör konumu düzeltip sürdürür. Gerçek robotta ayrıca Ayarlar → Konumlama'daki
          izin gerekir (sahada doğrulanana kadar kapalı).

Görev mantığı Python üreteçleriyle yazılır: üreteç her denetim döngüsünde bir hız isteği
(`Cmd`) verir, `yield from` ile alt davranışları (dön, git, bekle, çek) sırayla çağırır.
Böylece sıralı robot davranışı, döngüyü bloklamadan düz kod gibi okunur.
"""

from __future__ import annotations

import logging
import math
import secrets
import threading
import time
from collections.abc import Generator
from dataclasses import dataclass, field
from datetime import datetime, timezone

import numpy as np
from sqlalchemy import select, update

from ..db import SessionLocal
from ..models import (
    Location,
    Mission,
    MissionKind,
    MissionStatus,
    Observation,
    ObservationStatus,
    Rack,
    Scan,
    ScanMode,
    ScanStatus,
    Warehouse,
)
from ..services.inventory import finish_scan, iso, scan_counts, start_scan
from ..services.kapsama import Kamera, gorulen_kat
from ..services.layout import level_at, location_code, rack_local_to_world, same_footprint
from ..services.live import broker
from ..services.mapping import get_map_store
from ..services.settings_store import store
from .deney import Olcum
from .gezgin import GezginError
from .hizalama import to_map
from .kinematics import clamp, wrap_angle

log = logging.getLogger("depogoz.gorev")

BLOCKED_TIMEOUT_S = 10.0
NAV_RETRIES = 2  # Nav2 bir hedefi bu kadar kez daha dener, sonra görev düşer
NAV_SILENT_S = 3.0  # köprüden bu kadar süre haber gelmezse gezinme bırakılır
POSE_KINDS = {"tour"}  # dünya konumuna dayanan görevler
PAUSED_MSG = "Görev duraklatıldı"
# Akarak tarama (tam tur, kayıtlı haritayla)
V_SWEEP_MAX = 0.30  # gezginin haritadaki en yüksek hızı (ISO 3691-4 kısıtlı hız)
SWEEP_LEAD_M = 0.5  # ilk gözden bu kadar önce çizgiye girilir (yan sapma düzelsin)
# Giriş noktası başka bir rafa / duvara bu kadar yakınsa (gövde yarı boyu + durma mesafesi + bu
# pay) kısaltılır: robot oraya hangi yönden gelirse gelsin engel korumasına takılmasın (8 Aralık:
# R3'ün girişi R2'nin 0,4 m önüne düştü, robot R2'ye burnunu dayayıp sağa sola döndü).
SWEEP_LEAD_STEPS = (SWEEP_LEAD_M, 0.3, 0.15)
SWEEP_LEAD_CLEAR_M = 0.05
SWEEP_STOP_EARLY_M = 0.01  # dur-çek kipinde göz ortasına bu kadar kala durulur
SWEEP_V_MIN = 0.04
SWEEP_LAT_GAIN = 3.0
SWEEP_TURN_FIRST = math.radians(25)  # yön bundan çok saptıysa önce yerinde dön
SWEEP_OFF_LINE_M = 0.40
SWEEP_STUCK_S = 15.0
SWEEP_POSE_STALE_S = 0.8
SWEEP_LOST_S = 8.0
# Tur gözlerinde hassas varışın kabul farkı: kamera okuma için birkaç cm'ye duyarlı değil; 2 cm'ye
# inmek için 50 cm geri gidip yeniden yaklaşmak ~30 sn sürüyordu (30 Kasım robotta 2,8 cm'de
# yeniden yaklaşırken operatör takıldı sanıp durdurdu). Başlangıca dönüşte 2 cm.
BAY_TOL = 0.05
HOME_TOL = 0.02
FATAL_NAV = ("LiDAR", "RealSense", "Konum kayboldu", "konum izlenmiyor", "Sürüş kartı")
KIND_TR = {
    "manual": "Elle tarama",
    "aisle": "Koridor taraması",
    "tour": "Tam tur",
    "speed": "Hız ölçümü",
}
SPEED_STEPS = (0.05, 0.08, 0.12, 0.16, 0.20, 0.25, 0.30)  # hız ölçümünde denenecek hızlar (m/s)
QR_TYPES = ("QRCode", "MicroQRCode", "rMQRCode")


@dataclass
class Cmd:
    """Görevin bu döngüdeki isteği. `move` False ise görev hareket istemiyor demektir
    (elle taramada sürüş operatördedir)."""

    v: float = 0.0
    w: float = 0.0
    state: str = "auto"
    move: bool = True


class MissionError(RuntimeError):
    """Görev sürdürülemiyor (mesaj operatöre gösterilir)."""


@dataclass
class _Active:
    id: str
    kind: str
    scan_id: str
    warehouse_id: int
    actor: str
    gen: Generator[Cmd, None, dict | None]
    paused: bool = False
    pause_reason: str | None = None
    progress: float = 0.0
    message: str = ""
    state: str = "starting"
    captures: int = 0
    codes: int = 0
    errors: int = 0
    capture_now: bool = False
    saved_at: float = 0.0
    stats: dict = field(default_factory=dict)
    olcum: Olcum | None = None  # deney kaydı ölçütleri (bitince sonuca "metrics")
    # Canlı okuma: süren çekimin aşaması {"stage", "since"} ve son biten okuma (operatör
    # çekim sürerken robotun takıldığını sanmasın, okunan kodu hemen görsün).
    reading: dict | None = None
    pending_reads: int = 0
    last_read: dict | None = None


def new_mission_id() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("G%y%m%d-%H%M%S-") + secrets.token_hex(
        2
    )


def mission_dict(m: Mission) -> dict:
    return {
        "id": m.id,
        "warehouse_id": m.warehouse_id,
        "kind": m.kind,
        "status": m.status,
        "params": m.params or {},
        "progress": round(m.progress or 0.0, 3),
        "message": m.message,
        "result": m.result,
        "scan_id": m.scan_id,
        "created_by": m.created_by,
        "started_at": iso(m.started_at),
        "finished_at": iso(m.finished_at),
    }


class MissionRunner:
    def __init__(self, runtime) -> None:
        self.rt = runtime
        self._lock = threading.RLock()
        self._active: _Active | None = None

    # --- yaşam döngüsü -------------------------------------------------------------------

    def start(self, kind: str, params: dict, actor: str) -> dict:
        rt = self.rt
        with self._lock:
            if self._active is not None:
                raise MissionError("Zaten çalışan bir görev var")
            if rt.estop:
                raise MissionError("Acil duruş etkin: önce kaldırın")
            wid = rt.warehouse_id
            if wid is None:
                raise MissionError("Tanımlı depo yok")
            if kind in ("aisle", "tour", "speed"):
                if not rt.drive_ready():
                    raise MissionError("Sürüş kartı bağlı değil")
                if store.safety.lidar_required_for_auto and rt.lidar_xy() is None:
                    raise MissionError("LiDAR verisi yok: otonom görev başlatılamaz")
            if kind == "tour":
                _parse_location(params.get("location"))  # biçim hatası hemen bildirilsin
                # Robot kayıtlı haritada konumlu ve raflar o haritaya yerleştirilmişse tur gezginle
                # (haritada yol bulma, engelden dolanma, hassas yaklaşma) yürür; izin gerekmez.
                via_map = rt.map_depo() is not None
                if not via_map and not rt.simulated and not store.localization.allow_real_tour:
                    raise MissionError(
                        "Tam tur için robotu Haritalama sayfasında kayıtlı haritada konumlayın ve "
                        "rafları o haritaya yerleştirin. Koridor taramasını ya da elle taramayı "
                        "da kullanabilirsiniz."
                    )
                if (
                    not via_map
                    and not rt.simulated
                    and store.localization.mode == "ros"
                    and not rt.nav_ready()
                ):
                    raise MissionError(
                        "ROS 2 / Nav2 hazır değil: Jetson'da “ros2 launch depogoz_ros "
                        "gezinme.launch.py” çalışmalı (Cihazlar sayfasında ROS 2 satırına bakın)."
                    )
                if not rt.pose_reliable:
                    raise MissionError(
                        f"Tam tur güvenilir konumlama ister. {rt.pose_problem()}. Robotu "
                        "bilinen bir yere koyup “Konumu ayarla” ile bildirin."
                    )
            if not rt.hub.devices:
                raise MissionError("Etkin kamera yok (Ayarlar → Kameralar)")

            mode = (
                ScanMode.MANUAL
                if kind == "manual"
                else ScanMode.DEMO
                if rt.simulated
                else ScanMode.ROBOT
            )
            note = KIND_TR[kind] + (" (simülasyon)" if rt.simulated else "")
            mission_id = new_mission_id()
            with SessionLocal() as session:
                scan = start_scan(session, wid, mode, note)
                m = Mission(
                    id=mission_id,
                    warehouse_id=wid,
                    kind=MissionKind(kind),
                    params=params,
                    scan_id=scan.id,
                    created_by=actor,
                    message="Başlıyor",
                )
                session.add(m)
                session.commit()
                data = mission_dict(m)
            factory = {
                "manual": self._manual,
                "aisle": self._aisle,
                "tour": self._tour,
                "speed": self._speed,
            }[kind]
            a = _Active(mission_id, kind, data["scan_id"], wid, actor, iter(()))  # type: ignore[arg-type]
            a.gen = factory(a, params)
            a.olcum = Olcum(t0=rt.now())
            self._active = a
        broker.publish(wid, {"type": "mission", "mission": data})
        broker.event(wid, f"{KIND_TR[kind]} başladı ({actor})")
        log.info("Görev başladı: %s %s (%s)", mission_id, kind, actor)
        return data

    def stop(self, actor: str = "sistem") -> dict | None:
        with self._lock:
            a = self._active
            if a is None:
                return None
            self._finish(a, MissionStatus.CANCELLED, f"Durduruldu ({actor})")
            return self.last(a.id)

    def pause(self, reason: str = "Operatör duraklattı") -> None:
        with self._lock:
            a = self._active
            if a is not None and not a.paused:
                a.paused, a.pause_reason = True, reason
                self.rt.ros.clear_goal()  # Nav2 sürüyorsa bıraksın
                if self.rt.gezgin.for_mission:  # sürünce aynı hedefe yeniden başlar
                    self.rt.gezgin.stop(PAUSED_MSG)
                self._save(a, MissionStatus.PAUSED, reason, force=True)
                broker.event(a.warehouse_id, f"Görev duraklatıldı: {reason}", "warn")

    def resume(self) -> None:
        with self._lock:
            a = self._active
            if a is None or not a.paused:
                return
            if self.rt.estop:
                raise MissionError("Acil duruş etkin: önce kaldırın")
            if a.kind in POSE_KINDS and not self.rt.pose_reliable:
                raise MissionError(
                    f"{self.rt.pose_problem()}. Önce “Konumu ayarla” ile konumu düzeltin."
                )
            a.paused, a.pause_reason = False, None
            self._save(a, MissionStatus.RUNNING, "Sürüyor", force=True)
            broker.event(a.warehouse_id, "Görev sürüyor")

    def request_capture(self) -> bool:
        """Elle taramada "şimdi çek" (arayüz düğmesi ya da koldaki ✕)."""
        with self._lock:
            if self._active is not None and self._active.kind == "manual":
                self._active.capture_now = True
                return True
        return False

    def current(self) -> dict | None:
        with self._lock:
            a = self._active
            if a is None:
                return None
            return {
                "id": a.id,
                "kind": a.kind,
                "scan_id": a.scan_id,
                "status": "paused" if a.paused else "running",
                "pause_reason": a.pause_reason,
                "progress": round(a.progress, 3),
                "message": a.message,
                "state": a.state,
                "captures": a.captures,
                "codes": a.codes,
                "errors": a.errors,
                "created_by": a.actor,
                "reading": self._reading_live(a),
                "last_read": a.last_read,
            }

    @property
    def active_scan(self) -> str | None:
        a = self._active
        return a.scan_id if a else None

    def last(self, mission_id: str) -> dict | None:
        with SessionLocal() as session:
            m = session.get(Mission, mission_id)
            return mission_dict(m) if m else None

    # --- denetim döngüsünden çağrılır ------------------------------------------------------

    def tick(self, manual_active: bool) -> Cmd | None:
        """Görevi bir adım ilerletir; hareket isteği varsa döndürür."""
        with self._lock:
            a = self._active
            if a is None:
                return None
            if manual_active and a.kind != "manual" and not a.paused:
                self.pause("Operatör sürüşü devraldı")
            if a.kind in POSE_KINDS and not a.paused and not self.rt.pose_reliable:
                # Konumunu bilmeyen robot raflar arasında kendi başına gezmemeli.
                self.pause(f"Konum güvenilir değil ({self.rt.pose_problem()})")
            if a.olcum is not None:
                a.olcum.izle(self.rt.now(), self.rt.x, self.rt.y, a.paused)
            if a.paused:
                return None
            try:
                cmd = next(a.gen)
            except StopIteration as done:
                msg, level = _completed_message(done.value)
                self._finish(a, MissionStatus.COMPLETED, msg, done.value, level=level)
                return None
            except MissionError as e:
                self._finish(a, MissionStatus.FAILED, str(e))
                return None
            except Exception as e:  # görev hatası sunucuyu düşürmesin
                log.exception("Görev hatası: %s", a.id)
                self._finish(a, MissionStatus.FAILED, f"Beklenmeyen hata: {e}")
                return None
            a.state = cmd.state
            self._save(a, MissionStatus.RUNNING, a.message)
            return cmd if cmd.move else None

    def on_estop(self) -> None:
        self.pause("Acil duruş")

    # --- kayıt ---------------------------------------------------------------------------

    def _save(self, a: _Active, status: MissionStatus, message: str, force: bool = False) -> None:
        now = time.monotonic()
        if not force and now - a.saved_at < 1.0:
            return
        a.saved_at = now
        with SessionLocal() as session:
            m = session.get(Mission, a.id)
            if m is None:
                return
            m.status, m.progress, m.message = status, a.progress, message[:256]
            session.commit()
            data = mission_dict(m)
        broker.publish(a.warehouse_id, {"type": "mission", "mission": data})

    def _finish(
        self,
        a: _Active,
        status: MissionStatus,
        message: str,
        result: dict | None = None,
        level: str | None = None,
    ) -> None:
        self._active = None
        a.gen.close()
        self.rt.ros.clear_goal()
        if self.rt.gezgin.for_mission:
            self.rt.gezgin.stop(f"Görev bitti: {message}")
        result = {**(result or {}), "captures": a.captures, "codes": a.codes, "errors": a.errors}
        if a.olcum is not None:
            result["metrics"] = a.olcum.ozet(self.rt.now(), result)
        scan_status = {
            MissionStatus.COMPLETED: ScanStatus.COMPLETED,
            MissionStatus.CANCELLED: ScanStatus.CANCELLED,
        }.get(status, ScanStatus.FAILED)
        with SessionLocal() as session:
            scan = session.get(Scan, a.scan_id)
            if scan is not None and scan.status == ScanStatus.RUNNING:
                finish_scan(session, scan, scan_status)
            result["counts"] = scan_counts(session, a.scan_id)
            m = session.get(Mission, a.id)
            if m is not None:
                m.status, m.message, m.result = status, message[:256], result
                if status == MissionStatus.COMPLETED:
                    m.progress = 1.0
                m.finished_at = datetime.now(timezone.utc)
                session.commit()
                data = mission_dict(m)
        broker.publish(a.warehouse_id, {"type": "mission", "mission": data})
        level = level or {MissionStatus.COMPLETED: "ok", MissionStatus.CANCELLED: "warn"}.get(
            status, "error"
        )
        broker.event(a.warehouse_id, f"{KIND_TR[a.kind]}: {message}", level)
        get_map_store().flush()
        log.info("Görev bitti: %s %s — %s", a.id, status.value, message)

    # --- alt davranışlar -------------------------------------------------------------------

    def _wait(self, seconds: float, state: str = "settling") -> Generator[Cmd, None, None]:
        t0 = self.rt.now()
        while self.rt.now() - t0 < seconds:
            yield Cmd(0.0, 0.0, state)

    def _capture(
        self, a: _Active, hints: dict[str, str] | None = None, move: bool = True
    ) -> Generator[Cmd, None, dict | None]:
        """Bütün kameralardan çekip okur; iş arka planda sürerken robot durur."""
        t0 = self.rt.now()
        future = self._submit(a, hints)
        while not future.done():
            yield Cmd(0.0, 0.0, "capturing", move)
        return self._collect(a, future, self.rt.now() - t0)

    def _submit(self, a: _Active, hints: dict[str, str] | None = None):
        """Çek-ve-oku işini başlatır; aşamaları canlı gösterim için `a.reading`'e yazar."""
        rt = self.rt
        a.pending_reads += 1
        a.reading = {"stage": "capturing", "since": rt.now()}

        def stage(name: str) -> None:  # kameraların iş parçacığından çağrılır
            a.reading = {"stage": name, "since": rt.now()}

        return rt.submit_capture(a.scan_id, hints, on_stage=stage)

    def _reading_live(self, a: _Active) -> dict | None:
        r = a.reading
        if r is None:
            return None
        return {"stage": r["stage"], "elapsed_s": round(max(0.0, self.rt.now() - r["since"]), 1)}

    def _guard(self, v: float, blocked_since: float | None) -> float | None:
        """İleri gitmek isterken engel koruması durdurduysa süreyi sayar; uzun sürerse
        görev düşer. Dönüş: güncel "ne zamandır kapalı" değeri."""
        if v > 0 and self.rt.safety.level == "stop":
            now = self.rt.now()
            if blocked_since is None:
                return now
            if now - blocked_since > BLOCKED_TIMEOUT_S:
                raise MissionError("Yol kapalı: engel kaldırılınca görevi yeniden başlatın")
            return blocked_since
        return None

    def _rotate_to(self, target: float, tol: float = 0.03) -> Generator[Cmd, None, None]:
        limit = store.robot.auto_turn_rps
        while True:
            err = wrap_angle(target - self.rt.yaw)
            if abs(err) < tol:
                return
            yield Cmd(0.0, clamp(2.2 * err, -limit, limit), "turning")

    def _drive_to(self, tx: float, ty: float, tol: float = 0.05) -> Generator[Cmd, None, None]:
        """Dünya konumuna gider: hedef yöne döner, sonra yönü düzelterek ilerler."""
        rc = store.robot
        blocked: float | None = None
        while True:
            dx, dy = tx - self.rt.x, ty - self.rt.y
            dist = math.hypot(dx, dy)
            if dist < tol:
                return
            err = wrap_angle(math.atan2(dy, dx) - self.rt.yaw)
            if abs(err) > 0.5:  # hedef yanda/arkada: önce yerinde dön (geri gitme)
                yield Cmd(0.0, clamp(2.2 * err, -rc.auto_turn_rps, rc.auto_turn_rps), "turning")
                continue
            v = min(rc.auto_speed_mps, 0.9 * dist + 0.04) * max(0.2, math.cos(err))
            blocked = self._guard(v, blocked)
            yield Cmd(v, clamp(2.0 * err, -rc.auto_turn_rps, rc.auto_turn_rps), "moving")

    def _navigate_to(self, x: float, y: float, yaw: float) -> Generator[Cmd, None, None]:
        """Hedefe ROS 2 / Nav2 ile gider. Hedefi köprüye verir; Nav2'nin hız komutunu görevin
        isteği olarak geri verir (hız sınırı, engel koruması ve ivme yine denetim döngüsünde).
        Nav2 yol bulamazsa birkaç kez yeniden dener; köprü susarsa görev düşer."""
        link = self.rt.ros
        failures = 0
        while True:
            goal = link.set_goal(x, y, yaw)
            silent_since: float | None = None
            while True:
                st = link.nav_status(goal)
                status = st["status"] if st else None
                if status == "succeeded":
                    link.clear_goal()
                    return
                if status in ("aborted", "rejected"):
                    failures += 1
                    if failures > NAV_RETRIES:
                        link.clear_goal()
                        raise MissionError(
                            f"Nav2 hedefe ulaşamadı ({st['detail'] or status}): yol kapalı olabilir"
                        )
                    break
                if status == "canceled" or (link.outbox()["goal"] or {}).get("id") != goal:
                    break  # duraklatıldı ya da köprü yeniden başladı: hedefi yeniden ver
                if link.connected():
                    silent_since = None
                else:
                    now = time.monotonic()
                    silent_since = now if silent_since is None else silent_since
                    if now - silent_since > NAV_SILENT_S:
                        link.clear_goal()
                        raise MissionError("ROS 2 köprüsü yanıt vermiyor: gezinme durdu")
                v, w = link.command(goal) or (0.0, 0.0)
                state = "moving" if abs(v) > 0.02 else "turning" if abs(w) > 0.05 else "settling"
                yield Cmd(v, w, state)

    def _map_goto(
        self, goal, yaw: float, fine: bool = True, tol: float = BAY_TOL
    ) -> Generator[Cmd, None, tuple[bool, str]]:
        """Kayıtlı haritada gezginle hedefe gider (harita ekseninde). (varıldı mı, mesaj).
        Sensör ya da konum kaybında görev düşer; yol bulunamazsa False döner (hedef atlanır).
        `fine`: hassas yaklaşma (2 cm); değilse olağan pay (12 cm, 4°)."""
        rt, g, rc = self.rt, self.rt.gezgin, store.robot
        started = False
        while True:
            if not g.active:
                st = g.status() if started else {}
                if st.get("state") == "vardi":
                    a = self._active
                    if a is not None and a.olcum is not None and fine:
                        a.olcum.varis(st.get("arrival"))
                    return True, st.get("message", "")
                if started and st.get("message") != PAUSED_MSG:
                    msg = st.get("message", "Hedefe gidilemedi")
                    if any(k in msg for k in FATAL_NAV):
                        raise MissionError(msg)
                    return False, msg
                try:
                    g.start(goal, "görev", yaw, mission=True, fine=fine, tol=tol)
                except GezginError as e:
                    return False, str(e)
                started = True
            cmd = g.tick(
                rt.lidar_xy(),
                rt.depth_xyz(),
                store.depth.enabled,
                rc.auto_speed_mps,
                rc.auto_turn_rps,
                rt.safety.level,
                rt.rear_visible,
            )
            if cmd is None:
                continue
            v, w = cmd
            state = "moving" if abs(v) > 0.02 else "turning" if abs(w) > 0.05 else "settling"
            yield Cmd(v, w, state)

    def _rack_line(self, sign: int) -> tuple[float, float] | None:
        """LiDAR'dan robotun `sign` (+1 sol, −1 sağ) yanındaki raf yüzüne doğru uydurur.
        Dönüş: (yüze dik mesafe, rafın robota göre açısı). Yeterli nokta yoksa None."""
        pts = self.rt.lidar_xy()
        if pts is None or len(pts) < 12:
            return None
        side = pts[:, 1] * sign
        sel = pts[(side > 0.15) & (side < 3.0) & (pts[:, 0] > -1.0) & (pts[:, 0] < 1.6)]
        if len(sel) < 12:
            return None
        # Rafın ön yüzü o yandaki en yakın yapıdır: arkadaki duvarı ayıkla.
        near = np.percentile(sel[:, 1] * sign, 20)
        sel = sel[sel[:, 1] * sign < near + 0.35]
        if len(sel) < 10 or np.ptp(sel[:, 0]) < 0.5:
            return None
        m, b = np.polyfit(sel[:, 0], sel[:, 1], 1)
        resid = np.abs(sel[:, 1] - (m * sel[:, 0] + b))
        keep = sel[resid < 0.12]
        if len(keep) >= 10 and np.ptp(keep[:, 0]) >= 0.5:
            m, b = np.polyfit(keep[:, 0], keep[:, 1], 1)
        angle = math.atan(m)
        return abs(b) * math.cos(angle), angle

    # --- görevler ------------------------------------------------------------------------

    def _manual(self, a: _Active, params: dict) -> Generator[Cmd, None, dict]:
        """Elle tarama: operatör durdurana kadar aralıklarla çekip okur."""
        interval = float(params.get("interval_s") or store.scan.manual_interval_s)
        continuous = bool(params.get("continuous", True))
        a.message = "Kameralar okuyor" if continuous else "“Çek ve oku” bekleniyor"
        next_at = self.rt.now()
        while True:
            now = self.rt.now()
            if a.capture_now or (continuous and now >= next_at):
                a.capture_now = False
                yield from self._capture(a, move=False)
                next_at = self.rt.now() + interval
                a.message = f"{a.captures} çekim · {a.codes} kod"
            yield Cmd(state="scanning", move=False)

    def _aisle(self, a: _Active, params: dict) -> Generator[Cmd, None, dict]:
        cfg, rc = store.scan, store.robot
        side = params.get("side") or self.rt.camera_side()
        sign = -1 if side == "right" else 1
        target = float(params.get("distance_m") or cfg.rack_distance_m)
        max_len = float(params.get("max_length_m") or cfg.max_aisle_length_m)
        step = float(params.get("step_m") or cfg.step_m)

        dist = yield from self._find_and_align(a, sign)
        if dist > target + 0.7:
            # Uzaktaki bir yapıya (karşı raf, duvar) doğru çapraz sürmesin: operatör yaklaştırsın.
            raise MissionError(
                f"Raf {dist:.1f} m uzakta: robotu rafın ön yüzüne yaklaşık {target:.1f} m yaklaştırın"
            )

        mode = params.get("mode") or cfg.aisle_mode
        if mode == "targeted":
            return (yield from self._aisle_targeted(a, sign, target, max_len))

        traveled, lost = 0.0, 0.0
        px, py = self.rt.x, self.rt.y
        blocked: float | None = None
        while traveled < max_len:
            yield from self._wait(cfg.settle_ms / 1000)
            yield from self._capture(a)
            a.message = f"{traveled:.1f} m · {a.captures} çekim · {a.codes} kod"
            a.progress = min(0.99, traveled / max_len)

            seg = 0.0
            while seg < step:
                moved = math.hypot(self.rt.x - px, self.rt.y - py)
                px, py = self.rt.x, self.rt.y
                seg += moved
                traveled += moved
                line = self._rack_line(sign)
                if line is None:
                    lost += moved
                    if lost > 0.8:
                        break
                    w = 0.0
                else:
                    lost = 0.0
                    dist, angle = line
                    # Açı hatası rafa paralelliği, mesafe hatası yüze uzaklığı düzeltir.
                    w = clamp(1.8 * angle + sign * 1.4 * (dist - target), -0.7, 0.7)
                v = min(rc.auto_speed_mps, 0.25)
                blocked = self._guard(v, blocked)
                yield Cmd(v, w, "moving")
            if lost > 0.8:
                break

        yield from self._wait(cfg.settle_ms / 1000)
        a.message = "Koridor bitti" if lost > 0.8 else "En uzun koridor boyuna ulaşıldı"
        return {
            "distance_m": round(traveled, 2),
            "ended": "raf bitti" if lost > 0.8 else "uzunluk sınırı",
        }

    def _find_and_align(self, a: _Active, sign: int) -> Generator[Cmd, None, float]:
        """Robotun `sign` yanındaki raf/duvar yüzünü bulur, ona paralel döner. Dönüş: yüze uzaklık."""
        a.message = "Raf aranıyor"
        t0 = self.rt.now()
        while self._rack_line(sign) is None:
            if self.rt.now() - t0 > 4.0:
                raise MissionError(
                    f"{'Sağda' if sign < 0 else 'Solda'} raf görünmüyor: robotu rafın yanına, "
                    "ona paralel yerleştirin"
                )
            yield Cmd(state="starting")
        a.message = "Rafa hizalanıyor"
        t0 = self.rt.now()
        line = self._rack_line(sign)
        while True:
            now = self._rack_line(sign)
            line = now or line
            if now is None or abs(now[1]) < math.radians(2.5) or self.rt.now() - t0 > 12:
                break
            yield Cmd(0.0, clamp(1.8 * now[1], -0.6, 0.6), "turning")
        return line[0] if line else 0.0

    def _speed(self, a: _Active, params: dict) -> Generator[Cmd, None, dict]:
        """Hız ölçümü. Robot ilk etiketin önünde, duvara/rafa paralel durur. Önce durarak okur
        (referans: bu kodların hepsi okunabiliyor). Sonra `spacing_m` arayla yapıştırılmış aynı
        etiketleri sırayla artan hızlarla geçer; her etiketin ortasına gelince hareket hâlinde
        bir kez çeker (tam turdaki gibi). Bir hızda referans kodların hepsi okunduysa o hız
        geçer. En yüksek geçen hız (kendinden yavaşların hepsi de geçmiş olmalı) sonuçtur ve
        istenirse Ayarlar → Tarama → okuma hızı'na yazılır (simülasyonda bulanıklık olmadığı için
        yazılmaz)."""
        rt, cfg, rc = self.rt, store.scan, store.robot
        side = params.get("side") or rt.camera_side()
        sign = -1 if side == "right" else 1
        spacing = float(params.get("spacing_m") or 1.0)
        limit = min(rc.auto_speed_mps, V_SWEEP_MAX)
        asked = params.get("speeds") or SPEED_STEPS
        speeds = sorted({round(float(v), 3) for v in asked if 0 < float(v) <= limit + 1e-9})
        if not speeds:
            raise MissionError(
                f"Denenecek hız yok: hızlar otonom hızı ({limit:.2f} m/s) aşmamalı "
                "(Ayarlar → Robot ve sürüş → Otonom hız)"
            )
        save = bool(params.get("save", not rt.simulated))
        target = yield from self._find_and_align(a, sign)

        def codes(res) -> set[tuple[str, str]]:
            return {
                (c["text"], c.get("symbology", ""))
                for cam in (res or {}).get("cameras", [])
                for c in cam.get("codes", [])
            }

        a.message = "İlk etiket durarak okunuyor"
        yield from self._wait(cfg.settle_ms / 1000)
        expected = codes((yield from self._capture(a)))
        if not expected:
            raise MissionError(
                "Başlangıçta kamerada etiket okunmadı: robotu ilk etiketin tam önüne koyun"
            )
        rows: list[dict] = []
        traveled, lost = 0.0, 0.0
        px, py = rt.x, rt.y
        blocked: float | None = None
        for k, v in enumerate(speeds, start=1):
            goal, fut, shot_v = k * spacing, None, 0.0
            while fut is None or not fut.done():
                moved = math.hypot(rt.x - px, rt.y - py)
                px, py = rt.x, rt.y
                traveled += moved
                if fut is None and traveled >= goal:
                    fut, shot_v = self._submit(a), abs(rt.v)
                w, visible = self._follow(sign, target)
                lost = 0.0 if visible else lost + moved
                if lost > 0.8:
                    raise MissionError("Duvar/raf yüzü kayboldu: etiketler düz bir yüzde olmalı")
                blocked = self._guard(v, blocked)
                a.message = f"{k}. etiket, {v:.2f} m/s · {traveled:.1f} m"
                a.progress = min(0.99, traveled / (len(speeds) * spacing + 0.01))
                yield Cmd(v, w, "moving")
            got = codes(self._collect(a, fut))
            missing = expected - got
            rows.append(
                {
                    "speed_mps": v,
                    "shot_speed_mps": round(shot_v, 3),
                    "read": len(expected) - len(missing),
                    "expected": len(expected),
                    "missing": sorted(t for t, _ in missing),
                    "qr_ok": not any(s in QR_TYPES for _, s in missing),
                    "other_ok": not any(s not in QR_TYPES for _, s in missing),
                }
            )
        yield from self._wait(cfg.settle_ms / 1000)

        def best(ok_key) -> float:
            out = 0.0
            for row in rows:
                if not ok_key(row):
                    break
                out = row["speed_mps"]
            return out

        has_qr = any(s in QR_TYPES for _, s in expected)
        has_other = any(s not in QR_TYPES for _, s in expected)
        overall = best(lambda r: r["read"] == r["expected"])
        result = {
            "rows": rows,
            "best_mps": overall,
            "best_qr_mps": best(lambda r: r["qr_ok"]) if has_qr else None,
            "best_other_mps": best(lambda r: r["other_ok"]) if has_other else None,
            "codes": sorted(t for t, _ in expected),
            "saved": save,
        }
        if save:
            store.update("scan", {"read_speed_mps": overall})
        verdict = (
            f"en yüksek okuma hızı {overall:.2f} m/s" if overall else "hareket hâlinde okuyamadı"
        )
        a.message = f"Hız ölçümü: {verdict}" + (" (ayara yazıldı)" if save else "")
        broker.event(a.warehouse_id, a.message, "ok" if overall else "warn")
        return result

    def _follow(self, sign: int, target: float) -> tuple[float, bool]:
        """Rafa paralel ve hedef mesafede kalmak için dönüş komutu; raf görünüyor mu."""
        line = self._rack_line(sign)
        if line is None:
            return 0.0, False
        dist, angle = line
        # Açı hatası rafa paralelliği, mesafe hatası yüze uzaklığı düzeltir.
        return clamp(1.8 * angle + sign * 1.4 * (dist - target), -0.7, 0.7), True

    def _aisle_targeted(
        self, a: _Active, sign: int, target: float, max_len: float
    ) -> Generator[Cmd, None, dict]:
        """Hedefli koridor taraması: robot yavaşça ilerlerken önizlemede kod arar. Yeni bir kod
        görünce durur, tam çözünürlükte çekip okur ve devam eder; kod yoksa durmaz. Önizlemenin
        göremediği uzak/küçük kodlar kaçmasın diye en çok `max_gap_m`'de bir yine çeker."""
        cfg, rc = store.scan, store.robot
        seen: set[str] = set()
        traveled, lost, last_cap = 0.0, 0.0, 0.0
        px, py = self.rt.x, self.rt.y
        blocked: float | None = None
        detect = None
        detect_from = 0.0
        stops = 0

        def texts(res: dict | None) -> set[str]:
            if not res:
                return set()
            return {c["text"] for cam in res.get("cameras", []) for c in cam.get("codes", [])}

        def shoot(reason: str) -> Generator[Cmd, None, None]:
            nonlocal last_cap, stops
            yield from self._wait(cfg.settle_ms / 1000)
            res = yield from self._capture(a)
            got = texts(res)
            seen.update(got)
            last_cap = traveled
            stops += 1
            a.message = f"{traveled:.1f} m · {a.captures} çekim · {a.codes} kod · {reason}"

        yield from shoot("başlangıç")
        while traveled < max_len:
            moved = math.hypot(self.rt.x - px, self.rt.y - py)
            px, py = self.rt.x, self.rt.y
            traveled += moved
            a.progress = min(0.99, traveled / max_len)

            if detect is None:
                detect, detect_from = self.rt.submit_detect(), traveled
            elif detect.done():
                try:
                    found = detect.result()
                except Exception:
                    found = set()
                detect = None
                new = found - seen
                if new:
                    yield from shoot(f"{len(new)} yeni kod")
                    seen.update(new)  # okunamasa da aynı kod için yeniden durma
                    continue
            if traveled - last_cap >= cfg.max_gap_m:
                yield from shoot("ara çekim")
                continue

            w, visible = self._follow(sign, target)
            lost = 0.0 if visible else lost + moved
            if lost > 0.8:
                break
            v = min(rc.auto_speed_mps, cfg.creep_speed_mps)
            if detect is not None and traveled - detect_from > cfg.detect_max_travel_m:
                v = 0.0  # önizleme sonucu gecikti: kör ilerleme, bekle
            blocked = self._guard(v, blocked)
            a.message = f"{traveled:.1f} m · {a.captures} çekim · {a.codes} kod · aranıyor"
            yield Cmd(v, w, "moving")

        if detect is not None:
            while not detect.done():
                yield Cmd(0.0, 0.0, "settling")
        yield from self._wait(cfg.settle_ms / 1000)
        a.message = "Koridor bitti" if lost > 0.8 else "En uzun koridor boyuna ulaşıldı"
        return {
            "distance_m": round(traveled, 2),
            "ended": "raf bitti" if lost > 0.8 else "uzunluk sınırı",
            "mode": "targeted",
            "stops": stops,
        }

    def _tour(self, a: _Active, params: dict) -> Generator[Cmd, None, dict]:
        """Rafları göz göz gezer. `racks`: yalnız bu raf kodları; `location`: yalnız bu göz
        (ör. "A01-2-3", gözün önüne hassas gidip çeker ve döner).

        Üst üste konmuş raflar (aynı yer) tek "yığın" sayılır ve bir kez gezilir; her durakta her
        kamera yüksekliğine denk gelen rafın gözünü ipucu olarak alır (`services.kapsama`)."""
        rt, cfg = self.rt, store.scan
        side = params.get("side") or rt.camera_side()
        left = side != "right"
        only = _parse_location(params.get("location"))
        codes = set(params.get("racks") or ([only[0]] if only else []))
        with SessionLocal() as session:
            wh = session.get(Warehouse, a.warehouse_id)
            racks = list(session.scalars(select(Rack).where(Rack.warehouse_id == a.warehouse_id)))
            session.expunge_all()
        if codes:
            racks = [r for r in racks if r.code in codes]
        if wh is None or not racks:
            raise MissionError(
                "Bu depoda raf tanımlı değil (Ayarlar → Depo düzeni)"
                if not codes
                else f"Raf bulunamadı: {', '.join(sorted(codes))}"
            )
        if only and not 1 <= only[2] <= racks[0].positions:
            raise MissionError(f"{params.get('location')} gözü bu rafta yok")
        if not params.get("side") and (warn := rt.side_warning()):
            broker.event(a.warehouse_id, warn, "warn")

        if params.get("reset", not only):  # temiz başlangıç: harita ve önceki sonuçlar silinir
            get_map_store().reset_map(a.warehouse_id)
            with SessionLocal() as session:
                session.execute(
                    update(Location)
                    .where(Location.rack_id.in_([r.id for r in racks]))
                    .values(last_observation_id=None)
                )
                session.commit()
            broker.publish(a.warehouse_id, {"type": "reset"})
        if rt.world is not None and not only:
            seed = params.get("scenario_seed")
            rt.world.reset_truth(int(seed) if seed is not None else None)
            if rt.world.scenario:
                broker.event(a.warehouse_id, "Senaryo: " + ", ".join(rt.world.scenario))

        dist = cfg.rack_distance_m
        cams = [
            Kamera(d.node.id, d.node.name, d.node.height_mm / 1000, d.node.vfov_deg)
            for d in rt.hub.devices.values()
            if d.node.side == side
        ]
        stacks = _stacks(racks)

        def stops(stack: list[Rack]) -> list[float]:
            """Yığının durakları: gözlerin ortası (rafın yerel x'i), gidiş sırasıyla."""
            if only:
                r = stack[0]
                return [(only[2] - 0.5) * r.bay_width_m]
            xs: list[float] = []
            for r in stack:
                for pos in range(1, r.positions + 1):
                    x = (pos - 0.5) * r.bay_width_m
                    if all(abs(x - q) > 0.05 for q in xs):
                        xs.append(x)
            return sorted(xs, reverse=not left)

        def hints_at(stack: list[Rack], lx: float) -> dict[str, str]:
            """Her kamera için gördüğü göz: merceğin hizasındaki raf öncelikli (üst üste raflarda
            kamera alttakinin üst katını da görebilir)."""
            out = {}
            for cam in cams:
                seen = [(r, lv) for r in stack if (lv := gorulen_kat(r, cam, dist)) is not None]
                seen.sort(key=lambda p: level_at(p[0], cam.height_m) is None)
                if seen:
                    r, level = seen[0]
                    pos = min(r.positions, max(1, int(lx // r.bay_width_m) + 1))
                    out[cam.id] = location_code(r.code, level, pos)
            return out

        def local(stack: list[Rack], lx: float) -> tuple[float, float]:
            return rack_local_to_world(stack[0], lx, -dist)

        # Sıra: her seferinde başlangıcı en yakın olan yığın (açgözlü; küçük depolar için yeterli).
        todo, order = list(stacks), []
        cx, cy = rt.x, rt.y
        while todo:
            nxt = min(todo, key=lambda st: math.dist((cx, cy), local(st, stops(st)[0])))
            todo.remove(nxt)
            order.append(nxt)
            cx, cy = local(nxt, stops(nxt)[-1])

        # Yol: kayıtlı haritada gezgin (raflar haritaya yerleştirilmişse), Nav2 ya da düz çizgi.
        found = rt.map_depo()
        tf = found[1] if found else None
        # Tur bitince haritanın başlangıç noktasına (haritalamaya başlanan yer ve yön, "Başlangıca
        # dön"ün gittiği yer) dönülür; oraya yol yoksa turun başladığı yere.
        home_map = (0.0, 0.0, 0.0) if found else None
        tour_start = tuple(found[0]["pose"]) if found else None
        home = (rt.x, rt.y, rt.yaw)
        nav = tf is None and rt.nav_ready()
        sweep = tf is not None and not only and cfg.tour_mode == "sweep"
        if tf is not None:
            how = (
                "rafların önünden akarak"
                + (f", {cfg.read_speed_mps:.2f} m/s'de durmadan" if cfg.read_speed_mps > 0 else "")
                if sweep
                else "her göze hassas yaklaşarak"
            )
            broker.event(a.warehouse_id, f"Tam tur kayıtlı haritayla yürüyor ({how})")
        st = {"total": sum(len(stops(s)) for s in stacks), "done": 0, "skipped": 0, "misses": 0}

        def skip(label: str, why: str) -> None:
            st["skipped"] += 1
            st["done"] += 1
            a.progress = st["done"] / st["total"] * 0.97
            broker.event(a.warehouse_id, f"{label} atlandı: {why}", "warn")
            if st["skipped"] == st["total"]:
                raise MissionError(f"Hiçbir göze gidilemedi: {why}")

        for stack in order:
            heading = math.radians(stack[0].yaw_deg) + (0.0 if left else math.pi)
            name = "/".join(r.code for r in stack)
            if sweep:
                yield from self._sweep(a, stack, tf, stops(stack), heading, hints_at, skip, st)
                continue
            for lx in stops(stack):
                hints = hints_at(stack, lx)
                pos = int(lx // stack[0].bay_width_m) + 1
                label = location_code(stack[0].code, only[1], pos) if only else f"{name}-{pos}"
                a.message = f"{name} rafı, {pos}. göz"
                if tf is not None:
                    ok, why = yield from self._map_goto(
                        to_map(tf, *local(stack, lx)), wrap_angle(heading + tf[2])
                    )
                    if not ok:
                        skip(label, why)
                        continue
                else:
                    if nav:
                        yield from self._navigate_to(*local(stack, lx), heading)
                    else:
                        yield from self._drive_to(*local(stack, lx))
                    yield from self._rotate_to(heading)
                yield from self._wait(cfg.settle_ms / 1000)
                yield from self._capture(a, hints)
                st["done"] += 1
                a.progress = st["done"] / st["total"] * 0.97

        a.message = "Haritanın başlangıç noktasına dönüyor"
        home_res: dict = {"ok": True, "target": "map"}
        if home_map is not None:
            ok, why = yield from self._map_goto(home_map[:2], home_map[2], tol=HOME_TOL)
            if not ok and tour_start is not None:
                broker.event(
                    a.warehouse_id,
                    f"Haritanın başlangıç noktasına dönülemedi ({why}); turun başladığı yere dönülüyor",
                    "warn",
                )
                a.message = "Turun başladığı yere dönüyor"
                home_res["target"] = "tour_start"
                ok, why = yield from self._map_goto(tour_start[:2], tour_start[2], tol=HOME_TOL)
            if not ok:
                # Raflar tarandı ama robot yolun ortasında kaldı: "Tamamlandı" denip geçilmesin.
                home_res = {"ok": False, "target": home_res["target"], "message": why}
        else:
            home_res["target"] = "tour_start"
            if nav:
                yield from self._navigate_to(*home)
            else:
                yield from self._drive_to(home[0], home[1])
            yield from self._rotate_to(home[2])
        out = self._scenario_result(a)
        if sweep:
            out["mode"] = "sweep"
            out["read_speed_mps"] = cfg.read_speed_mps
            if st["misses"]:
                out["moving_misses"] = st["misses"]
        if st["skipped"]:
            out["skipped"] = st["skipped"]
        out["bays"] = {"total": st["total"], "done": st["done"], "skipped": st["skipped"]}
        out["home"] = home_res
        out.setdefault("mode", "precise")  # gerçekte nasıl yürüdü (ayar "sweep" olsa da tek göz hassas)
        return out

    def _map_pose(self) -> Generator[Cmd, None, tuple[float, float, float]]:
        """Haritadaki konum (gezginin yaptığı denetimlerle). Konum kısa süre kaybolursa bekler;
        sensör ya da konum kaybında görev düşer."""
        rt = self.rt
        t0 = None
        while True:
            if rt.lidar_xy() is None:
                raise MissionError("LiDAR verisi kesildi")
            if store.depth.enabled and rt.depth_xyz() is None:
                # LiDAR yukarıda: alçak engeli yalnız derinlik kamerası görür.
                raise MissionError("Derinlik kamerası (RealSense) verisi kesildi")
            snap = rt.haritaci.snapshot()
            if snap is None:
                raise MissionError("Haritada konum izlenmiyor")
            if not snap["lost"] and snap["age"] <= SWEEP_POSE_STALE_S:
                return tuple(snap["pose"][:3])
            t0 = rt.now() if t0 is None else t0
            if rt.now() - t0 > SWEEP_LOST_S:
                raise MissionError("Konum kayboldu")
            yield Cmd(0.0, 0.0, "settling")

    def _collect(self, a: _Active, future, waited: float | None = None) -> dict | None:
        """Biten bir çekim işinin sonucunu sayaçlara işler. `waited`: robotun bu çekim için
        durup beklediği süre (None: robot beklemeden sürdü)."""
        a.pending_reads = max(0, a.pending_reads - 1)
        if a.pending_reads == 0:
            a.reading = None
        try:
            res = future.result()
        except Exception as e:
            a.errors += 1
            if a.olcum is not None:
                a.olcum.basarisiz_okuma(waited)
            a.last_read = {"ok": False, "error": str(e)[:120], "codes": [], "at": _now_iso()}
            log.warning("Çekim başarısız (%s): %s", a.id, e)
            broker.event(a.warehouse_id, f"Çekim başarısız: {e}", "warn")
            return None
        if a.olcum is not None:
            a.olcum.okuma(res, waited)
        a.captures += 1
        a.codes += res["total_codes"]
        a.errors += len(res["failed"])
        a.last_read = _read_summary(res)
        return res

    def _sweep(self, a, stack, tf, xs, heading, hints_at, skip, st) -> Generator[Cmd, None, None]:
        """Akarak tarama: rafın başına bir kez gider, sonra rafın önündeki çizgi üzerinde düz
        ilerler, yan sapmayı düzeltir. Her gözün ortasında çeker: `read_speed_mps` 0 ise kısa
        durarak, değilse durmadan. Durmadan kipinde önizlemede yeni kod görülürse ayrıca çeker;
        o çekim önizlemenin gördüğü kodu kaçırırsa robot durup yeniden çeker (şüpheli kod).
        Yol kapanırsa sıradaki göze gezginle dolaşarak gider."""
        rt, cfg, rc = self.rt, store.scan, store.robot
        r0 = stack[0]
        name = "/".join(r.code for r in stack)
        dist = cfg.rack_distance_m
        yaw_r = math.radians(r0.yaw_deg) + tf[2]
        ux, uy = math.cos(yaw_r), math.sin(yaw_r)  # rafın yerel +x'i (harita ekseni)
        ox, oy = to_map(tf, *rack_local_to_world(r0, 0.0, -dist))  # çizginin yerel x = 0 noktası
        sdir = 1.0 if math.cos(heading - math.radians(r0.yaw_deg)) > 0 else -1.0
        head = wrap_angle(heading + tf[2])

        def point(lx: float) -> tuple[float, float]:
            return ox + ux * lx, oy + uy * lx

        def where(pose) -> tuple[float, float]:
            """(yerel x, gidiş yönüne göre sola sapma)."""
            dx, dy = pose[0] - ox, pose[1] - oy
            lx = dx * ux + dy * uy
            off = -dx * uy + dy * ux  # yerel +y (rafa doğru) yönünde sapma
            return lx, off * sdir

        def label(lx: float) -> str:
            return f"{name}-{int(lx // r0.bay_width_m) + 1}"

        def lead_in() -> tuple[float, float]:
            """Çizgiye giriş noktası: ilk gözün `SWEEP_LEAD_M` gerisi; orası başka bir engele çok
            yakınsa daha kısa bir geri, hiçbiri olmazsa ilk gözün kendisi."""
            need = rt.gezgin.dims()[0] + store.safety.stop_distance_m + SWEEP_LEAD_CLEAR_M
            for lead in SWEEP_LEAD_STEPS:
                p = point(xs[0] - sdir * lead)
                room = rt.gezgin.clearance(p)
                if room is None or room >= need:
                    return p
            return point(xs[0])

        moving = cfg.read_speed_mps > 0
        v_travel = min(rc.auto_speed_mps, V_SWEEP_MAX)
        v_scan = min(cfg.read_speed_mps, v_travel) if moving else v_travel
        i, n = 0, len(xs)

        def reach(k: int) -> Generator[Cmd, None, bool]:
            """`k`. durağa (ya da rafın başındaki giriş noktasına) gezginle gider."""
            nonlocal i
            a.message = f"{name} rafına gidiliyor" if k == 0 else f"{label(xs[k])}: dolaşılıyor"
            if k == 0:
                ok, _ = yield from self._map_goto(lead_in(), head, fine=False)
                if ok:
                    return True
            ok, why = yield from self._map_goto(point(xs[k]), head, fine=False)
            if not ok:
                skip(label(xs[k]), why)
                i = k + 1
            return ok

        while i < n and not (yield from reach(i)):
            pass
        pending: list[tuple[object, set[str]]] = []  # (çekim işi, önizlemenin gördüğü kodlar)
        seen: set[str] = set()
        detect, detect_at = None, 0.0
        blocked_since: float | None = None
        best_q, progress_at = -math.inf, rt.now()

        def texts(res) -> set[str]:
            return {
                c["text"] for cam in (res or {}).get("cameras", []) for c in cam.get("codes", [])
            }

        while i < n or pending:
            pose = yield from self._map_pose()
            lx, lat = where(pose)
            q = sdir * lx
            # bitmiş durmadan çekimler: önizlemenin gördüğü kod okunamadıysa durup yeniden çek
            recheck: set[str] = set()
            for fut, expect in list(pending):
                if fut.done():
                    pending.remove((fut, expect))
                    got = texts(self._collect(a, fut))
                    seen |= got
                    recheck |= expect - got
            if recheck:
                st["misses"] += 1
                a.message = f"{label(lx)}: {len(recheck)} kod hareketteyken okunamadı, duruyor"
                yield from self._wait(cfg.settle_ms / 1000)
                seen |= texts((yield from self._capture(a, hints_at(stack, lx))))
                continue
            if i >= n:  # bütün duraklar geçildi, son çekimler bekleniyor
                yield Cmd(0.0, 0.0, "capturing")
                continue
            target = sdir * xs[i]
            # durak: göz ortasına geldi (geçtiyse de çeker)
            if q >= target - (cfg.bay_tol_m if moving else SWEEP_STOP_EARLY_M):
                hints = hints_at(stack, xs[i])
                if moving:
                    pending.append((self._submit(a, hints), set()))
                else:
                    a.message = f"{label(xs[i])}: çekiliyor"
                    yield from self._wait(cfg.settle_ms / 1000)
                    seen |= texts((yield from self._capture(a, hints)))
                i += 1
                st["done"] += 1
                a.progress = st["done"] / st["total"] * 0.97
                progress_at = rt.now()
                continue
            # önizleme (yalnız durmadan kipinde): yeni kod görülünce o an çek
            if moving:
                if detect is None:
                    detect, detect_at = rt.submit_detect(), q
                elif detect.done():
                    try:
                        new = detect.result() - seen
                    except Exception:
                        new = set()
                    detect = None
                    if new:
                        seen |= new
                        pending.append((self._submit(a, hints_at(stack, lx)), new))
            # çizgiden çok sapıldıysa ya da ilerlenemiyorsa sıradaki göze dolaşarak git
            if q > best_q + 0.02:
                best_q, progress_at = q, rt.now()
            stuck = rt.now() - progress_at > SWEEP_STUCK_S
            if abs(lat) > SWEEP_OFF_LINE_M or stuck:
                why = "ilerleyemiyor" if stuck else f"çizgiden {abs(lat) * 100:.0f} cm saptı"
                log.info("Akarak tarama: %s, %s gözüne dolaşılıyor", why, label(xs[i]))
                while i < n and not (yield from reach(i)):
                    pass
                best_q, progress_at, blocked_since = -math.inf, rt.now(), None
                continue
            # sürüş: çizgiye dönerek ilerle, durak yaklaşınca yavaşla
            err = wrap_angle(head - pose[2])
            if abs(err) > SWEEP_TURN_FIRST:
                yield Cmd(0.0, clamp(2.2 * err, -rc.auto_turn_rps, rc.auto_turn_rps), "turning")
                continue
            ref = head + clamp(math.atan(-SWEEP_LAT_GAIN * lat), -0.35, 0.35)
            w = clamp(2.5 * wrap_angle(ref - pose[2]), -rc.auto_turn_rps, rc.auto_turn_rps)
            v = v_scan if moving else min(v_travel, max(SWEEP_V_MIN, 0.8 * (target - q)))
            if detect is not None and q - detect_at > cfg.detect_max_travel_m:
                v = 0.0  # önizleme sonucu gecikti: kör ilerleme, bekle
            if v > 0 and rt.safety.level == "stop":
                blocked_since = blocked_since or rt.now()
                if rt.now() - blocked_since > BLOCKED_TIMEOUT_S:
                    progress_at = -math.inf  # bir sonraki döngüde dolaşarak git
                a.message = f"{label(lx)}: önde engel, bekleniyor"
            else:
                blocked_since = None
                a.message = f"{label(lx)} · {a.captures} çekim · {a.codes} kod"
            yield Cmd(v, w, "moving" if v > 0 else "settling")
        if detect is not None:
            while not detect.done():
                yield Cmd(0.0, 0.0, "settling")

    def _scenario_result(self, a: _Active) -> dict:
        """Simülasyonda bilinçli konan anomalilerin kaçının yakalandığını ölçer."""
        world = self.rt.world
        if world is None or not world.anomalies:
            return {}
        with SessionLocal() as session:
            rows = session.execute(
                select(Location.code, Observation.status)
                .join(Location, Observation.location_id == Location.id)
                .where(Observation.scan_id == a.scan_id)
            ).all()
        flagged = {
            code
            for code, st in rows
            if st in (ObservationStatus.CONFLICT, ObservationStatus.UNREADABLE)
        }
        anomalies = set(world.anomalies)
        result = {
            "scenario": {
                "summary": world.scenario,
                "anomalies": len(anomalies),
                "detected": len(anomalies & flagged),
                "false_alarms": len(flagged - anomalies),
                "details": world.anomalies,
            }
        }
        s = result["scenario"]
        broker.event(
            a.warehouse_id,
            f"Senaryo kontrolü: {s['detected']}/{s['anomalies']} anomali yakalandı, "
            f"{s['false_alarms']} yanlış alarm",
            "ok" if s["detected"] == s["anomalies"] else "warn",
        )
        return result


def _completed_message(result: dict | None) -> tuple[str, str]:
    """Biten görevin mesajı ve bildirim düzeyi: başlangıca dönülemediyse ya da göz atlandıysa
    düz "Tamamlandı" denmez, operatör uyarılır."""
    res = result or {}
    home = res.get("home") or {}
    skipped = (res.get("bays") or {}).get("skipped", 0)
    parts = []
    if skipped:
        parts.append(f"{skipped} göz atlandı")
    if home.get("ok") is False:
        why = home.get("message") or "yol bulunamadı"
        head = "Raflar tarandı" + (f" ({', '.join(parts)})" if parts else "")
        return f"{head}, başlangıca dönülemedi: {why}. Robotu elle geri götürün.", "warn"
    if parts:
        return f"Tamamlandı ({', '.join(parts)})", "warn"
    return "Tamamlandı", "ok"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_summary(res: dict) -> dict:
    """Son okumanın operatöre gösterilecek özeti: koli kodları ve hangi göze işlendikleri."""
    codes, seen = [], set()
    ignored = {
        c["text"]
        for cam in res.get("cameras", [])
        for c in cam.get("codes", [])
        if c.get("kind") == "ignored"
    }
    for cam in res.get("cameras", []):
        for c in cam.get("codes", []):
            if c.get("kind") != "item" or c["text"] in seen:
                continue
            seen.add(c["text"])
            codes.append({"text": c["text"], "location": c.get("location_code")})
    timing = res.get("timing") or {}
    return {
        "ok": True,
        "codes": codes[:8],
        "more": max(0, len(codes) - 8),
        "ignored": len(ignored),
        "failed": list(res.get("failed", [])),
        "total_ms": timing.get("total_ms"),
        "at": _now_iso(),
    }


def _stacks(racks: list[Rack]) -> list[list[Rack]]:
    """Aynı yerdeki (üst üste konmuş) rafları gruplar; her grup alttan üste sıralı."""
    out: list[list[Rack]] = []
    for r in racks:
        for g in out:
            if same_footprint(g[0], r):
                g.append(r)
                break
        else:
            out.append([r])
    for g in out:
        g.sort(key=lambda r: r.base_height_m or 0.0)
    return out


def _parse_location(code) -> tuple[str, int, int] | None:
    """ "A01-2-3" → ("A01", 2, 3). Raf kodunda tire olabilir: son iki parça kat ve göz."""
    if not code:
        return None
    parts = str(code).rsplit("-", 2)
    if len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
        raise MissionError(f"Göz kodu anlaşılamadı: {code} (biçim: RAF-KAT-GÖZ)")
    return parts[0], int(parts[1]), int(parts[2])
