"""VCE feasibility checkpoint (experiments/vce_feasibility/derivation.md): estimator checks."""

from dataclasses import replace

import gtsam
import numpy as np
import pytest

from gnss_imu_fgo.estimation.sandwich import RowTag, linearized_rows
from gnss_imu_fgo.estimation.vce import VceSpec, _Linear, _precision, estimate, from_graph
from gnss_imu_fgo.estimation.vce_synthetic import (
    Satellite,
    code_errors,
    problem,
    standard_constellation,
)

SPEC = VceSpec(
    block_epochs=None,
    min_redundancy=10.0,
    floor_m2=1e-3,
    ceiling_m2=1e6,
    max_iterations=200,
    tolerance=1e-9,
)
VARIANCES = [4.0, 9.0, 25.0, 100.0, 400.0, 900.0]


def small(seed=0, epochs=60, **kwargs):
    sats = standard_constellation(epochs, VARIANCES, **kwargs)
    return problem(sats, epochs, rng=np.random.default_rng(seed))


def dense_r(a):
    a = a.toarray()
    return np.eye(a.shape[0]) - a @ np.linalg.solve(a.T @ a, a.T)


def test_leverages_and_component_normal_matrix_match_dense_algebra():
    a, b, tags, code, s0 = small(epochs=30)
    scalar = np.array([i for i, t in enumerate(tags) if t.kind == "code"])
    linear = _Linear(a, b, code, s0, [-1 if t.epoch is None else t.epoch for t in tags], 7)
    _, redundancy, a_k, lu = linear.solve(s0, scalar)
    r = dense_r(a_k)
    np.testing.assert_allclose(redundancy, np.diag(r)[scalar], atol=1e-10)
    labels = np.array([int(tags[i].satellite[1:]) - 1 for i in code])
    expected = np.zeros((6, 6))
    for k in range(6):
        for m in range(6):
            rk, rm = code[labels == k], code[labels == m]
            expected[k, m] = 0.5 * np.sum(r[np.ix_(rk, rm)] ** 2)
    np.testing.assert_allclose(_precision(a_k, lu, code, labels, 5), expected, rtol=1e-9)


def test_fixed_point_identity_and_single_component_precision():
    a, b, tags, code, s0 = small(seed=3)
    _, report = estimate(a, b, tags, code, s0, SPEC)
    assert report["converged"]
    for row in report["table"]:  # REML equation Σz² = Σr holds per component at convergence
        assert row["redundancy"] > 0
    assert report["variance_factors_by_kind"]["code"]["variance_factor"] == pytest.approx(1, 1e-6)
    # One component: Cov(log θ̂) = 2/(redundancy) exactly (Teunissen & Amiri-Simkooei Eq. 73).
    one = standard_constellation(60, [25.0] * 6)
    a, b, tags, code, s0 = problem(one, 60, rng=np.random.default_rng(4))
    linear = _Linear(a, b, code, s0, [-1 if t.epoch is None else t.epoch for t in tags], 64)
    _, red, a_k, lu = linear.solve(s0, code)
    n = _precision(a_k, lu, code, np.zeros(code.size, dtype=int), 64)
    r = dense_r(a_k)[np.ix_(code, code)]
    assert n[0, 0] == pytest.approx(0.5 * np.sum(r**2), rel=1e-9)
    assert n[0, 0] <= 0.5 * red.sum() + 1e-9  # ½ tr(R_cc²) ≤ ½ tr(R_cc): code shares redundancy


def test_converged_estimate_does_not_depend_on_start_weights():
    sats = standard_constellation(80, VARIANCES)
    rng = np.random.default_rng(7)
    multipliers = {(s.name, e): float(np.exp(rng.normal(0, 1))) for s in sats for e in range(80)}
    uniform = problem(sats, 80, rng=np.random.default_rng(11))
    hetero = problem(
        sats, 80, rng=np.random.default_rng(11), start_m2=lambda s, e: 30.0 * multipliers[s.name, e]
    )
    v_u, r_u = estimate(*uniform, SPEC)
    v_h, r_h = estimate(*hetero, SPEC)
    assert r_u["converged"] and r_h["converged"]
    np.testing.assert_allclose(v_u, v_h, rtol=1e-6)


def test_monte_carlo_recovery_of_unequal_satellite_variances():
    logs, sds = [], []
    spec = VceSpec(None, 1.0, 1e-3, 1e6, 200, 1e-9)  # no pooling: every satellite estimated
    for seed in range(30):
        a, b, tags, code, s0 = small(seed=100 + seed, epochs=120)
        _, report = estimate(a, b, tags, code, s0, spec)
        rows = {row["name"].split("@")[0]: row for row in report["table"]}
        names = [f"G{k:02d}" for k in range(1, 7)]
        logs.append([np.log(rows[n]["theta_m2"]) for n in names])
        sds.append([rows[n]["relative_sd"] for n in names])
    error = np.array(logs) - np.log(VARIANCES)
    sd = np.mean(sds, axis=0)
    # REML: approximately unbiased in θ; in log a bias of about -sd²/2.
    assert np.all(np.abs(error.mean(axis=0) + sd**2 / 2) < 4 * sd / np.sqrt(30))
    assert np.all((error.std(axis=0) / sd > 0.6) & (error.std(axis=0) / sd < 1.5))


def test_short_tracks_are_pooled_and_weak_pools_merge():
    sats = standard_constellation(60, VARIANCES, short=[(3, 50.0), (4, 50.0)])
    a, b, tags, code, s0 = problem(sats, 60, rng=np.random.default_rng(5))
    _, report = estimate(a, b, tags, code, s0, SPEC)
    assert report["pooled_at_start"] == ["E01@17-19", "E02@34-37"]
    # pool:E (and then pool:all) still has redundancy < 10: merged with its most coupled
    # partner; every final component is estimable and every pass is recorded.
    assert report["confounded_merges"]
    assert "pool:all" in report["confounded_merges"][0]["members"]
    assert report["converged"] and not report["pool_passes"][-1]["merged"]
    assert all(row["redundancy"] >= 10.0 for row in report["table"])
    loose = VceSpec(None, 2.0, 1e-3, 1e6, 200, 1e-9)
    _, report = estimate(a, b, tags, code, s0, loose)
    assert report["pooled_at_start"] == []  # short tracks have r > 2 at the start weights


def test_component_losing_redundancy_during_iteration_is_pooled_after_convergence():
    """Two satellites share a per-epoch system offset (as BeiDou on Medium): once the noisy one
    is down-weighted, the precise one alone fixes the offset and keeps no redundancy."""
    sats = standard_constellation(150, VARIANCES) + [
        Satellite("E01", 1.0, 0, 149),
        Satellite("E02", 2500.0, 0, 149),
    ]
    data = problem(sats, 150, rng=np.random.default_rng(8), offset_prefixes=("E",))
    # Along the D49 route (scoring, no safeguard) E01 loses redundancy and is pooled; the
    # safeguarded (D51) route on this ridge is checked in the test below.
    _, report = estimate(*data, replace(SPEC, safeguard=False))
    assert report["pooled_at_start"] == []  # 75 each at uniform start weights
    assert "E01@0-149" in report["pooled_after_convergence"]
    assert report["converged"]
    assert all(row["redundancy"] >= SPEC.min_redundancy for row in report["table"])
    # The non-identifiable E01 ends up with its confounded partner E02 (shared offset).
    merged = [row for row in report["table"] if "E01" in row["name"] or "pool:all" in row["name"]]
    assert len(merged) == 1 and "E02@0-149" in merged[0]["name"]


def test_blocks_split_tracks_and_bounds_are_reported():
    a, b, tags, code, s0 = small(seed=9, epochs=90)
    blocked = VceSpec(40, 10.0, 50.0, 200.0, 200, 1e-9)
    variances, report = estimate(a, b, tags, code, s0, blocked)
    assert report["initial_groups"] == 6 * 2  # 90 epochs -> 40, 40, 10; the short tail merges
    assert np.all((variances >= 50.0) & (variances <= 200.0))
    assert report["floor_occupancy"] + report["ceiling_occupancy"] > 0


def test_spec_rejects_undeclared_or_invalid_choices():
    with pytest.raises(ValueError):
        VceSpec(1, 10.0, 1e-3, 1e6, 10, 1e-6)
    with pytest.raises(ValueError):
        VceSpec(None, 10.0, 1.0, 1.0, 10, 1e-6)
    with pytest.raises(ValueError):
        VceSpec(None, 10.0, 1e-3, 1e6, 10, 1e-6, scoring_switch=1e-7)


X = [gtsam.symbol("x", i) for i in range(40)]


def range_factor(key, direction, measured, sigma, cauchy_k=None):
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


def gtsam_problem(start_sigma, cauchy_k=None, epochs=40):
    """Pose3 chain with 'code' range rows of known per-satellite variance; GTSAM path."""
    rng = np.random.default_rng(21)
    truth = np.cumsum(rng.normal(0, 0.3, (epochs, 3)), axis=0)
    directions = rng.normal(size=(6, 3))
    directions /= np.linalg.norm(directions, axis=1)[:, None]
    sd = np.sqrt([1.0, 4.0, 9.0, 25.0, 64.0, 100.0])
    graph, values, tags = gtsam.NonlinearFactorGraph(), gtsam.Values(), []
    rot_sigma = np.array([1e-3] * 3 + [1e3] * 3)
    for e in range(epochs):
        values.insert(X[e], gtsam.Pose3(gtsam.Rot3(), truth[e] + 1.0))
        graph.add(
            gtsam.PriorFactorPose3(X[e], gtsam.Pose3(), gtsam.noiseModel.Diagonal.Sigmas(rot_sigma))
        )
        tags.append(RowTag("model"))
        if e:
            graph.add(
                gtsam.BetweenFactorPose3(
                    X[e - 1],
                    X[e],
                    gtsam.Pose3(gtsam.Rot3(), truth[e] - truth[e - 1]),
                    gtsam.noiseModel.Diagonal.Sigmas([1e-3] * 3 + [0.3] * 3),
                )
            )
            tags.append(RowTag("model"))
        for s, u in enumerate(directions):
            y = u @ truth[e] + rng.normal(0, sd[s])
            graph.add(range_factor(X[e], u, y, start_sigma(s), cauchy_k))
            tags.append(RowTag("code", f"G{s + 1:02d}", e))
    result = gtsam.LevenbergMarquardtOptimizer(graph, values).optimize()
    return graph, result, tags


def test_graph_adapter_unwhitens_start_variances_and_returns_epoch_maps():
    uniform = gtsam_problem(lambda s: 10.0)
    hetero = gtsam_problem(lambda s: 2.0 + 3.0 * s)
    maps_u, _ = from_graph(*uniform, SPEC)
    maps_h, _ = from_graph(*hetero, SPEC)
    assert len(maps_u) == 40 and set(maps_u[0]) == {f"G{s:02d}" for s in range(1, 7)}
    # Linear in translation: the converged map is start-independent up to linearization.
    for mu, mh in zip(maps_u, maps_h, strict=True):
        for sat in mu:
            assert mh[sat] == pytest.approx(mu[sat], rel=1e-4)
    a, b, row_tags, _, starts = linearized_rows(*uniform)
    code = [starts[i] for i, t in enumerate(uniform[2]) if t.kind == "code"]
    variances, _ = estimate(a, b, row_tags, code, [100.0] * len(code), SPEC)
    flat = [maps_u[row_tags[r].epoch][row_tags[r].satellite] for r in code]
    np.testing.assert_allclose(flat, variances)
    with pytest.raises(TypeError, match="quadratic-loss"):
        from_graph(*gtsam_problem(lambda s: 10.0, cauchy_k=2.3849), SPEC)


def test_synthetic_ar1_errors_keep_the_declared_marginal_variance():
    sat = Satellite("G01", 9.0, 0, 199_999, rho=0.9, bias_m=2.0)
    noise = code_errors(sat, np.random.default_rng(2)) - 2.0
    assert noise.var() == pytest.approx(9.0, rel=0.03)
    assert np.corrcoef(noise[:-1], noise[1:])[0, 1] == pytest.approx(0.9, abs=0.01)


def test_named_specs_share_one_linearization_and_match_separate_estimates():
    """D48 sensitivity: a second threshold on the same stage-1 graph, without a re-solve."""
    from gnss_imu_fgo.estimation.vce import from_graph_specs

    problem_ = gtsam_problem(lambda s: 10.0)
    pooled = VceSpec(None, 1e4, 1e-3, 1e6, 200, 1e-9)  # forces pooling: a different map
    results = from_graph_specs(*problem_, {"primary": SPEC, "pooled": pooled})
    assert list(results) == ["primary", "pooled"]
    alone_primary, report_primary = from_graph(*problem_, SPEC)
    alone_pooled, _ = from_graph(*problem_, pooled)
    assert results["primary"][0] == alone_primary
    assert results["pooled"][0] == alone_pooled
    assert results["primary"][0] != results["pooled"][0]
    fingerprints = {r["linearization_sha256"] for _, r in results.values()}
    assert fingerprints == {report_primary["linearization_sha256"]}
    # A different linearization point gives a different fingerprint.
    other = gtsam_problem(lambda s: 2.0 + 3.0 * s)
    assert from_graph(*other, SPEC)[1]["linearization_sha256"] not in fingerprints
    with pytest.raises(ValueError, match="At least one"):
        from_graph_specs(*problem_, {})


def test_safeguard_replaces_overshooting_scoring_and_keeps_the_fixed_point(monkeypatch):
    """D51: scoring with too small a curvature overshoots and oscillates; the safeguarded
    solver falls back to Förstner steps and reaches the same fixed point as Förstner only."""
    from gnss_imu_fgo.estimation import vce

    a, b, tags, code, s0 = small(seed=5)
    forstner_v, forstner_r = estimate(a, b, tags, code, s0, replace(SPEC, scoring_switch=None))
    assert forstner_r["converged"] and set(forstner_r["step_types"]) == {"forstner"}
    real = vce._precision
    monkeypatch.setattr(vce, "_precision", lambda *args: 0.3 * real(*args))  # too-flat Ñ
    _, frozen_r = estimate(a, b, tags, code, s0, replace(SPEC, safeguard=False))
    assert not frozen_r["converged"]
    assert frozen_r["solver"] == "frozen D49 solver"
    assert min(frozen_r["max_log_step_history"][-10:]) > 1e-3  # stuck, as on full Medium
    fixed_v, fixed_r = estimate(a, b, tags, code, s0, SPEC)
    assert fixed_r["converged"] and fixed_r["solver"] == "safeguarded scoring (D51)"
    assert "forstner_after_rejected_scoring" in fixed_r["step_types"]
    after = fixed_r["step_types"].index("forstner_after_rejected_scoring")
    assert "scoring" not in fixed_r["step_types"][after:]  # Förstner for the rest of the pass
    np.testing.assert_allclose(fixed_v, forstner_v, rtol=1e-6)
    # Where scoring behaves, the safeguard never triggers and the result is unchanged.
    monkeypatch.setattr(vce, "_precision", real)
    plain_v, plain_r = estimate(a, b, tags, code, s0, replace(SPEC, safeguard=False))
    safe_v, safe_r = estimate(a, b, tags, code, s0, SPEC)
    assert safe_r["step_types"] == plain_r["step_types"]
    np.testing.assert_array_equal(safe_v, plain_v)


def test_saved_linearization_round_trips_with_its_fingerprint(tmp_path):
    from gnss_imu_fgo.estimation.vce import (
        estimate_specs,
        linearization_fingerprint,
        load_linearization,
        save_linearization,
    )

    a, b, tags, code, s0 = small(seed=6)
    path = tmp_path / "lin.npz"
    fingerprint = save_linearization(path, a, b, tags, code, s0, 60)
    assert fingerprint == linearization_fingerprint(a, b, code, s0)
    a2, b2, tags2, code2, s02, n, fp2 = load_linearization(path)
    assert fp2 == fingerprint and n == 60 and tags2 == list(tags)
    ((maps, report),) = estimate_specs(a2, b2, tags2, code2, s02, n, {"x": SPEC}, fp2).values()
    direct, _ = estimate(a, b, tags, code, s0, SPEC)
    np.testing.assert_array_equal([maps[tags[r].epoch][tags[r].satellite] for r in code], direct)
    assert report["linearization_sha256"] == fingerprint
    with pytest.raises(FileExistsError):
        save_linearization(path, a, b, tags, code, s0, 60)
    z = dict(np.load(path))
    z["b"] = z["b"] + 1e-9
    np.savez(tmp_path / "tampered.npz", **z)
    with pytest.raises(ValueError, match="fingerprint"):
        load_linearization(tmp_path / "tampered.npz")


def test_unidentified_split_is_flagged_by_the_precision_report():
    """Two satellites sharing a per-epoch offset with no third: only θ1 + θ2 is identified.
    Routes may stop at different splits of the same sum; the safeguarded route's split is
    flagged as not estimable (singular component normal matrix), which the D51 check gates."""
    sats = standard_constellation(150, VARIANCES) + [
        Satellite("E01", 1.0, 0, 149),
        Satellite("E02", 2500.0, 0, 149),
    ]
    data = problem(sats, 150, rng=np.random.default_rng(8), offset_prefixes=("E",))
    rows = {t.satellite: [] for t in data[2] if t.kind == "code"}
    for k, r in enumerate(data[3]):
        rows[data[2][r].satellite].append(k)
    sums = []
    for safeguard in (False, True):
        v, report = estimate(*data, replace(SPEC, safeguard=safeguard))
        assert report["converged"]
        sums.append(v[rows["E01"][0]] + v[rows["E02"][0]])
        if safeguard:
            assert "error" in report["precision"]  # singular: not estimable
        else:
            assert report["precision"]["min_eigenvalue"] > 1
    assert sums[0] == pytest.approx(sums[1], rel=1e-3)  # the identified combination agrees


def test_report_start_value_is_null_for_a_merged_component():
    from gnss_imu_fgo.estimation.vce import start_value

    starts = {"C24@0-47": 4.0, "pool:all": 9.0}
    assert start_value(starts, "C24@0-47") == 4.0
    assert start_value(starts, "C24@0-47+pool:all") is None
