"""Kimlik doğrulama bağımlılıkları: isteği yapan kim ve hangi yetkiyle?

İki yol vardır:
  1. Tarayıcı oturumu: girişte verilen HttpOnly çerez (`depogoz_oturum`).
  2. API anahtarı: `X-API-Key: dg_...` ya da `Authorization: Bearer dg_...` (betikler, WMS).

Yetki sırası: izleyici < operatör < yönetici. Uçlar en düşük gerekli rolü bildirir
(`require_operator`, `require_admin`); yalnız okuma yapan uçlar için oturum yeterlidir.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, WebSocketException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.requests import HTTPConnection

from ..config import get_settings
from ..db import get_session
from ..models import ROLE_RANK, ApiKey, AuthSession, Role, User
from ..security import API_KEY_PREFIX, SESSION_COOKIE, token_hash
from ..services.settings_store import store

_TOUCH_EVERY = timedelta(seconds=60)

log = logging.getLogger("depogoz.auth")

# Saat sıçraması: Jetson'ın saat pili yok; açılışta saat geride başlar, internet gelince NTP onu
# bir anda günlerce ileri alır. Oturumların "en son görülme" zamanı eski saatle yazıldığı için
# boşta kalma sınırı aşılmış sayılır ve herkes giriş ekranına düşerdi (22 Kasım, sürüş sırasında).
# Duvar saati ile tekdüze saat arasındaki fark birden değişirse oturum zamanları aynı miktar
# kaydırılır. Tekdüze saat olarak askıya alınma süresini de sayan CLOCK_BOOTTIME kullanılır;
# böylece uyku sonrası gerçek boşta kalma süresi silinmez.
_CLOCK_JUMP_S = 120.0
_BOOTTIME = getattr(time, "CLOCK_BOOTTIME", None)
_clock_lock = threading.Lock()
_wall_minus_steady: float | None = None


def _clock_offset() -> float:
    steady = time.clock_gettime(_BOOTTIME) if _BOOTTIME is not None else time.monotonic()
    return time.time() - steady


def _absorb_clock_jump(session: Session) -> None:
    global _wall_minus_steady
    offset = _clock_offset()
    with _clock_lock:
        previous, _wall_minus_steady = _wall_minus_steady, offset
    if previous is None or abs(offset - previous) < _CLOCK_JUMP_S:
        return
    delta = timedelta(seconds=offset - previous)
    rows = list(session.scalars(select(AuthSession)))
    for row in rows:
        row.last_seen_at = aware(row.last_seen_at) + delta
        row.expires_at = aware(row.expires_at) + delta
    session.commit()
    log.warning(
        "Sistem saati %+.0f sn sıçradı; %d oturumun zamanı kaydırıldı",
        delta.total_seconds(),
        len(rows),
    )


@dataclass(frozen=True)
class Principal:
    username: str
    role: Role
    kind: str  # "user" | "key"
    full_name: str = ""
    user_id: int | None = None
    session_id: int | None = None
    must_change_password: bool = False

    def at_least(self, role: Role) -> bool:
        return ROLE_RANK[Role(self.role)] >= ROLE_RANK[role]


def aware(dt: datetime) -> datetime:
    """SQLite saat dilimini saklamaz; okunan saf zamanlar UTC kabul edilir."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def client_ip(conn: HTTPConnection) -> str | None:
    if get_settings().trust_proxy:
        fwd = conn.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()[:64]
    return conn.client.host if conn.client else None


def _api_key(conn: HTTPConnection) -> str | None:
    key = conn.headers.get("x-api-key")
    if not key:
        auth = conn.headers.get("authorization", "")
        if auth[:7].lower() == "bearer ":
            key = auth[7:].strip()
    return key if key and key.startswith(API_KEY_PREFIX) else None


def resolve_principal(conn: HTTPConnection, session: Session) -> Principal | None:
    _absorb_clock_jump(session)
    now = datetime.now(timezone.utc)

    key = _api_key(conn)
    if key:
        row = session.scalar(
            select(ApiKey).where(ApiKey.key_hash == token_hash(key), ApiKey.revoked_at.is_(None))
        )
        if row is None:
            return None
        if row.last_used_at is None or now - aware(row.last_used_at) > _TOUCH_EVERY:
            row.last_used_at = now
            session.commit()
        return Principal(username=f"anahtar:{row.name}", role=Role(row.role), kind="key")

    token = conn.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    row = session.scalar(select(AuthSession).where(AuthSession.token_hash == token_hash(token)))
    if row is None:
        return None
    idle = timedelta(minutes=store.security.session_idle_minutes)
    if now >= aware(row.expires_at) or now - aware(row.last_seen_at) > idle:
        session.delete(row)
        session.commit()
        return None
    user = session.get(User, row.user_id)
    if user is None or not user.is_active:
        session.delete(row)
        session.commit()
        return None
    if now - aware(row.last_seen_at) > _TOUCH_EVERY:
        row.last_seen_at = now
        session.commit()
    return Principal(
        username=user.username,
        role=Role(user.role),
        kind="user",
        full_name=user.full_name,
        user_id=user.id,
        session_id=row.id,
        must_change_password=user.must_change_password,
    )


def _deny(conn: HTTPConnection, code: int, detail: str) -> Exception:
    if conn.scope["type"] == "websocket":
        return WebSocketException(code=status.WS_1008_POLICY_VIOLATION, reason=detail)
    return HTTPException(code, detail)


def current_principal(conn: HTTPConnection, session: Session = Depends(get_session)) -> Principal:
    principal = resolve_principal(conn, session)
    if principal is None:
        raise _deny(conn, 401, "Oturum açmanız gerekiyor")
    if principal.must_change_password and not conn.url.path.startswith("/api/auth"):
        raise _deny(conn, 403, "Devam etmeden önce parolanızı değiştirmelisiniz")
    conn.state.principal = principal
    return principal


def require(role: Role):
    def dependency(
        conn: HTTPConnection, principal: Principal = Depends(current_principal)
    ) -> Principal:
        if not principal.at_least(role):
            raise _deny(conn, 403, "Bu işlem için yetkiniz yok")
        return principal

    return dependency


require_user = current_principal
require_operator = require(Role.OPERATOR)
require_admin = require(Role.ADMIN)
