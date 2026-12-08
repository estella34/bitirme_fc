"""Çek-ve-oku: kameralardan tam çözünürlüklü kare al → kodları çöz → gözlere bağla → işle.

Robotun bütün tarama yolları (elle "çek ve oku", elle tarama, koridor taraması, tam tur)
bu tek fonksiyondan geçer; böylece sahadaki davranışla simülasyondaki davranış aynıdır.
"""

from __future__ import annotations

import asyncio
import io
import logging
import time
from collections.abc import Callable

from fastapi.concurrency import run_in_threadpool
from PIL import Image
from sqlalchemy import select

from ..config import get_settings
from ..db import SessionLocal
from ..models import Scan, ScanMode, ScanStatus, Warehouse
from .association import associate, associate_by_view, is_item_code, raf_yuzleri, split_labels
from .decoder import DecodeOutcome, decode_image
from .inventory import ingest_frame, start_scan
from .izdusum import Gorus
from .settings_store import store

log = logging.getLogger("depogoz.tarama")

_ROTATE = {
    90: Image.Transpose.ROTATE_270,
    180: Image.Transpose.ROTATE_180,
    270: Image.Transpose.ROTATE_90,
}


def rotate_jpeg(data: bytes, rotation: int, quality: int = 85) -> bytes:
    """Ters/yan takılı kameranın canlı karesini düz gösterir (çekimde `_decode` aynısını yapar)."""
    if rotation not in _ROTATE:
        return data
    img = Image.open(io.BytesIO(data)).transpose(_ROTATE[rotation])
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def open_manual_scan(
    warehouse_id: int, scan_id: str | None, note: str = "Kamerayla elle okuma"
) -> str:
    """Verilen taramayı ya da deponun açık elle taramasını kullanır; yoksa yenisini açar."""
    with SessionLocal() as session:
        if session.get(Warehouse, warehouse_id) is None:
            raise LookupError(f"Depo bulunamadı: {warehouse_id}")
        if scan_id:
            scan = session.get(Scan, scan_id)
            if scan is None:
                raise LookupError(f"Tarama bulunamadı: {scan_id}")
            return scan.id
        scan = session.scalar(
            select(Scan)
            .where(
                Scan.warehouse_id == warehouse_id,
                Scan.mode == ScanMode.MANUAL,
                Scan.status == ScanStatus.RUNNING,
            )
            .order_by(Scan.started_at.desc())
            .limit(1)
        )
        if scan is None:
            scan = start_scan(session, warehouse_id, ScanMode.MANUAL, note)
        return scan.id


def _decode(data: bytes, rotation: int) -> tuple[bytes, DecodeOutcome]:
    img = Image.open(io.BytesIO(data))
    img.load()
    if rotation in _ROTATE:  # kamera yan/ters takılıysa kanıt görüntüsü düz saklansın
        img = img.transpose(_ROTATE[rotation])
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="JPEG", quality=92)
        data = buf.getvalue()
    outcome = decode_image(
        img,
        fallback=get_settings().decode_fallback,
        robust_fallback=store.scan.robust_decode,
        formats=store.scan.barcode_formats,
    )
    return data, outcome


def _ms(t0: float) -> float:
    return (time.monotonic() - t0) * 1000


async def _read_one(dev, first: bytes | Exception, timing: dict) -> tuple[bytes, DecodeOutcome]:
    """Kareyi çözer; bulanıksa (ayar verilmişse) yeniden çeker. Süreler `timing`e eklenir."""
    cfg = store.scan
    if isinstance(first, Exception):
        raise first
    t0 = time.monotonic()
    data, outcome = await run_in_threadpool(_decode, first, dev.node.rotation)
    timing["decode_ms"] = timing.get("decode_ms", 0.0) + _ms(t0)
    for _ in range(cfg.retries):
        if not cfg.min_sharpness or outcome.sharpness >= cfg.min_sharpness or outcome.codes:
            break
        t0 = time.monotonic()
        await asyncio.sleep(0.25)
        data, outcome = await run_in_threadpool(
            _decode, await dev.snapshot(True), dev.node.rotation
        )
        timing["retries"] = timing.get("retries", 0) + 1
        timing["retry_ms"] = timing.get("retry_ms", 0.0) + _ms(t0)
    return data, outcome


def _first_timing(dev) -> dict:
    """Kameranın ilk tam çekiminin süreleri (cihaz son çekimde kaydeder)."""
    return {k: v for k, v in getattr(dev, "last_timing", {}).items()}


def _round_timing(t: dict) -> dict:
    return {k: (round(v) if isinstance(v, float) else v) for k, v in t.items()}


def _commit(
    readings: list[tuple[str, bytes, DecodeOutcome]],
    *,
    hub,
    warehouse_id: int | None,
    scan_id: str | None,
    location_code: str | None,
    hints: dict[str, str],
    box_counts: dict[str, int],
    note: str,
    views: dict[str, Gorus] | None = None,
) -> tuple[str | None, dict[str, dict]]:
    """Çözülmüş kareleri gözlere bağlar ve taramaya işler (iş parçacığında çalışır).
    `views`: kamera → çekim geometrisi; verilen kamerada kodlar görüntüdeki yerlerine göre
    gözlere dağıtılır (izdüşüm), verilmeyende görevin bildirdiği göz / etiket / stok."""
    cfg = store.scan
    out: dict[str, dict] = {}
    used_scan: str | None = None
    views = views or {}
    racks = raf_yuzleri(warehouse_id) if views and warehouse_id is not None else None
    for cam_id, data, outcome in readings:
        node = hub.get(cam_id).node
        entry: dict = {"codes": [], "locations": []}
        out[cam_id] = entry
        label_of: dict[int, str] = {}
        where: dict[int, str | None] = {}
        points: dict[int, tuple[float, float]] = {}
        if warehouse_id is not None:
            view = views.get(cam_id)
            if view is not None and not location_code:
                assignments = associate_by_view(
                    outcome.codes,
                    view,
                    warehouse_id=warehouse_id,
                    prefix=cfg.location_label_prefix,
                    item_pattern=cfg.item_code_pattern,
                    depth_m=cfg.label_depth_m,
                    main=hints.get(cam_id),
                    box_count=box_counts.get(cam_id),
                    racks=racks,
                )
                entry["view"] = view.as_dict()
            else:
                assignments = associate(
                    outcome.codes,
                    warehouse_id=warehouse_id,
                    mode=cfg.association,
                    prefix=cfg.location_label_prefix,
                    explicit=location_code or hints.get(cam_id),
                    box_count=box_counts.get(cam_id),
                    item_pattern=cfg.item_code_pattern,
                )
            for a in assignments:
                points.update(a.points)
                for c in a.codes:
                    where[id(c)] = a.location_code
                for c in a.ignored:
                    where[id(c)] = a.location_code
                if a.label is not None:
                    label_of[id(a.label)] = a.location_code or ""
            if not label_of:  # etiketler göze bağlanmadıysa bile koli kodu sanılmasın
                labels, _ = split_labels(outcome.codes, warehouse_id, cfg.location_label_prefix)
                label_of = {id(c): loc for c, loc in labels}
            if assignments:
                used_scan = used_scan or open_manual_scan(warehouse_id, scan_id, note)
                for res in ingest_frame(
                    used_scan,
                    data,
                    outcome,
                    assignments,
                    camera_id=cam_id,
                    vertical_position_mm=node.height_mm,
                ):
                    entry["locations"].append(
                        {
                            "location_code": res["capture"]["location_code"],
                            "location": res["location"],
                            "capture_id": res["capture"]["id"],
                        }
                    )
        for c in outcome.codes:
            is_label = id(c) in label_of
            # koli kodu biçimine uymayan: kargo barkodu vb. (sayılmaz)
            kind = (
                "label"
                if is_label
                else "item"
                if is_item_code(c.text, cfg.item_code_pattern)
                else "ignored"
            )
            entry["codes"].append(
                {
                    "text": c.text,
                    "symbology": c.symbology,
                    "method": c.method,
                    "polygon": c.polygon,
                    "kind": kind,
                    "location_code": label_of[id(c)] if is_label else where.get(id(c)),
                    "point": points.get(id(c)),  # raf yüzünde (rafın başından, yerden; m)
                }
            )
    return used_scan, out


async def _refocus_missed(hub, readings: list, cameras: dict, stage=None) -> None:
    """Hiç kod okunamayan kamera bir kez otomatik odaklanıp yeniden çeker (koli rafın içinde ya
    da dışarı taşmış: sabit odağın net aralığı dışında), sonra sabit odağa döner."""
    for k, (cam_id, _data, outcome) in enumerate(readings):
        dev = hub.get(cam_id)
        if outcome.codes or not hasattr(dev, "restore_focus"):
            continue
        timing = cameras[cam_id].setdefault("timing", {})
        if stage is not None:
            stage("refocusing")
        t0 = time.monotonic()
        try:
            await dev.autofocus(timeout=6.0)
            frame = (await hub.capture_all([cam_id], full=True))[cam_id]
            data, again = await _read_one(dev, frame, {})
            if again.codes:
                readings[k] = (cam_id, data, again)
                cameras[cam_id].update(
                    width=again.width,
                    height=again.height,
                    sharpness=round(again.sharpness, 1),
                    refocused=True,
                )
        except Exception as e:  # odaklanamadıysa ilk kare geçerli
            log.info("%s: yeniden odaklanıp okunamadı: %s", cam_id, e)
        finally:
            try:
                await dev.restore_focus()
            except Exception as e:
                log.warning("%s: sabit odağa dönülemedi: %s", cam_id, e)
            timing["refocus_ms"] = _ms(t0)


async def capture_and_read(
    hub,
    *,
    warehouse_id: int | None = None,
    scan_id: str | None = None,
    location_code: str | None = None,
    camera_ids: list[str] | None = None,
    hints: dict[str, str] | None = None,
    box_counts: dict[str, int] | None = None,
    note: str = "Kamerayla elle okuma",
    on_stage: Callable[[str], None] | None = None,
    pose: tuple[float, float, float] | None = None,
) -> dict:
    """Kameralardan kare alıp kodları okur.

    warehouse_id   verilirse okunanlar bu deponun taramasına işlenir (dijital ikiz güncellenir)
    scan_id        işlenecek tarama; yoksa deponun açık elle taraması kullanılır / açılır
    location_code  bütün kameraların baktığı göz (elle "bu göze işle")
    hints          kamera → göz (görev kameranın nereye baktığını biliyorsa)
    box_counts     kamera → görünen koli sayısı (koli tespit modeli ya da simülasyon)
    on_stage       aşama değişince çağrılır: capturing, decoding, refocusing, saving (canlı gösterim)
    pose           robotun çekim anındaki yeri (depo ekseni; güvenilirse): kodlar görüntüdeki
                   yerlerine göre gözlere dağıtılır, aynı koli iki kez sayılmaz (izdüşüm)
    """

    def stage(name: str) -> None:
        if on_stage is not None:
            try:
                on_stage(name)
            except Exception:  # gösterim hatası okumayı bozmasın
                log.exception("Okuma aşaması bildirilemedi")

    stage("capturing")
    t_start = time.monotonic()
    frames = await hub.capture_all(camera_ids, full=True)
    capture_ms = _ms(t_start)
    ids = list(frames)
    timings = {i: _first_timing(hub.get(i)) for i in ids}
    stage("decoding")
    t0 = time.monotonic()
    results = await asyncio.gather(
        *(_read_one(hub.get(i), frames[i], timings[i]) for i in ids), return_exceptions=True
    )
    decode_ms = _ms(t0)
    cameras: dict[str, dict] = {}
    readings: list[tuple[str, bytes, DecodeOutcome]] = []
    for cam_id, res in zip(ids, results, strict=True):
        dev = hub.get(cam_id)
        base = {
            "camera": cam_id,
            "name": dev.node.name,
            "ok": True,
            "error": None,
            "timing": timings[cam_id],
        }
        if isinstance(res, Exception):
            if not isinstance(res, (RuntimeError, LookupError, OSError)):
                log.exception("Kamera okuması başarısız: %s", cam_id, exc_info=res)
            cameras[cam_id] = {
                **base,
                "ok": False,
                "error": str(res) or type(res).__name__,
                "codes": [],
                "locations": [],
            }
            continue
        data, outcome = res
        readings.append((cam_id, data, outcome))
        cameras[cam_id] = {
            **base,
            "width": outcome.width,
            "height": outcome.height,
            "sharpness": round(outcome.sharpness, 1),
            "elapsed_ms": round(outcome.elapsed_ms, 1),
            "methods_tried": outcome.methods_tried,
        }
    t0 = time.monotonic()
    if store.scan.refocus_on_miss:
        await _refocus_missed(hub, readings, cameras, stage)
    refocus_ms = _ms(t0)
    views: dict[str, Gorus] = {}
    if pose is not None and warehouse_id is not None:
        for cam_id, _data, outcome in readings:
            try:
                view = hub.get(cam_id).gorus(pose, outcome.width, outcome.height)
            except Exception:  # geometri hesaplanamazsa eski yol (görevin bildirdiği göz)
                log.exception("%s: çekim geometrisi hesaplanamadı", cam_id)
                view = None
            if view is not None:
                views[cam_id] = view
    stage("saving")
    t0 = time.monotonic()
    used_scan, extra = await run_in_threadpool(
        _commit,
        readings,
        hub=hub,
        warehouse_id=warehouse_id,
        scan_id=scan_id,
        location_code=location_code,
        hints=hints or {},
        box_counts=box_counts or {},
        note=note,
        views=views,
    )
    commit_ms = _ms(t0)
    for cam_id, more in extra.items():
        cameras[cam_id].update(more)
    for c in cameras.values():
        c["timing"] = _round_timing(c["timing"])
    ordered = [cameras[i] for i in ids]
    # Okumanın parçaları (ms, duvar saati): kameralar paralel çalıştığı için toplam, kamera
    # sürelerinin toplamı değil, aşamaların toplamıdır.
    timing = _round_timing(
        {
            "capture_ms": capture_ms,
            "decode_ms": decode_ms,
            "refocus_ms": refocus_ms,
            "commit_ms": commit_ms,
            "total_ms": _ms(t_start),
        }
    )
    log.info(
        "Okuma süreleri: toplam %s ms (çekim %s, çözme %s, yeniden odak %s, kayıt %s); %s",
        timing["total_ms"],
        timing["capture_ms"],
        timing["decode_ms"],
        timing["refocus_ms"],
        timing["commit_ms"],
        "; ".join(f"{c['camera']} {_describe(c['timing'])}" for c in ordered),
    )
    return {
        "scan_id": used_scan,
        "cameras": ordered,
        "total_codes": sum(1 for c in ordered for code in c["codes"] if code["kind"] == "item"),
        "failed": [c["camera"] for c in ordered if not c["ok"]],
        "timing": timing,
    }


def _describe(t: dict) -> str:
    """Günlük için tek kamera: "kamerada 1200 (sensör 900, JPEG 300), aktarım 8000, çözme 2500"."""
    parts = []
    if t.get("camera_ms") is not None:
        inner = [
            f"{name} {t[key]}"
            for key, name in (("sensor_ms", "sensör"), ("encode_ms", "JPEG"))
            if t.get(key) is not None
        ]
        parts.append(f"kamerada {t['camera_ms']}" + (f" ({', '.join(inner)})" if inner else ""))
    if t.get("transfer_ms") is not None:
        parts.append(f"aktarım {t['transfer_ms']}")
    elif t.get("fetch_ms") is not None:
        parts.append(f"çekim+aktarım {t['fetch_ms']}")
    for key, name in (("decode_ms", "çözme"), ("retry_ms", "yeniden çekim"), ("refocus_ms", "odak")):
        if t.get(key):
            parts.append(f"{name} {t[key]}")
    return ", ".join(parts) or "süre yok"
