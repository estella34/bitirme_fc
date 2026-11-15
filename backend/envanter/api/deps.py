"""Kimlik doğrulama bağımlılıkları: isteği yapan kim ve hangi yetkiyle?

İki yol vardır:
  1. Tarayıcı oturumu: girişte verilen HttpOnly çerez (`depogoz_oturum`).
  2. API anahtarı: `X-API-Key: dg_...` ya da `Authorization: Bearer dg_...` (betikler, WMS).

Yetki sırası: izleyici < operatör < yönetici. Uçlar en düşük gerekli rolü bildirir
(`require_operator`, `require_admin`); yalnız okuma yapan uçlar için oturum yeterlidir.
"""

from __future__ import annotations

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
