"""Salınım (osilasyon): önü kapalı robot engelin dibinde sağa sola dönüp durmaz (8–10 Aralık,
robotta R3'e giderken görüldü)."""

import math
import types
from collections import deque
from itertools import pairwise

import numpy as np
import pytest
from test_raf_haritasi import FakeHaritaci

from envanter.robot import gezgin as mod
from envanter.robot.kinematics import wrap_angle
from envanter.robot.missions import Cmd
from envanter.services.settings_store import store


def _box(x0, y0, x1, y1):
    return [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]


# 3,4 x 4 m oda, ortada ve sağda birer raf
ODA = np.array(_box(0, 0, 3.4, 4.0) + _box(1.3, 1.3, 1.8, 2.6) + _box(2.75, 1.0, 3.3, 2.2), float)


class GecikenHarita(FakeHaritaci):
    """Konumu gerçek robottaki gibi geç (0,3 sn) ve gürültülü (1,5 cm, 0,6°) verir."""

    def __init__(self, rt):
        super().__init__(rt, (0.0, 0.0, 0.0))
        self.eski, self.rng = deque(maxlen=7), np.random.default_rng(3)

    def snapshot(self):
        n = self.rng.normal
        x, y, yaw = self.eski[0] if self.eski else self.rt.world.pose()
        pose = (x + n(0, 0.015), y + n(0, 0.015), yaw + n(0, 0.01))
        return {**super().snapshot(), "pose": pose}


class _Hemen:
    """Yol iş parçacığı yerine: plan aynı adımda hesaplanır (sonuç zamanlamaya bağlı olmasın)."""

    def __init__(self, target, args=(), **_):
        self.target, self.args = target, args

    def start(self):
        self.target(*self.args)


@pytest.fixture
def oda(sim_robot, monkeypatch):
    rt = sim_robot
    store.update("safety", {"stop_distance_m": 0.25})
    store.update("robot", {"spin_min_duty": 0.5})  # robottaki değer
    rt.chassis = type(rt.chassis)(**{**rt.chassis.__dict__, "spin_min_duty": 0.5})
    rt.world.chassis = rt.chassis
    rt.world.segments = ODA
    monkeypatch.setattr(mod, "time", types.SimpleNamespace(monotonic=lambda: rt.t + 1000.0))
    monkeypatch.setattr(
        mod, "threading", types.SimpleNamespace(Thread=_Hemen, Lock=mod.threading.Lock)
    )
    yield rt
    rt.gezgin.stop("test")
    store.reset("safety")
    store.reset("robot")


def _yon_degisimi(yaws) -> int:
    """8°'den büyük dönüşlerin kaç kez ters yöne geçtiği."""
    flips, sign, seg = 0, 0.0, 0.0
    for a, b in pairwise(yaws):
        d = wrap_angle(b - a)
        if abs(d) < 1e-4:
            continue
        s = math.copysign(1.0, d)
        if s == sign:
            seg += abs(d)
            continue
        flips += seg > math.radians(8)
        sign, seg = s, abs(d)
    return flips


@pytest.mark.parametrize(
    ("start", "goal", "yaw"),
    [
        ((1.0, 3.4, -0.5), (0.44, 2.81), -math.pi / 2),  # hedef sol duvara 44 cm
        ((0.6, 2.2, -1.5), (0.58, 0.41), 0.0),  # hedef alt duvara 41 cm
    ],
)
def test_robot_does_not_oscillate_in_front_of_an_obstacle(oda, start, goal, yaw):
    """Hedef duvarın dibinde: engel koruması robotu hedefin biraz önünde durdurur. Robot orada
    sağa sola dönüp durmaz; varmış sayılır ya da bırakır, duvara da değmez."""
    rt = oda
    rt.world.set_pose(*start)
    harita = rt.haritaci = rt.gezgin.h = GecikenHarita(rt)
    for _ in range(8):
        rt.step(0.05)
        harita.eski.append(rt.world.pose())
    rt.gezgin.start(goal, "test", yaw=yaw, fine=False)
    t0, yaws = rt.t, []
    while rt.gezgin.active and rt.t - t0 < 90:
        rt.step(0.05)
        harita.eski.append(rt.world.pose())
        yaws.append(rt.world.pose()[2])
    assert not rt.gezgin.active, "90 sn'de ne vardı ne bıraktı"
    assert _yon_degisimi(yaws) <= 8
    assert rt.world.collisions == 0


def test_blocked_arc_does_not_become_a_spin(oda, monkeypatch):
    """Önde engel varken otonom yayın ileri payı kesilince dönüş payı da kesilir: en az dönüş gücü
    kalan küçük dönüşü tam güçte yerinde dönüşe çevirmesin. Bilerek yerinde dönüş kısılmaz."""
    rt = oda
    rt.world.set_pose(0.50, 3.2, math.pi)  # burnu sol duvara ~17 cm
    cmd = [Cmd(0.2, 0.2)]
    monkeypatch.setattr(rt.missions, "tick", lambda manual: cmd[0])
    for _ in range(20):
        rt.step(0.05)
    assert rt.safety.level == "stop"
    assert abs(wrap_angle(rt.world.pose()[2] - math.pi)) < math.radians(1)
    cmd[0] = Cmd(0.0, 0.5)
    for _ in range(20):
        rt.step(0.05)
    assert abs(wrap_angle(rt.world.pose()[2] - math.pi)) > math.radians(10)


def _salla(g, genlik, yer=0.0, sure=20.0):
    """Gezginin gözcüsüne `genlik` genlikli, 3 sn'de bir gidip gelen bir yön izi verir."""
    durdu = []
    g.stop = lambda reason, *a, **k: durdu.append(reason)
    run = types.SimpleNamespace(extra={})
    for t in np.arange(0.0, sure, 0.05):
        run.extra["pose"] = (yer * t, 0.0, genlik * math.sin(2 * math.pi * t / 3))
        g._watch_swing(run, 100.0 + t)
        if durdu:
            return durdu[0]
    return None


def test_oscillation_watch_gives_up_only_when_swinging_in_place():
    g = mod.Gezgin(None, lambda: (0.33, 0.26))
    assert "salınım" in _salla(g, math.radians(20))
    assert _salla(g, math.radians(2)) is None  # ölçüm titremesi
    assert _salla(g, math.radians(20), yer=0.1) is None  # ilerlerken yön düzeltme
