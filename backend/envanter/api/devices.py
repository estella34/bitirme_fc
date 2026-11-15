"""Cihazlar: robotun bütün donanımının tek bakışta durumu (devreye alma ve arıza bulma)."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool

from ..robot import ports
from ..robot.cameras import get_hub
from ..robot.runtime import get_runtime
from ..services.settings_store import store

router = APIRouter(tags=["cihaz"])

KIND_TR = {"pi": "Raspberry Pi", "jetson_csi": "Jetson CSI", "sim": "Sanal"}


def _camera_entry(st: dict, simulation: bool) -> dict:
    detail = st.get("error") or st.get("warning")
    if not detail and st.get("online"):
        bits = [st.get("model"), st.get("address")]
        if st.get("width"):
            bits.append(f"{st['width']}×{st['height']}")
        detail = " · ".join(str(b) for b in bits if b)
    return {
        "id": f"camera:{st['id']}",
        "name": f"{st['name']} ({KIND_TR.get(st['kind'], st['kind'])})",
        "state": ("sim" if simulation else "ok") if st.get("online") else "offline",
        "detail": detail or "Yanıt yok",
        "info": st,
    }


@router.get("/devices")
async def devices() -> dict:
    rt = get_runtime()
    simulation = store.simulation
    items = rt.devices() if rt is not None else []
    cameras: list[dict] = []
    discovered: list[dict] = []
    try:
        hub = get_hub()
        cameras = [_camera_entry(st, simulation) for st in await hub.statuses()]
        discovered = hub.found()
    except RuntimeError:
        pass
    port_list = [] if simulation else await run_in_threadpool(ports.list_ports)
    return {
        "simulation": simulation,
        "robot_enabled": rt is not None,
        "devices": items + cameras,
        "ports": [{**p.as_dict(), "owner": ports.owner_of(p.device)} for p in port_list],
        "discovered": discovered,
    }
