"""Analytic motion, bias process, gaps and runtime GNSS/IMU graph checks."""

import runpy
from dataclasses import replace
from pathlib import Path

import gtsam
import numpy as np
import pytest

from gnss_imu_fgo.estimation.fusion import ImuSample, bias_walk_sigmas, preintegrate, solve_batch

SCENARIO = runpy.run_path(str(Path(__file__).parents[1] / "tools/synthetic_fusion.py"))


def test_acceleration_known_sensor_bias_and_code_outage():
    result = SCENARIO["scenario"]()
    assert result["max_position_error_m"] < 0.001
    assert result["max_velocity_error_mps"] < 0.001
    assert result["max_bias_error"] < 1e-5
    assert result["final_cost"] < result["initial_cost"] * 1e-5
    assert not result["iteration_limit_reached"]
    assert result["epochs"][2]["clock_m"] is None
    assert result["epochs"][2]["code_residuals_m"] == {}
    for epoch in result["epochs"]:
        assert np.min(np.linalg.eigvalsh(epoch["imu_position_covariance_enu_m2"])) > 0


def test_turning_body_frame_and_measured_bias_compensation():
    policy = SCENARIO["settings"]()
    bias = gtsam.imuBias.ConstantBias(
        np.array([0.02, -0.01, 0.03]), np.array([0.001, -0.002, 0.003])
    )
    samples = [
        ImuSample(
            0.01,
            np.array([0.0, 0.0, 9.81]) + bias.accelerometer(),
            np.array([0.0, 0.0, 0.3]) + bias.gyroscope(),
        )
    ] * 100
    pim = preintegrate(samples, 1.0, bias, policy)
    state = pim.predict(gtsam.NavState(gtsam.Pose3(), np.array([2.0, 0.0, 0.0])), bias)
    np.testing.assert_allclose(state.position(), [2.0, 0.0, 0.0], atol=1e-8)
    np.testing.assert_allclose(state.velocity(), [2.0, 0.0, 0.0], atol=1e-8)
    np.testing.assert_allclose(state.attitude().matrix(), gtsam.Rot3.Yaw(0.3).matrix(), atol=1e-10)


def test_bias_random_walk_variance_scales_with_elapsed_time():
    density = np.array([0.001] * 3 + [0.0001] * 3)
    np.testing.assert_allclose(
        bias_walk_sigmas(density, 4.0) ** 2, 4.0 * bias_walk_sigmas(density, 1.0) ** 2
    )
    # Check GTSAM factor whitening, including accel/gyro ordering.
    keys = [gtsam.symbol("b", i) for i in range(2)]
    increment = density * 2.0
    values = gtsam.Values()
    values.insert(keys[0], gtsam.imuBias.ConstantBias())
    values.insert(keys[1], gtsam.imuBias.ConstantBias(increment[:3], increment[3:]))
    factor = gtsam.BetweenFactorConstantBias(
        *keys,
        gtsam.imuBias.ConstantBias(),
        gtsam.noiseModel.Diagonal.Sigmas(bias_walk_sigmas(density, 4.0)),
    )
    assert factor.error(values) == pytest.approx(3.0)  # six unit whitened residuals / 2


def test_rejects_imu_gaps_missing_coverage_and_invalid_settings():
    policy = SCENARIO["settings"]()
    bias = gtsam.imuBias.ConstantBias()
    for samples in (
        [],
        [ImuSample(0.5, np.zeros(3), np.zeros(3))],
        [ImuSample(0.01, np.array([np.nan, 0.0, 0.0]), np.zeros(3))],
    ):
        with pytest.raises(ValueError):
            preintegrate(samples, 1.0, bias, policy)
    with pytest.raises(ValueError):
        replace(policy, bias_walk_density=np.zeros(6))


def test_code_factor_jacobian_includes_lever_earth_rotation_and_atmosphere():
    from gnss_imu_fgo.estimation.fusion import Epoch, Frame, code_factor
    from gnss_imu_fgo.gnss.code_measurement import OMEGA_E, C, GpsCode

    frame = Frame(np.array([6378137.0, 0.0, 0.0]), np.eye(3), np.array([0.3, 0.8, -0.2]))
    pose = gtsam.Pose3(gtsam.Rot3.Ypr(0.2, 0.1, -0.05), np.array([2.0, 3.0, 1.0]))
    sat = np.array([2e7, 1e7, 2e7])
    stamp = 1305254000.0
    record = GpsCode(
        "G01",
        stamp,
        stamp - 0.08,
        stamp - 1000.0,
        2.4e7,
        35.0,
        tuple(sat),
        1e-5,
        2e-9,
        2.4,
        0,
        3.0,
        4.0,
        0.7,
        "synthetic",
    )
    epoch = Epoch(stamp, lambda p: [replace(record, troposphere_m=4.0 + p[0] * 1e-4)])
    keys = [gtsam.symbol("x", 0), gtsam.symbol("c", 0)]
    factor = code_factor(epoch, "G01", *keys, frame, 25.0)
    values = gtsam.Values()
    values.insert(keys[0], pose)
    values.insert(keys[1], 40.0)
    linear = factor.linearize(values)
    jacobian = linear.getA()
    antenna = frame.antenna(pose)
    gradient = (antenna - sat) / np.linalg.norm(antenna - sat)
    gradient += OMEGA_E / C * np.array([-sat[1], sat[0], 0.0]) + np.array([1e-4, 0.0, 0.0])
    x, y, z = frame.lever_imu_to_antenna_body_m
    skew = np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])
    analytic = gradient @ pose.rotation().matrix() @ np.column_stack((-skew, np.eye(3)))
    np.testing.assert_allclose(jacobian[0, :6] * 5.0, analytic, atol=3e-5, rtol=0)
    assert jacobian[0, 6] * 5.0 == pytest.approx(1.0)
    missing = code_factor(Epoch(stamp, lambda p: []), "G01", *keys, frame, 25.0)
    with pytest.raises(ValueError, match="disappeared"):
        missing.error(values)


def test_larger_code_noise_increases_marginal_uncertainty():
    precise, loose = SCENARIO["scenario"](), SCENARIO["scenario"](sigma_scale=2.0)
    trace = lambda r: np.trace(r["epochs"][-1]["imu_position_covariance_enu_m2"])
    assert trace(loose) > trace(precise)


@pytest.mark.parametrize("failure_stage", ["construction", "extraction"])
def test_full_rank_qr_fallback_preserves_solution_and_covariance(monkeypatch, failure_stage):
    baseline = SCENARIO["scenario"]()

    class BrokenMarginals:
        def marginalCovariance(self, key):
            raise RuntimeError("Indeterminate linear system")

    def broken(*args):
        if failure_stage == "construction":
            raise RuntimeError("Indeterminate linear system")
        return BrokenMarginals()

    monkeypatch.setattr(gtsam, "Marginals", broken)
    fallback = SCENARIO["scenario"]()
    assert fallback["covariance_diagnostics"]["method"] == "dense_qr_after_gtsam_indeterminate"
    assert fallback["final_cost"] == baseline["final_cost"]
    for a, b in zip(baseline["epochs"], fallback["epochs"], strict=True):
        assert a["antenna_ecef_m"] == b["antenna_ecef_m"]
        np.testing.assert_allclose(
            a["imu_position_covariance_enu_m2"],
            b["imu_position_covariance_enu_m2"],
            rtol=1e-6,
            atol=1e-10,
        )


def test_unrelated_marginal_failure_propagates(monkeypatch):
    def unrelated(*args):
        raise RuntimeError("unrelated library failure")

    monkeypatch.setattr(gtsam, "Marginals", unrelated)
    with pytest.raises(RuntimeError, match="unrelated library failure"):
        SCENARIO["scenario"]()


def test_optional_marginals_keep_solution_and_record_failure(monkeypatch):
    epochs, intervals, seeds, frame, policy, *_ = SCENARIO["build_scenario"](outage=True)
    reference = solve_batch(epochs, intervals, seeds, frame, policy, seed_provenance="synthetic")

    def indeterminate(*args):
        raise RuntimeError("covariance recovery failed")

    monkeypatch.setattr(gtsam, "Marginals", indeterminate)
    with pytest.raises(RuntimeError, match="Marginal covariance calculation failed"):
        solve_batch(epochs, intervals, seeds, frame, policy, seed_provenance="synthetic")
    report = solve_batch(
        epochs,
        intervals,
        seeds,
        frame,
        policy,
        seed_provenance="synthetic",
        require_marginals=False,
    )
    assert report["covariance_diagnostics"]["method"] == "failed"
    assert all(e["imu_position_covariance_enu_m2"] is None for e in report["epochs"])
    for a, b in zip(report["epochs"], reference["epochs"], strict=True):
        assert a["imu_position_enu_m"] == b["imu_position_enu_m"]
