"""Stage C step 4 (D39): adaptive per-satellite reliability, synthetic checks only.

Written before the implementation, from experiments/stage_c_adaptive/README.md
sections 2 and 5. These check the arithmetic and bookkeeping of the factors; they say
nothing about physical accuracy or calibrated uncertainty on real data.
"""

import json
from pathlib import Path

import numpy as np
import pytest

from gnss_imu_fgo.estimation.adaptive_reliability import (
    F_BOUNDS,
    M_BOUNDS,
    MIN_TRACK,
    correlation_factor,
    reliability_factor,
    satellite_tracks,
    variance_maps,
    window_from_residuals,
    window_rule,
    window_slice,
)
from gnss_imu_fgo.full_sequence import check_map_support, load_code_variances, main

ROOT = Path(__file__).parents[1]


def ar1(rng, rho, n):
    """Stationary AR(1) with unit innovations (first sample from the stationary law)."""
    y = np.empty(n)
    y[0] = rng.standard_normal() / np.sqrt(1 - rho**2)
    e = rng.standard_normal(n)
    for k in range(1, n):
        y[k] = rho * y[k - 1] + e[k]
    return y


def graph_from(rows):
    """Minimal graph.json shape: per epoch residuals; admitted = residual keys."""
    return {
        "epochs": [
            {"code_residuals_m": dict(row), "admitted_satellites": list(row)} for row in rows
        ]
    }


def series_graph(series, prior=1.0, start=0, total=None):
    """One satellite G01 with the given residual series from epoch `start`."""
    total = total or start + len(series)
    rows = [{} for _ in range(total)]
    for k, r in enumerate(series):
        rows[start + k]["G01"] = float(r)
    priors = [{s: prior for s in row} for row in rows]
    return graph_from(rows), priors


# --- reliability m (section 2.4) -------------------------------------------------------


def test_robust_scale_of_unit_normal_gives_m_near_one_and_doubling_gives_four():
    z = np.random.default_rng(1).standard_normal(200_001)
    m, flag = reliability_factor(z)
    assert flag is None and abs(m - 1.0) < 0.02
    m2, _ = reliability_factor(2 * z)
    assert m2 == pytest.approx(4 * m, rel=1e-12)  # median scales exactly


def test_m_is_exactly_one_at_the_consistency_constant_and_is_uncentred():
    assert reliability_factor(np.full(31, 0.6745))[0] == pytest.approx(1.0)
    # Not centred: a persistent bias counts as unreliability (median of |z|, not MAD).
    z = 3.0 + np.random.default_rng(2).normal(0, 0.01, 31)
    assert reliability_factor(z)[0] == pytest.approx((3.0 / 0.6745) ** 2, rel=0.01)


def test_m_bounds_clip():
    assert M_BOUNDS == (0.5, 100.0)
    assert reliability_factor(np.full(31, 1e-3))[0] == 0.5
    assert reliability_factor(np.full(31, 1e3))[0] == 100.0


# --- correlation f (section 2.5) -------------------------------------------------------


def test_lag1_estimate_and_marriott_pope_correction_match_hand_computation():
    z = np.array([1.0, 2.0, 0.5, -1.0, -2.0, 0.0, 1.5, 0.5, -0.5, 1.0])
    x = z - z.mean()
    rho_hat = np.sum(x[:-1] * x[1:]) / np.sum(x**2)
    rho = np.clip(rho_hat + (1 + 4 * rho_hat) / len(x), 0, 0.99)
    f, detail = correlation_factor(z)
    assert detail["rho_hat"] == pytest.approx(rho_hat)
    assert detail["rho"] == pytest.approx(rho)
    assert f == pytest.approx(np.clip((1 + rho) / (1 - rho), 1, 30))


def test_bias_correction_on_simulated_ar1_rho_08_n31():
    # Declared test, tolerance amended 4 Nov 2026 (user-accepted): the first-order
    # Marriott-Pope correction leaves about -0.03 at N = 31, rho = 0.8 (higher-order bias).
    rng = np.random.default_rng(39)
    raw, corrected = [], []
    for _ in range(20_000):
        _, d = correlation_factor(ar1(rng, 0.8, 31))
        raw.append(d["rho_hat"])
        corrected.append(d["rho"])
    bias_raw = np.mean(raw) - 0.8
    bias_corrected = np.mean(corrected) - 0.8
    assert bias_raw < -0.10  # uncorrected estimate is biased low
    assert abs(bias_corrected) < 0.04
    assert abs(bias_corrected) < 0.25 * abs(bias_raw)


def test_f_formula_and_bounds():
    assert F_BOUNDS == (1.0, 30.0)
    rng = np.random.default_rng(3)
    for _ in range(50):
        f, d = correlation_factor(ar1(rng, 0.5, 31))
        assert f == pytest.approx(np.clip((1 + d["rho"]) / (1 - d["rho"]), 1, 30))
    alternating = np.array([1.0, -1.0] * 15 + [1.0])  # rho_hat about -1 -> rho clipped to 0
    f, d = correlation_factor(alternating)
    assert d["rho"] == 0.0 and f == 1.0
    ramp = np.arange(31.0)  # rho_hat near 1 -> rho clipped to 0.99 -> f clipped to 30
    f, d = correlation_factor(ramp)
    assert d["rho"] == 0.99 and f == 30.0


def test_constant_window_gives_f_one_and_is_flagged():
    f, d = correlation_factor(np.full(31, 2.0))
    assert f == 1.0 and d["flag"] == "zero_variance"


# --- tracks and windows (sections 2.2-2.3) --------------------------------------------


def test_tracks_split_at_missing_epochs_including_empty_gap_epochs():
    rows = [{"G01": 1.0, "E05": 1.0}] * 3 + [{"E05": 1.0}] + [{}] * 2 + [{"G01": 1.0}] * 2
    tracks = satellite_tracks(graph_from(rows))
    assert tracks["G01"] == [[0, 1, 2], [6, 7]]
    assert tracks["E05"] == [[0, 1, 2, 3]]


def test_window_is_centred_and_shifts_inside_the_track_at_both_ends():
    assert window_slice(100, 50, 31) == slice(35, 66)
    assert window_slice(100, 0, 31) == slice(0, 31)
    assert window_slice(100, 5, 31) == slice(0, 31)
    assert window_slice(100, 99, 31) == slice(69, 100)
    assert window_slice(20, 7, 31) == slice(0, 20)  # 10 <= len < W: whole track
    for i in range(100):
        s = window_slice(100, i, 31)
        assert s.stop - s.start == 31 and s.start <= i < s.stop


def test_window_contents_come_from_the_satellites_own_track():
    # Residual = epoch index; a second track after a gap must not leak into the first.
    series = 0.1 * (np.arange(40.0) + 1.0)
    rows = [{"G01": float(v)} for v in series] + [{}] + [{"G01": 6.0}] * 40
    graph = graph_from(rows)
    priors = [{s: 1.0 for s in row} for row in rows]
    maps, _ = variance_maps(graph, priors, mode="m", window=31)
    # last epoch of track 1: window = samples 9..39 -> values 1.0..4.0, median 2.5
    assert maps[39]["G01"] == pytest.approx((2.5 / 0.6745) ** 2)
    # first epoch of track 2 sees only track-2 samples
    assert maps[41]["G01"] == pytest.approx((6.0 / 0.6745) ** 2)
    # first epoch of track 1: samples 0..30 -> values 0.1..3.1, median 1.6
    assert maps[0]["G01"] == pytest.approx((1.6 / 0.6745) ** 2)


def test_short_tracks_fall_back_to_one_and_are_counted():
    assert MIN_TRACK == 10
    rng = np.random.default_rng(4)
    big = 50 * rng.standard_normal(9)  # would give m at the upper bound if not a fallback
    graph, priors = series_graph(big)
    maps, report = variance_maps(graph, priors, mode="mf", window=31)
    assert all(row["G01"] == 1.0 for row in maps)
    assert report["fallbacks"]["short_track"] == 9
    graph, priors = series_graph(50 * rng.standard_normal(10))
    maps, report = variance_maps(graph, priors, mode="m", window=31)
    assert report["fallbacks"]["short_track"] == 0
    assert all(row["G01"] > 1.0 for row in maps)


def test_nonfinite_input_is_rejected_not_silently_replaced():
    graph, priors = series_graph(np.ones(20))
    graph["epochs"][3]["code_residuals_m"]["G01"] = float("nan")
    with pytest.raises(ValueError, match="finite"):
        variance_maps(graph, priors, mode="m", window=31)
    graph, priors = series_graph(np.ones(20))
    priors[3]["G01"] = 0.0
    with pytest.raises(ValueError, match="positive"):
        variance_maps(graph, priors, mode="m", window=31)


# --- maps (sections 1, 2.1, 3) ---------------------------------------------------------


def three_satellite_case(seed=5, n=120):
    rng = np.random.default_rng(seed)
    rows = []
    for t in range(n):
        row = {"G01": 3 * rng.standard_normal(), "C20": 8 * ar1(rng, 0.9, 1)[0]}
        if not 50 <= t < 60:  # E05 drops out for 10 epochs
            row["E05"] = rng.standard_normal()
        if 70 <= t < 75:  # gap epochs with nothing admitted
            row = {}
        rows.append(row)
    priors = [{s: 4.0 + (hash(s) % 5) for s in row} for row in rows]
    return graph_from(rows), priors


def test_maps_cover_exactly_the_admitted_satellites_of_every_epoch():
    graph, priors = three_satellite_case()
    for mode in ("m", "f", "mf"):
        maps, report = variance_maps(graph, priors, mode=mode, window=31)
        assert len(maps) == len(graph["epochs"])
        for row, epoch in zip(maps, graph["epochs"], strict=True):
            assert set(row) == set(epoch["admitted_satellites"])
            assert all(np.isfinite(v) and v > 0 for v in row.values())
        assert report["observations"] == sum(len(r) for r in maps)
        assert report["window"] == 31 and report["mode"] == mode


def test_modes_apply_only_their_own_factor_and_mf_is_the_product():
    graph, priors = three_satellite_case()
    m_maps, m_rep = variance_maps(graph, priors, mode="m", window=31)
    f_maps, f_rep = variance_maps(graph, priors, mode="f", window=31)
    mf_maps, _ = variance_maps(graph, priors, mode="mf", window=31)
    m_only = [{s: v / priors[t][s] for s, v in row.items()} for t, row in enumerate(m_maps)]
    f_only = [{s: v / priors[t][s] for s, v in row.items()} for t, row in enumerate(f_maps)]
    assert m_rep["f_percentiles"] == [1.0] * 5
    assert f_rep["m_percentiles"] == [1.0] * 5
    assert len({v for row in m_only for v in row.values()}) > 5  # m actually varies
    assert len({v for row in f_only for v in row.values()}) > 5
    for t, row in enumerate(mf_maps):
        for s, v in row.items():
            assert v == pytest.approx(priors[t][s] * m_only[t][s] * f_only[t][s], rel=1e-12)


def test_factors_are_relative_to_the_prior_not_the_previous_pass_variance():
    graph, priors = three_satellite_case()
    graph["code_variances_m2"] = [{s: 1e6 for s in row} for row in priors]  # pass-1 variances
    a, _ = variance_maps(graph, priors, mode="mf", window=31)
    del graph["code_variances_m2"]
    b, _ = variance_maps(graph, priors, mode="mf", window=31)
    assert a == b
    # z = r / sqrt(v0): quadrupling the prior quarters m (away from the bounds).
    rng = np.random.default_rng(6)
    g, p = series_graph(5 * rng.standard_normal(40), prior=1.0)  # m about 25, inside bounds
    var1, _ = variance_maps(g, p, mode="m", window=31)
    var4, _ = variance_maps(g, [{s: 4.0 for s in row} for row in p], mode="m", window=31)
    for r1, r4 in zip(var1, var4, strict=True):
        m1, m4 = r1["G01"] / 1.0, r4["G01"] / 4.0
        assert m1 == pytest.approx(4 * m4)  # z = r / sqrt(v0)
        assert r4["G01"] == pytest.approx(r1["G01"])  # so v0 * m is invariant to the prior


def test_admission_must_match_the_prior_run_exactly():
    graph, priors = three_satellite_case()
    priors[10] = {**priors[10], "G99": 4.0}  # prior admitted a satellite this run did not
    with pytest.raises(ValueError, match="admission"):
        variance_maps(graph, priors, mode="m", window=31)
    graph, priors = three_satellite_case()
    graph["epochs"][10]["admitted_satellites"].append("G99")  # residual missing
    with pytest.raises(ValueError, match="admission|residual"):
        variance_maps(graph, priors, mode="m", window=31)
    graph, priors = three_satellite_case()
    with pytest.raises(ValueError, match="epoch"):
        variance_maps(graph, priors[:-1], mode="m", window=31)


def test_inputs_are_not_mutated_and_results_are_deterministic():
    graph, priors = three_satellite_case()
    before = json.dumps([graph, priors], sort_keys=True)
    a = variance_maps(graph, priors, mode="mf", window=31)
    b = variance_maps(graph, priors, mode="mf", window=31)
    assert json.dumps([graph, priors], sort_keys=True) == before
    assert a == b


def test_bad_mode_or_window_is_rejected():
    graph, priors = three_satellite_case()
    with pytest.raises(ValueError):
        variance_maps(graph, priors, mode="x", window=31)
    for bad in (30, 0, -31, 31.0):
        with pytest.raises(ValueError):
            variance_maps(graph, priors, mode="m", window=bad)


def test_report_has_the_declared_fields():
    graph, priors = three_satellite_case()
    _, report = variance_maps(graph, priors, mode="mf", window=31, l_e=6)
    assert set(report["fallbacks"]) == {"short_track", "zero_variance", "nonfinite"}
    for key in ("m_percentiles", "f_percentiles", "sigma_m_percentiles"):
        assert len(report[key]) == 5  # 5/25/50/75/95
    assert set(report["share_at_bounds"]) == {"m_lower", "m_upper", "f_lower", "f_upper"}
    assert report["window"] == 31 and report["l_e"] == 6
    json.dumps(report, allow_nan=False)


# --- window rule (section 2, "Window length W") ----------------------------------------


def test_window_rule_values():
    assert window_rule(6) == 31
    assert window_rule(15) == 31  # 2*15 -> 31
    assert window_rule(16) == 33
    assert window_rule(20) == 41


def cosine_tracks(period, length, count):
    """Tracks whose sample autocorrelation is close to cos(2*pi*k/period)."""
    rows = [{} for _ in range(count * (length + 1))]
    for j in range(count):
        phase = 2 * np.pi * j / count
        for k in range(length):
            rows[j * (length + 1) + k]["G01"] = float(np.cos(2 * np.pi * k / period + phase))
    return graph_from(rows), [{s: 1.0 for s in row} for row in rows]


def test_window_from_residuals_crosses_at_lag_6_and_at_lag_20():
    # cos(2 pi k / 29) crosses 1/e between lags 5 (0.47) and 6 (0.27).
    graph, priors = cosine_tracks(29, 290, 11)
    assert window_from_residuals(graph, priors) == (31, 6)
    # cos(2 pi k / 102.6) crosses between lags 19 (0.40) and 20 (0.34).
    graph, priors = cosine_tracks(102.6, 1026, 11)
    assert window_from_residuals(graph, priors) == (41, 20)


def test_window_from_residuals_ignores_short_tracks_and_fails_without_a_crossing():
    graph, priors = cosine_tracks(29, 59, 20)  # all tracks shorter than 60
    with pytest.raises(ValueError, match="60"):
        window_from_residuals(graph, priors)
    graph, priors = cosine_tracks(4000, 1000, 5)  # stays near 1 beyond lag 40
    with pytest.raises(ValueError, match="1/e"):
        window_from_residuals(graph, priors)


def test_window_61_override_is_used_as_given():
    graph, priors = three_satellite_case()
    _, report = variance_maps(graph, priors, mode="mf", window=61)
    assert report["window"] == 61


# --- runner guards (section 4) ---------------------------------------------------------


def test_code_variance_file_validation(tmp_path):
    good = tmp_path / "maps.json"
    good.write_text(json.dumps([{"G01": 4.0}, {}, {"G01": 5.0, "E05": 6.0}]))
    maps, digest = load_code_variances(good)
    assert maps == [{"G01": 4.0}, {}, {"G01": 5.0, "E05": 6.0}] and len(digest) == 64
    for bad in ({"G01": 1.0}, [{"G01": -1.0}], [{"G01": 0.0}], [{"G01": "1"}], [[1.0]]):
        path = tmp_path / f"bad{abs(hash(str(bad)))}.json"
        path.write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            load_code_variances(path)
    nan = tmp_path / "nan.json"
    nan.write_text('[{"G01": NaN}]')
    with pytest.raises(ValueError):
        load_code_variances(nan)


def test_map_must_match_admitted_satellites_exactly():
    admitted = [["G01", "E05"], [], ["G02"]]
    check_map_support([{"G01": 1.0, "E05": 1.0}, {}, {"G02": 1.0}], admitted)
    with pytest.raises(ValueError, match="missing"):
        check_map_support([{"G01": 1.0}, {}, {"G02": 1.0}], admitted)
    with pytest.raises(ValueError, match="extra"):
        check_map_support([{"G01": 1.0, "E05": 1.0}, {"G07": 1.0}, {"G02": 1.0}], admitted)
    with pytest.raises(ValueError, match="epochs"):
        check_map_support([{"G01": 1.0, "E05": 1.0}, {}], admitted)


def run_main(tmp_path, config, *extra):
    raw, out = tmp_path / "raw", tmp_path / "out"
    raw.mkdir()
    with pytest.raises(SystemExit):
        main(
            [
                "--config", str(config), "--raw", str(raw), "--component", str(tmp_path),
                "--output", str(out), *extra,
            ]
        )  # fmt: skip
    return json.loads((out / "summary.json").read_text())


def test_runner_refuses_code_variances_together_with_code_weighting(tmp_path):
    maps = tmp_path / "maps.json"
    maps.write_text("[{}]")
    config = ROOT / "experiments/stage_c_robust/configs/gogps_cauchy.yaml"
    summary = run_main(tmp_path, config, "--code-variances", str(maps), "--case", "adaptive_m")
    assert summary["status"] == "failed" and summary["phase"] == "configuration"
    assert "code_weighting" in summary["error"]


def test_runner_requires_case_name_with_code_variances_and_vice_versa(tmp_path):
    maps = tmp_path / "maps.json"
    maps.write_text("[{}]")
    config = ROOT / "experiments/stage_c_adaptive/configs/adaptive.yaml"
    summary = run_main(tmp_path, config, "--code-variances", str(maps))
    assert summary["phase"] == "configuration" and "--case" in summary["error"]


def test_adaptive_config_is_the_robust_goGPS_config_without_weighting():
    import yaml

    adaptive = yaml.safe_load(
        (ROOT / "experiments/stage_c_adaptive/configs/adaptive.yaml").read_text()
    )
    robust = yaml.safe_load(
        (ROOT / "experiments/stage_c_robust/configs/gogps_cauchy.yaml").read_text()
    )
    assert "code_weighting" not in adaptive
    assert adaptive["code_loss"] == robust["code_loss"]
    for key in set(robust) - {"code_weighting", "assumptions"}:
        assert adaptive[key] == robust[key], key
    assert {k: v for k, v in adaptive["assumptions"].items() if k != "code"} == {
        k: v for k, v in robust["assumptions"].items() if k != "code"
    }
