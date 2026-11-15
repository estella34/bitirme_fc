"""Denetim kaydı ve süreç içi günlük tamponu.

`audit()` işlemi kimin, ne zaman, hangi adresten yaptığını kalıcı olarak yazar. Kendi
oturumunu açar; çağıranın veritabanı işlemi geri alınsa bile kayıt kalır (ör. reddedilen giriş).

`LogBuffer` son günlük satırlarını bellekte tutar: sahada SSH açmadan arayüzden
(Ayarlar → Sistem → Günlük) bakılabilsin diye.
"""

from __future__ import annotations

import logging
import threading
from collections import deque
from datetime import datetime, timezone
from typing import Any

from ..db import SessionLocal
from ..models import AuditLog

log = logging.getLogger("depogoz")


def audit(
    actor: str,
    action: str,
    target: str | None = None,
    detail: dict[str, Any] | None = None,
    ip: str | None = None,
) -> None:
    try:
        with SessionLocal() as session:
            session.add(
                AuditLog(
                    actor=actor[:64],
                    action=action[:64],
                    target=(target or None) and str(target)[:128],
                    detail=detail,
                    ip=ip,
                )
            )
            session.commit()
    except Exception:  # denetim kaydı yazılamadı diye asıl işlem düşmesin
        log.exception("Denetim kaydı yazılamadı: %s %s", actor, action)


class LogBuffer(logging.Handler):
    def __init__(self, capacity: int = 1500) -> None:
        super().__init__()
        self._items: deque[dict] = deque(maxlen=capacity)
        self._guard = threading.Lock()
        self._seq = 0

    def emit(self, record: logging.LogRecord) -> None:
        try:
            text = record.getMessage()
            if record.exc_info:
                text += "\n" + logging.Formatter().formatException(record.exc_info)
        except Exception:
            text = str(record.msg)
        with self._guard:
            self._seq += 1
            self._items.append(
                {
                    "id": self._seq,
                    "ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
                    "level": record.levelname.lower(),
                    "logger": record.name,
                    "text": text[:4000],
                }
            )

    def tail(self, limit: int = 200, level: str | None = None) -> list[dict]:
        with self._guard:
            items = list(self._items)
        if level:
            rank = {"debug": 10, "info": 20, "warning": 30, "error": 40, "critical": 50}
            floor = rank.get(level, 0)
            items = [i for i in items if rank.get(i["level"], 0) >= floor]
        return items[-limit:]


log_buffer = LogBuffer()


def setup_logging() -> None:
    """Uygulama günlüğünü hem konsola (journald) hem bellekteki tampona bağlar."""
    root = logging.getLogger("depogoz")
    if getattr(root, "_depogoz_ready", False):
        return
    root.setLevel(logging.INFO)
    root.addHandler(log_buffer)
    if not any(isinstance(h, logging.StreamHandler) for h in root.handlers):
        stream = logging.StreamHandler()
        stream.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
        root.addHandler(stream)
    root.propagate = False
    root._depogoz_ready = True  # type: ignore[attr-defined]
