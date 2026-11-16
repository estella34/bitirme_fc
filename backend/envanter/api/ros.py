"""ROS 2 köprüsünün konuştuğu uçlar (`ros2/depogoz_ros`). Ayrıntı: `robot/ros.py`.

Köprü operatör yetkili bir API anahtarıyla bağlanır (Ayarlar → API anahtarları):
  GET  /api/ros/config   sabit bilgiler: LiDAR'ın montajı, robotun ölçüleri, hız sınırları
  GET  /api/ros/map      depo düzeninden doluluk haritası
  GET  /api/ros/state    yeni LiDAR turu gelene kadar bekler; tur + odometri + hedef döner
  POST /api/ros/update   AMCL'nin map→odom dönüşümü, Nav2'nin hız komutu ve hedef durumu
"""

from __future__ import annotations

import asyncio
import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from ..robot.ros import layout_grid, scan_message
from ..services.settings_store import store
from .deps import require_operator
from .robot import runtime

router = APIRouter(prefix="/ros", tags=["ros"], dependencies=[Depends(require_operator)])


@router.get("/config")
def config() -> dict:
    rt = runtime()
    lc, rc, sc = store.lidar, store.robot, store.safety
    return {
        "warehouse_id": rt.warehouse_id,
        "simulation": rt.simulated,
        "lidar": {"x": lc.x_m, "y": lc.y_m, "z": lc.z_m, "yaw_deg": lc.yaw_deg},
        "robot": {"width": sc.robot_width_m, "length": sc.robot_length_m},
        "limits": {
            "speed": rc.auto_speed_mps,
            "turn": rc.auto_turn_rps,
            "accel": rc.accel_mps2,
            "turn_accel": rc.turn_accel_rps2,
        },
        "localization_mode": store.localization.mode,
    }


@router.get("/map")
async def layout_map() -> dict:
    rt = runtime()
    if rt.warehouse_id is None:
        raise HTTPException(409, "Tanımlı depo yok")
    try:
        return await run_in_threadpool(layout_grid, rt.warehouse_id, store.localization.use_walls)
    except (LookupError, ValueError) as e:
        raise HTTPException(409, f"Depo düzeninden harita üretilemedi: {e}") from e


@router.get("/state")
async def state(after: int = -1, wait: float = Query(0.2, ge=0, le=2)) -> dict:
    """`after`tan yeni bir LiDAR turu gelene kadar (en çok `wait` saniye) bekler."""
    rt = runtime()
    deadline = time.monotonic() + wait
    while rt.scan_seq <= after and time.monotonic() < deadline:
        await asyncio.sleep(0.004)
    scan = rt.latest_scan()
    fresh = scan is not None and rt.scan_seq > after
    ox, oy, oyaw = rt.odom
    return {
        "seq": rt.scan_seq,
        "scan": scan_message(scan, store.lidar) if fresh else None,
        "odom": {
            "x": round(ox, 4),
            "y": round(oy, 4),
            "yaw": round(oyaw, 5),
            "v": round(rt.odom_twist[0], 4),
            "w": round(rt.odom_twist[1], 4),
        },
        "mode": rt.mode,
        "estop": rt.estop,
        **rt.ros.outbox(),
    }


class Transform(BaseModel):
    x: float = Field(ge=-10000, le=10000)
    y: float = Field(ge=-10000, le=10000)
    yaw: float = Field(ge=-7, le=7)


class LocalizationBody(BaseModel):
    map_to_odom: Transform
    ok: bool = True
    # AMCL'nin bildirdiği belirsizlik (standart sapma): konum (m) ve yön (rad).
    sigma_xy: float | None = Field(default=None, ge=0, le=1000)
    sigma_yaw: float | None = Field(default=None, ge=0, le=7)


class CmdVelBody(BaseModel):
    v: float = Field(ge=-5, le=5)
    w: float = Field(ge=-10, le=10)
    goal_id: int = 0


class NavBody(BaseModel):
    goal_id: int
    status: Literal["active", "succeeded", "aborted", "canceled", "rejected"]
    detail: str = Field(default="", max_length=200)


class NodeBody(BaseModel):
    name: str = Field(default="depogoz_bridge", max_length=64)
    nav2: bool = False


class UpdateBody(BaseModel):
    localization: LocalizationBody | None = None
    cmd_vel: CmdVelBody | None = None
    nav: NavBody | None = None
    node: NodeBody | None = None
    initial_pose_ack: int | None = None


@router.post("/update")
def update(body: UpdateBody) -> dict:
    rt = runtime()
    rt.ros.update(
        localization=body.localization.model_dump() if body.localization else None,
        cmd_vel=body.cmd_vel.model_dump() if body.cmd_vel else None,
        nav=body.nav.model_dump() if body.nav else None,
        node=body.node.model_dump() if body.node else None,
        initial_pose_ack=body.initial_pose_ack,
    )
    return {"ok": True, **rt.ros.outbox()}
