"""Stage C classical code weighting: goGPS factor, model dispatch, direct variances."""

from itertools import pairwise
from types import SimpleNamespace

import numpy as np
import pytest
from test_runtime_fusion import SCENARIO

from gnss_imu_fgo.estimation.fusion import solve_batch
from gnss_imu_fgo.gnss.quality import gogps_multiplier, shape_multiplier

EL30 = np.deg2rad(30.0)


def test_gogps_factor_endpoints_and_monotonicity():
    s = np.sin(EL30) ** 2
    assert gogps_multiplier(50.0, EL30) == 1.0
    assert gogps_multiplier(49.999, EL30) == pytest.approx(1 / s, rel=1e-3)
    assert gogps_multiplier(10.0, EL30) == pytest.approx(30 / s)
    values = [gogps_multiplier(c, EL30) for c in (15, 25, 35, 45)]
    assert all(a > b for a, b in pairwise(values))
    assert gogps_multiplier(35.0, np.deg2rad(15)) > gogps_multiplier(35.0, np.deg2rad(60))
    with pytest.raises(ValueError):
        gogps_multiplier(35.0, 0.0)


def test_shape_multiplier_models_and_missing_cn0_fallback():
    rec = SimpleNamespace(elevation_rad=EL30, cn0_dbhz=35.0)
    assert shape_multiplier(rec, "uniform") == (1.0, None)
    assert shape_multiplier(rec, "elevation")[0] == pytest.approx(4.0)
    assert shape_multiplier(rec, "cn0", {"threshold_dbhz": 40})[0] == pytest.approx(10**0.5)
    assert shape_multiplier(rec, "cn0", {"threshold_dbhz": 30})[0] == 1.0
    assert shape_multiplier(rec, "gogps")[0] == pytest.approx(gogps_multiplier(35.0, EL30))
    missing = SimpleNamespace(elevation_rad=EL30, cn0_dbhz=None)
    assert shape_multiplier(missing, "gogps") == (pytest.approx(4.0), "missing_cn0_elevation_only")
    with pytest.raises(ValueError):
        shape_multiplier(rec, "learned")


def _scenario():
    epochs, intervals, seeds, frame, settings, *_ = SCENARIO["build_scenario"]()
    support = [
        [r.satellite for r in e.records_at(frame.antenna(s.pose))]
        for e, s in zip(epochs, seeds, strict=True)
    ]
    return epochs, intervals, seeds, frame, settings, support


def test_direct_uniform_variances_reproduce_default_solution():
    epochs, intervals, seeds, frame, settings, support = _scenario()
    default = solve_batch(epochs, intervals, seeds, frame, settings, seed_provenance="synthetic")
    maps = [{sat: settings.code_variance_m2 for sat in sats} for sats in support]
    direct = solve_batch(
        epochs,
        intervals,
        seeds,
        frame,
        settings,
        seed_provenance="synthetic",
        code_variances_m2=maps,
    )
    assert direct["final_cost"] == pytest.approx(default["final_cost"])
    for a, b in zip(direct["epochs"], default["epochs"], strict=True):
        assert np.allclose(a["imu_position_enu_m"], b["imu_position_enu_m"])
    assert direct["code_noise_schema"] == 1 and len(direct["code_variances_m2"]) == len(epochs)


def test_direct_variances_change_the_objective_and_must_cover_admission():
    epochs, intervals, seeds, frame, settings, support = _scenario()
    default = solve_batch(epochs, intervals, seeds, frame, settings, seed_provenance="synthetic")
    maps = [{sat: 4 * settings.code_variance_m2 for sat in sats} for sats in support]
    scaled = solve_batch(
        epochs,
        intervals,
        seeds,
        frame,
        settings,
        seed_provenance="synthetic",
        code_variances_m2=maps,
    )
    assert scaled["initial_cost"] < default["initial_cost"]
    incomplete = [dict(list(m.items())[1:]) if m else m for m in maps]
    with pytest.raises(ValueError):
        solve_batch(
            epochs,
            intervals,
            seeds,
            frame,
            settings,
            seed_provenance="synthetic",
            code_variances_m2=incomplete,
        )


def test_robust_code_loss_options():
    epochs, intervals, seeds, frame, settings, _support = _scenario()
    default = solve_batch(epochs, intervals, seeds, frame, settings, seed_provenance="synthetic")
    for loss in (("huber", 1.345), ("cauchy", 2.3849)):
        out = solve_batch(
            epochs,
            intervals,
            seeds,
            frame,
            settings,
            seed_provenance="synthetic",
            code_loss=loss,
        )
        assert out["code_loss"]["type"] == loss[0]
        # Noise-free synthetic data: robust losses must reach the same solution.
        for a, b in zip(out["epochs"], default["epochs"], strict=True):
            assert np.allclose(a["imu_position_enu_m"], b["imu_position_enu_m"], atol=1e-3)
    with pytest.raises(ValueError):
        solve_batch(
            epochs,
            intervals,
            seeds,
            frame,
            settings,
            seed_provenance="synthetic",
            code_loss=("tukey", 4.685),
        )
