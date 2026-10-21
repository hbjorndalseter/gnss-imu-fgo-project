"""Saved-row pairing, provenance and failure retention for the diagnostic audit."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location(
    "fusion_contribution_audit",
    Path(__file__).resolve().parents[1] / "experiments/completed/fusion_contribution/audit.py",
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def row(time, fused, code):
    return {
        "gps_s": time,
        "reference_status": "matched",
        "quality": 3,
        "fused_error_enu_m": fused,
        "gnss_error_enu_m": code,
    }


def test_pairing_keeps_full_coverage_separate_and_empty_is_not_zero():
    result = module.paired([row(1, [3, 4, 2], [0, 2, -3]), row(2, [6, 8, 4], None)])
    assert result["all_fused"]["epochs"] == 2
    assert result["paired_epochs"] == 1
    assert result["paired_fused"]["horizontal_m"]["rmse"] == 5
    assert result["paired_code"]["vertical_bias_m"] == -3
    assert module.paired([])["paired_fused"]["horizontal_m"] is None


def test_duplicate_nonfinite_and_unmatched_errors_are_rejected():
    good = row(1, [1, 2, 3], [4, 5, 6])
    with pytest.raises(ValueError, match="Duplicate"):
        module.paired([good, good])
    with pytest.raises(ValueError, match="Invalid"):
        module.paired([row(1, [np.nan, 2, 3], None)])
    with pytest.raises(ValueError, match="unmatched"):
        module.paired([dict(good, reference_status="truth_gap")])


def fixture(tmp_path):
    workflow, control = tmp_path / "workflow", tmp_path / "control"
    bound = {}

    def write(path, obj, bind=False):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(obj))
        if bind:
            bound[str(path.resolve())] = module.digest(path)
        return module.digest(path)

    windows = [
        {"id": "window_0100", "source_indices": [100, 101], "start_gps_s": 1},
        {"id": "window_0210", "source_indices": [210, 211], "start_gps_s": 20},
    ]
    planhash = write(workflow / "plan/plan.json", {"selected": windows})
    rows = [row(1, [3, 4, 2], [0, 2, -3]), row(2, [6, 8, 4], [0, 4, -6])]
    evaluation = {
        "rows": rows,
        "reference_point_policy": "raw exported point",
        "common_epoch_fused": module.metrics([r["fused_error_enu_m"] for r in rows]),
        "common_epoch_gnss": module.metrics([r["gnss_error_enu_m"] for r in rows]),
    }
    graph = {
        "status": "optimized",
        "iteration_limit_reached": False,
        "iterations": 4,
        "epochs": [{"velocity_enu_mps": [0, 0, 2], "code_residuals_m": {"G01": 1}}] * 2,
        "initialization": [{"usable": 1}] * 2,
    }
    base = workflow / "batch/window_0100_diagnostic/run"
    summary = {
        "selected_source_indices": [100, 101],
        "results": {"base": {"evaluation": {k: v for k, v in evaluation.items() if k != "rows"}}},
        "measurement_policy": {"signal": "GPS C1C"},
    }
    summaryhash = write(base / "summary.json", summary, True)
    write(base / "base/preparation.json", {"seed_velocity_enu_mps": [0, 0, 2]}, True)
    write(base / "base/graph-1.json", graph, True)
    write(
        base / "base/report.json",
        {
            "graph": graph,
            "evaluation": evaluation,
            "repeat_identical": True,
            "solve_runtime_s": [1, 1],
        },
    )
    jobs = [
        dict(w, interval=w["id"], template="diagnostic", status=status, result_sha256=summaryhash)
        for w, status in zip(windows, ["completed", "failed"])
    ]
    batchhash = write(
        workflow / "batch/batch.json",
        {"reserved_evaluated": False, "plan_sha256": planhash, "jobs": jobs},
    )
    write(
        control / "review.json",
        {
            "complete": True,
            "reserved_inspected": False,
            "truth_loaded": False,
            "input_sha256": {"plan": planhash, "batch": batchhash},
            "bound_original_and_bootstrap_artifacts": bound,
        },
    )
    return workflow, control, base


def test_bound_audit_retains_failed_selected_support(tmp_path):
    workflow, control, _ = fixture(tmp_path)
    result = module.audit(workflow, control)
    assert result["selected_epochs"] == 4
    assert result["pooled"]["paired_epochs"] == 2
    assert result["windows"][1]["comparison"]["paired_epochs"] == 0
    assert not result["fit_recomputed"] and not result["raw_truth_loaded"]


def test_modified_bound_graph_is_rejected(tmp_path):
    workflow, control, base = fixture(tmp_path)
    (base / "base/graph-1.json").write_text("{}")
    with pytest.raises(ValueError, match="hash mismatch"):
        module.audit(workflow, control)


def test_report_mismatch_is_rejected_without_loading_truth(tmp_path):
    workflow, control, base = fixture(tmp_path)
    report = base / "base/report.json"
    data = json.loads(report.read_text())
    data["evaluation"]["rows"][0]["gps_s"] = 50
    report.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="epoch mismatch"):
        module.audit(workflow, control)
