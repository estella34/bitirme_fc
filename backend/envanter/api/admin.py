"""Yönetim uçları: kullanıcılar, API anahtarları, ayarlar ve denetim kaydı."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_session
from ..models import ApiKey, AuditLog, AuthSession, Role, User
from ..security import hash_password, new_api_key, password_problem, token_hash
from ..services.audit import audit
from ..services.inventory import iso
from ..services.settings_store import SECTIONS, store
from .auth import Username, user_dict
from .deps import Principal, client_ip, require_admin, require_operator

router = APIRouter(tags=["yönetim"])

RoleName = Literal["viewer", "operator", "admin"]


# --- kullanıcılar ------------------------------------------------------------------------


def _user(session: Session, user_id: int) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(404, "Kullanıcı bulunamadı")
    return user


def _active_admins(session: Session, excluding: int | None = None) -> int:
    q = select(func.count(User.id)).where(User.role == Role.ADMIN, User.is_active.is_(True))
    if excluding is not None:
        q = q.where(User.id != excluding)
    return session.scalar(q)


@router.get("/users")
def list_users(
    _: Principal = Depends(require_admin), session: Session = Depends(get_session)
) -> list[dict]:
    counts = dict(
        session.execute(
            select(AuthSession.user_id, func.count(AuthSession.id)).group_by(AuthSession.user_id)
        ).all()
    )
    return [
        {**user_dict(u), "sessions": counts.get(u.id, 0)}
        for u in session.scalars(select(User).order_by(User.username))
    ]


class UserCreate(BaseModel):
    username: Username
    full_name: str = Field(default="", max_length=128)
    role: RoleName = "viewer"
    password: str = Field(min_length=1, max_length=256)


@router.post("/users", status_code=201)
def create_user(
    body: UserCreate,
    request: Request,
    admin: Principal = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict:
    if session.scalar(select(User.id).where(User.username == body.username)) is not None:
        raise HTTPException(409, "Bu kullanıcı adı kullanılıyor")
    problem = password_problem(body.password, body.username, store.security.password_min_length)
    if problem:
        raise HTTPException(422, problem)
    user = User(
        username=body.username,
        full_name=body.full_name.strip(),
        role=Role(body.role),
        password_hash=hash_password(body.password),
        must_change_password=False,  # basit kullanım: yöneticinin verdiği parola geçerli
    )
    session.add(user)
    session.commit()
    audit(admin.username, "user.created", user.username, {"role": body.role}, client_ip(request))
    return user_dict(user)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=128)
    role: RoleName | None = None
    is_active: bool | None = None


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    body: UserUpdate,
    request: Request,
    admin: Principal = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict:
    user = _user(session, user_id)
    changes: dict[str, Any] = {}
    losing_admin = user.role == Role.ADMIN and (
        (body.role is not None and body.role != "admin") or body.is_active is False
    )
    if losing_admin and _active_admins(session, excluding=user.id) == 0:
        raise HTTPException(409, "Sistemde en az bir etkin yönetici kalmalı")
    if body.is_active is False and user.id == admin.user_id:
        raise HTTPException(409, "Kendi hesabınızı devre dışı bırakamazsınız")
    if body.full_name is not None and body.full_name.strip() != user.full_name:
        user.full_name = body.full_name.strip()
        changes["full_name"] = user.full_name
    if body.role is not None and body.role != user.role:
        changes["role"] = [user.role, body.role]
        user.role = Role(body.role)
    if body.is_active is not None and body.is_active != user.is_active:
        user.is_active = body.is_active
        changes["is_active"] = body.is_active
        if not body.is_active:  # açık oturumları hemen kapat
            for row in session.scalars(select(AuthSession).where(AuthSession.user_id == user.id)):
                session.delete(row)
    session.commit()
    if changes:
        audit(admin.username, "user.updated", user.username, changes, client_ip(request))
    return user_dict(user)


class PasswordReset(BaseModel):
    password: str = Field(min_length=1, max_length=256)


@router.post("/users/{user_id}/password")
def reset_password(
    user_id: int,
    body: PasswordReset,
    request: Request,
    admin: Principal = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict:
    user = _user(session, user_id)
    problem = password_problem(body.password, user.username, store.security.password_min_length)
    if problem:
        raise HTTPException(422, problem)
    user.password_hash = hash_password(body.password)
    user.must_change_password = False  # basit kullanım: yöneticinin verdiği parola geçerli
    for row in session.scalars(select(AuthSession).where(AuthSession.user_id == user.id)):
        if row.id != admin.session_id:
            session.delete(row)
    session.commit()
    audit(admin.username, "user.password_reset", user.username, ip=client_ip(request))
    return user_dict(user)


@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    request: Request,
    admin: Principal = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict:
    user = _user(session, user_id)
    if user.id == admin.user_id:
        raise HTTPException(409, "Kendi hesabınızı silemezsiniz")
    if user.role == Role.ADMIN and user.is_active and _active_admins(session, user.id) == 0:
        raise HTTPException(409, "Sistemde en az bir etkin yönetici kalmalı")
    name = user.username
    session.delete(user)
    session.commit()
    audit(admin.username, "user.deleted", name, ip=client_ip(request))
    return {"ok": True}


# --- API anahtarları ---------------------------------------------------------------------


def _key_dict(k: ApiKey) -> dict:
    return {
        "id": k.id,
        "name": k.name,
        "prefix": k.prefix,
        "role": k.role,
        "created_by": k.created_by,
        "created_at": iso(k.created_at),
        "last_used_at": iso(k.last_used_at),
        "revoked_at": iso(k.revoked_at),
    }


@router.get("/api-keys")
def list_api_keys(
    _: Principal = Depends(require_admin), session: Session = Depends(get_session)
) -> list[dict]:
    return [_key_dict(k) for k in session.scalars(select(ApiKey).order_by(ApiKey.id.desc()))]


class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=64)
    role: Literal["viewer", "operator"] = "operator"


@router.post("/api-keys", status_code=201)
def create_api_key(
    body: ApiKeyCreate,
    request: Request,
    admin: Principal = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict:
    key = new_api_key()
    row = ApiKey(
        name=body.name.strip(),
        prefix=key[:9],
        key_hash=token_hash(key),
        role=Role(body.role),
        created_by=admin.username,
    )
    session.add(row)
    session.commit()
    audit(admin.username, "apikey.created", row.name, {"role": body.role}, client_ip(request))
    # Anahtarın kendisi yalnız şimdi gösterilir; veritabanında özeti durur.
    return {**_key_dict(row), "key": key}


@router.delete("/api-keys/{key_id}")
def revoke_api_key(
    key_id: int,
    request: Request,
    admin: Principal = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict:
    row = session.get(ApiKey, key_id)
    if row is None:
        raise HTTPException(404, "Anahtar bulunamadı")
    if row.revoked_at is None:
        row.revoked_at = datetime.now(timezone.utc)
        session.commit()
        audit(admin.username, "apikey.revoked", row.name, ip=client_ip(request))
    return _key_dict(row)


# --- ayarlar -----------------------------------------------------------------------------


@router.get("/settings")
def get_settings_all(principal: Principal = Depends(require_operator)) -> dict:
    return {
        "values": store.dump(reveal_secrets=principal.at_least(Role.ADMIN)),
        "defaults": {name: store.defaults(name) for name in SECTIONS},
        "simulation": store.simulation,
        "simulation_locked": store.simulation_locked,
    }


def _validation_message(e: ValidationError) -> str:
    parts = []
    for err in e.errors():
        loc = ".".join(str(x) for x in err["loc"])
        parts.append(f"{loc}: {err['msg']}")
    return "; ".join(parts)[:900]


@router.put("/settings/{section}")
def update_settings(
    section: str,
    body: dict[str, Any],
    request: Request,
    admin: Principal = Depends(require_admin),
) -> dict:
    if section not in SECTIONS:
        raise HTTPException(404, "Böyle bir ayar bölümü yok")
    try:
        changes = store.update(section, body, admin.username)
    except ValidationError as e:
        raise HTTPException(422, _validation_message(e)) from e
    if changes:
        audit(admin.username, "settings.updated", section, changes, client_ip(request))
    return {"values": store.dump(reveal_secrets=True)[section], "changed": sorted(changes)}


@router.post("/settings/{section}/reset")
def reset_settings(
    section: str, request: Request, admin: Principal = Depends(require_admin)
) -> dict:
    if section not in SECTIONS:
        raise HTTPException(404, "Böyle bir ayar bölümü yok")
    changes = store.reset(section, admin.username)
    if changes:
        audit(admin.username, "settings.reset", section, changes, client_ip(request))
    return {"values": store.dump(reveal_secrets=True)[section], "changed": sorted(changes)}


# --- denetim kaydı -----------------------------------------------------------------------


@router.get("/audit")
def list_audit(
    limit: int = 100,
    offset: int = 0,
    actor: str | None = None,
    action: str | None = None,
    q: str | None = None,
    _: Principal = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict:
    cond = []
    if actor:
        cond.append(AuditLog.actor == actor)
    if action:
        cond.append(AuditLog.action.like(f"{action}%"))
    if q:
        like = f"%{q}%"
        cond.append(
            or_(AuditLog.actor.like(like), AuditLog.action.like(like), AuditLog.target.like(like))
        )
    total = session.scalar(select(func.count(AuditLog.id)).where(*cond))
    rows = session.scalars(
        select(AuditLog)
        .where(*cond)
        .order_by(AuditLog.id.desc())
        .limit(max(1, min(limit, 500)))
        .offset(max(0, offset))
    )
    return {
        "total": total,
        "items": [
            {
                "id": r.id,
                "ts": iso(r.ts),
                "actor": r.actor,
                "action": r.action,
                "target": r.target,
                "detail": r.detail,
                "ip": r.ip,
            }
            for r in rows
        ],
    }
