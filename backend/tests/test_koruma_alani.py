"""Hıza bağlı koruma alanı (ISO 3691-4): durma mesafesi = v·t + v²/2a + pay, ayardan küçük olmaz."""

import numpy as np
import pytest

from envanter.robot.safety import evaluate, protective_distance
from envanter.services.settings_store import SafetySettings


def test_protective_distance_formula_and_floor():
    cfg = SafetySettings(
        stop_distance_m=0.25, response_time_s=0.15, brake_decel_mps2=0.5, field_margin_m=0.20
    )
    # raporun örnekleri: 0,30 m/s → ≥ 0,34 m; 0,10 m/s → ≥ 0,23 m (ayar 0,25 m ile 0,25)
    assert protective_distance(0.30, cfg) == pytest.approx(0.30 * 0.15 + 0.09 / 1.0 + 0.20)
    assert protective_distance(0.10, cfg) == pytest.approx(0.25)
    assert protective_distance(-0.30, cfg) == protective_distance(0.30, cfg)  # geri gidiş
    assert protective_distance(0.0, cfg) == 0.25


def test_faster_robot_stops_earlier():
    """Aynı engel (önde 0,30 m): yavaş giderken yavaşlar, hızlı giderken durur."""
    cfg = SafetySettings(
        stop_distance_m=0.25, robot_length_m=0.6, robot_width_m=0.5, side_margin_m=0.0
    )
    wall = np.array([[0.3 + 0.30, y] for y in np.linspace(-0.2, 0.2, 9)])  # tampondan 0,30 m
    slow = evaluate(0.10, wall, None, cfg)
    fast = evaluate(0.30, wall, None, cfg)
    assert slow.level == "slow" and slow.scale > 0
    assert fast.level == "stop" and fast.scale == 0.0
    assert fast.stop_m == pytest.approx(0.335, abs=1e-3)
