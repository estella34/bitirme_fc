"""Görevler: robotun yürüttüğü taramalar.

  manual  Elle tarama. Robotu operatör sürer (ya da robot durur); kameralar belirli
          aralıklarla çekip okur. Gerçek donanımda ilk denenecek kip budur.
  aisle   Koridor taraması. Robot rafın yanına, ona paralel konur; LiDAR ile rafın ön yüzüne
          sabit mesafede ilerler, adım adım durup çeker, raf bitince durur. Robotun depodaki
          konumunu bilmesi gerekmez: yalnız rafa göre *göreli* ölçüm kullanır.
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
from ..services.layout import location_code, rack_local_to_world
from ..services.live import broker
from ..services.mapping import get_map_store
from ..services.settings_store import store
from .gezgin import GezginError
from .hizalama import to_map
from .kinematics import clamp, wrap_angle

log = logging.getLogger("depogoz.gorev")

BLOCKED_TIMEOUT_S = 10.0
NAV_RETRIES = 2  # Nav2 bir hedefi bu kadar kez daha dener, sonra görev düşer
NAV_SILENT_S = 3.0  # köprüden bu kadar süre haber gelmezse gezinme bırakılır
POSE_KINDS = {"tour"}  # dünya konumuna dayanan görevler
PAUSED_MSG = "Görev duraklatıldı"
FATAL_NAV = ("LiDAR", "RealSense", "Konum kayboldu", "konum izlenmiyor", "Sürüş kartı")
KIND_TR = {"manual": "Elle tarama", "aisle": "Koridor taraması", "tour": "Tam tur"}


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
            if kind in ("aisle", "tour"):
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
            factory = {"manual": self._manual, "aisle": self._aisle, "tour": self._tour}[kind]
            a = _Active(mission_id, kind, data["scan_id"], wid, actor, iter(()))  # type: ignore[arg-type]
            a.gen = factory(a, params)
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
            if a.paused:
                return None
            try:
                cmd = next(a.gen)
            except StopIteration as done:
                self._finish(a, MissionStatus.COMPLETED, "Tamamlandı", done.value)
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
        self, a: _Active, status: MissionStatus, message: str, result: dict | None = None
    ) -> None:
        self._active = None
        a.gen.close()
        self.rt.ros.clear_goal()
        if self.rt.gezgin.for_mission:
            self.rt.gezgin.stop(f"Görev bitti: {message}")
        result = {**(result or {}), "captures": a.captures, "codes": a.codes, "errors": a.errors}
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
        level = {MissionStatus.COMPLETED: "ok", MissionStatus.CANCELLED: "warn"}.get(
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
        future = self.rt.submit_capture(a.scan_id, hints)
        while not future.done():
            yield Cmd(0.0, 0.0, "capturing", move)
        try:
            res = future.result()
        except Exception as e:
            a.errors += 1
            log.warning("Çekim başarısız (%s): %s", a.id, e)
            broker.event(a.warehouse_id, f"Çekim başarısız: {e}", "warn")
            return None
        a.captures += 1
        a.codes += res["total_codes"]
        a.errors += len(res["failed"])
        return res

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

    def _map_goto(self, goal, yaw: float) -> Generator[Cmd, None, tuple[bool, str]]:
        """Kayıtlı haritada gezginle hedefe gider (harita ekseninde). (varıldı mı, mesaj).
        Sensör ya da konum kaybında görev düşer; yol bulunamazsa False döner (hedef atlanır)."""
        rt, g, rc = self.rt, self.rt.gezgin, store.robot
        started = False
        while True:
            if not g.active:
                st = g.status() if started else {}
                if st.get("state") == "vardi":
                    return True, st.get("message", "")
                if started and st.get("message") != PAUSED_MSG:
                    msg = st.get("message", "Hedefe gidilemedi")
                    if any(k in msg for k in FATAL_NAV):
                        raise MissionError(msg)
                    return False, msg
                try:
                    g.start(goal, "görev", yaw, mission=True)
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

        a.message = "Raf aranıyor"
        t0 = self.rt.now()
        while self._rack_line(sign) is None:
            if self.rt.now() - t0 > 4.0:
                raise MissionError(
                    f"{'Sağda' if sign < 0 else 'Solda'} raf görünmüyor: robotu rafın yanına, "
                    "ona paralel yerleştirin"
                )
            yield Cmd(state="starting")

        dist = self._rack_line(sign)[0] if self._rack_line(sign) else target
        if dist > target + 0.7:
            # Uzaktaki bir yapıya (karşı raf, duvar) doğru çapraz sürmesin: operatör yaklaştırsın.
            raise MissionError(
                f"Raf {dist:.1f} m uzakta: robotu rafın ön yüzüne yaklaşık {target:.1f} m yaklaştırın"
            )

        a.message = "Rafa hizalanıyor"
        t0 = self.rt.now()
        while True:
            line = self._rack_line(sign)
            if line is None or abs(line[1]) < math.radians(2.5) or self.rt.now() - t0 > 12:
                break
            yield Cmd(0.0, clamp(1.8 * line[1], -0.6, 0.6), "turning")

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
        (ör. "A01-2-3", gözün önüne gidip çeker ve döner)."""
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

        def waypoint(rack: Rack, pos: int) -> tuple[float, float]:
            return rack_local_to_world(rack, (pos - 0.5) * rack.bay_width_m, -cfg.rack_distance_m)

        def bays(rack: Rack) -> list[int]:
            if only:
                return [only[2]]
            order = list(range(1, rack.positions + 1))
            return order if left else order[::-1]

        # Sıra: her seferinde başlangıcı en yakın olan raf (açgözlü; küçük depolar için yeterli).
        todo, order = list(racks), []
        cx, cy = rt.x, rt.y
        while todo:
            nxt = min(todo, key=lambda r: math.dist((cx, cy), waypoint(r, bays(r)[0])))
            todo.remove(nxt)
            order.append(nxt)
            cx, cy = waypoint(nxt, bays(nxt)[-1])

        # Yol: kayıtlı haritada gezgin (raflar haritaya yerleştirilmişse), Nav2 ya da düz çizgi.
        found = rt.map_depo()
        tf = found[1] if found else None
        home_map = tuple(found[0]["pose"]) if found else None
        home = (rt.x, rt.y, rt.yaw)
        nav = tf is None and rt.nav_ready()
        if tf is not None:
            broker.event(a.warehouse_id, "Tam tur kayıtlı haritayla yürüyor")
        total = sum(len(bays(r)) for r in racks)
        done = skipped = 0
        cameras = [d.node for d in rt.hub.devices.values() if d.node.side == side]
        for rack in order:
            heading = math.radians(rack.yaw_deg) + (0.0 if left else math.pi)
            for pos in bays(rack):
                label = location_code(rack.code, only[1], pos) if only else f"{rack.code}-{pos}"
                a.message = f"{rack.code} rafı, {pos}. göz"
                if tf is not None:
                    ok, why = yield from self._map_goto(
                        to_map(tf, *waypoint(rack, pos)), wrap_angle(heading + tf[2])
                    )
                    if not ok:
                        skipped += 1
                        done += 1
                        a.progress = done / total * 0.97
                        broker.event(a.warehouse_id, f"{label} atlandı: {why}", "warn")
                        if skipped == total:
                            raise MissionError(f"Hiçbir göze gidilemedi: {why}")
                        continue
                else:
                    if nav:
                        yield from self._navigate_to(*waypoint(rack, pos), heading)
                    else:
                        yield from self._drive_to(*waypoint(rack, pos))
                    yield from self._rotate_to(heading)
                yield from self._wait(cfg.settle_ms / 1000)
                hints = {}
                for cam in cameras:
                    level = int(cam.height_mm / 1000 // rack.level_height_m) + 1
                    if 1 <= level <= rack.levels:
                        hints[cam.id] = location_code(rack.code, level, pos)
                yield from self._capture(a, hints)
                done += 1
                a.progress = done / total * 0.97

        a.message = "Başlangıç noktasına dönüyor"
        if home_map is not None:
            ok, why = yield from self._map_goto(home_map[:2], home_map[2])
            if not ok:
                broker.event(a.warehouse_id, f"Başlangıca dönülemedi: {why}", "warn")
        else:
            if nav:
                yield from self._navigate_to(*home)
            else:
                yield from self._drive_to(home[0], home[1])
            yield from self._rotate_to(home[2])
        out = self._scenario_result(a)
        if skipped:
            out["skipped"] = skipped
        return out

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


def _parse_location(code) -> tuple[str, int, int] | None:
    """ "A01-2-3" → ("A01", 2, 3). Raf kodunda tire olabilir: son iki parça kat ve göz."""
    if not code:
        return None
    parts = str(code).rsplit("-", 2)
    if len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
        raise MissionError(f"Göz kodu anlaşılamadı: {code} (biçim: RAF-KAT-GÖZ)")
    return parts[0], int(parts[1]), int(parts[2])
