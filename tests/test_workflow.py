import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import yaml

from gnss_imu_fgo import workflow as w


def fixture_data():
    policy = w.policy_read(Path("config/medium_workflow.yaml"))
    policy.update(split_guard_s=2.0, discovery_exclusion_gps_s=[0.0, 9.0], discovery_guard_s=0.0)
    times = np.arange(-0.1, 131.0, 0.01)
    rows = [
        {
            "source_index": i,
            "gps_s": float(i),
            "status": "converged",
            "usable_satellites": 6 + i % 3,
            "median_cn0_dbhz": float(20 + i % 25),
            "residual_rms_m": float(i % 7),
            "pdop": 3.0,
            "position_ecef_m": [float(i * (1 + i // 10)), 0.0, 0.0],
        }
        for i in range(130)
    ]
    data = {
        "complete": True,
        "truth_used": False,
        "input_sha256": {},
        "source_sha256": w.source_hashes(),
        "rows": rows,
        "imu": {
            "times": times.tolist(),
            "gyro_norm_radps": (0.01 + times / 100).tolist(),
            "accel_norm_mps2": (9.81 + 0.1 * np.sin(times)).tolist(),
        },
    }
    config, _ = w.load_config(Path("config/medium_diagnostic.yaml"))
    templates = {"diagnostic": {"config": config}}
    return data, policy, templates


def test_selection_truth_independence_disjointness_and_reservation():
    data, policy, templates = fixture_data()
    plan = w.make_plan(data, policy, templates)
    assert len(plan["selected"]) == 6
    assert plan["reserved_count"] == 3
    assert not plan["unfilled_categories"]
    assert [x["temporal_bin"] for x in plan["selected"]] == [0, 1, 2, 0, 1, 2]
    seen = set()
    for window in plan["selected"]:
        assert window["pool"] == "development"
        assert window["end_gps_s"] <= plan["split_gps_s"] - policy["split_guard_s"]
        assert not seen.intersection(window["source_indices"])
        seen.update(window["source_indices"])
    assert not seen.intersection(range(10))
    for row in data["rows"]:
        row["truth_error_m"] = -999999.0 if row["source_index"] < 50 else 999999.0
    assert w.make_plan(data, policy, templates)["selected"] == plan["selected"]
    assert w.make_plan(data, policy, templates) == w.make_plan(data, policy, templates)


def test_bad_reception_is_retained_and_technical_exclusions_are_recorded():
    data, policy, templates = fixture_data()
    for row in data["rows"][30:40]:
        row.update(
            status="insufficient_satellites",
            usable_satellites=2,
            residual_rms_m=None,
            pdop=None,
            median_cn0_dbhz=5.0,
            position_ecef_m=None,
        )
    plan = w.make_plan(data, policy, templates)
    weak = next(c for c in plan["selected"] if c["category"] == "weaker_reception")
    assert weak["id"] == "window_0030"
    assert weak["indicators"]["initializer_failures"] == 10
    data["rows"][41]["gps_s"] += 0.1
    keep = [not 55.0 < x < 55.1 for x in data["imu"]["times"]]
    for key in data["imu"]:
        data["imu"][key] = [x for x, kept in zip(data["imu"][key], keep, strict=True) if kept]
    plan = w.make_plan(data, policy, templates)
    reasons = {c["id"]: c.get("reason") for c in plan["candidates"]}
    assert reasons["window_0040"] == "non_1hz_gnss_cadence"
    assert reasons["window_0050"] == "imu_gap"
    assert reasons["window_0000"] == "previously_inspected_discovery"


def test_smoke_or_truth_based_survey_cannot_select():
    data, policy, templates = fixture_data()
    for changed in [{"complete": False}, {"truth_used": True}]:
        with pytest.raises(ValueError, match="complete truth-independent"):
            w.make_plan({**data, **changed}, policy, templates)


def test_ties_missing_categories_and_final_tail_are_explicit():
    data, policy, templates = fixture_data()
    policy["categories"] = ["stronger_reception", "weaker_reception"]
    for row in data["rows"]:
        row.update(median_cn0_dbhz=30.0, residual_rms_m=5.0, pdop=3.0, usable_satellites=6)
    plan = w.make_plan(data, policy, templates)
    assert [c["id"] for c in plan["selected"]] == ["window_0010", "window_0030"]
    policy["stride_epochs"] = 16
    plan = w.make_plan(data, policy, templates)
    assert plan["candidates"][-1]["reason"] == "incomplete_window"
    policy["categories"] = list(w.CATEGORIES)
    assert w.make_plan(data, policy, templates)["unfilled_categories"]


def test_fresh_output_guards(tmp_path):
    protected = tmp_path / "raw"
    protected.mkdir()
    with pytest.raises(ValueError):
        w.fresh(protected / "outputs", [protected])
    w.fresh(tmp_path / "results")
    with pytest.raises(FileExistsError):
        w.fresh(tmp_path / "results")


def frozen_batch(tmp_path, monkeypatch):
    data, policy, templates = fixture_data()
    plan = w.make_plan(data, policy, templates)
    plan["selected"] = plan["selected"][:2]
    plan["input_sha256"] = {}
    monkeypatch.setattr(w, "input_files", lambda raw: {})
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan))
    return plan, path


def test_batch_continues_failures_and_keeps_reserved_out(tmp_path, monkeypatch):
    plan, path = frozen_batch(tmp_path, monkeypatch)
    commands = []

    def fake_run(command, **kwargs):
        commands.append(command)
        output = Path(command[command.index("--output") + 1])
        output.mkdir()
        if len(commands) == 1:
            (output / "summary.json").write_text(
                json.dumps({"status": "failed", "error": "GNSS seed failure"})
            )
            return SimpleNamespace(returncode=1)
        window = plan["selected"][1]
        case = {
            "evaluation": {
                "fused_all_matched": {"epochs": 10, "horizontal_m": {"rmse": 5.0}},
                "common_epoch_fused": {"epochs": 10, "horizontal_m": {"rmse": 5.0}},
                "common_epoch_gnss": {"epochs": 10, "horizontal_m": {"rmse": 6.0}},
                "fused_by_quality": {"2": {"epochs": 10}},
                "truth_match_fraction": 1.0,
            },
            "repeat_identical": True,
        }
        (output / "summary.json").write_text(
            json.dumps(
                {
                    "status": "completed",
                    "raw_files_unchanged": True,
                    "selected_source_indices": window["source_indices"],
                    "source_sha256": plan["source_sha256"],
                    "input_sha256": plan["input_sha256"],
                    "config_sha256": w.sha(Path(command[command.index("--config") + 1])),
                    "results": {"base": case},
                }
            )
        )
        (output / "base").mkdir()
        (output / "base/graph-1.json").write_text(
            json.dumps({"iterations": 5, "covariance_diagnostics": {"method": "gtsam"}})
        )
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(w.subprocess, "run", fake_run)
    output = w.fresh(tmp_path / "batch")
    batch = w.batch_run(plan, path, tmp_path / "raw", tmp_path / "component", output, 2)
    assert len(commands) == 2
    assert [j["status"] for j in batch["jobs"]] == ["failed", "completed"]
    assert batch["reserved_evaluated"] is False
    review = json.loads((output / "review.json").read_text())
    assert review["counts"] == {"completed": 1, "failed": 1}
    assert review["jobs"][0]["error"] == "GNSS seed failure"
    assert review["jobs"][1]["gnss_seed_metrics"]["horizontal_m"] == 6.0
    config_path = Path(commands[0][commands[0].index("--config") + 1])
    config = yaml.safe_load(config_path.read_text())
    assert config["settings"] == plan["templates"]["diagnostic"]["config"]["settings"]
    assert config["segment"]["expected_epochs"] == 10
    assert config["cases"]["base"]["noise_density_scale"] == 1.0


def test_changed_inputs_source_or_reserved_selection_rejected(tmp_path, monkeypatch):
    plan, path = frozen_batch(tmp_path, monkeypatch)
    for change, match in [
        ({"source_sha256": {}}, "Source changed"),
        ({"input_sha256": {"imu": "different"}}, "Raw inputs changed"),
    ]:
        with pytest.raises(ValueError, match=match):
            w.batch_run(
                {**plan, **change}, path, tmp_path / "raw", tmp_path / "component", tmp_path, 2
            )
    plan["selected"][0]["pool"] = "reserved"
    with pytest.raises(ValueError, match="reserved"):
        w.batch_run(plan, path, tmp_path / "raw", tmp_path / "component", tmp_path, 2)


def test_cli_failure_protects_immutable_roots_from_survey(tmp_path, monkeypatch):
    data, _, _ = fixture_data()
    raw = tmp_path / "raw"
    raw.mkdir()
    data["protected_roots"] = [str(raw)]
    path = tmp_path / "survey.json"
    path.write_text(json.dumps(data))
    monkeypatch.setattr(
        "sys.argv", ["workflow", "plan", "--survey", str(path), "--output", str(raw / "plan")]
    )
    with pytest.raises(ValueError, match="outside"):
        w.main()
    assert not (raw / "plan").exists()


def test_all_orchestrates_fresh_processes_without_reserved_execution(tmp_path, monkeypatch):
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        assert kwargs["check"] is True
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(w.subprocess, "run", run)
    monkeypatch.setattr(
        "sys.argv",
        [
            "workflow",
            "all",
            "--raw",
            str(tmp_path / "raw"),
            "--component",
            str(tmp_path / "component"),
            "--output",
            str(tmp_path / "workflow"),
        ],
    )
    w.main()
    assert [command[3] for command in calls] == ["survey", "plan", "run"]
    assert all("--reserved" not in command for command in calls)


def test_cli_bad_policy_records_failure_and_never_overwrites(tmp_path, monkeypatch):
    data, _, _ = fixture_data()
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    survey = inputs / "survey.json"
    survey.write_text(json.dumps(data))
    policy = inputs / "bad.yaml"
    policy.write_text("schema_version: 999\n")
    output = tmp_path / "plan"
    argv = [
        "workflow",
        "plan",
        "--survey",
        str(survey),
        "--policy",
        str(policy),
        "--output",
        str(output),
    ]
    monkeypatch.setattr("sys.argv", argv)
    with pytest.raises(ValueError, match="Unknown workflow policy"):
        w.main()
    before = (output / "failure.json").read_bytes()
    assert json.loads(before)["stage"] == "plan"
    with pytest.raises(FileExistsError):
        w.main()
    assert (output / "failure.json").read_bytes() == before
