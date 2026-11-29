"""Çek-ve-oku: kameralardan tam çözünürlüklü kare al → kodları çöz → gözlere bağla → işle.

Robotun bütün tarama yolları (elle "çek ve oku", elle tarama, koridor taraması, tam tur)
bu tek fonksiyondan geçer; böylece sahadaki davranışla simülasyondaki davranış aynıdır.
"""

from __future__ import annotations

import asyncio
import io
import logging

from fastapi.concurrency import run_in_threadpool
from PIL import Image
from sqlalchemy import select

from ..config import get_settings
from ..db import SessionLocal
from ..models import Scan, ScanMode, ScanStatus, Warehouse
from .association import associate, split_labels
from .decoder import DecodeOutcome, decode_image
from .inventory import ingest_frame, start_scan
from .settings_store import store

log = logging.getLogger("depogoz.tarama")

_ROTATE = {
    90: Image.Transpose.ROTATE_270,
    180: Image.Transpose.ROTATE_180,
    270: Image.Transpose.ROTATE_90,
}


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


async def _read_one(dev, first: bytes | Exception) -> tuple[bytes, DecodeOutcome]:
    """Kareyi çözer; bulanıksa (ayar verilmişse) yeniden çeker."""
    cfg = store.scan
    if isinstance(first, Exception):
        raise first
    data, outcome = await run_in_threadpool(_decode, first, dev.node.rotation)
    for _ in range(cfg.retries):
        if not cfg.min_sharpness or outcome.sharpness >= cfg.min_sharpness or outcome.codes:
            break
        await asyncio.sleep(0.25)
        data, outcome = await run_in_threadpool(
            _decode, await dev.snapshot(True), dev.node.rotation
        )
    return data, outcome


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
) -> tuple[str | None, dict[str, dict]]:
    """Çözülmüş kareleri gözlere bağlar ve taramaya işler (iş parçacığında çalışır)."""
    cfg = store.scan
    out: dict[str, dict] = {}
    used_scan: str | None = None
    for cam_id, data, outcome in readings:
        node = hub.get(cam_id).node
        entry: dict = {"codes": [], "locations": []}
        out[cam_id] = entry
        label_of: dict[int, str] = {}
        where: dict[int, str | None] = {}
        if warehouse_id is not None:
            explicit = location_code or hints.get(cam_id)
            assignments = associate(
                outcome.codes,
                warehouse_id=warehouse_id,
                mode=cfg.association,
                prefix=cfg.location_label_prefix,
                explicit=explicit,
                box_count=box_counts.get(cam_id),
            )
            for a in assignments:
                for c in a.codes:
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
            entry["codes"].append(
                {
                    "text": c.text,
                    "symbology": c.symbology,
                    "method": c.method,
                    "polygon": c.polygon,
                    "kind": "label" if is_label else "item",
                    "location_code": label_of[id(c)] if is_label else where.get(id(c)),
                }
            )
    return used_scan, out


async def _refocus_missed(hub, readings: list, cameras: dict) -> None:
    """Hiç kod okunamayan kamera bir kez otomatik odaklanıp yeniden çeker (koli rafın içinde ya
    da dışarı taşmış: sabit odağın net aralığı dışında), sonra sabit odağa döner."""
    for k, (cam_id, _data, outcome) in enumerate(readings):
        dev = hub.get(cam_id)
        if outcome.codes or not hasattr(dev, "restore_focus"):
            continue
        try:
            await dev.autofocus(timeout=6.0)
            frame = (await hub.capture_all([cam_id], full=True))[cam_id]
            data, again = await _read_one(dev, frame)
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
) -> dict:
    """Kameralardan kare alıp kodları okur.

    warehouse_id   verilirse okunanlar bu deponun taramasına işlenir (dijital ikiz güncellenir)
    scan_id        işlenecek tarama; yoksa deponun açık elle taraması kullanılır / açılır
    location_code  bütün kameraların baktığı göz (elle "bu göze işle")
    hints          kamera → göz (görev kameranın nereye baktığını biliyorsa)
    box_counts     kamera → görünen koli sayısı (koli tespit modeli ya da simülasyon)
    """
    frames = await hub.capture_all(camera_ids, full=True)
    ids = list(frames)
    results = await asyncio.gather(
        *(_read_one(hub.get(i), frames[i]) for i in ids), return_exceptions=True
    )
    cameras: dict[str, dict] = {}
    readings: list[tuple[str, bytes, DecodeOutcome]] = []
    for cam_id, res in zip(ids, results, strict=True):
        dev = hub.get(cam_id)
        base = {"camera": cam_id, "name": dev.node.name, "ok": True, "error": None}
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
    if store.scan.refocus_on_miss:
        await _refocus_missed(hub, readings, cameras)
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
    )
    for cam_id, more in extra.items():
        cameras[cam_id].update(more)
    ordered = [cameras[i] for i in ids]
    return {
        "scan_id": used_scan,
        "cameras": ordered,
        "total_codes": sum(1 for c in ordered for code in c["codes"] if code["kind"] == "item"),
        "failed": [c["camera"] for c in ordered if not c["ok"]],
    }
