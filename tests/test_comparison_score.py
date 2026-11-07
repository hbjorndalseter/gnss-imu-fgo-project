"""Frozen D53 scoring on synthetic runs: classes, cross-check, start reading, failures."""

import json
from pathlib import Path

import numpy as np
import pytest

from gnss_imu_fgo.evaluation import comparison_score as cs

PROTOCOL = Path(__file__).resolve().parents[1] / (
    "experiments/uncertainty_model_comparison/protocol_medium.json"
)


def scoring():
    return json.loads(PROTOCOL.read_text())["scoring"]


def synthetic_run(scale, n=300, seed=0):
    rng = np.random.default_rng(seed)
    # Errors correlated over about 20 s, like the real drive (smoothed white noise).
    white = rng.standard_normal((n + 40, 2))
    kernel = np.ones(20) / np.sqrt(20)
    base = np.stack([np.convolve(white[:, i], kernel, "valid")[:n] for i in range(2)], 1)
    err = base * 3.0 * scale
    cov = np.tile(np.eye(2) * 9.0, (n, 1, 1))
    times = np.arange(n, dtype=float)
    return {
        "times": times,
        "canyon": times < 100,
        "cov": cov,
        "ref_cov": np.zeros_like(cov),
        "err": {"imu_point": err, "antenna_point": err + 0.01},
        "up": {"imu_point": err[:, 0], "antenna_point": err[:, 0], "var": cov[:, 0, 0]},
        "imu_only_gap": None,
        "frame_origin_ecef_m": [0.0, 0.0, 0.0],
        "dropped_without_truth": 1,
        "variance_factors": {"k2_code": 1.5, "k2_doppler": 2.0},
    }


def summary_for(run):
    rmse = float(np.sqrt(np.mean(np.sum(run["err"]["antenna_point"] ** 2, axis=1))))
    return {"metrics": {"fused_gnss_epochs": {"horizontal_error_m": {"rmse": rmse}}}}


def test_claim_class_needs_both_block_lengths():
    def r(lo, hi):
        return {"rmse_difference_m": {"ci95": [lo, hi]}}

    assert cs.claim_class([r(-2, -0.1), r(-2.5, -0.2)]) == "better"
    assert cs.claim_class([r(0.1, 2), r(0.2, 3)]) == "worse"
    assert cs.claim_class([r(-2, -0.1), r(-2.5, 0.1)]) == "not_resolved"  # 60 s overlaps zero
    with pytest.raises(ValueError):
        cs.claim_class([])


def test_score_cells_classes_cross_check_and_start_reading():
    cells = [
        "U-L2",
        "U-C",
        "G-L2",
        "G-C",
        "A-L2",
        "A-C",
        "A-L2-ustart",
        "A-C-ustart",
        "A-L2-ablate",
    ]
    scale = {
        "U-L2": 1.0,
        "U-C": 1.0,
        "G-L2": 1.0,
        "G-C": 1.0,
        "A-L2": 0.5,
        "A-C": 0.5,
        "A-L2-ustart": 0.5,
        "A-C-ustart": 1.0,
        "A-L2-ablate": 1.0,
    }
    runs = {c: synthetic_run(scale[c]) for c in cells}
    summaries = {c: summary_for(runs[c]) for c in cells}
    summaries["G-C"]["metrics"]["fused_gnss_epochs"]["horizontal_error_m"]["rmse"] += 0.5
    missing = ["A-L2-norm", "A-C-norm", "A-L2-r10", "A-C-r10"]
    report = cs.score_cells(runs, summaries, scoring(), failed=missing)
    c = report["contrasts"]
    assert c["P1"]["accuracy"]["class"] == "better"
    assert c["P3"]["accuracy"]["class"] == "not_resolved"  # identical errors: difference 0
    assert [r["block_s"] for r in c["P1"]["accuracy"]["intervals"]] == [30, 60]
    # Same errors at the antenna, so the summary scorer agrees, except where G-C was shifted.
    assert c["P1"]["cross_check"]["agrees"] is True
    assert c["P2"]["cross_check"]["agrees"] is False and "P2" in report["cross_check_flagged"]
    assert set(c["P1"]["credibility"]) == {"plus_truth_sd", "residual_scaled_plus_truth_sd"}
    # S2 (A-C-ustart vs G-C) loses the gain: the conclusion depends on the start.
    reading = report["start_reading"]
    assert reading["pairs"]["P1"]["same_class"] is True
    assert reading["pairs"]["P2"]["classes"] == ["better", "not_resolved"]
    assert reading["verdict"] == "start_dependent"
    # D54: the ablated cell loses the gain, so the gain rests on the dominant tracks.
    assert report["ablation_reading"]["class"] == "not_resolved"
    assert report["ablation_reading"]["verdict"] == "gain_rests_on_dominant_tracks"
    assert c["D2"]["accuracy"]["class"] == "worse"
    # Failed cells are reported and their contrasts kept as missing, never dropped.
    assert report["failed_or_missing_cells"] == sorted(missing)
    assert c["E1"]["missing"] == ["A-L2-norm"]
    cell = report["cells"]["A-L2"]
    assert "iterated_trigger" not in cell["credibility"]  # retired (D53 G2-3)
    assert cell["accuracy"]["frozen"]["epochs"] == 300 and cell["dropped_without_truth"] == 1
    text = cs.tables(report)
    assert "start_dependent" in text and "FLAG" in text and "missing" in text
    assert "gain_rests_on_dominant_tracks" in text


def test_score_cells_refuses_different_epochs():
    runs = {"U-L2": synthetic_run(1.0), "G-L2": synthetic_run(1.0, n=299)}
    summaries = {c: summary_for(r) for c, r in runs.items()}
    with pytest.raises(ValueError, match="identical epochs"):
        cs.score_cells(runs, summaries, scoring())
