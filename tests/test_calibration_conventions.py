"""Physical meaning of the dataset RFU/heading contract, not Euler name guesses."""

import runpy
from pathlib import Path

import numpy as np
import pytest

AUDIT = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "experiments/completed/calibration_readiness/audit.py")
)


def test_north_heading_rfu_basis_maps_to_enu():
    rotation = AUDIT["truth_rfu_to_enu"](0.0, 0.0, 0.0)
    np.testing.assert_allclose(
        rotation.apply([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]), np.eye(3), atol=1e-12
    )


def test_east_heading_forward_east_right_south():
    rotation = AUDIT["truth_rfu_to_enu"](0.0, 0.0, 90.0)
    np.testing.assert_allclose(
        rotation.apply([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0]]),
        [[1.0, 0.0, 0.0], [0.0, -1.0, 0.0]],
        atol=1e-12,
    )


def test_positive_pitch_raises_forward_axis():
    forward = AUDIT["truth_rfu_to_enu"](0.0, 10.0, 0.0).apply([0.0, 1.0, 0.0])[0]
    assert forward[2] > 0 and forward[1] > 0


def test_duplicate_sensor_times_fail():
    with pytest.raises(ValueError, match="Non-increasing"):
        AUDIT["cadence"](np.array([0.0, 0.1, 0.1]))
