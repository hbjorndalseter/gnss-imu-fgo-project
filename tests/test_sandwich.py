"""Checks 2 and 3 of D40 probe A (experiments/stage_c_sandwich/method.md, section 5)."""

from itertools import pairwise

import gtsam
import numpy as np
import pytest

from gnss_imu_fgo.estimation.sandwich import (
    RowTag,
    Spec,
    code_scores,
    lag_rule,
    linearized_rows,
    pooled_autocorrelation,
    sandwich_position_covariances,
    tracks,
)

X = [gtsam.symbol("x", i) for i in range(4)]


def range_factor(key, direction, measured, sigma, cauchy_k=None):
    """Scalar 'pseudorange' u·t - y on a Pose3 translation (identity rotation in tests)."""
    direction = np.asarray(direction, dtype=float)
    noise = gtsam.noiseModel.Isotropic.Sigma(1, sigma)
    if cauchy_k is not None:
        noise = gtsam.noiseModel.Robust.Create(
            gtsam.noiseModel.mEstimator.Cauchy.Create(cauchy_k), noise
        )

    def error(this, values, jacobians):
        pose = values.atPose3(key)
        if jacobians is not None:
            jac = np.zeros((1, 6), order="F")
            jac[0, 3:] = direction @ pose.rotation().matrix()
            jacobians[0] = jac
        return np.array([direction @ pose.translation() - measured])

    return gtsam.CustomFactor(noise, [key], error)


def chain_graph(rng, cauchy_k=None):
    """Four poses linked by between factors with scalar GNSS-like rows; returns graph, values, tags."""
    graph, values, tags = gtsam.NonlinearFactorGraph(), gtsam.Values(), []
    for i, key in enumerate(X):
        values.insert(key, gtsam.Pose3(gtsam.Rot3(), rng.normal(size=3)))
    graph.add(gtsam.PriorFactorPose3(X[0], gtsam.Pose3(), gtsam.noiseModel.Isotropic.Sigma(6, 1.0)))
    tags.append(RowTag("model"))
    for a, b in pairwise(X):
        graph.add(
            gtsam.BetweenFactorPose3(
                a, b, gtsam.Pose3(gtsam.Rot3(), [1, 0, 0]), gtsam.noiseModel.Isotropic.Sigma(6, 0.5)
            )
        )
        tags.append(RowTag("model"))
    directions = rng.normal(size=(3, 3))
    for i, key in enumerate(X):
        for s, u in enumerate(directions):
            graph.add(range_factor(key, u / np.linalg.norm(u), rng.normal(scale=3), 2.0, cauchy_k))
            tags.append(RowTag("code", f"G{s:02d}", i))
            graph.add(range_factor(key, u / np.linalg.norm(u), rng.normal(), 1.0))
            tags.append(RowTag("doppler", f"G{s:02d}", i))
    values = gtsam.LevenbergMarquardtOptimizer(graph, values).optimize()
    return graph, values, tags


@pytest.mark.parametrize("cauchy_k", [None, 2.3849])
def test_identity_meat_reproduces_gtsam_marginals(cauchy_k):
    graph, values, tags = chain_graph(np.random.default_rng(1), cauchy_k)
    covs, report = sandwich_position_covariances(
        graph, values, X, tags, [Spec("track", "track", "track", 2)]
    )
    marginals = gtsam.Marginals(graph, values)
    for i, key in enumerate(X):
        expected = marginals.marginalCovariance(key)[3:, 3:]
        assert np.allclose(covs["model"][i], expected, rtol=1e-8, atol=1e-12)
    assert report["rows"] == {"code": 12, "doppler": 12, "model": 4 * 6 - 6 + 6}
    for block in covs["track"]:
        assert np.all(np.linalg.eigvalsh(block) >= -1e-12)


def test_robust_rows_carry_sqrt_weight_and_score_is_psi():
    k, sigma = 2.3849, 2.0
    graph, values, tags = gtsam.NonlinearFactorGraph(), gtsam.Values(), []
    values.insert(X[0], gtsam.Pose3(gtsam.Rot3(), [0.0, 0.0, 0.0]))
    graph.add(range_factor(X[0], [1, 0, 0], 9.0, sigma, k))
    tags.append(RowTag("code", "G01", 0))
    a, b, _, _, _ = linearized_rows(graph, values, tags)
    z = (0.0 - 9.0) / sigma
    w = k * k / (k * k + z * z)
    assert a.toarray()[0, 3] == pytest.approx(np.sqrt(w) / sigma)
    assert b[0] == pytest.approx(-np.sqrt(w) * z)
    assert code_scores(graph, values, tags)[0] == pytest.approx(w * z)


def test_tracks_split_at_missing_epochs_and_sort_in_time():
    tags = [RowTag("code", "G01", e) for e in (3, 1, 2, 5, 6)] + [RowTag("doppler", "G01", 1)]
    assert sorted(list(map(int, t)) for t in tracks(tags, "code")) == [[1, 2, 0], [3, 4]]


def test_pair_normalized_autocorrelation_ignores_short_tracks_without_partners():
    rng = np.random.default_rng(0)
    long = [ar1(rng, 2000, 0.8)]
    short = [rng.normal(size=2) for _ in range(500)]
    rho_long, _ = pooled_autocorrelation(long, 5)
    rho_mixed, _ = pooled_autocorrelation(long + short, 5)
    assert rho_mixed[4] == pytest.approx(rho_long[4], abs=0.02)
    assert rho_long[4] == pytest.approx(0.8**5, abs=0.06)
    lag, _, _ = lag_rule(long)
    assert lag == pytest.approx(np.ceil(-2 / np.log(0.8)), abs=2)


def ar1(rng, n, rho):
    x = np.empty(n)
    x[0] = rng.normal()
    for t in range(1, n):
        x[t] = rho * x[t - 1] + np.sqrt(1 - rho * rho) * rng.normal()
    return x


def static_problem(errors, directions, sigma):
    """One pose observed by S 'satellites' over T epochs: y = u·p + e. Linear in p."""
    n_t, n_s = errors.shape
    p_true = np.array([1.0, -2.0, 0.5])
    y = np.array([[directions[s] @ p_true + errors[t, s] for s in range(n_s)] for t in range(n_t)])
    u = np.tile(directions, (n_t, 1))
    p_hat = np.linalg.lstsq(u, y.ravel(), rcond=None)[0]
    graph, values, tags = gtsam.NonlinearFactorGraph(), gtsam.Values(), []
    values.insert(X[0], gtsam.Pose3(gtsam.Rot3(), p_hat))
    graph.add(
        gtsam.PriorFactorPose3(
            X[0],
            gtsam.Pose3(gtsam.Rot3(), p_hat),
            gtsam.noiseModel.Diagonal.Sigmas([1e-3] * 3 + [1e6] * 3),
        )
    )
    tags.append(RowTag("model"))
    for t in range(n_t):
        for s in range(n_s):
            graph.add(range_factor(X[0], directions[s], y[t, s], sigma))
            tags.append(RowTag("code", f"G{s:02d}", t))
    return p_hat - p_true, graph, values, tags


def test_sandwich_tracks_monte_carlo_covariance_under_ar1_errors():
    rng = np.random.default_rng(7)
    directions = np.linalg.qr(rng.normal(size=(3, 3)))[0]
    n_t, rho = 300, 0.8
    estimates, sandwich, model = [], [], []
    for draw in range(200):
        errors = np.column_stack([ar1(rng, n_t, rho) for _ in range(3)])
        delta, graph, values, tags = static_problem(errors, directions, 1.0)
        estimates.append(delta)
        if draw < 15:
            covs, _ = sandwich_position_covariances(
                graph, values, [X[0]], tags, [Spec("track", "track", "model", 30)]
            )
            sandwich.append(np.trace(covs["track"][0]))
            model.append(np.trace(covs["model"][0]))
    mc = np.trace(np.cov(np.array(estimates).T))
    assert np.mean(model) / mc < 0.2  # independence assumption is overconfident
    print(f"AR(1): sandwich/MC {np.mean(sandwich) / mc:.2f}, model/MC {np.mean(model) / mc:.3f}")
    assert 0.6 < np.mean(sandwich) / mc < 1.3  # Bartlett HAC is biased low, not by much here


def test_epoch_aggregation_needed_for_common_mode_errors():
    rng = np.random.default_rng(11)
    directions = rng.normal(size=(6, 3))
    directions[:, 2] = np.abs(directions[:, 2]) + 1.0  # all "above the horizon": coherent sum
    directions /= np.linalg.norm(directions, axis=1, keepdims=True)
    n_t = 300
    estimates, by_track, by_epoch = [], [], []
    for draw in range(200):
        errors = ar1(rng, n_t, 0.8)[:, None] + 0.3 * rng.normal(size=(n_t, 6))  # common mode
        delta, graph, values, tags = static_problem(errors, directions, 1.0)
        estimates.append(delta)
        if draw < 15:
            covs, _ = sandwich_position_covariances(
                graph,
                values,
                [X[0]],
                tags,
                [Spec("track", "track", "model", 30), Spec("epoch", "epoch", "model", 30)],
            )
            by_track.append(np.trace(covs["track"][0]))
            by_epoch.append(np.trace(covs["epoch"][0]))
    mc = np.trace(np.cov(np.array(estimates).T))
    epoch_ratio, track_ratio = np.mean(by_epoch) / mc, np.mean(by_track) / mc
    print(f"common mode: epoch/MC {epoch_ratio:.2f}, track/MC {track_ratio:.2f}")
    assert 0.5 < epoch_ratio < 1.5
    # Per-track HAC drops the cross-satellite terms; whether that over- or understates depends on
    # the geometry (here it overstates the weak horizontal axes), so only distance to MC is tested.
    assert abs(np.log(track_ratio)) > 1.5 * abs(np.log(epoch_ratio))


def test_spec_validation():
    with pytest.raises(ValueError):
        Spec("bad", "track", "epoch")
    with pytest.raises(ValueError):
        Spec("bad", "nonsense", "model")
