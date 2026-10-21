"""Reference-contract and rejection tests independent of external checkouts."""

import runpy
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

FUNCTIONS = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "experiments/completed/gnss_discrepancy/investigate.py")
)


def test_rinex_accuracy_metres_are_not_a_variance_index():
    variance = FUNCTIONS["reference_gps_ura_variance"]
    assert variance(2.4) == pytest.approx(5.76)
    assert variance(3.4) == pytest.approx(11.56)
    assert variance(2.5) == pytest.approx(11.56)
    assert variance(4.85) == pytest.approx(23.5225)


@pytest.mark.parametrize("value", [-1.0, float("nan"), 7000.0])
def test_unsupported_accuracy_is_rejected(value):
    with pytest.raises(ValueError):
        FUNCTIONS["reference_gps_ura_variance"](value)


def test_diagnostic_solver_rejects_insufficient_geometry():
    solve = FUNCTIONS["solve"]
    with patch.dict(solve.__globals__, gps_model=lambda *args: []):
        assert solve(None, None, (), np.zeros(3), None, None, True)["converged"] is False
    rows = [{"H": np.ones(4), "residual": 1.0, "variance": 1.0} for _ in range(4)]
    with patch.dict(solve.__globals__, gps_model=lambda *args: rows):
        assert solve(None, None, (), np.zeros(3), None, None, True)["reason"] == "rank deficient"
