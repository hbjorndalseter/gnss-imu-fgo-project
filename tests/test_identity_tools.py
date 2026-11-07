"""D56 T2 tools: end-to-end identity check and solve-input fingerprints (no data needed)."""

import importlib.util
import json
from pathlib import Path

import gtsam
import numpy as np

TOOLS = Path(__file__).parents[1] / "tools"
DECLARED = {
    "max_position_difference_m": 1e-6,
    "max_relative_final_cost_difference": 1e-9,
    "iterations_equal": True,
}


def tool(name):
    spec = importlib.util.spec_from_file_location(name, TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_run(path, shift=0.0, iterations=12, cost=100.0, map_value=1.0):
    path.mkdir()
    graph = {
        "epochs": [{"antenna_ecef_m": [1.0 + shift, 2.0, 3.0]}],
        "iterations": iterations,
        "final_cost": cost,
    }
    (path / "graph.json").write_text(json.dumps(graph))
    (path / "vce_code_variances_primary.json").write_text(json.dumps([{"G01": map_value}]))
    return path


def test_identity_check_passes_on_identical_runs_and_names_each_failure(tmp_path):
    check = tool("medium_identity_check").check
    ref = write_run(tmp_path / "ref")
    same = check(write_run(tmp_path / "same"), ref, DECLARED)
    assert same["identity"]["passed"]
    assert same["sha256_equal"]["graph.json"] is True
    moved = check(write_run(tmp_path / "moved", shift=2e-6, iterations=13), ref, DECLARED)
    assert not moved["identity"]["passed"]
    assert any("positions differ" in f for f in moved["identity"]["failures"])
    assert "iteration counts differ" in moved["identity"]["failures"]
    other_map = check(write_run(tmp_path / "map", map_value=2.0), ref, DECLARED)
    assert other_map["identity"]["passed"]
    assert other_map["sha256_equal"]["vce_code_variances_primary.json"] is False


def test_fingerprint_hashes_exact_floats_and_compare_names_differing_parts():
    fp = tool("solve_input_fingerprint")
    pose = gtsam.Pose3(gtsam.Rot3(), np.array([1.0, 2.0, 3.0]))
    assert fp.digest([pose, 0.1]) == fp.digest([pose, 0.1])
    assert fp.digest([pose, 0.1]) != fp.digest([pose, np.nextafter(0.1, 1.0)])
    a = {"code_revision": "a", "runs": {"X": {"total": "1", "parts": {"seeds": "s", "e": "e"}}}}
    b = {"code_revision": "b", "runs": {"X": {"total": "2", "parts": {"seeds": "t", "e": "e"}}}}
    result = fp.compare(a, b)
    assert not result["all_identical"] and result["runs"]["X"] == "differs: ['seeds']"
    assert fp.compare(a, a)["all_identical"]
    assert not fp.compare(a, {"runs": {}})["all_identical"]
