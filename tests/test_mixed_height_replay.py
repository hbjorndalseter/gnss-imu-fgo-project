"""Independent two-clock algebra and translation invariance without fitting."""

import runpy
from pathlib import Path

import gtsam
import numpy as np
import pytest

M = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "experiments/completed/height_diagnosis/mixed_replay.py")
)


def fixture():
    values = gtsam.Values()
    values.insert(gtsam.symbol("x", 0), gtsam.Pose3())
    values.insert(gtsam.symbol("v", 0), np.zeros(3))
    values.insert(gtsam.symbol("c", 0), 3.0)
    values.insert(gtsam.symbol("g", 0), 7.0)
    factors = []
    for family, rows in [
        ("gps_code", [(1.0, 2.0), (3.0, 6.0)]),
        ("galileo_code", [(2.0, 8.0), (6.0, 12.0)]),
    ]:
        for gain, measurement in rows:

            def error(this, v, jacobians, gain=gain, measurement=measurement, family=family):
                prediction = gain * v.atPose3(gtsam.symbol("x", 0)).z() + v.atDouble(
                    gtsam.symbol("c", 0)
                )
                if family == "galileo_code":
                    prediction += v.atDouble(gtsam.symbol("g", 0))
                return np.array([prediction - measurement])

            keys = [gtsam.symbol("x", 0), gtsam.symbol("c", 0)]
            if family == "galileo_code":
                keys.append(gtsam.symbol("g", 0))
            factors.append(
                (family, 0, gtsam.CustomFactor(gtsam.noiseModel.Isotropic.Sigma(1, 1), keys, error))
            )
    return factors, values


def test_two_clock_profile_has_independent_zero_means_and_known_curvature(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("No optimizer permitted")

    monkeypatch.setattr(gtsam, "LevenbergMarquardtOptimizer", forbidden)
    factors, values = fixture()
    result = M["diagnose"](factors, values, [0.0], -10.0)
    fixed = result["modes"]["fixed_clocks"]["finite_differences"][0]["families"]
    profiled = result["modes"]["profiled"]["finite_differences"][0]["families"]
    # Sum of gain squares versus sum of centered gain squares, unit sigma.
    for family, raw, conditional in [("gps_code", 10, 2), ("galileo_code", 40, 8)]:
        assert fixed[family]["curvature_per_m2"] == pytest.approx(raw)
        assert profiled[family]["curvature_per_m2"] == pytest.approx(conditional)
    shifted = M["H"]["vertical_mode"](values, [0.0], -10.0, drift=False)
    out = M["profile"](factors, shifted)
    for family in ("gps_code", "galileo_code"):
        assert np.mean(
            [f.unwhitenedError(out)[0] for name, _, f in factors if name == family]
        ) == pytest.approx(0)
    assert out.atDouble(gtsam.symbol("c", 0)) == pytest.approx(24.0)
    # Galileo total clock=50; offset=50-24=26, not an independent subtraction from g.
    assert out.atDouble(gtsam.symbol("g", 0)) == pytest.approx(26.0)


def test_translation_preserves_velocity_and_original_values():
    _, values = fixture()
    shifted = M["H"]["vertical_mode"](values, [0.0], -10.0, drift=False)
    assert values.atPose3(gtsam.symbol("x", 0)).z() == 0
    assert shifted.atPose3(gtsam.symbol("x", 0)).z() == -10
    np.testing.assert_array_equal(shifted.atVector(gtsam.symbol("v", 0)), np.zeros(3))
