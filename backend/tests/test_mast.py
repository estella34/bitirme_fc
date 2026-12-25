"""Direk motoru: sürekli hareket, dur, acil duruş ve bağlantı kopunca durma."""

import time

import pytest

from envanter.robot import mast, ports, protocol
from envanter.robot.mast import SerialMast, SimMast
from envanter.robot.runtime import RobotError
from envanter.services.settings_store import RobotSettings


class FakeBoard:
    """firmware/direk gibi yanıt veren kart."""

    def __init__(self, name="depogoz-direk"):
        self.out = protocol.frame(f"ID {name} 1.0.0")
        self.power = 0
        self.sent: list[str] = []
        self.silent = False
        self.closed = False
        self._last = 0.0

    def write(self, data: bytes) -> None:
        for raw in data.splitlines():
            payload, ok = protocol.unframe(raw)
            assert ok and b"*" in raw
            self.sent.append(payload)
            if payload.startswith("M "):
                self.power = int(payload[2:])
            elif payload == "S":
                self.power = 0

    def read(self, _n: int) -> bytes:
        time.sleep(0.005)
        out, self.out = self.out, b""
        if not self.silent and time.monotonic() - self._last > 0.05:
            self._last = time.monotonic()
            out += protocol.frame(f"D 1 {self.power} 0")
        return out

    def close(self) -> None:
        self.closed = True


def wait(cond, seconds=3.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture
def make():
    made = []

    def _make(board, **cfg):
        m = SerialMast(RobotSettings(mast_port="COMTEST", **cfg), opener=lambda _d: board)
        made.append(m)
        m.start()
        return m

    yield _make
    for m in made:
        m.stop()
    assert ports.owner_of("COMTEST") is None


def test_port_is_not_opened_until_panel_is_used(make):
    opened = []
    m = make(FakeBoard())
    m._open = lambda d: opened.append(d) or FakeBoard()
    time.sleep(0.5)
    assert opened == []
    m.touch()
    assert wait(lambda: m.state().connected)


@pytest.mark.parametrize("invert,sign", [(False, 1), (True, -1)])
def test_runs_until_stopped(make, invert, sign):
    board = FakeBoard()
    m = make(board, mast_invert=invert)
    m.touch()
    assert wait(lambda: m.state().connected)
    m.move(1)
    assert wait(lambda: board.power == 255 * sign)
    assert wait(lambda: m.state().power == 255)  # ekranda yukarı hep artı
    time.sleep(0.8)
    m.touch()
    assert board.power == 255 * sign  # kendiliğinden durmaz
    m.move(-1)
    assert wait(lambda: board.power == -255 * sign)
    m.halt()
    assert wait(lambda: board.power == 0)
    assert "S" in board.sent


def test_stops_when_screen_goes_silent(make, monkeypatch):
    monkeypatch.setattr(mast, "KEEPALIVE_S", 0.4)
    board = FakeBoard()
    m = make(board, mast_invert=False)
    m.touch()
    assert wait(lambda: m.state().connected)
    m.move(1)
    assert wait(lambda: board.power == 255, 0.3)
    assert wait(lambda: board.power == 0, 1.5)
    assert m.state().stopped_by == "Ekranla bağlantı kesildi"
    m.touch()  # ekran geri gelince kendiliğinden yeniden başlamaz
    time.sleep(0.2)
    assert board.power == 0


def test_lost_board_does_not_resume(make):
    board = FakeBoard()
    m = make(board)
    m.touch()
    assert wait(lambda: m.state().connected)
    m.move(1)
    board.silent = True
    assert wait(lambda: board.closed, 3)
    s = m.state()
    assert s.direction == 0 and "koptu" in s.stopped_by


def test_other_board_is_left_alone(make):
    board = FakeBoard(name="depogoz-surus")
    m = make(board)
    m.touch()
    assert wait(lambda: board.closed)
    assert not m.state().connected
    assert not any(x.startswith("M") for x in board.sent)


def test_estop_stops_mast_and_blocks_it(sim_robot):
    rt = sim_robot
    assert isinstance(rt.mast, SimMast)
    rt.move_mast(1, "test")
    assert rt.mast.state().direction == 1
    rt.emergency_stop("test")
    assert rt.mast.state().direction == 0
    with pytest.raises(RobotError):
        rt.move_mast(1, "test")
    rt.move_mast(0, "test")  # dur her zaman kabul edilir
    rt.reset_estop("test")
    assert rt.mast.state().direction == 0


def test_api_roles_and_validation(sim_robot, make_user, anon):
    assert anon.get("/api/robot/mast").status_code == 401
    viewer = make_user("viewer")
    assert viewer.post("/api/robot/mast", json={"direction": 1}).status_code == 403
    op = make_user("operator")
    assert op.post("/api/robot/mast", json={"direction": 2}).status_code == 422
    r = op.post("/api/robot/mast", json={"direction": -1})
    assert r.status_code == 200 and r.json()["direction"] == -1
    assert op.get("/api/robot/mast").json()["power"] == -255
    assert op.post("/api/robot/mast", json={"direction": 0}).json()["direction"] == 0
