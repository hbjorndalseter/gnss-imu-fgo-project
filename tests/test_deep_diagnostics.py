"""D58 diagnostics: weights, dominant tracks and the declared reading rule (synthetic)."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

PATH = Path(__file__).parents[1] / "experiments/uncertainty_model_comparison/deep_diagnostics.py"
spec = importlib.util.spec_from_file_location("deep_diagnostics", PATH)
dd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dd)


def test_epoch_weights_and_dominant_tracks():
    n_eff, top, count, _ = dd.epoch_weights({"G01": 1.0, "C27": 0.25, "E05": 1.0})
    assert count == 3 and top == pytest.approx(4 / 6)
    assert n_eff == pytest.approx(1 / ((4 / 6) ** 2 + 2 * (1 / 6) ** 2))
    assert dd.epoch_weights({})[2] == 0
    tracks = dd.dominant_tracks([{"G01": 1.0, "C27": 0.25}, {"C27": 0.25, "G21": 0.5}, {}])
    assert [t["satellite"] for t in tracks] == ["C27", "G21"]


def pair(rho, lo30, lo60, tertiles=(0.0, 0.5, 1.0), rho_n=0.1):
    ci = lambda lo: {"rho_d_share": {"ci95": [lo, lo + 0.4]}}
    return {
        "rho_d_share": rho,
        "rho_d_satellites": rho_n,
        "intervals": {"30": ci(lo30), "60": ci(lo60)},
        "mean_d_by_share_tertile_m": list(tertiles),
    }


def test_reading_rule_supported_mixed_and_not_supported():
    supported = {"a": pair(0.3, 0.05, 0.02), "b": pair(0.25, 0.1, 0.01)}
    assert dd.verdict(supported)["reading"] == "supported"
    mixed = {"a": pair(0.3, 0.05, 0.02), "b": pair(0.1, -0.1, -0.2)}
    assert dd.verdict(mixed)["reading"] == "mixed"
    flat = {"a": pair(0.05, -0.2, -0.3), "b": pair(-0.1, -0.5, -0.6)}
    assert dd.verdict(flat)["reading"] == "not_supported"
    tertiles_wrong = {"a": pair(0.3, 0.05, 0.02, (1.0, 0.5, 0.0)), "b": pair(0.3, 0.1, 0.1)}
    assert dd.verdict(tertiles_wrong)["reading"] == "mixed"
    geometry = dd.verdict({"a": pair(0.3, 0.05, 0.02, rho_n=-0.4), "b": pair(0.3, 0.1, 0.1)})
    assert geometry["geometry_at_least_as_strong"] == {"a": True, "b": False}


def test_pair_statistics_detects_a_planted_relation():
    rng = np.random.default_rng(1)
    n = 600
    times = np.arange(n, dtype=float)
    share = np.clip(0.3 + 0.2 * np.sin(times / 40) + 0.05 * rng.standard_normal(n), 0.05, 1)
    d = 10 * share + rng.standard_normal(n)
    out = dd.pair_statistics(times, d, share, rng.integers(5, 15, n).astype(float), np.abs(d))
    assert out["rho_d_share"] > 0.5
    assert out["intervals"]["60"]["rho_d_share"]["ci95"][0] > 0
    assert out["mean_d_by_share_tertile_m"][2] > out["mean_d_by_share_tertile_m"][0]
    assert dd.verdict({"x": out, "y": out})["reading"] == "supported"
