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
    geometric_mean,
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


# --- reliability m (section 2.4, normalized per pass: amendment 8) --------------------


def test_raw_robust_scale_of_unit_normal_is_one_and_doubling_gives_four():
    z = np.random.default_rng(1).standard_normal(200_001)
    m = reliability_factor(z)
    assert abs(m - 1.0) < 0.02
    assert reliability_factor(2 * z) == pytest.approx(4 * m, rel=1e-12)  # median scales exactly


def test_raw_m_is_one_at_the_consistency_constant_and_is_uncentred():
    assert reliability_factor(np.full(31, 0.6745)) == pytest.approx(1.0)
    # Not centred: a persistent bias counts as unreliability (median of |z|, not MAD).
    z = 3.0 + np.random.default_rng(2).normal(0, 0.01, 31)
    assert reliability_factor(z) == pytest.approx((3.0 / 0.6745) ** 2, rel=0.01)


def satellites_case(scales, n=60):
    """Long tracks, one satellite per scale; residuals +-scale (alternating), prior 1.

    Deterministic: every window has median |z| equal to the scale exactly, so raw
    m = (scale / 0.6745)^2 at every code.
    """
    rows = [
        {f"G{j + 1:02d}": float(sc * (-1) ** t) for j, sc in enumerate(scales)} for t in range(n)
    ]
    return graph_from(rows), [{s: 1.0 for s in row} for row in rows]


def test_m_is_normalized_to_geometric_mean_one_per_pass():
    graph, priors = satellites_case([0.8, 1.0, 1.25])
    maps, report = variance_maps(graph, priors, mode="m", window=31)
    assert report["share_at_bounds"]["m_lower"] == report["share_at_bounds"]["m_upper"] == 0.0
    applied = [v for row in maps for v in row.values()]  # prior 1: variance = m
    assert geometric_mean(applied) == pytest.approx(1.0, rel=1e-12)
    assert report["m_normalizer"] == pytest.approx((1.0 / 0.6745) ** 2, rel=1e-12)
    assert maps[0]["G01"] == pytest.approx(0.64, rel=1e-12)  # (0.8 / 1.0)^2


def test_normalized_m_ignores_the_overall_residual_level():
    # Residuals understate errors overall (D37); m only ranks satellites against each other.
    graph, priors = satellites_case([0.8, 1.0, 1.25])
    reference, _ = variance_maps(graph, priors, mode="m", window=31)
    for epoch in graph["epochs"]:
        epoch["code_residuals_m"] = {s: 0.1 * r for s, r in epoch["code_residuals_m"].items()}
    shrunk, report = variance_maps(graph, priors, mode="m", window=31)
    for a, b in zip(shrunk, reference, strict=True):
        for s in a:
            assert a[s] == pytest.approx(b[s], rel=1e-12)
    # The declared (unnormalized) rule would have put every code on the 0.5 floor here.
    assert max((0.125 / 0.6745) ** 2, 0.5) == 0.5
    assert report["share_at_bounds"]["m_lower"] == 0.0


def test_m_bounds_clip_after_normalization():
    assert M_BOUNDS == (0.5, 100.0)
    graph, priors = satellites_case([1e-3, 1.0, 1.0, 1.0, 1e3])  # geometric mean of raw m: 1 unit
    maps, report = variance_maps(graph, priors, mode="m", window=31)
    assert {row["G01"] for row in maps} == {0.5}
    assert {row["G05"] for row in maps} == {100.0}
    assert all(row["G02"] == pytest.approx(1.0) for row in maps)
    assert report["share_at_bounds"]["m_lower"] == pytest.approx(0.2)
    assert report["share_at_bounds"]["m_upper"] == pytest.approx(0.2)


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
    rows = [{"G01": float(v)} for v in series] + [{}] + [{"G01": 2.0}] * 40
    graph = graph_from(rows)
    priors = [{s: 1.0 for s in row} for row in rows]
    maps, report = variance_maps(graph, priors, mode="m", window=31)
    # One normalizer per pass, so ratios of m are ratios of raw scales.
    # last epoch of track 1: samples 9..39 -> values 1.0..4.0, median 2.5
    # first epoch of track 1: samples 0..30 -> values 0.1..3.1, median 1.6
    # first epoch of track 2: only track-2 samples (constant 2.0)
    assert report["share_at_bounds"]["m_lower"] == report["share_at_bounds"]["m_upper"] == 0.0
    assert maps[39]["G01"] / maps[0]["G01"] == pytest.approx((2.5 / 1.6) ** 2)
    assert maps[41]["G01"] / maps[0]["G01"] == pytest.approx((2.0 / 1.6) ** 2)


def short_track_case(seed=8):
    """Two long tracks (G01, G02) and E05 on 3-epoch tracks with large residuals."""
    rng = np.random.default_rng(seed)
    rows = []
    for t in range(80):
        row = {"G01": float(ar1(rng, 0.7, 1)[0]), "G02": float(2 * rng.standard_normal())}
        if t % 8 < 3:  # E05 present 3 of every 8 epochs: tracks of length 3
            row["E05"] = float(5 * rng.standard_normal())
        rows.append(row)
    return graph_from(rows), [{s: 1.0 for s in row} for row in rows]


def test_short_tracks_get_the_pooled_m_and_the_median_long_track_f():
    assert MIN_TRACK == 10
    graph, priors = short_track_case()
    maps, report = variance_maps(graph, priors, mode="mf", window=31)
    short_z = [
        e["code_residuals_m"]["E05"] for e in graph["epochs"] if "E05" in e["code_residuals_m"]
    ]
    pooled_raw = (np.median(np.abs(short_z)) / 0.6745) ** 2
    m_short = np.clip(pooled_raw / report["m_normalizer"], *M_BOUNDS)
    assert report["short_track"]["m"] == pytest.approx(m_short)
    long_f = []
    f_maps, _ = variance_maps(graph, priors, mode="f", window=31)
    for row in f_maps:
        long_f += [row[s] for s in ("G01", "G02")]
    assert report["short_track"]["f"] == pytest.approx(np.median(long_f))
    e05 = [row["E05"] for row in maps if "E05" in row]
    assert e05 and all(v == pytest.approx(m_short * np.median(long_f)) for v in e05)
    assert report["fallbacks"]["short_track"] == len(e05) == len(short_z)
    assert m_short > 1.0  # the noisy intermittent satellite is not treated as average


def test_short_track_pooling_respects_mode():
    graph, priors = short_track_case()
    m_maps, m_rep = variance_maps(graph, priors, mode="m", window=31)
    f_maps, f_rep = variance_maps(graph, priors, mode="f", window=31)
    assert {row["E05"] for row in m_maps if "E05" in row} == {m_rep["short_track"]["m"]}
    assert {row["E05"] for row in f_maps if "E05" in row} == {f_rep["short_track"]["f"]}


def test_a_track_of_exactly_ten_uses_its_own_history():
    graph, priors = series_graph(np.random.default_rng(9).standard_normal(10))
    _, report = variance_maps(graph, priors, mode="m", window=31)
    assert report["fallbacks"]["short_track"] == 0


def test_only_short_tracks_cannot_be_normalized():
    graph, priors = series_graph(np.ones(9))
    with pytest.raises(ValueError, match="long track"):
        variance_maps(graph, priors, mode="mf", window=31)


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
    base = {"G01": 4.0, "C20": 7.0, "E05": 5.5}  # fixed per satellite (no hash(): randomized)
    priors = [{s: base[s] + 0.01 * (t % 7) for s in row} for t, row in enumerate(rows)]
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
    del rng
    g, p = satellites_case([2.0, 1.0, 1.0])
    var1, _ = variance_maps(g, p, mode="m", window=31)
    # A uniform change of the prior passes straight through: the overall level is the prior's.
    var4, _ = variance_maps(g, [{s: 4.0 for s in row} for row in p], mode="m", window=31)
    for r1, r4 in zip(var1, var4, strict=True):
        for s in r1:
            assert r4[s] == pytest.approx(4 * r1[s])
    # Away from the bounds v0 * m = (residual scale)^2 / (shared normalizer): the prior's
    # per-satellite shape cancels and only its geometric mean sets the level. Quadrupling one
    # of three equally sampled satellites' priors raises that mean, so every variance rises
    # by 4^(1/3), and m itself falls by 4 for that satellite relative to the others.
    # (G01: m 4^(2/3) before, 1 after; G02, G03: 4^(-1/3) before, 1 after: inside bounds.)
    p_one = [{s: (4.0 if s == "G01" else 1.0) for s in row} for row in p]
    var_one, _ = variance_maps(g, p_one, mode="m", window=31)
    for r1, r_one in zip(var1, var_one, strict=True):
        for s in r1:
            assert r_one[s] == pytest.approx(r1[s] * 4 ** (1 / 3))
        m_ratio_before = r1["G01"] / r1["G02"]
        m_ratio_after = (r_one["G01"] / 4.0) / r_one["G02"]
        assert m_ratio_after == pytest.approx(m_ratio_before / 4)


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
    assert report["m_normalizer"] > 0
    assert set(report["short_track"]) == {"codes", "m", "f", "pooled_raw_m"}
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
