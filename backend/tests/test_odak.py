"""Kamera odağı: kenara uzaklıktan hesaplanır; okunamayan gözde bir kez otomatik odaklanılır."""

import asyncio
from types import SimpleNamespace

import pytest

from envanter.robot.cameras.hub import PiCamera
from envanter.services import capture
from envanter.services.settings_store import CameraNode, store


def _node(**k):
    return CameraNode(id="cam1", name="Kamera 1", side="right", **k)


def test_focus_is_computed_from_rack_distance_and_camera_inset():
    store.update("safety", {"robot_width_m": 0.50})
    store.update("scan", {"rack_distance_m": 0.90, "label_depth_m": 0.10})
    cam = PiCamera(_node(edge_inset_m=0.05), hub=None)
    # rafa 0,90 − (0,25 − 0,05) + 0,10 = 0,80 m
    assert cam.focus_distance() == pytest.approx(0.80)
    lens, _ = cam.wanted_controls()
    assert lens == pytest.approx(1 / 0.80, abs=1e-3)
    assert PiCamera(_node(focus_auto=False, focus_m=0.7), None).focus_distance() == 0.7
    assert PiCamera(_node(focus_auto=False), None).focus_distance() is None
    front = CameraNode(id="cam2", name="Ön", side="front", focus_m=1.5)
    assert PiCamera(front, None).focus_distance() == 1.5


def test_missed_read_refocuses_once_then_returns_to_fixed_focus(monkeypatch):
    calls = []

    class Dev:
        node = _node()

        async def autofocus(self, timeout=15.0):
            calls.append("af")

        async def restore_focus(self):
            calls.append("sabit")

    dev = Dev()
    hub = SimpleNamespace(get=lambda i: dev)

    async def capture_all(ids, full=True):
        calls.append("çek")
        return {i: b"kare" for i in ids}

    hub.capture_all = capture_all
    found = SimpleNamespace(codes=["X"], width=10, height=10, sharpness=50.0)

    async def read_one(d, frame, timing=None):
        return frame, found

    monkeypatch.setattr(capture, "_read_one", read_one)
    empty = SimpleNamespace(codes=[], width=10, height=10, sharpness=5.0)
    readings = [("cam1", b"ilk", empty)]
    cameras = {"cam1": {"camera": "cam1"}}
    asyncio.run(capture._refocus_missed(hub, readings, cameras))
    assert calls == ["af", "çek", "sabit"]
    assert readings[0][2] is found and cameras["cam1"]["refocused"]
    # okunan gözde yeniden odaklanılmaz
    calls.clear()
    asyncio.run(capture._refocus_missed(hub, [("cam1", b"ilk", found)], cameras))
    assert calls == []
