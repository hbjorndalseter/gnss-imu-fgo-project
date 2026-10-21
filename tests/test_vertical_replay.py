"""Independent saved-state replay and vertical-mode invariance checks."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import gtsam
import numpy as np
import pytest
from test_graph_controls import fixture, run

from gnss_imu_fgo.evaluation.fusion_seed_comparison import controls_metadata

spec = importlib.util.spec_from_file_location(
    "vertical_replay", Path(__file__).resolve().parents[1] / "experiments/completed/vertical_replay/run.py"
)
replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)


def setup_case():
    frame, epochs, intervals, seeds, settings, controls = fixture()
    graph = run(frame, epochs, intervals, seeds, settings, controls)
    slices = [SimpleNamespace(samples=s) for s in intervals]
    metadata = controls_metadata(controls, frame, settings)
    return metadata, graph, epochs, slices


def test_replay_reconstructs_runtime_objective_without_optimizer(monkeypatch):
    metadata, graph, epochs, slices = setup_case()

    def forbidden(*args, **kwargs):
        raise AssertionError("Replay must not construct an optimizer")

    monkeypatch.setattr(gtsam, "LevenbergMarquardtOptimizer", forbidden)
    result = replay.replay(metadata, graph, epochs, slices)
    assert result["replayed_cost"] == pytest.approx(graph["final_cost"], abs=1e-7)
    for mode in result["vertical_modes"].values():
        a, b = mode["finite_differences"]
        for family in a["families"]:
            assert a["families"][family]["gradient"] == pytest.approx(
                b["families"][family]["gradient"], abs=1e-4
            )


def test_constant_vertical_velocity_preserves_imu_residual_but_wrong_positions_do_not():
    metadata, graph, epochs, slices = setup_case()
    values = replay.saved_values(graph["epochs"])
    factors = replay.build(metadata, epochs, slices)
    times = [e.gps_s for e in epochs]
    shifted = replay.vertical_mode(values, times, 5.0, drift=True)
    for family, _, f in factors:
        if family == "imu":
            np.testing.assert_allclose(f.whitenedError(shifted), f.whitenedError(values), atol=1e-8)
    # A velocity-only change is inconsistent with the unchanged positions.
    inconsistent = gtsam.Values(values)
    for i in range(len(times)):
        key = gtsam.symbol("v", i)
        inconsistent.update(key, values.atVector(key) + [0, 0, 5])
    assert any(
        np.linalg.norm(f.whitenedError(inconsistent) - f.whitenedError(values)) > 1
        for family, _, f in factors
        if family == "imu"
    )


def test_clock_profile_removes_mean_code_error_and_never_increases_code_cost():
    metadata, graph, epochs, slices = setup_case()
    values = replay.vertical_mode(
        replay.saved_values(graph["epochs"]), [e.gps_s for e in epochs], 2, drift=True
    )
    factors = replay.build(metadata, epochs, slices)
    profiled = replay.profile_clocks(factors, values)
    before, _ = replay.factor_costs(factors, values)
    after, _ = replay.factor_costs(factors, profiled)
    assert after["code"] <= before["code"] + 1e-8
    for i in range(len(epochs)):
        r = [
            float(np.asarray(f.unwhitenedError(profiled)).item())
            for family, j, f in factors
            if family == "code" and j == i
        ]
        if r:
            assert np.mean(r) == pytest.approx(0, abs=1e-6)
    assert after["imu"] == pytest.approx(before["imu"], abs=1e-10)


def test_replay_stops_on_cost_or_admission_mismatch():
    metadata, graph, epochs, slices = setup_case()
    with pytest.raises(ValueError, match="cost mismatch"):
        replay.replay(metadata, dict(graph, final_cost=graph["final_cost"] + 1), epochs, slices)
    metadata["admitted_satellites"][0].append("G99")
    with pytest.raises(ValueError, match="admission mismatch"):
        replay.replay(metadata, graph, epochs, slices)


def test_cli_refuses_output_inside_original_artifacts_before_creating_it(tmp_path, monkeypatch):
    import json
    import sys

    original = tmp_path / "original"
    original.mkdir()
    comparison = tmp_path / "comparison"
    comparison.mkdir()
    (comparison / "review.json").write_text(
        json.dumps(
            {"bound_original_and_bootstrap_artifacts": {str(original / "graph.json"): "digest"}}
        )
    )
    target = original / "new-replay"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run.py",
            "--comparison",
            str(comparison),
            "--component",
            str(tmp_path / "component"),
            "--raw",
            str(tmp_path / "raw"),
            "--output",
            str(target),
        ],
    )
    with pytest.raises(ValueError, match="overlaps immutable"):
        replay.main()
    assert not target.exists()
