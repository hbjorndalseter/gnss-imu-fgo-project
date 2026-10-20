"""Analytic motion oracle and reference-comparison coverage/quality accounting."""

from types import SimpleNamespace

import numpy as np
import pytest

from gnss_imu_fgo.evaluation.reference_comparison import compare, imu_check, summarize


def test_simultaneous_turning_acceleration_converges_to_closed_form():
    result = imu_check()
    assert result["pass"]
    final = result["refinements"][-1]
    assert final["position_error_m"] < 0.002
    assert final["velocity_error_mps"] < 0.002
    # Vertical motion is initial velocity, with gravity cancelled by specific force.
    assert result["expected_position_m"][2] == pytest.approx(0.4)
    assert result["expected_velocity_mps"][2] == pytest.approx(0.2)


def test_reference_cannot_drop_or_duplicate_frozen_epochs():
    windows = [{"source_indices": [80, 81]}]
    for solutions in ([{"epoch": "80"}], [{"epoch": "80"}, {"epoch": "80"}]):
        with pytest.raises(ValueError, match="coverage/uniqueness"):
            compare(None, None, windows, [], solutions)


def test_reference_requires_exact_frozen_epoch_alignment():
    windows = [{"source_indices": [80], "start_gps_s": 604900.0}]
    decoder = SimpleNamespace(obslist={80: SimpleNamespace(t=604901.0)})
    provider = SimpleNamespace(absolute=lambda t: t)
    with pytest.raises(ValueError, match="epoch times"):
        compare(provider, decoder, windows, [], [{"epoch": "80", "sow": "100.0"}])


def test_native_rejection_does_not_become_failed_numerical_solution_or_accuracy():
    row = {
        "masks_equal": True,
        "measurements": [],
        "active_position": {"converged": True},
        "active_header_velocity": {"solved": True},
        "c_solution": {
            "controlled_solved": "1",
            "accepted": "0",
            "velocity_solved": "1",
            "reason": "chi-square error nv=8 vv=99 cs=10.8",
        },
        "controlled_position_delta_m": 0.0001,
        "native_weighted_position_delta_m": None,
        "header_velocity_delta_mps": 0.01,
        "c_inputs_current_rate_velocity_delta_mps": 0.01,
        "same_rate_model_input_velocity_delta_mps": 0.0001,
        "rate_equation_deltas_mps": [-0.002],
    }
    result = summarize([row])
    assert result["active_position_solves"] == result["c_controlled_position_solves"] == 1
    assert result["c_native_accepted"] == 0
    assert result["c_native_rejection_reasons"]["chi-square error"] == 1
    assert result["native_weighted_position_delta_m"]["count"] == 0
    assert result["native_weighted_position_delta_m"]["maximum"] is None
    assert np.isfinite(result["controlled_position_delta_m"]["maximum"])


def test_doppler_matches_exact_earth_rotation_geometric_oracle():
    from gnss_imu_fgo.evaluation.reference_comparison import exact_rotation_rate_check

    result = exact_rotation_rate_check()
    assert result["pass"]
    assert result["velocity_error_mps"] < 1e-4
    assert result["clock_rate_error_mps"] < 1e-4
