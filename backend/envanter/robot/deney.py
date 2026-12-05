"""Deney kaydı: her görevin ölçütleri (süre, yol, okuma oranı, okuma süresinin parçaları,
varış hatası) ve o andaki koşullar (ayarlar).

Görev sürerken `Olcum` örnekleri toplar; görev bitince `ozet()` görev sonucuna
`metrics` olarak yazılır. Deney kaydı sayfası ve CSV bu özetleri okur (rapor için).
"""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass, field
from statistics import mean

from ..services.settings_store import store

# Okumanın kamera başına parçaları (ms). Sıra CSV sütun sırasıdır.
PHASES = (
    ("camera_ms", "kamerada"),
    ("sensor_ms", "sensör"),
    ("encode_ms", "JPEG"),
    ("transfer_ms", "aktarım"),
    ("decode_ms", "çözme"),
    ("retry_ms", "yeniden çekim"),
    ("refocus_ms", "yeniden odak"),
)


def kosullar() -> dict:
    """Sonucu etkileyen ayarlar: deneyler karşılaştırılırken hangisinin değiştiği görülsün."""
    sc, rc = store.scan, store.robot
    cams = [
        {
            "id": n.id,
            "side": n.side,
            "height_mm": n.height_mm,
            "focus_m": n.focus_m,
            "focus_auto": n.focus_auto,
            "exposure_us": n.exposure_us,
            "gain": n.gain,
        }
        for n in store.cameras.nodes
        if n.enabled
    ]
    return {
        "tour_mode": sc.tour_mode,
        "read_speed_mps": sc.read_speed_mps,
        "rack_distance_m": sc.rack_distance_m,
        "barcode_formats": list(sc.barcode_formats or []),
        "refocus_on_miss": sc.refocus_on_miss,
        "auto_speed_mps": rc.auto_speed_mps,
        "simulation": bool(store.simulation),
        "cameras": cams,
    }


@dataclass
class Olcum:
    t0: float
    conditions: dict = field(default_factory=kosullar)
    distance_m: float = 0.0
    paused_s: float = 0.0
    reads: list[dict] = field(default_factory=list)
    arrivals: list[dict] = field(default_factory=list)
    _last_xy: tuple[float, float] | None = None
    _last_t: float | None = None

    def izle(self, now: float, x: float, y: float, paused: bool) -> None:
        """Denetim döngüsünün her adımında: yol ve duraklamada geçen süre."""
        if self._last_t is not None and paused:
            self.paused_s += max(0.0, now - self._last_t)
        if self._last_xy is not None:
            step = math.dist(self._last_xy, (x, y))
            if step < 1.0:  # konum düzeltmesi / ışınlama yol sayılmaz
                self.distance_m += step
        self._last_xy, self._last_t = (x, y), now

    def okuma(self, res: dict, waited_s: float | None) -> None:
        """Bir çek-ve-oku sonucu. `waited_s`: robotun bu çekim için beklediği süre."""
        cams = [c for c in res.get("cameras", []) if c.get("ok")]
        self.reads.append(
            {
                "waited_s": waited_s,
                "codes": res.get("total_codes", 0),
                "failed": len(res.get("failed", [])),
                "timing": res.get("timing") or {},
                "cameras": [c.get("timing") or {} for c in cams],
            }
        )

    def basarisiz_okuma(self, waited_s: float | None) -> None:
        self.reads.append(
            {"waited_s": waited_s, "codes": 0, "failed": 1, "timing": {}, "cameras": []}
        )

    def varis(self, arrival: dict | None) -> None:
        if arrival:
            self.arrivals.append(arrival)

    def ozet(self, now: float, result: dict) -> dict:
        duration = max(0.0, now - self.t0)
        reads = self.reads
        with_codes = sum(1 for r in reads if r["codes"] > 0)
        waits = [r["waited_s"] for r in reads if r["waited_s"] is not None]
        out: dict = {
            "duration_s": round(duration, 1),
            "active_s": round(duration - self.paused_s, 1),
            "paused_s": round(self.paused_s, 1),
            "distance_m": round(self.distance_m, 2),
            "captures": len(reads),
            "captures_with_codes": with_codes,
            "read_rate": round(with_codes / len(reads), 3) if reads else None,
            "codes": sum(r["codes"] for r in reads),
            "camera_failures": sum(r["failed"] for r in reads),
            "wait_avg_s": _r(mean(waits), 1) if waits else None,
            "wait_max_s": _r(max(waits), 1) if waits else None,
            "read_total_avg_ms": _avg(r["timing"].get("total_ms") for r in reads),
            "read_total_max_ms": _max(r["timing"].get("total_ms") for r in reads),
        }
        for key, _ in PHASES:
            vals = [c.get(key) for r in reads for c in r["cameras"]]
            out[f"{key[:-3]}_avg_ms"] = _avg(vals)
        bays = result.get("bays")
        if bays:
            done = bays.get("done", 0) - bays.get("skipped", 0)
            out["bays_total"] = bays.get("total")
            out["bays_read"] = done
            out["bays_skipped"] = bays.get("skipped", 0)
            out["seconds_per_bay"] = _r(out["active_s"] / done, 1) if done else None
        if self.arrivals:
            pos = [a["pos_cm"] for a in self.arrivals if a.get("pos_cm") is not None]
            yaw = [abs(a["yaw_deg"]) for a in self.arrivals if a.get("yaw_deg") is not None]
            out["arrivals"] = len(self.arrivals)
            out["arrival_pos_avg_cm"] = _r(mean(pos), 1) if pos else None
            out["arrival_pos_max_cm"] = _r(max(pos), 1) if pos else None
            out["arrival_yaw_avg_deg"] = _r(mean(yaw), 1) if yaw else None
            out["arrival_yaw_max_deg"] = _r(max(yaw), 1) if yaw else None
        sc = result.get("scenario")
        if sc:
            out["anomalies"] = sc.get("anomalies")
            out["anomalies_detected"] = sc.get("detected")
            out["false_alarms"] = sc.get("false_alarms")
        out["conditions"] = self.conditions
        return out


def _r(v: float, n: int = 0) -> float:
    return round(v, n) if n else round(v)


def _avg(values) -> float | None:
    vals = [v for v in values if v is not None]
    return round(mean(vals)) if vals else None


def _max(values) -> float | None:
    vals = [v for v in values if v is not None]
    return round(max(vals)) if vals else None


# --- CSV ---------------------------------------------------------------------------------------

COLUMNS = [
    ("id", "görev"),
    ("kind", "tür"),
    ("status", "durum"),
    ("started_at", "başladı"),
    ("note", "not"),
    ("duration_s", "süre (sn)"),
    ("active_s", "etkin süre (sn)"),
    ("paused_s", "duraklama (sn)"),
    ("distance_m", "yol (m)"),
    ("bays_total", "göz"),
    ("bays_read", "çekilen göz"),
    ("bays_skipped", "atlanan göz"),
    ("seconds_per_bay", "göz başına (sn)"),
    ("captures", "çekim"),
    ("captures_with_codes", "kod okunan çekim"),
    ("read_rate", "okuma oranı"),
    ("codes", "okunan kod"),
    ("camera_failures", "kamera hatası"),
    ("wait_avg_s", "çekim bekleme ort. (sn)"),
    ("wait_max_s", "çekim bekleme en çok (sn)"),
    ("read_total_avg_ms", "okuma ort. (ms)"),
    ("read_total_max_ms", "okuma en çok (ms)"),
    *((f"{k[:-3]}_avg_ms", f"{name} ort. (ms)") for k, name in PHASES),
    ("arrival_pos_avg_cm", "varış hatası ort. (cm)"),
    ("arrival_pos_max_cm", "varış hatası en çok (cm)"),
    ("arrival_yaw_avg_deg", "açı hatası ort. (°)"),
    ("anomalies", "anomali"),
    ("anomalies_detected", "yakalanan"),
    ("false_alarms", "yanlış alarm"),
    ("tour_mode", "tur kipi"),
    ("read_speed_mps", "okuma hızı (m/s)"),
    ("rack_distance_m", "rafa uzaklık (m)"),
    ("auto_speed_mps", "otonom hız (m/s)"),
    ("barcode_formats", "kod türleri"),
    ("simulation", "simülasyon"),
]


def satir(m: dict) -> dict:
    """Görev sözlüğünden (mission_dict) tek CSV satırı; ölçüt yoksa boş hücreler."""
    res = m.get("result") or {}
    met = res.get("metrics") or {}
    cond = met.get("conditions") or {}
    row = {
        "id": m["id"],
        "kind": getattr(m["kind"], "value", m["kind"]),
        "status": getattr(m["status"], "value", m["status"]),
        "started_at": m["started_at"],
    }
    row["note"] = res.get("note", "")
    if res.get("mode"):  # turun gerçekte yürüdüğü kip, ayardakinden önce
        row["tour_mode"] = res["mode"]
    for key, _ in COLUMNS:
        if key in row:
            continue
        v = met.get(key, cond.get(key))
        row[key] = " ".join(v) if isinstance(v, list) else v
    return row


def csv_metni(missions: list[dict]) -> str:
    """Excel'in Türkçe ayarıyla açılsın diye `;` ayraçlı, ondalık virgüllü."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow([name for _, name in COLUMNS])
    for m in missions:
        row = satir(m)
        w.writerow([_cell(row.get(k)) for k, _ in COLUMNS])
    return "﻿" + buf.getvalue()


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "evet" if v else "hayır"
    if isinstance(v, float):
        return f"{v:g}".replace(".", ",")
    return str(v)
