"""Sanal 2B LiDAR: simülasyon dünyasında ışın izler. Robottaki Hokuyo UTM-30LX'e
benzetilmiştir (270°, 0,25° adım, 30 m, 40 Hz); gerçek sürücülerle aynı `Scan` yapısını üretir."""

from __future__ import annotations

import math
import threading
import time

from ...services.settings_store import LidarSettings
from ..world import SimWorld
from .base import Scan

PERIOD_S = 0.025
RAYS = 1081
MAX_RANGE_M = 30.0
MAX_FOV = math.radians(270)


class SimLidar:
    kind = "sim"

    def __init__(self, world: SimWorld, cfg: LidarSettings) -> None:
        self.world = world
        self.cfg = cfg
        self._lock = threading.Lock()
        self._scan: Scan | None = None
        self._made_at = -1.0  # son taramanın sanal zamanı
        self._running = False

    def start(self) -> None:
        self._running = True

    def stop(self) -> None:
        self._running = False

    def latest(self) -> Scan | None:
        if not self._running:
            return None
        with self._lock:
            if self._scan is None or self.world.t - self._made_at >= PERIOD_S:
                self._made_at = self.world.t
                fov = min(math.radians(self.cfg.fov_deg), MAX_FOV)
                angles, ranges = self.world.lidar_scan(
                    (self.cfg.x_m, self.cfg.y_m, math.radians(self.cfg.yaw_deg)),
                    fov,
                    max(8, round(RAYS * fov / MAX_FOV)),
                    self.cfg.min_range_m,
                    min(self.cfg.max_range_m, MAX_RANGE_M),
                )
                if (
                    self.cfg.upside_down
                ):  # çalışma zamanı ters montajı düzeltir; burada da ters üret
                    angles = -angles[::-1]
                    ranges = ranges[::-1]
                self._scan = Scan(angles, ranges, time.monotonic())
            return self._scan

    def status(self) -> dict:
        scan = self._scan
        return {
            "kind": "sim",
            "connected": self._running,
            "port": "sim",
            "hz": 1 / PERIOD_S if self._running else 0.0,
            "age_s": round(time.monotonic() - scan.stamp, 2) if scan else None,
            "points": int((scan.ranges == scan.ranges).sum()) if scan else 0,
            "error": None,
            "model": "Sanal LiDAR (UTM-30LX benzeri)",
        }
