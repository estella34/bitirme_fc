"""Giriş, çıkış, ilk kurulum ve kendi hesabını yönetme."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import __version__
from ..config import get_settings
from ..db import get_session
from ..models import AuthSession, Role, User
from ..security import (
    SESSION_COOKIE,
    burn_password_check,
    canonical_username,
    hash_password,
    login_throttle,
    needs_rehash,
    new_token,
    password_problem,
    token_hash,
    verify_password,
)
from ..services.audit import audit
from ..services.inventory import iso
from ..services.settings_store import store
from .deps import Principal, client_ip, current_principal, resolve_principal

router = APIRouter(prefix="/auth", tags=["kimlik"])

def normalize_username(value: str) -> str:
    """Kullanıcı adı serbesttir (Türkçe harf, boşluk, rakam…): baştaki/sondaki boşluk atılır,
    küçük harfe çevrilir (giriş büyük-küçük harf ayırmaz). Yalnız boş olamaz, 64 karakteri
    geçemez ve görünmez denetim karakteri içeremez."""
    name = canonical_username(value)
    if not name:
        raise ValueError("Kullanıcı adı boş olamaz.")
    if len(name) > 64:
        raise ValueError("Kullanıcı adı en fazla 64 karakter olabilir.")
    if any(ord(c) < 32 or ord(c) == 127 for c in name):
        raise ValueError("Kullanıcı adında görünmez karakter olamaz.")
    return name


Username = Annotated[str, AfterValidator(normalize_username)]


def user_dict(u: User) -> dict:
    return {
        "id": u.id,
        "username": u.username,
        "full_name": u.full_name,
        "role": u.role,
        "is_active": u.is_active,
        "must_change_password": u.must_change_password,
        "created_at": iso(u.created_at),
        "last_login_at": iso(u.last_login_at),
    }


def _has_users(session: Session) -> bool:
    return session.scalar(select(func.count(User.id))) > 0


def _start_session(
    session: Session, user: User, request: Request, response: Response
) -> AuthSession:
    sec = store.security
    token = new_token()
    now = datetime.now(timezone.utc)
    row = AuthSession(
        token_hash=token_hash(token),
        user_id=user.id,
        created_at=now,
        last_seen_at=now,
        expires_at=now + timedelta(days=sec.session_max_days),
        ip=client_ip(request),
        user_agent=(request.headers.get("user-agent") or "")[:256] or None,
    )
    session.add(row)
    user.last_login_at = now
    session.commit()
    secure = get_settings().cookie_secure
    if secure is None:
        secure = request.url.scheme == "https"
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=sec.session_max_days * 86400,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
    )
    return row


@router.get("/status")
def auth_status(request: Request, session: Session = Depends(get_session)) -> dict:
    """Giriş ekranının oturum açmadan görebildiği tek bilgi. Geçerli bir oturum varsa
    kullanıcıyı da döndürür; böylece arayüz açılışta ayrıca 401 alacağı bir istek yapmaz."""
    general = store.general
    principal = resolve_principal(request, session)
    user = session.get(User, principal.user_id) if principal and principal.user_id else None
    return {
        "user": user_dict(user) if user is not None else None,
        "setup_required": not _has_users(session),
        "site_name": general.site_name,
        "organization": general.organization,
        "version": __version__,
        "simulation": store.simulation,
    }


class SetupBody(BaseModel):
    username: Username
    full_name: str = Field(default="", max_length=128)
    password: str = Field(min_length=1, max_length=256)


@router.post("/setup", status_code=201)
def setup(
    body: SetupBody, request: Request, response: Response, session: Session = Depends(get_session)
) -> dict:
    """İlk kurulum: sistemde hiç kullanıcı yokken ilk yönetici hesabını oluşturur."""
    if _has_users(session):
        raise HTTPException(409, "İlk kurulum zaten yapılmış")
    problem = password_problem(body.password, body.username, store.security.password_min_length)
    if problem:
        raise HTTPException(422, problem)
    user = User(
        username=body.username,
        full_name=body.full_name.strip(),
        role=Role.ADMIN,
        password_hash=hash_password(body.password),
    )
    session.add(user)
    session.commit()
    _start_session(session, user, request, response)
    audit(user.username, "auth.setup", user.username, ip=client_ip(request))
    return user_dict(user)


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


@router.post("/login")
def login(
    body: LoginBody, request: Request, response: Response, session: Session = Depends(get_session)
) -> dict:
    sec = store.security
    username = canonical_username(body.username)
    ip = client_ip(request)
    key = f"{username}|{ip}"

    wait = login_throttle.locked_for(key)
    if wait > 0:
        raise HTTPException(
            429,
            f"Çok fazla hatalı deneme. {int(wait) + 1} saniye sonra yeniden deneyin.",
            headers={"Retry-After": str(int(wait) + 1)},
        )

    user = session.scalar(select(User).where(User.username == username))
    ok = False
    if user is None:
        burn_password_check(body.password)
    else:
        ok = verify_password(body.password, user.password_hash) and user.is_active
    if not ok or user is None:
        locked = login_throttle.fail(key, sec.login_max_attempts, sec.lockout_seconds)
        audit(
            username,
            "auth.login_failed",
            detail={"locked_s": round(locked)} if locked else None,
            ip=ip,
        )
        raise HTTPException(401, "Kullanıcı adı ya da parola hatalı")

    login_throttle.success(key)
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
    _start_session(session, user, request, response)
    audit(user.username, "auth.login", ip=ip)
    return user_dict(user)


@router.post("/logout")
def logout(request: Request, response: Response, session: Session = Depends(get_session)) -> dict:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        row = session.scalar(select(AuthSession).where(AuthSession.token_hash == token_hash(token)))
        if row is not None:
            user = session.get(User, row.user_id)
            session.delete(row)
            session.commit()
            if user is not None:
                audit(user.username, "auth.logout", ip=client_ip(request))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(
    principal: Principal = Depends(current_principal), session: Session = Depends(get_session)
) -> dict:
    if principal.user_id is None:
        return {
            "id": None,
            "username": principal.username,
            "full_name": "",
            "role": principal.role,
            "is_active": True,
            "must_change_password": False,
            "created_at": None,
            "last_login_at": None,
        }
    return user_dict(session.get(User, principal.user_id))


class ProfileBody(BaseModel):
    full_name: str = Field(max_length=128)


@router.patch("/me")
def update_profile(
    body: ProfileBody,
    principal: Principal = Depends(current_principal),
    session: Session = Depends(get_session),
) -> dict:
    if principal.user_id is None:
        raise HTTPException(400, "API anahtarının profili olmaz")
    user = session.get(User, principal.user_id)
    user.full_name = body.full_name.strip()
    session.commit()
    return user_dict(user)


class PasswordBody(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


@router.post("/password")
def change_password(
    body: PasswordBody,
    request: Request,
    principal: Principal = Depends(current_principal),
    session: Session = Depends(get_session),
) -> dict:
    if principal.user_id is None:
        raise HTTPException(400, "API anahtarının parolası olmaz")
    user = session.get(User, principal.user_id)
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(403, "Mevcut parola hatalı")
    problem = password_problem(body.new_password, user.username, store.security.password_min_length)
    if problem:
        raise HTTPException(422, problem)
    if body.new_password == body.current_password:
        raise HTTPException(422, "Yeni parola eskisiyle aynı olamaz")
    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    # Bu oturum dışındaki bütün oturumlar kapanır (parola ele geçtiyse erişim kesilsin).
    for row in session.scalars(select(AuthSession).where(AuthSession.user_id == user.id)):
        if row.id != principal.session_id:
            session.delete(row)
    session.commit()
    audit(user.username, "auth.password_changed", ip=client_ip(request))
    return user_dict(user)


@router.get("/sessions")
def list_sessions(
    principal: Principal = Depends(current_principal), session: Session = Depends(get_session)
) -> list[dict]:
    if principal.user_id is None:
        return []
    rows = session.scalars(
        select(AuthSession)
        .where(AuthSession.user_id == principal.user_id)
        .order_by(AuthSession.last_seen_at.desc())
    )
    return [
        {
            "id": r.id,
            "current": r.id == principal.session_id,
            "created_at": iso(r.created_at),
            "last_seen_at": iso(r.last_seen_at),
            "ip": r.ip,
            "user_agent": r.user_agent,
        }
        for r in rows
    ]


@router.delete("/sessions/{session_id}")
def revoke_session(
    session_id: int,
    principal: Principal = Depends(current_principal),
    session: Session = Depends(get_session),
) -> dict:
    row = session.get(AuthSession, session_id)
    if row is None or row.user_id != principal.user_id:
        raise HTTPException(404, "Oturum bulunamadı")
    session.delete(row)
    session.commit()
    return {"ok": True}
