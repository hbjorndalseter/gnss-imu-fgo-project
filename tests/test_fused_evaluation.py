"""Reference interpolation never extrapolates or invents covariance."""

import numpy as np
import pandas as pd
import pytest

from gnss_imu_fgo.evaluation.fused import (
    enu_frame,
    error_metrics,
    evaluate_fused,
    interpolate_reference,
)


def truth_fixture():
    return pd.DataFrame(
        {
            "gps_week": [0.0, 0.0, 0.0],
            "gps_sow": [10.0, 11.0, 13.0],
            "longitude_deg": [0.0, 0.0, 0.0],
            "latitude_deg": [0.0, 0.0, 0.0],
            "height_m": [0.0, 2.0, 6.0],
            "quality": [1.0, 2.0, 3.0],
        }
    )


def test_bounded_interpolation_quality_and_exact_endpoint():
    rows = interpolate_reference(
        truth_fixture(), [9.0, 10.0, 10.5, 12.0, 13.0, 14.0], max_gap_s=1.1
    )
    assert [r["reason"] for r in rows] == [
        "outside_truth_support",
        "matched",
        "matched",
        "truth_gap",
        "matched",
        "outside_truth_support",
    ]
    np.testing.assert_allclose(rows[2]["ecef_m"], [6378138.0, 0.0, 0.0], atol=1e-7)
    assert rows[2]["quality"] == 2 and rows[4]["quality"] == 3


def test_metrics_axes_common_epochs_and_missing_truth():
    rotation = enu_frame([6378137.0, 0.0, 0.0])
    np.testing.assert_allclose(rotation.T @ rotation, np.eye(3), atol=1e-12)
    metrics = error_metrics([[3.0, 4.0, 12.0]])
    assert metrics["horizontal_m"]["rmse"] == 5.0
    assert metrics["three_d_m"]["rmse"] == 13.0
    assert metrics["vertical_abs_m"]["rmse"] == 12.0
    epochs = [{"gps_s": t, "antenna_ecef_m": [6378137.0, 3.0, 4.0]} for t in [10.0, 10.5, 14.0]]
    initial = [
        {"converged": c, "antenna_ecef_m": [6378137.0, 0.0, 0.0]} for c in [True, False, True]
    ]
    result = evaluate_fused(
        epochs,
        initial,
        truth_fixture(),
        rotation,
        max_gap_s=1.1,
        reference_policy="unresolved raw export point",
    )
    assert result["matched_truth_epochs"] == 2
    assert result["common_epoch_fused"]["epochs"] == result["common_epoch_gnss"]["epochs"] == 1
    assert set(result["fused_by_quality"]) == {"1", "2"}
    assert result["truth_match_fraction"] == pytest.approx(2 / 3)
    assert error_metrics([])["horizontal_m"] is None
    with pytest.raises(ValueError):
        error_metrics([[np.nan, 0.0, 0.0]])
