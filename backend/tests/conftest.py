import os
import tempfile

# Motor içe aktarılırken oluşturulduğu için ortam değişkenleri her şeyden önce ayarlanmalı.
os.environ["ENVANTER_DATA_DIR"] = tempfile.mkdtemp(prefix="envanter-test-")
os.environ["ENVANTER_CAMERA_ENABLED"] = "false"  # testler gerçek kameraya dokunmasın
os.environ["ENVANTER_WEB_DIST"] = os.path.join(os.environ["ENVANTER_DATA_DIR"], "no-web")
os.environ["ENVANTER_SIMULATION"] = "true"  # testler gerçek seri porta / LiDAR'a dokunmasın
# Uygulamanın kendi robot döngüsü kapalı: robot testleri çalışma zamanını elle adımlar
# (iş parçacığı yok, sanal saat), böylece sonuç zamanlamaya bağlı olmaz.
os.environ["ENVANTER_ROBOT_ENABLED"] = "false"
os.environ["ENVANTER_PASSWORD_HASH_N"] = "1024"  # scrypt maliyeti: testlerde hızlı olsun

import pytest
from fastapi.testclient import TestClient

ADMIN = {"username": "yonetici", "full_name": "Test Yöneticisi", "password": "cok-gizli-parola"}


@pytest.fixture(scope="session", autouse=True)
def _database():
    """Tablolar her testten önce hazır olsun (uygulamayı başlatmayan testler de ayar okur)."""
    from envanter.db import init_db

    init_db()


@pytest.fixture(scope="session")
def app():
    from envanter.main import create_app

    return create_app()


@pytest.fixture(scope="session")
def client(app):
    """Yönetici olarak oturum açmış istemci (ilk kurulum akışıyla)."""
    with TestClient(app) as c:
        r = c.post("/api/auth/setup", json=ADMIN)
        assert r.status_code == 201, r.text
        yield c


@pytest.fixture
def anon(app, client):
    """Oturumsuz istemci (aynı uygulama; `client` yaşam döngüsünü açık tutar)."""
    return TestClient(app)


@pytest.fixture
def make_user(client, anon):
    """Verilen rolde kullanıcı oluşturup o kullanıcıyla oturum açmış istemci döndürür."""
    from envanter.security import login_throttle

    created = []

    def make(role: str, username: str | None = None, password: str = "deneme-parola-1"):
        username = username or f"{role}-{len(created)}-{os.urandom(3).hex()}"
        r = client.post(
            "/api/users",
            json={"username": username, "role": role, "password": password, "full_name": role},
        )
        assert r.status_code == 201, r.text
        created.append(r.json()["id"])
        from fastapi.testclient import TestClient as TC

        c = TC(anon.app)
        assert (
            c.post("/api/auth/login", json={"username": username, "password": password}).status_code
            == 200
        )
        # Yönetici geçici parola verdi: kullanıcı ilk girişte değiştirmek zorunda.
        r = c.post(
            "/api/auth/password",
            json={"current_password": password, "new_password": password + "-yeni"},
        )
        assert r.status_code == 200, r.text
        c.username = username
        c.password = password + "-yeni"
        return c

    yield make
    login_throttle.reset()
    for uid in created:
        client.delete(f"/api/users/{uid}")


@pytest.fixture
def sim_robot():
    """Demo deposunda, iş parçacıksız, elle adımlanan sanal robot + sanal kameralar."""
    from envanter.db import init_db
    from envanter.robot.cameras import CameraHub, set_hub
    from envanter.robot.runtime import RobotRuntime, set_runtime
    from envanter.services.demo import ensure_demo_world
    from envanter.services.settings_store import store

    init_db()
    ensure_demo_world()
    store.invalidate()
    rt = RobotRuntime(None)
    hub = CameraHub(world_getter=lambda: rt.world)
    rt.hub = hub
    rt.build()
    set_runtime(rt)
    set_hub(hub)
    for _ in range(3):
        rt.step(0.05)
    yield rt
    rt.missions.stop("test")
    rt._teardown()
    set_runtime(None)
    set_hub(None)


@pytest.fixture
def sim_robot_estimated():
    """`sim_robot` gibi, ama "gerçekçi konum" kipinde: sanal robotun tekerleri kayar, konum
    gerçek robottaki gibi komuttan tahmin edilir ve LiDAR konumlamasıyla düzeltilir."""
    from envanter.db import init_db
    from envanter.robot.cameras import CameraHub, set_hub
    from envanter.robot.runtime import RobotRuntime, set_runtime
    from envanter.services.demo import ensure_demo_world
    from envanter.services.settings_store import store

    init_db()
    ensure_demo_world()
    store.invalidate()
    store.update("localization", {"sim_realistic": True, "mode": "builtin"})
    rt = RobotRuntime(None)
    hub = CameraHub(world_getter=lambda: rt.world)
    rt.hub = hub
    rt.build()
    set_runtime(rt)
    set_hub(hub)
    for _ in range(3):
        rt.step(0.05)
    yield rt
    rt.missions.stop("test")
    rt._teardown()
    set_runtime(None)
    set_hub(None)
    store.reset("localization")


def run_until(rt, done, *, max_s: float = 3000.0, dt: float = 0.05) -> None:
    """Sanal saati `done()` doğru olana kadar ilerletir."""
    t_end = rt.t + max_s
    while not done():
        assert rt.t < t_end, "zaman aşımı"
        rt.step(dt)
