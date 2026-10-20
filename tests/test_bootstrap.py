"""Independent known-motion observations, derivative and failure checks."""

from dataclasses import replace

import numpy as np
import pytest

from gnss_imu_fgo.estimation.bootstrap import (
    BootstrapEpoch,
    BootstrapPolicy,
    RateObservation,
    linearize,
    solve_bootstrap,
)
from gnss_imu_fgo.gnss.code_measurement import OMEGA_E, C, GpsCode


def scenario(n=3, satellites=7):
    origin = np.array([-2.4e6, 5.4e6, 2.4e6])
    rng = np.random.default_rng(333)
    directions = rng.normal(size=(satellites, 3))
    directions /= np.linalg.norm(directions, axis=1)[:, None]
    base = origin + directions * 2.1e7
    vs = rng.normal(size=(satellites, 3)) * 1000
    v0, a = np.array([10.0, 3.0, 0.2]), np.array([0.3, -0.2, 0.05])
    epochs, truth = [], []
    for i in range(n):
        p = origin + v0 * i + 0.5 * a * i * i
        velocity = v0 + a * i
        clock, clock_rate = 40 + 3 * i, 3.0
        truth.append(np.r_[p, velocity, clock, clock_rate])
        records, rates = [], []
        for j in range(satellites):
            s = base[j] + vs[j] * i
            sat = f"G{j + 1:02}"
            delay, drift = 1e-5 + j * 1e-7, 2e-11 * j
            travel = np.linalg.norm(s - p)
            rotation = OMEGA_E / C * (s[0] * p[1] - s[1] * p[0])
            # Independent observable equations, no evaluate_code-generated data.
            raw = travel + rotation + clock - C * delay + 2 + 3 + C * 2e-9
            records.append(
                GpsCode(
                    sat,
                    1305254000.0 + i,
                    1305253999.92 + i,
                    1305253000.0,
                    raw,
                    40.0,
                    tuple(s),
                    delay,
                    2e-9,
                    2.4,
                    0,
                    2.0,
                    3.0,
                    0.7,
                    "analytic fixture",
                )
            )
            los = (s - p) / travel
            rate = (
                (vs[j] - velocity) @ los
                + OMEGA_E
                / C
                * (vs[j, 0] * p[1] + s[0] * velocity[1] - vs[j, 1] * p[0] - s[1] * velocity[0])
                + clock_rate
                - C * drift
            )
            rates.append(RateObservation(sat, s, vs[j], drift, rate))

        def records_at(position, records=tuple(records), p=p):
            # Test refreshed, position-dependent atmosphere as well as geometry.
            correction = np.array([1e-4, -2e-4, 3e-4]) @ (position - p)
            return [replace(r, troposphere_m=3.0 + correction) for r in records]

        epochs.append(
            BootstrapEpoch(
                1305254000.0 + i, records_at, tuple(r.satellite for r in records), tuple(rates)
            )
        )
    truth = np.array(truth)
    initial = truth + np.tile([50, -30, 20, 3, -2, 1, 10, 2], (n, 1)) * np.arange(1, n + 1)[:, None]
    return epochs, truth, initial


def policy():
    return BootstrapPolicy(10.0, 1.0, 1.0, 1e8)


def test_joint_position_velocity_clock_recovery_with_acceleration():
    epochs, truth, initial = scenario()
    result = solve_bootstrap(epochs, initial, policy())
    assert result["solved"], result["reason"]
    np.testing.assert_allclose(result["states"], truth, atol=1e-3, rtol=0)
    assert result["final_cost"] < result["initial_cost"] * 1e-10
    assert result["rank"] == 24
    assert not result["quality_accepted"]
    assert result["residual_counts"] == {"code": 21, "rate": 21, "motion": 6}


def test_rate_and_motion_jacobians_match_independent_differences():
    epochs, truth, _ = scenario()
    residual, jac, _ = linearize(epochs, truth, policy())
    for column in (0, 1, 2, 3, 4, 5, 6, 7, 8, 11, 23):
        h = 0.1 if column % 8 < 3 else 0.01
        delta = np.zeros_like(truth)
        delta.flat[column] = h
        plus = linearize(epochs, truth + delta, policy(), derivatives=False)[0]
        minus = linearize(epochs, truth - delta, policy(), derivatives=False)[0]
        np.testing.assert_allclose(jac[:, column], (plus - minus) / (2 * h), atol=1e-6, rtol=0)
    assert np.linalg.norm(residual) < 1e-7


def test_three_satellites_never_gain_an_initial_fix_from_motion_assumption():
    epochs, _, initial = scenario(satellites=3)
    result = solve_bootstrap(epochs, initial, policy())
    assert not result["solved"]
    assert result["reason"] == "insufficient_initial_code_geometry"


def test_four_satellite_redundancy_is_reported_even_with_temporal_constraints():
    epochs, _, initial = scenario(satellites=4)
    result = solve_bootstrap(epochs, initial, policy())
    assert result["per_epoch_code_dof"] == [0, 0, 0]
    assert result["per_epoch_rate_dof"] == [0, 0, 0]
    assert not result["quality_accepted"]


def test_unusable_frozen_admission_aborts_instead_of_silent_satellite_deletion():
    epochs, truth, _ = scenario()
    original = epochs[0].records_at
    epochs[0] = replace(epochs[0], records_at=lambda p: [replace(r, health=1) for r in original(p)])
    with pytest.raises(ValueError, match="became unusable"):
        solve_bootstrap(epochs, truth, policy())


def test_unbound_rate_or_duplicate_admissions_rejected():
    epochs, _, initial = scenario()
    epochs[0] = replace(epochs[0], rates=epochs[0].rates + (epochs[0].rates[0],))
    with pytest.raises(ValueError, match="Duplicate or unbound"):
        solve_bootstrap(epochs, initial, policy())


def test_nonincreasing_time_and_invalid_policy_rejected():
    epochs, _, initial = scenario()
    epochs[1] = replace(epochs[1], gps_s=epochs[0].gps_s)
    with pytest.raises(ValueError, match="increasing"):
        solve_bootstrap(epochs, initial, policy())
    with pytest.raises(ValueError, match="finite positive"):
        BootstrapPolicy(10.0, 0.0, 1.0, 1e8)


def saved_seed_fixture():
    from gnss_imu_fgo.gnss.provider import PIN

    sources = {
        k: "bound-source"
        for k in ("gnss/load.py", "gnss/code_measurement.py", "estimation/initialize.py")
    }
    hashes = {"plan": "compact-plan", "observations": "raw-obs", "navigation": "raw-nav"}
    metadata = {
        "complete": True,
        "truth_used": False,
        "seed_changed": False,
        "component_revision": PIN,
        "input_sha256": hashes,
        "source_sha256": sources,
    }
    review = {**metadata, "epochs_sha256": "bound-detail"}
    detail = {**metadata, "epochs": [{"source_index": i, "gps_s": 100.0 + i} for i in range(2)]}
    windows = [{"source_indices": [0, 1], "start_gps_s": 100.0}]
    return review, detail, hashes, windows, sources


def test_seed_binding_uses_original_compact_plan_and_exact_detail_bytes():
    from gnss_imu_fgo.evaluation.bootstrap import validate_seeds

    review, detail, hashes, windows, sources = saved_seed_fixture()
    assert set(validate_seeds(review, detail, "bound-detail", hashes, windows, sources)) == {0, 1}
    with pytest.raises(ValueError, match="detail hash"):
        validate_seeds(review, detail, "changed-detail", hashes, windows, sources)
    with pytest.raises(ValueError, match="scope/input"):
        validate_seeds(
            review, detail, "bound-detail", {**hashes, "plan": "different-plan"}, windows, sources
        )


def test_seed_binding_rejects_missing_epoch_or_changed_model():
    from gnss_imu_fgo.evaluation.bootstrap import validate_seeds

    review, detail, hashes, windows, sources = saved_seed_fixture()
    detail["epochs"].pop()
    with pytest.raises(ValueError, match="every frozen epoch"):
        validate_seeds(review, detail, "bound-detail", hashes, windows, sources)
    review, detail, hashes, windows, sources = saved_seed_fixture()
    with pytest.raises(ValueError, match="model changed"):
        validate_seeds(
            review, detail, "bound-detail", hashes, windows, {**sources, "gnss/load.py": "changed"}
        )


def test_seed_binding_rejects_truth_initialization_or_shifted_time():
    from gnss_imu_fgo.evaluation.bootstrap import validate_seeds

    review, detail, hashes, windows, sources = saved_seed_fixture()
    detail["truth_used"] = True
    with pytest.raises(ValueError, match="scope/input"):
        validate_seeds(review, detail, "bound-detail", hashes, windows, sources)
    detail["truth_used"] = False
    detail["epochs"][1]["gps_s"] += 1.0
    with pytest.raises(ValueError, match="time/index"):
        validate_seeds(review, detail, "bound-detail", hashes, windows, sources)


def test_postfit_comparison_uses_equal_support_and_retains_failed_cases():
    from gnss_imu_fgo.evaluation.bootstrap_reference import compare_window

    state = np.array(
        [
            [6.4e6, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0],
            [6.4e6 + 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0],
        ]
    )
    window = {
        "id": "window_0000",
        "source_indices": [0, 1],
        "cases": [
            {
                "motion_sigma_m": 1.0,
                "solved": True,
                "reason": "converged",
                "primary": {"states": state.tolist()},
            },
            {"motion_sigma_m": 10.0, "solved": False, "reason": "rank_deficient"},
        ],
    }
    entries = {
        i: {
            "gps_s": float(i),
            "position_fix": {
                "converged": True,
                "antenna_ecef_m": state[i, :3] + np.array([2.0, 0.0, 0.0]),
            },
        }
        for i in range(2)
    }
    refs = [
        {"ecef_m": state[0, :3] - np.array([1.0, 0.0, 0.0]), "reason": "matched", "quality": 2},
        {"ecef_m": None, "reason": "truth_gap", "quality": None},
    ]
    result = compare_window(window, entries, refs, np.eye(3))
    solved, failed = result["cases"]
    assert (
        solved["position_discrepancy"]["epochs"]
        == solved["saved_code_position_discrepancy"]["epochs"]
        == 1
    )
    assert solved["position_discrepancy"]["horizontal_m"]["rmse"] == pytest.approx(1.0)
    assert solved["saved_code_position_discrepancy"]["horizontal_m"]["rmse"] == pytest.approx(3.0)
    assert solved["matched_reference_epochs"] == failed["matched_reference_epochs"] == 1
    assert failed["fit_epochs"] == 0
    assert failed["selected_epochs"] == 2
    assert "reference_endpoint_average_enu_mps" not in solved
