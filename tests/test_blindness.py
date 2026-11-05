"""Diagnostic F (D40) helpers: definitions and the declared reading."""

import numpy as np
import pytest

from gnss_imu_fgo.evaluation.blindness import (
    compare,
    efolding_lag,
    position_need,
    reading,
    remove_system_median,
    series_statistics,
    stretch_of,
)


def test_system_median_is_removed_per_system():
    out = remove_system_median({"G01": 10.0, "G02": 12.0, "G03": 20.0, "E01": -3.0, "C01": 7.0})
    assert out["G01"] == pytest.approx(-2.0) and out["G03"] == pytest.approx(8.0)
    assert out["E01"] == 0.0 and out["C01"] == 0.0  # single satellite: absorbed entirely


def test_efolding_lag_and_window_limit():
    assert efolding_lag([0.9, 0.5, 0.3]) == 3  # 0.5 > 1/e = 0.368
    assert efolding_lag([0.9, 0.8]) is None


def test_compare_handles_correlation_beyond_the_window():
    true = {"rms": 2.0, "efolding_lag": None}
    assert compare({"rms": 1.8, "efolding_lag": 12}, true)["efolding_ratio_is_upper_bound"]
    assert compare({"rms": 1.8, "efolding_lag": 12}, true)["blind"]  # 12/60 = 0.2 <= 0.5
    c = compare({"rms": 1.8, "efolding_lag": None}, true)
    assert c["efolding_ratio"] is None and not c["blind"]  # ratio 0.9, no shorter memory
    assert compare({"rms": 1.0, "efolding_lag": 30}, {"rms": 2.0, "efolding_lag": 40})["blind"]


def test_reading_requires_a_larger_effect_in_the_canyons():
    def row(r, t):
        return {
            "rms_ratio": r,
            "efolding_ratio": t,
            "blind": r <= 0.7 or (t is not None and t <= 0.5),
        }

    assert reading({"all": row(0.6, 0.8), "canyon": row(0.5, 0.8), "open": row(0.8, 0.8)})[
        "blindness_supported"
    ]
    r = reading({"all": row(0.6, 0.8), "canyon": row(0.9, 0.9), "open": row(0.5, 0.6)})
    assert r["blind_overall"] and not r["effect_larger_in_canyon"] and not r["blindness_supported"]


def test_stretches_follow_d34():
    assert stretch_of(50) == "canyon" and stretch_of(450) == "canyon"
    assert stretch_of(100) == "open" and stretch_of(300) == "open"


def test_smoother_like_residuals_are_detected_as_blind():
    rng = np.random.default_rng(3)
    rows = []
    for s in range(8):
        x = np.zeros(400)
        for t in range(1, 400):
            x[t] = 0.97 * x[t - 1] + np.sqrt(1 - 0.97**2) * rng.normal()
        slow = np.convolve(x, np.ones(31) / 31, mode="same")  # the part a smoother absorbs
        for t in range(400):
            rows.append(
                {"satellite": f"G{s:02d}", "epoch": t, "post": x[t] - slow[t], "true": x[t]}
            )
    post, true = series_statistics(rows, "post"), series_statistics(rows, "true")
    c = compare(post, true)
    assert c["rms_ratio"] < 0.7
    assert c["efolding_lag_post"] < c["efolding_lag_true"]
    assert c["blind"]


def test_series_statistics_splits_tracks_at_stretch_boundaries():
    rows = [{"satellite": "G01", "epoch": t, "v": 1.0} for t in range(10)]
    mask = [t < 4 or t >= 6 for t in range(10)]
    stats = series_statistics(rows, "v", mask, max_lag=3)
    assert stats["codes"] == 8
    assert stats["pairs"][0] == 3 + 3  # no pair across the removed epochs 4-5


def test_position_need_ratio():
    frame = np.eye(3)
    epochs = [{"imu_position_enu_m": [3.0, 4.0, 0.0]}, {"imu_position_enu_m": [0.0, 0.0, 0.0]}]
    truth = [np.zeros(3), None]
    covs = {"m": [np.diag([4.0, 4.0, 1.0]).tolist()] * 2}
    out = position_need(
        epochs, covs, truth, np.zeros(3), frame, np.array([50.0, 51.0]), [True, True]
    )
    assert out["all"]["epochs"] == 1
    assert out["all"]["rmse_per_axis_m"] == pytest.approx(np.sqrt(12.5))
    assert out["canyon"]["m"]["needed_inflation"] == pytest.approx(np.sqrt(12.5) / 2)
