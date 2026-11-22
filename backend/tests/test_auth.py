"""Kimlik doğrulama, roller, oturumlar, API anahtarları ve denetim kaydı."""

import pytest
from conftest import ADMIN
from fastapi.testclient import TestClient

from envanter.security import (
    LoginThrottle,
    hash_password,
    login_throttle,
    needs_rehash,
    password_problem,
    verify_password,
)


def test_password_hash_roundtrip():
    h = hash_password("doğru-parola")
    assert h.startswith("scrypt$") and "doğru-parola" not in h
    assert verify_password("doğru-parola", h)
    assert not verify_password("yanlış-parola", h)
    assert not verify_password("doğru-parola", "bozuk")
    assert not needs_rehash(h)
    assert needs_rehash("scrypt$16$8$3$AAAA$BBBB")  # maliyet değişmişse yenilenmeli
    assert hash_password("doğru-parola") != h  # her özet kendi tuzuyla


def test_password_policy():
    """Tek kural uzunluk: içerik serbest (kullanıcının isteği, 22 Kasım 2026)."""
    assert password_problem("kısa", "ali", 8)
    assert password_problem("ali-veli", "ali-veli", 8) is None
    assert password_problem("aaaaaaaa", "ali", 8) is None
    assert password_problem("yeterince-uzun-1", "ali", 8) is None
    assert password_problem("x" * 257, "ali", 8)


def test_throttle_locks_and_doubles():
    t = LoginThrottle()
    assert t.fail("k", 3, 10) == 0 and t.fail("k", 3, 10) == 0
    first = t.fail("k", 3, 10)
    assert 9 < first <= 10 and t.locked_for("k") > 9
    assert 19 < t.fail("k", 3, 10) <= 20
    t.success("k")
    assert t.locked_for("k") == 0


def test_status_and_setup_only_once(client, anon):
    st = anon.get("/api/auth/status").json()
    assert st["setup_required"] is False and st["site_name"] and st["simulation"] is True
    assert st["user"] is None  # oturum yok
    assert client.get("/api/auth/status").json()["user"]["username"] == ADMIN["username"]
    r = anon.post("/api/auth/setup", json={**ADMIN, "username": "baska"})
    assert r.status_code == 409


def test_everything_requires_login(anon):
    for path in (
        "/api/warehouses",
        "/api/scans?warehouse_id=1",
        "/api/settings",
        "/api/users",
        "/api/system",
        "/api/devices",
        "/api/cameras",
        "/api/robot/state",
        "/api/auth/me",
        "/media/captures/x/y.jpg",
    ):
        assert anon.get(path).status_code == 401, path
    assert anon.post("/api/robot/estop").status_code == 401
    assert anon.get("/api/health").status_code == 200


def test_login_logout_and_wrong_password(anon):
    bad = anon.post(
        "/api/auth/login", json={"username": ADMIN["username"], "password": "yanlis-parola"}
    )
    assert bad.status_code == 401 and "hatalı" in bad.json()["detail"]
    # Var olmayan kullanıcı da aynı yanıtı alır (kullanıcı adı sızmaz).
    ghost = anon.post("/api/auth/login", json={"username": "yok-boyle-biri", "password": "x" * 10})
    assert ghost.status_code == 401 and ghost.json()["detail"] == bad.json()["detail"]
    login_throttle.reset()

    ok = anon.post(
        "/api/auth/login", json={"username": " Yonetici ", "password": ADMIN["password"]}
    )
    assert ok.status_code == 200 and ok.json()["role"] == "admin"
    cookie = ok.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert anon.get("/api/auth/me").json()["username"] == ADMIN["username"]
    assert anon.post("/api/auth/logout").json() == {"ok": True}
    assert anon.get("/api/auth/me").status_code == 401


def test_lockout_after_repeated_failures(client, anon):
    client.put("/api/settings/security", json={"login_max_attempts": 3, "lockout_seconds": 30})
    try:
        body = {"username": ADMIN["username"], "password": "yanlis-parola"}
        codes = [anon.post("/api/auth/login", json=body).status_code for _ in range(4)]
        assert codes == [401, 401, 401, 429]
        # Kilitliyken doğru parola da kabul edilmez.
        r = anon.post("/api/auth/login", json={**body, "password": ADMIN["password"]})
        assert r.status_code == 429 and int(r.headers["retry-after"]) > 0
    finally:
        login_throttle.reset()
        client.post("/api/settings/security/reset")


def test_roles(client, make_user):
    viewer, operator = make_user("viewer"), make_user("operator")
    wh = client.get("/api/warehouses").json()[0]

    assert viewer.get(f"/api/warehouses/{wh['id']}/twin").status_code == 200
    assert viewer.post("/api/scans", json={"warehouse_id": wh["id"]}).status_code == 403
    assert viewer.get("/api/users").status_code == 403
    assert viewer.get("/api/settings").status_code == 403
    assert viewer.post("/api/cameras/read", json={}).status_code == 403

    assert operator.post("/api/scans", json={"warehouse_id": wh["id"]}).status_code == 201
    assert operator.get("/api/settings").status_code == 200
    assert operator.put("/api/settings/general", json={"site_name": "X"}).status_code == 403
    assert operator.get("/api/audit").status_code == 403
    assert operator.post("/api/warehouses", json={"code": "Y", "name": "Y"}).status_code == 403
    assert operator.get("/api/system/logs").status_code == 403


def test_new_user_can_work_and_change_own_password(client, anon):
    """Yöneticinin verdiği parola geçerlidir (zorla değiştirtme yok); kullanıcı isterse değiştirir."""
    r = client.post(
        "/api/users",
        json={"username": "  Yeni Kişi ", "role": "operator", "password": "gecici-parola"},
    )
    assert r.status_code == 201 and r.json()["username"] == "yeni kişi"  # serbest ad, küçük harf
    uid = r.json()["id"]
    try:
        assert r.json()["must_change_password"] is False
        c = TestClient(anon.app)
        login = {"username": "YENİ KİŞİ", "password": "gecici-parola"}  # Türkçe büyük harf
        assert c.post("/api/auth/login", json=login).status_code == 200
        assert c.get("/api/warehouses").status_code == 200
        bad = c.post(
            "/api/auth/password", json={"current_password": "gecici-parola", "new_password": "kisa"}
        )
        assert bad.status_code == 422
        ok = c.post(
            "/api/auth/password",
            json={"current_password": "gecici-parola", "new_password": "kalici-parola-9"},
        )
        assert ok.status_code == 200 and ok.json()["must_change_password"] is False
        assert c.get("/api/warehouses").status_code == 200
    finally:
        client.delete(f"/api/users/{uid}")


def test_user_admin_guards(client, make_user):
    me = client.get("/api/auth/me").json()
    # Son yönetici düşürülemez, devre dışı bırakılamaz, silinemez.
    assert client.patch(f"/api/users/{me['id']}", json={"role": "viewer"}).status_code == 409
    assert client.patch(f"/api/users/{me['id']}", json={"is_active": False}).status_code == 409
    assert client.delete(f"/api/users/{me['id']}").status_code == 409
    assert (
        client.post(
            "/api/users", json={"username": me["username"], "password": "baska-parola-1"}
        ).status_code
        == 409
    )
    for bad_name in ("   ", "x" * 65, "sekme\tli"):  # boş, çok uzun, görünmez karakter
        r = client.post("/api/users", json={"username": bad_name, "password": "baska-parola-1"})
        assert r.status_code == 422, bad_name

    op = make_user("operator")
    uid = next(u["id"] for u in client.get("/api/users").json() if u["username"] == op.username)
    assert op.get("/api/auth/me").status_code == 200
    # Devre dışı bırakınca açık oturumu hemen düşer.
    assert client.patch(f"/api/users/{uid}", json={"is_active": False}).json()["is_active"] is False
    assert op.get("/api/auth/me").status_code == 401
    assert (
        op.post(
            "/api/auth/login", json={"username": op.username, "password": op.password}
        ).status_code
        == 401
    )
    login_throttle.reset()


def test_password_reset_revokes_sessions(client, make_user):
    op = make_user("operator")
    uid = next(u["id"] for u in client.get("/api/users").json() if u["username"] == op.username)
    assert (
        client.post(
            f"/api/users/{uid}/password", json={"password": "sifirlandi-parola"}
        ).status_code
        == 200
    )
    assert op.get("/api/auth/me").status_code == 401


def test_sessions_list_and_revoke(client, anon):
    c = TestClient(anon.app)
    c.post("/api/auth/login", json={"username": ADMIN["username"], "password": ADMIN["password"]})
    sessions = client.get("/api/auth/sessions").json()
    assert sum(s["current"] for s in sessions) == 1 and len(sessions) >= 2
    other = next(s for s in sessions if not s["current"])
    assert client.delete(f"/api/auth/sessions/{other['id']}").status_code == 200
    assert len(client.get("/api/auth/sessions").json()) == len(sessions) - 1


def test_api_key(client, anon):
    created = client.post("/api/api-keys", json={"name": "wms", "role": "operator"}).json()
    key = created["key"]
    assert key.startswith("dg_") and created["prefix"] == key[:9]
    assert all("key" not in k for k in client.get("/api/api-keys").json())

    wh = client.get("/api/warehouses").json()[0]
    h = {"X-API-Key": key}
    assert anon.get("/api/warehouses", headers=h).status_code == 200
    assert (
        anon.get("/api/warehouses", headers={"Authorization": f"Bearer {key}"}).status_code == 200
    )
    assert anon.post("/api/scans", json={"warehouse_id": wh["id"]}, headers=h).status_code == 201
    assert anon.get("/api/users", headers=h).status_code == 403
    assert anon.get("/api/auth/me", headers=h).json()["username"] == "anahtar:wms"
    assert anon.get("/api/warehouses", headers={"X-API-Key": "dg_yanlis"}).status_code == 401

    assert client.delete(f"/api/api-keys/{created['id']}").json()["revoked_at"]
    assert anon.get("/api/warehouses", headers=h).status_code == 401


def test_cross_origin_post_is_rejected(client):
    r = client.post("/api/auth/logout", headers={"Origin": "http://kotu.example"})
    assert r.status_code == 403
    # Kendi kökeninden ve geliştirme sunucusundan gelen istek geçer.
    wh = client.get("/api/warehouses").json()[0]
    ok = client.post(
        "/api/scans", json={"warehouse_id": wh["id"]}, headers={"Origin": "http://testserver"}
    )
    assert ok.status_code == 201
    dev = client.post(
        "/api/scans", json={"warehouse_id": wh["id"]}, headers={"Origin": "http://localhost:5173"}
    )
    assert dev.status_code == 201


def test_security_headers(client):
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"


def test_audit_log_records_actions(client, make_user):
    op = make_user("operator")
    log = client.get("/api/audit", params={"limit": 200}).json()
    actions = {(i["actor"], i["action"]) for i in log["items"]}
    assert (ADMIN["username"], "auth.setup") in actions
    assert (ADMIN["username"], "user.created") in actions
    assert (op.username, "auth.login") in actions
    assert (op.username, "auth.password_changed") in actions
    assert log["total"] >= len(log["items"]) > 0
    only = client.get("/api/audit", params={"actor": op.username}).json()
    assert only["items"] and all(i["actor"] == op.username for i in only["items"])
    assert all("parola" not in str(i["detail"]).lower() for i in log["items"])


@pytest.mark.parametrize(
    "path", ["/media/envanter.db", "/media/../envanter.db", "/media/captures/../envanter.db"]
)
def test_media_never_serves_database(client, path):
    assert client.get(path).status_code == 404


def _back_date_session(c: TestClient, days: float) -> None:
    """İstemcinin oturumunu, sanki `days` gün önce son görülmüş gibi geriye çeker."""
    from datetime import datetime, timedelta, timezone

    from sqlalchemy import select

    from envanter.db import SessionLocal
    from envanter.models import AuthSession
    from envanter.security import SESSION_COOKIE, token_hash

    with SessionLocal() as s:
        row = s.scalar(
            select(AuthSession).where(
                AuthSession.token_hash == token_hash(c.cookies[SESSION_COOKIE])
            )
        )
        row.last_seen_at = datetime.now(timezone.utc) - timedelta(days=days)
        s.commit()


def test_idle_session_still_expires(anon):
    c = TestClient(anon.app)
    c.post("/api/auth/login", json={"username": ADMIN["username"], "password": ADMIN["password"]})
    assert c.get("/api/auth/me").status_code == 200
    _back_date_session(c, 2)  # 12 saatlik boşta kalma sınırı aşıldı
    assert c.get("/api/auth/me").status_code == 401


def test_clock_jump_does_not_log_everyone_out(anon, monkeypatch):
    """Jetson açılışta eski saatle başlar; NTP saati iki gün ileri alınca oturum düşmemeli."""
    from envanter.api import deps

    c = TestClient(anon.app)
    c.post("/api/auth/login", json={"username": ADMIN["username"], "password": ADMIN["password"]})
    base = 1_000_000.0
    monkeypatch.setattr(deps, "_wall_minus_steady", None)  # test bitince gerçek değer geri gelir
    monkeypatch.setattr(deps, "_clock_offset", lambda: base)
    assert c.get("/api/auth/me").status_code == 200  # sıçramadan önceki saat
    _back_date_session(c, 2)  # son görülme eski saatle yazılmıştı
    monkeypatch.setattr(deps, "_clock_offset", lambda: base + 2 * 86400)  # NTP: +2 gün
    assert c.get("/api/auth/me").status_code == 200
    assert c.get("/api/auth/me").status_code == 200  # kayma bir kez uygulanır
