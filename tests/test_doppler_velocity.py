"""Recover known motion from independently differenced synthetic observations."""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from gnss_imu_fgo.evaluation.doppler import L1_HZ, solve_epoch, solve_velocity
from gnss_imu_fgo.gnss.code_measurement import OMEGA_E, C


def synthetic(velocity, receiver_clock_rate, n=8):
    receiver = np.array([-2.4e6, 5.4e6, 2.4e6])
    rng = np.random.default_rng(761)
    directions = rng.normal(size=(n, 3))
    directions /= np.linalg.norm(directions, axis=1)[:, None]
    satellites = receiver + directions * 2.1e7
    velocities = rng.normal(size=(n, 3)) * 1800
    drift = np.linspace(-3e-11, 5e-11, n)

    def observed_range(t):
        s, r = satellites + velocities * t, receiver + np.asarray(velocity) * t
        geometric = np.linalg.norm(s - r, axis=1)
        sagnac = OMEGA_E / C * (s[:, 0] * r[1] - s[:, 1] * r[0])
        return geometric + sagnac + receiver_clock_rate * t - C * drift * t

    observed_rate = (observed_range(0.05) - observed_range(-0.05)) / 0.1
    return receiver, satellites, velocities, drift, -observed_rate * L1_HZ / C


@pytest.mark.parametrize(
    "velocity,clock", [([0, 0, 0], 23), ([12, -7, 2], -140), ([-30, 20, -4], 0)]
)
def test_independent_known_motion_and_clock_recovery(velocity, clock):
    inputs = synthetic(velocity, clock)
    result = solve_velocity(*inputs, max_condition=1e6)
    assert result["solved"]
    np.testing.assert_allclose(result["velocity_ecef_mps"], velocity, atol=2e-6)
    assert result["receiver_clock_rate_mps"] == pytest.approx(clock, abs=2e-6)
    assert result["rank"] == 4
    assert result["residual_dof"] == 4
    assert result["residual_rms_mps"] < 2e-6


def test_zero_and_three_satellites_are_explicit_failures():
    for n in (0, 3):
        result = solve_velocity(*synthetic([0, 0, 0], 0, n=n), max_condition=1e6)
        assert not result["solved"]
        assert result["reason"] == "insufficient_satellites"
        assert result["velocity_ecef_mps"] is None


def test_rank_and_conditioning_are_separate_failures():
    r, s, vs, drift, d = synthetic([1, 2, 3], 40)
    s[:] = s[0]
    result = solve_velocity(r, s, vs, drift, d, max_condition=1e6)
    assert result["reason"] == "rank_deficient"
    result = solve_velocity(*synthetic([1, 2, 3], 40), max_condition=1.01)
    assert result["reason"] == "ill_conditioned"
    assert result["condition_number"] > 1.01
    assert result["velocity_ecef_mps"] is None


def test_four_satellite_fit_has_no_residual_redundancy():
    r, s, vs, drift, d = synthetic([1, 2, 3], 40, n=4)
    d[0] += 20
    result = solve_velocity(r, s, vs, drift, d, max_condition=1e6)
    assert result["solved"]
    assert result["residual_dof"] == 0
    assert result["residual_rms_mps"] < 1e-9
    assert np.linalg.norm(np.array(result["velocity_ecef_mps"]) - [1, 2, 3]) > 1


def test_redundant_fit_reports_residuals_and_clock_correction_matters():
    r, s, vs, drift, d = synthetic([1, 2, 3], 40)
    wrong = solve_velocity(r, s, vs, np.ones(8) * 1e-7, d, max_condition=1e6)
    assert abs(wrong["receiver_clock_rate_mps"] - 40) > 20
    d[0] += 20
    result = solve_velocity(r, s, vs, drift, d, max_condition=1e6)
    assert result["residual_rms_mps"] > 0.1
    assert len(result["residuals_mps"]) == 8


def test_nonfinite_and_invalid_policy_rejected():
    values = list(synthetic([0, 0, 0], 0))
    values[-1][0] = np.nan
    with pytest.raises(ValueError, match="Nonfinite"):
        solve_velocity(*values, max_condition=1e6)
    for limit in (1, 0, np.inf, np.nan):
        with pytest.raises(ValueError, match="max_condition"):
            solve_velocity(*synthetic([0, 0, 0], 0), max_condition=limit)


def test_epoch_rejections_do_not_become_zero_velocity():
    records = [SimpleNamespace(satellite=f"G{i + 1:02}") for i in range(3)]
    provider = SimpleNamespace(
        records=lambda obs, p: records,
        evaluate=lambda obs, p, clock: [
            SimpleNamespace(usable=True, reason="usable"),
            SimpleNamespace(usable=True, reason="usable"),
            SimpleNamespace(usable=False, reason="missing_code"),
        ],
    )
    result = solve_epoch(
        provider,
        SimpleNamespace(D=np.array([[0], [np.nan], [200]])),
        [6e6, 0, 0],
        max_condition=1e6,
    )
    assert result["reason"] == "insufficient_satellites"
    assert result["rejections"] == {"missing_or_nonfinite_doppler": 2, "missing_code": 1}
    assert result["velocity_ecef_mps"] is None


def test_epoch_provider_state_and_clock_units_recover_known_velocity():
    r, s, vs, drift, d = synthetic([5, -2, 3], 70)
    records = [
        SimpleNamespace(satellite=f"G{i + 1:02}", transmit_gps_s=10, receive_gps_s=10.07)
        for i in range(8)
    ]

    def state(t, eph):
        return np.r_[s[eph], vs[eph]], 1, 1e-5 + drift[eph] * t

    provider = SimpleNamespace(
        records=lambda obs, p: records,
        evaluate=lambda obs, p, clock: [SimpleNamespace(usable=True, reason="usable")] * 8,
        gn=SimpleNamespace(timeadd=lambda t, dt: t + dt),
        eph=SimpleNamespace(satpos=state),
        satellite_state=lambda obs, i: (10.0, i, state(10.0, i)[0], state(10.0, i)[2]),
        nav=None,
    )
    result = solve_epoch(
        provider, SimpleNamespace(D=d[:, None], t=10.07, sat=np.arange(1, 9)), r, max_condition=1e6
    )
    np.testing.assert_allclose(result["velocity_ecef_mps"], [5, -2, 3], atol=2e-6)
    assert result["receiver_clock_rate_mps"] == pytest.approx(70, abs=2e-6)
    assert result["used_satellites"] == [f"G{i + 1:02}" for i in range(8)]


def test_enu_rotation_preserves_velocity_norm():
    from gnss_imu_fgo.evaluation.fused import enu_frame

    solution = {"solved": True, "velocity_ecef_mps": [3, -4, 12]}
    result = runner_module().with_enu(solution, enu_frame([-2.4e6, 5.4e6, 2.4e6]))
    assert np.linalg.norm(result["velocity_enu_mps"]) == pytest.approx(13)


def runner_module():
    directory = Path(__file__).parents[1] / "experiments/completed/doppler_initialization"
    sys.path.insert(0, str(directory))
    try:
        spec = importlib.util.spec_from_file_location("doppler_runner", directory / "solve.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.pop(0)


def test_inventory_binding_rejects_smoke_changed_inputs_missing_and_duplicate_epochs():
    from gnss_imu_fgo.gnss.provider import PIN

    runner = runner_module()
    hashes = {"plan": "abc"}
    windows = [{"source_indices": [1, 2], "start_gps_s": 10, "end_gps_s": 11}]
    inventory = {
        "component_revision": PIN,
        "complete": True,
        "truth_used": False,
        "seed_changed": False,
        "input_sha256": hashes,
        "epochs": [{"source_index": 1, "gps_s": 10}, {"source_index": 2, "gps_s": 11}],
    }
    runner.validate_binding(inventory, hashes, windows, [1, 2])
    for change in (
        {"complete": False},
        {"truth_used": True},
        {"input_sha256": {}},
        {"epochs": inventory["epochs"][:1]},
        {"epochs": [inventory["epochs"][0]] * 2},
        {"epochs": [{"source_index": 1, "gps_s": 12}, inventory["epochs"][1]]},
    ):
        with pytest.raises(ValueError):
            runner.validate_binding({**inventory, **change}, hashes, windows, [1, 2])


def test_failed_windows_remain_in_summary():
    runner = runner_module()
    failure = {"solved": False, "reason": "position_insufficient_satellites"}
    rows = [
        {
            "source_index": 210,
            "primary": failure,
            "header_sensitivity": {"solved": False, "reason": "insufficient_satellites"},
        }
    ]
    summary = runner.summarize(rows)
    assert summary["epochs"] == 1
    assert summary["primary_status"] == {"position_insufficient_satellites": 1}
    assert summary["velocity_enu_range_mps"] is None
