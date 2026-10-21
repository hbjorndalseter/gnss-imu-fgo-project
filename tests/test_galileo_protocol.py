"""Frozen support/control guards fail before optimization or truth parsing."""

import importlib.util
import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location(
    "galileo_protocol", Path(__file__).resolve().parents[1] / "experiments/completed/galileo_fusion/run.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
POLICY = json.loads(
    (Path(__file__).resolve().parents[1] / "config/galileo_fusion.json").read_text()
)


@pytest.mark.parametrize(
    "field,value",
    [
        ("code_variance_m2", 25.0),
        ("rate_sigma_mps", 2.0),
        ("max_iterations", 100),
        ("repeats", 1),
        ("deferred_window", None),
        ("primary_paired_epoch_ceiling", 60),
    ],
)
def test_protocol_refuses_tuning_or_changed_comparison_support(field, value):
    module.validate_policy(POLICY)
    with pytest.raises(ValueError, match="exact frozen"):
        module.validate_policy({**POLICY, field: value})


def test_source_bridge_requires_exact_approved_files_and_hashes():
    assert module.compatible_sources(
        {"a": "old", "b": "same"}, {"a": "new", "b": "same"}, {"a": "new"}
    ) == {"a": {"historical": "old", "current": "new"}}
    for current in ({"a": "unexpected", "b": "same"}, {"a": "new", "b": "changed"}):
        with pytest.raises(ValueError, match="Undeclared"):
            module.compatible_sources({"a": "old", "b": "same"}, current, {"a": "new"})


def prepared():
    seedprep = {
        "controls": {
            "admitted_satellites": [["G01"] for _ in range(10)],
            "settings": {"code_variance_m2": 100.0},
        },
        "seeds": [{"clock_m": 2.0} for _ in range(10)],
        "imu_slices": [{"pieces": 400} for _ in range(9)],
    }
    original = {
        "controls": deepcopy(seedprep["controls"]),
        "admissions": [{"gps_s": float(i), "rates": []} for i in range(10)],
    }
    prep = {
        **deepcopy(seedprep),
        "gps_rate_admissions": deepcopy(original["admissions"]),
        "mixed_admitted_satellites": [["G01", "E01"] for _ in range(10)],
        "galileo_admissions": [{"galileo": ["E01"], "rejections": {}} for _ in range(10)],
        "galileo_offset_seeds_m": [0.0] * 10,
    }
    return prep, original, seedprep


@pytest.mark.parametrize("change", ["seed", "gps_support", "rate", "offset"])
def test_only_galileo_code_and_clock_additions_can_change(change):
    prep, original, seedprep = prepared()
    module.validate_preparation(prep, original, seedprep)
    if change == "seed":
        prep["seeds"][0]["clock_m"] = 0.0
    elif change == "gps_support":
        prep["mixed_admitted_satellites"][0] = ["E01"]
    elif change == "rate":
        prep["gps_rate_admissions"][0]["rates"] = ["changed"]
    else:
        prep["galileo_offset_seeds_m"][0] = 4.0
    with pytest.raises(ValueError):
        module.validate_preparation(prep, original, seedprep)


def test_modified_plan_fails_before_loading_or_optimizing(tmp_path, monkeypatch):
    plan = tmp_path / "plan.json"
    plan.write_text("{}")

    def forbidden(*args, **kwargs):
        raise AssertionError("No engine call after failed binding")

    monkeypatch.setattr(module, "load_gps_galileo", forbidden)
    monkeypatch.setattr(module, "solve_batch", forbidden)
    output = tmp_path / "new-fit"
    with pytest.raises(ValueError, match="plan hash mismatch"):
        module.fit(
            SimpleNamespace(
                plan=plan,
                expected_plan_sha256="0" * 64,
                component=tmp_path / "component",
                output=output,
            )
        )
    assert not output.exists()


def test_changed_input_blocks_evaluation_before_reference_helper(tmp_path, monkeypatch):
    fit = tmp_path / "fit"
    fit.mkdir()
    data = tmp_path / "bound.json"
    data.write_text("changed")
    (fit / "review.json").write_text(
        json.dumps(
            {
                "policy": POLICY,
                "source_sha256": {},
                "runner_sha256": module.sha(Path(module.__file__)),
                "input_sha256": {str(data): "0" * 64},
            }
        )
    )
    monkeypatch.setattr(module, "source_hashes", dict)

    def forbidden(*args, **kwargs):
        raise AssertionError("Reference helper must not run")

    monkeypatch.setattr(module.runpy, "run_path", forbidden)
    with pytest.raises(ValueError, match="Bound inputs"):
        module.evaluate(SimpleNamespace(fit=fit))


def test_relative_artifact_cannot_escape_report_tree(tmp_path):
    with pytest.raises(ValueError, match="escapes"):
        module.child(tmp_path, "../outside.json")
