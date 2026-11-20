"""Sürüş kaydı: robot hareket ederken saniyede 10 satır CSV (motor gücü, akım, hız, engel).

Amaç arıza teşhisi: örneğin dönüşte gücün kesildiği an, o andaki akım ve görev oranıyla
birlikte görülsün. Dosya veri klasöründe `surus_kaydi.csv`; 5 MB'ı geçince bir öncekinin
üstüne `surus_kaydi.1.csv` olarak taşınır (yaklaşık 15–20 dakikalık sürüş başına bir dosya).
Robot dururken yazılmaz.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime
from pathlib import Path

log = logging.getLogger("depogoz.robot")

HEADER = (
    "zaman,kip,kaynak,v_mps,w_rps,guc_sol,guc_sag,akim_sol_A,akim_sag_A,"
    "tepe_sol_A,tepe_sag_A,engel,on_m,ariza,bekci,etkin\n"
)
PERIOD_S = 0.1
MAX_BYTES = 5_000_000


class DriveLog:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._last = 0.0
        self._failed = False

    def _rotate(self) -> None:
        try:
            if self.path.exists() and self.path.stat().st_size > MAX_BYTES:
                self.path.replace(self.path.with_suffix(".1.csv"))
        except OSError:
            pass

    def write(
        self,
        *,
        mode: str,
        source: str | None,
        v: float,
        w: float,
        duty: tuple[float, float],
        current: tuple[float, float] | None,
        peak: tuple[float, float] | None,
        level: str,
        front_m: float | None,
        fault: bool,
        watchdog: bool,
        enabled: bool,
    ) -> None:
        now = time.monotonic()
        if self._failed or now - self._last < PERIOD_S:
            return
        moving = abs(duty[0]) > 0.005 or abs(duty[1]) > 0.005 or (current and max(current) > 0.15)
        if not moving and mode not in ("manual", "auto"):
            return
        self._last = now
        cur = current or (None, None)
        pk = peak or (None, None)

        def num(x: float | None, nd: int = 3) -> str:
            return "" if x is None else f"{x:.{nd}f}"

        row = ",".join(
            [
                datetime.now().astimezone().isoformat(timespec="milliseconds"),
                mode,
                source or "",
                num(v),
                num(w),
                num(duty[0]),
                num(duty[1]),
                num(cur[0], 2),
                num(cur[1], 2),
                num(pk[0], 2),
                num(pk[1], 2),
                level,
                num(front_m, 2),
                "1" if fault else "0",
                "1" if watchdog else "0",
                "1" if enabled else "0",
            ]
        )
        try:
            self._rotate()
            new = not self.path.exists()
            with self.path.open("a", encoding="utf-8") as f:
                if new:
                    f.write(HEADER)
                f.write(row + "\n")
        except OSError as e:  # disk dolu ya da izin yok: sürüşü etkilemesin, bir kez söyle
            self._failed = True
            log.warning("Sürüş kaydı yazılamadı (%s): %s", self.path, e)
