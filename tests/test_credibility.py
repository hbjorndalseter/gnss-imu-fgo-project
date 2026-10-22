"""Check 3 scorer (D35): metrics on synthetic Gaussians with known calibration."""

import numpy as np
import pytest

from gnss_imu_fgo.evaluation.block_bootstrap import bootstrap_statistics
from gnss_imu_fgo.evaluation.credibility import (
    compare_runs,
    energy_score,
    frame_origin,
    gaussian_nll,
    nees,
    per_epoch,
    summarize,
)
from gnss_imu_fgo.evaluation.fused import enu_frame


def gaussian_errors(n=20000, sd=(3.0, 2.0), corr=0.4, seed=0):
    rng = np.random.default_rng(seed)
    cov = np.array([[sd[0] ** 2, corr * sd[0] * sd[1]], [corr * sd[0] * sd[1], sd[1] ** 2]])
    err = rng.multivariate_normal([0, 0], cov, n)
    return err, np.repeat(cov[None], n, axis=0)


def test_calibrated_gaussian_has_nominal_coverage_and_nees():
    err, cov = gaussian_errors()
    cols = per_epoch(err, cov)
    assert cols["in68"].mean() == pytest.approx(0.6827, abs=0.01)
    assert cols["in95"].mean() == pytest.approx(0.95, abs=0.005)
    assert cols["in99"].mean() == pytest.approx(0.99, abs=0.003)
    assert nees(err, cov).mean() == pytest.approx(2.0, abs=0.05)
    assert cols["east_in1"].mean() == pytest.approx(0.6827, abs=0.01)


def test_nll_is_proper_calibrated_beats_over_and_underconfident():
    err, cov = gaussian_errors()
    calibrated = gaussian_nll(err, cov).mean()
    assert calibrated < gaussian_nll(err, cov * 0.25).mean()  # overconfident
    assert calibrated < gaussian_nll(err, cov * 4.0).mean()  # underconfident
    # 2D standard normal: expected NLL = 1 + ln(2 pi)
    z = np.random.default_rng(1).standard_normal((20000, 2))
    unit = gaussian_nll(z, np.repeat(np.eye(2)[None], len(z), axis=0))
    assert unit.mean() == pytest.approx(1 + np.log(2 * np.pi), abs=0.03)


def test_energy_score_prefers_calibrated_and_matches_point_mass_limit():
    err, cov = gaussian_errors(n=400)
    calibrated = energy_score(err, cov, samples=400).mean()
    assert calibrated < energy_score(err, cov * 0.05, samples=400).mean()
    assert calibrated < energy_score(err, cov * 20.0, samples=400).mean()
    tiny = np.repeat((np.eye(2) * 1e-10)[None], 3, 0)
    y = np.array([[3.0, 4.0], [0.0, 0.0], [-6.0, 8.0]])
    assert energy_score(y, tiny, samples=50) == pytest.approx([5.0, 0.0, 10.0], abs=1e-3)


def test_overconfident_run_fails_t1_and_reports_direction():
    err, cov = gaussian_errors(n=656)
    times = np.arange(656.0)
    good = summarize(per_epoch(err, cov), times)
    bad = summarize(per_epoch(err, cov * 0.25), times)
    assert good["t1_calibrated"] and not bad["t1_calibrated"]
    assert bad["direction"] == "overconfident"
    assert len(good["intervals"]) == 2


def test_bootstrap_statistics_shares_draws_for_paired_differences():
    a = np.arange(120.0)
    out = bootstrap_statistics(
        {"a": a, "b": a + 1}, {"d": lambda d: d["a"].mean() - d["b"].mean()}, 30, draws=200
    )
    assert out["d"]["value"] == pytest.approx(-1.0)
    assert out["d"]["ci95"] == pytest.approx([-1.0, -1.0])
    assert out["d"]["share_below_zero"] == 1.0
    with pytest.raises(ValueError):
        bootstrap_statistics({"a": a, "b": a[:5]}, {}, 30)


def test_frame_origin_recovers_synthetic_origin():
    origin = np.array([-2418205.0, 5386040.0, 2405350.0])
    frame = enu_frame(origin)
    lever = np.array([0.0, 0.86, -0.31])
    rng = np.random.default_rng(2)
    epochs = []
    for _ in range(20):
        p = rng.normal(0, 500, 3)
        yaw = rng.uniform(-np.pi, np.pi)
        r = np.array([[np.cos(yaw), -np.sin(yaw), 0], [np.sin(yaw), np.cos(yaw), 0], [0, 0, 1]])
        ant = origin + frame @ (p + r @ lever)
        epochs.append({"imu_position_enu_m": p, "rotation_enu_body": r, "antenna_ecef_m": ant})
    found, _, spread = frame_origin(epochs, lever)
    assert np.allclose(found, origin, atol=1e-3) and spread < 1e-3


def test_compare_runs_detects_a_more_credible_method():
    err, cov = gaussian_errors(n=656, seed=4)
    times = np.arange(656.0)
    zeros = np.zeros_like(cov)
    base = {"times": times, "cov": cov * 0.2, "ref_cov": zeros, "err": {"imu_point": err}}
    good = {"times": times, "cov": cov, "ref_cov": zeros, "err": {"imu_point": err}}
    out = compare_runs(good, base)["imu_point"]["predicted"]
    assert out["t2_more_credible"] and out["t3_no_accuracy_loss"]
    assert not compare_runs(base, good)["imu_point"]["predicted"]["t2_more_credible"]


def test_score_run_reports_points_variants_and_verdict():
    from gnss_imu_fgo.evaluation.credibility import score_run

    err, cov = gaussian_errors(n=200, seed=5)
    times = np.arange(200.0)
    run = {
        "times": times,
        "canyon": times < 50,
        "cov": cov,
        "ref_cov": np.zeros_like(cov),
        "err": {"imu_point": err, "antenna_point": err},
        "up": {"imu_point": err[:, 0], "antenna_point": err[:, 0], "var": cov[:, 0, 0]},
        "imu_only_gap": None,
        "frame_origin_ecef_m": [0.0, 0.0, 0.0],
        "dropped_without_truth": 0,
    }
    report = score_run(run)
    assert set(report["points"]) == {"imu_point", "antenna_point"}
    assert "vertical_predicted" in report["points"]["imu_point"]
    assert report["t1_verdict"] in {"pass", "fail", "undetermined"}
    assert "imu_only_gap" in report


def test_residual_variance_factors_and_scaled_variants():
    from gnss_imu_fgo.evaluation.credibility import residual_variance_factors, score_run, variants

    graph = {
        "epochs": [
            {
                "code_residuals_m": {"G01": 20.0, "G02": -20.0},
                "doppler_residuals_mps": {"G01": 2.0},
            },
            {"code_residuals_m": {}, "doppler_residuals_mps": None},
        ],
        "code_variances_m2": [{"G01": 100.0, "G02": 400.0}, {}],
    }
    summary = {"config": {"settings": {"code_variance_m2": 100.0}, "doppler_sigma_mps": 1.0}}
    f = residual_variance_factors(graph, summary)
    assert f["k2_code"] == pytest.approx((4.0 + 1.0) / 2) and f["k2_doppler"] == pytest.approx(4.0)
    graph.pop("code_variances_m2")
    assert residual_variance_factors(graph, summary)["k2_code"] == pytest.approx(4.0)

    err, cov = gaussian_errors(n=300, seed=6)
    times = np.arange(300.0)
    run = {
        "times": times,
        "canyon": times < 50,
        "cov": cov / 4,
        "ref_cov": np.zeros_like(cov),
        "err": {"imu_point": err, "antenna_point": err},
        "imu_only_gap": None,
        "frame_origin_ecef_m": [0.0, 0.0, 0.0],
        "dropped_without_truth": 0,
        "variance_factors": {"k2_code": 4.0, "k2_doppler": 4.0},
    }
    v = variants(run)
    assert np.allclose(v["residual_scaled_plus_truth_sd"], cov)
    report = score_run(run)
    assert report["t1_verdict"] == "fail" and report["t1_verdict_residual_scaled"] == "pass"
    assert report["iterated_trigger"]["code_doppler_imbalance"] is False
