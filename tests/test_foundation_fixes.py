"""Regression coverage for the four foundational review findings."""

import json
import runpy
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from gnss_imu_fgo import workflow
from gnss_imu_fgo.evaluation import batch_audit
from gnss_imu_fgo.gnss.provider import PIN, GpsProvider
from gnss_imu_fgo.io.output import check_new_file

ROOT = Path(__file__).parents[1]


def test_forward_only_selector_cannot_leak_state_between_provider_evaluations():
    nav = SimpleNamespace(
        eph=[(7200, 0), (7200, None), (14400, 100)],
        eph_index=np.ones(200, dtype=int) * 2,
        ion=np.zeros((2, 4)),
    )

    def select(local, t, sat):
        assert local.eph is nav.eph  # read-only orbital data stays shared
        best, distance = None, float("inf")
        for index in range(int(local.eph_index[sat]), len(local.eph)):
            toe, offset = local.eph[index]
            if offset is None:
                continue
            dt = abs(t - toe)
            if dt > distance:
                break
            distance = dt
            best = SimpleNamespace(toe=toe, offset=offset, tgd=[0], sva=2.4, svh=0)
            local.eph_index[sat] = max(0, index - 1)
        return best

    gn = SimpleNamespace(
        time2gpst=lambda t: (2200, t),
        timeadd=lambda t, dt: t + dt,
        rCST=SimpleNamespace(CLIGHT=299792458),
        ecef2pos=lambda p: p,
        geodist=lambda s, p: (np.linalg.norm(s - p), (s - p) / np.linalg.norm(s - p)),
        satazel=lambda p, e: (0, 0.7),
        ionmodel=lambda *a: 0,
        tropmodel=lambda *a: (0, 0, 0),
    )
    eph = SimpleNamespace(
        seleph=select,
        ephclk=lambda t, e: 1e-5,
        satpos=lambda t, e: (np.array([2.6e7 + e.offset, 1e7, 1e7, 0, 0, 0]), 0, 0),
    )
    provider = GpsProvider(gn, eph, nav, revision=PIN)

    def obs(t):
        return SimpleNamespace(t=t, sat=[1], P=np.array([[2.4e7]]), S=np.array([[35]]))

    position = [6378137, 0, 0]
    expected = {t: provider.records(obs(t), position) for t in (10799, 10801)}
    for t in (10801, 10799, 10801, 10799):
        assert provider.records(obs(t), position) == expected[t]
        assert provider.evaluate(obs(t), position, 0)[0].usable
    assert expected[10799][0].toe_gps_s != expected[10801][0].toe_gps_s
    np.testing.assert_array_equal(nav.eph_index, np.ones(200) * 2)
    # Exact tie retains upstream <= tie behavior: later time-sorted record wins.
    assert provider.select_ephemeris(10800, 1).toe == 14400


def test_selector_exception_does_not_change_navigation_cursor():
    nav = SimpleNamespace(eph_index=np.array([7, 9]))

    def broken(local, time, sat):
        local.eph_index[1] = 99
        raise RuntimeError("component failure")

    p = GpsProvider(None, SimpleNamespace(seleph=broken), nav, revision=PIN)
    with pytest.raises(RuntimeError, match="component failure"):
        p.select_ephemeris(0, 1)
    np.testing.assert_array_equal(nav.eph_index, [7, 9])


@pytest.mark.parametrize(
    "target",
    [
        "observation",
        "navigation",
        "plan",
        "symlink",
        "raw_child",
        "component_child",
        "plan_child",
        "existing",
    ],
)
def test_inventory_rejects_unsafe_outputs_before_loading(tmp_path, monkeypatch, target):
    raw, component, prior = (tmp_path / n for n in ("raw", "component", "prior"))
    obs, nav, plan = raw / "obs", raw / "nav", prior / "plan.json"
    for p in (obs, nav, plan):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("unchanged")
    existing = tmp_path / "existing.json"
    existing.write_text("preserved")
    alias = tmp_path / "alias"
    alias.symlink_to(obs)
    outputs = {
        "observation": obs,
        "navigation": nav,
        "plan": plan,
        "symlink": alias,
        "raw_child": raw / "new.json",
        "component_child": component / "new.json",
        "plan_child": prior / "new.json",
        "existing": existing,
    }
    module = runpy.run_path(str(ROOT / "experiments/completed/doppler_initialization/investigate.py"))

    def unexpected(*args, **kwargs):
        pytest.fail("Unsafe output reached provider loader")

    monkeypatch.setitem(module["main"].__globals__, "load_gps", unexpected)
    monkeypatch.setattr(
        "sys.argv",
        [
            "investigate.py",
            "--component",
            str(component),
            "--observations",
            str(obs),
            "--navigation",
            str(nav),
            "--plan",
            str(plan),
            "--output",
            str(outputs[target]),
        ],
    )
    with pytest.raises((ValueError, FileExistsError)):
        module["main"]()
    assert all(p.read_text() == "unchanged" for p in (obs, nav, plan))
    assert existing.read_text() == "preserved"


def test_output_guard_preserves_sources_and_concurrent_artifact(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError, match="sources"):
        check_new_file(Path("sources/new.json"))
    output = check_new_file(tmp_path / "new.json")
    output.write_text("another process finished first")
    with pytest.raises(FileExistsError), output.open("x"):
        pass
    assert output.read_text() == "another process finished first"


def test_manifest_rejects_legacy_changed_missing_and_unknown_artifacts(tmp_path):
    from gnss_imu_fgo.baseline import sha

    paths = [tmp_path / n for n in ("preparation.json", "graph-1.json")]
    for p in paths:
        p.write_text("original")
    manifest = {p.name: sha(p) for p in paths}
    case = {"artifact_sha256": manifest}
    batch_audit.verify_fused_artifacts(tmp_path, case)
    with pytest.raises(ValueError, match="Legacy"):
        batch_audit.verify_fused_artifacts(tmp_path, {})
    with pytest.raises(ValueError, match="Unknown"):
        batch_audit.verify_fused_artifacts(tmp_path, {"artifact_sha256": {**manifest, "../x": "x"}})
    paths[1].write_text("changed")
    with pytest.raises(ValueError, match="changed"):
        batch_audit.verify_fused_artifacts(tmp_path, case)
    paths[1].unlink()
    with pytest.raises(FileNotFoundError):
        batch_audit.verify_fused_artifacts(tmp_path, case)


@pytest.mark.parametrize("missing", ["all", "one"])
def test_missing_saved_residuals_cannot_pass_complete_audit(tmp_path, monkeypatch, missing):
    fixture = runpy.run_path(str(ROOT / "tests/test_batch_audit.py"))["audit_fixture"]
    fixture(tmp_path, monkeypatch, completed=True)
    path = tmp_path / "batch/window_0000_diagnostic/run/base/graph-1.json"
    graph = json.loads(path.read_text())
    if missing == "all":
        for e in graph["epochs"]:
            e["code_residuals_m"] = {}
    else:
        graph["epochs"][0]["code_residuals_m"].pop("G01")
    path.write_text(json.dumps(graph))
    result, _ = batch_audit.audit(tmp_path, tmp_path / "raw", tmp_path / "component")
    assert result["complete"] is False
    assert "residual set" in result["windows"][0]["error"]


def test_legitimate_code_free_epoch_counts_zero_without_adding_final_usable_codes(
    tmp_path, monkeypatch
):
    fixture = runpy.run_path(str(ROOT / "tests/test_batch_audit.py"))["audit_fixture"]
    fixture(tmp_path, monkeypatch, completed=True)
    path = tmp_path / "batch/window_0000_diagnostic/run/base/graph-1.json"
    graph = json.loads(path.read_text())
    graph["epochs"][1].update(admitted_satellites=[], code_residuals_m={}, clock_m=None)
    path.write_text(json.dumps(graph))
    result, _ = batch_audit.audit(tmp_path, tmp_path / "raw", tmp_path / "component")
    assert result["complete"] is True
    item = result["windows"][0]
    assert item["fused_residual_replay_expected"] == item["fused_residual_replay_count"] == 15


def test_admission_rejects_duplicate_satellites_invalid_clock_and_nonfinite_residual():
    base = {"admitted_satellites": ["G01"], "code_residuals_m": {"G01": 0}, "clock_m": 10}
    assert batch_audit.validate_admission({"code_admission_schema": 1, "epochs": [base]}) == [1]
    for change in (
        {"admitted_satellites": ["G01", "G01"]},
        {"clock_m": None},
        {"code_residuals_m": {"G01": np.nan}},
    ):
        with pytest.raises(ValueError):
            batch_audit.validate_admission(
                {"code_admission_schema": 1, "epochs": [{**base, **change}]}
            )


def test_outage_compact_export_uses_paired_support_and_retains_all_epoch_error():
    evaluation = {
        "fused_all_matched": {"epochs": 2, "horizontal_m": {"rmse": 70.714}},
        "common_epoch_fused": {"epochs": 1, "horizontal_m": {"rmse": 1}},
        "common_epoch_gnss": {"epochs": 1, "horizontal_m": {"rmse": 1}},
    }
    fields = workflow.metric_summary(evaluation)
    assert fields["metric_epoch_counts"] == {"fused_all_matched": 2, "common": 1}
    assert fields["paired_fused_metrics"] == fields["gnss_seed_metrics"] == {"horizontal_m": 1}
    assert fields["metrics"]["horizontal_m"] == 70.714
    batch = {
        "jobs": [
            {
                "interval": "test",
                "category": "test",
                "template": "test",
                "status": "completed",
                **fields,
            }
        ],
        "unfilled_categories": [],
    }
    _, text = workflow.compact(batch)
    assert "Paired epochs" in text and "| 1 | 1 | 1 |" in text
    evaluation["common_epoch_gnss"]["epochs"] = 2
    with pytest.raises(ValueError, match="support"):
        workflow.metric_summary(evaluation)


def test_legacy_compact_summary_does_not_invent_paired_metric_support():
    job = {
        "interval": "legacy",
        "category": "test",
        "template": "test",
        "status": "completed",
        "metrics": {"horizontal_m": 70},
        "gnss_seed_metrics": {"horizontal_m": 1},
    }
    review, text = workflow.compact({"jobs": [job], "unfilled_categories": []})
    assert review["jobs"][0] == job
    assert "| — | — | — |" in text


@pytest.mark.parametrize(
    "script,options",
    [
        (
            "experiments/completed/provider_validation/check.py",
            ["component", "observations", "navigation", "reference"],
        ),
        (
            "experiments/completed/adapter_validation/check.py",
            ["component", "observations", "navigation", "reference"],
        ),
        (
            "experiments/completed/feasibility/gnss_probe.py",
            ["component", "observations", "navigation", "reference"],
        ),
        (
            "experiments/completed/gnss_discrepancy/investigate.py",
            ["component", "observations", "navigation", "c-measurements", "c-solutions"],
        ),
        ("experiments/completed/calibration_readiness/audit.py", ["raw", "upstream", "component"]),
        (
            "experiments/completed/prepared_fusion/check_medium_slicing.py",
            ["component", "observations", "navigation", "imu", "max-gap-s"],
        ),
        ("experiments/completed/feasibility/build_reference.py", ["rtklib"]),
        (
            "experiments/completed/gnss_discrepancy/run.py",
            ["rtklib", "component", "observations", "navigation"],
        ),
        ("experiments/completed/prepared_fusion/run.py", []),
        ("experiments/completed/synthetic_fusion/run.py", []),
        ("experiments/completed/feasibility/synthetic_graph.py", []),
    ],
)
def test_older_writers_reject_existing_output_before_computation(
    tmp_path, monkeypatch, script, options
):
    output = tmp_path / "existing"
    output.write_text("preserved")
    argv = [script, "--output", str(output)]
    for name in options:
        argv.extend(["--" + name, ".02" if name == "max-gap-s" else str(tmp_path / name / "input")])
    module = runpy.run_path(str(ROOT / script))
    monkeypatch.setattr("sys.argv", argv)
    with pytest.raises(FileExistsError):
        module["main"]()
    assert output.read_text() == "preserved"


def test_existing_inventory_remains_usable_as_explicitly_historical_provenance():
    import sys

    sys.path.insert(0, str(ROOT / "experiments/completed/doppler_initialization"))
    try:
        module = runpy.run_path(str(ROOT / "experiments/completed/doppler_initialization/solve.py"))
    finally:
        sys.path.pop(0)
    fingerprint = module["LEGACY_INVENTORY_SCRIPT"]
    assert "historical" in module["inventory_script_status"]({"script_sha256": fingerprint})
    with pytest.raises(ValueError, match="Unknown inventory"):
        module["inventory_script_status"]({"script_sha256": "unknown"})
