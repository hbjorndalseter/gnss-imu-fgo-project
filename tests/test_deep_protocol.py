"""Deep protocol (D56): declaration, held-out guard, and the Deep scoring settings."""

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import yaml

from gnss_imu_fgo import uncertainty_comparison as uc
from gnss_imu_fgo.evaluation import comparison_score as cs
from gnss_imu_fgo.evaluation import credibility as cred
from gnss_imu_fgo.full_sequence import held_out_permission

REPO = Path(__file__).resolve().parents[1]
DEEP = Path("experiments/uncertainty_model_comparison/protocol_deep.json")
MEDIUM = uc.DEFAULT_PROTOCOL


def test_deep_protocol_declares_the_d56_cells_and_keeps_the_medium_method():
    deep, medium = uc.load_protocol(REPO, DEEP), uc.load_protocol(REPO, MEDIUM)
    assert deep["dataset"] == "HK-Deep-Urban-1" and uc.held_out(deep) and uc.frozen(deep)
    assert deep["freeze"]["decision"] == "D57"
    assert list(deep["cells"]) == [
        "U-L2", "U-C", "G-L2", "G-C", "A-L2", "A-C", "A-L2-norm", "A-C-norm", "A-L2-r10", "A-C-r10"
    ]  # fmt: skip
    for cell, item in deep["cells"].items():
        assert item["map"] == medium["cells"][cell]["map"]
        assert item["config"].startswith("experiments/uncertainty_model_comparison/configs/deep/")
        assert "reuse" not in item
    for key in ("vce_specs", "normalized", "matched_settings"):
        assert deep[key] == medium[key]
    for key in ("start_validation", "start_sensitivity", "ablation", "carry"):
        assert key not in deep
    s, m = deep["scoring"], medium["scoring"]
    for key in ("primary", "blocks_s", "draws", "seed", "accuracy_point", "credibility_point"):
        assert s[key] == m[key]
    assert set(s["exploratory"]) == {"E1", "E2", "E3", "E4", "U1", "U2", "U3", "U4"}
    assert s["truth_sd_sha256"] is None and s["canyons_s"] == [] and s["q_strata"] is True
    assert deep["solver_check"]["frozen_must_not_converge"] is False
    assert "recorded_failure" not in deep["solver_check"]
    configs = {
        c: yaml.safe_load((REPO / i["config"]).read_text()) for c, i in deep["cells"].items()
    }
    assert uc.check_matched_settings(configs, deep["matched_settings"]["may_differ"])["matched"]


def plan_args(tmp_path, **kw):
    values = {
        "repo": str(REPO),
        "protocol": DEEP,
        "raw": str(tmp_path / "raw"),
        "component": str(tmp_path / "c"),
        "rtklib": None,
        "max_epochs": None,
        "output_root": tmp_path / "out",
        "tag": None,
        "allow_dirty": True,
    }
    values.update(kw)
    return SimpleNamespace(**values)


def test_unfrozen_deep_plans_only_truth_free_roots(tmp_path):
    unfrozen = json.loads((REPO / DEEP).read_text())
    unfrozen["freeze"] = {"status": "not frozen", "decision": None}
    copy = tmp_path / "protocol_deep_unfrozen.json"
    copy.write_text(json.dumps(unfrozen))
    with pytest.raises(SystemExit, match="held out"):
        uc.plan(plan_args(tmp_path, protocol=copy))
    root = uc.plan(plan_args(tmp_path, protocol=copy, max_epochs=40))
    manifest = json.loads((root / "manifest.json").read_text())
    assert manifest["classification"] == "smoke_truth_free"
    assert manifest["dataset"] == "HK-Deep-Urban-1"
    cmd = uc.Root(root).command("cfg.yaml", root / "U-L2")
    assert "--max-epochs" in cmd and "--protocol" not in cmd


def test_frozen_deep_plans_an_evaluation_root_whose_runs_carry_the_protocol(tmp_path):
    root = uc.plan(plan_args(tmp_path))
    manifest = json.loads((root / "manifest.json").read_text())
    assert manifest["classification"] == "held_out_frozen_evaluation"
    assert manifest["freeze"]["decision"] == "D57"
    cmd = uc.Root(root).command("cfg.yaml", root / "U-L2")
    assert "--max-epochs" not in cmd
    assert cmd[cmd.index("--protocol") + 1] == str(REPO / DEEP)


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def write_protocol(repo, freeze, dataset="HK-Deep-Urban-1"):
    path = repo / "protocol_deep.json"
    path.write_text(json.dumps({"dataset": dataset, "freeze": freeze}))
    return path


def test_held_out_permission_needs_a_committed_frozen_protocol(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "t@t")
    git(repo, "config", "user.name", "t")
    with pytest.raises(ValueError, match="held out"):
        held_out_permission("HK-Deep-Urban-1", None)
    path = write_protocol(repo, {"status": "not frozen", "decision": None})
    with pytest.raises(ValueError, match="not frozen"):
        held_out_permission("HK-Deep-Urban-1", path)
    path = write_protocol(repo, {"status": "frozen", "decision": "D57"})
    with pytest.raises(ValueError, match="not committed"):
        held_out_permission("HK-Deep-Urban-1", path)
    git(repo, "add", path.name)
    git(repo, "commit", "-q", "-m", "freeze")
    record = held_out_permission("HK-Deep-Urban-1", path)
    assert record["freeze"]["decision"] == "D57"
    with pytest.raises(ValueError, match="is not for"):
        held_out_permission("HK-Medium-Urban-1", path)
    path.write_text(path.read_text() + " ")
    with pytest.raises(ValueError, match="not committed"):
        held_out_permission("HK-Deep-Urban-1", path)


def test_reference_sds_must_span_the_truth_epochs():
    truth = pd.DataFrame({"gps_week": [2158.0, 2158.0], "gps_sow": [455342.0, 456880.0]})
    medium = (np.array([2158 * 604800.0 + 95593, 2158 * 604800.0 + 96379]), None, None)
    with pytest.raises(ValueError, match="not this drive"):
        cred.check_sd_covers_truth(medium, truth)
    deep = (np.array([2158 * 604800.0 + 455342, 2158 * 604800.0 + 456880]), None, None)
    cred.check_sd_covers_truth(deep, truth)


def test_no_canyon_split_gives_null_columns_and_quality_strata_are_diagnostic():
    err = np.array([[3.0, 4.0], [0.0, 1.0], [6.0, 8.0]])
    out = cs.horizontal_accuracy(err, None, np.array([1, 1, 5]))
    assert out["canyon_rmse_m"] is None and out["open_rmse_m"] is None
    assert out["quality_strata"]["1"]["epochs"] == 2
    assert out["quality_strata"]["5"]["rmse_m"] == pytest.approx(10.0)
    medium = cs.horizontal_accuracy(err, np.array([True, False, False]))
    assert "quality_strata" not in medium and medium["canyon_rmse_m"] == pytest.approx(5.0)


def test_deep_scoring_runs_without_split_reference_sds_or_start_cells():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "csd", Path(__file__).with_name("test_comparison_score.py")
    )
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    scoring = uc.load_protocol(REPO, DEEP)["scoring"]
    runs, summaries = {}, {}
    for k, (cell, scale) in enumerate((("G-L2", 1.0), ("A-L2", 0.6), ("A-C", 0.6), ("G-C", 1.0))):
        run = helper.synthetic_run(scale, seed=k)
        run.update(canyon=None, quality=np.where(run["times"] < 30, 5, 1))
        runs[cell], summaries[cell] = run, helper.summary_for(run)
    report = cs.score_cells(runs, summaries, scoring)
    assert report["start_reading"] is None and report["ablation_reading"] is None
    frozen = report["cells"]["A-L2"]["accuracy"]["frozen"]
    assert frozen["canyon_rmse_m"] is None and set(frozen["quality_strata"]) == {"1", "5"}
    split = report["cells"]["A-L2"]["credibility"]["points"]["imu_point"]["predicted"]["split"]
    assert split is None
    assert report["contrasts"]["P1"]["accuracy"]["class"] in {"better", "worse", "not_resolved"}
    assert "missing" in report["contrasts"]["P3"]
    assert "Start reading" not in cs.tables(report)


def test_deep_solver_check_reports_but_does_not_require_the_frozen_outcome(tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "tuc", Path(__file__).with_name("test_uncertainty_comparison.py")
    )
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    root = uc.plan(plan_args(tmp_path, max_epochs=60))
    helper.fake_stage1_from_linearization(root)
    result = helper.run_solver_check(root)
    for name in ("primary", "r10"):
        item = result["specs"][name]
        assert item["passed"] and item["criteria"]["frozen_does_not_converge"] is None
        assert item["frozen"]["map_equals_recorded"] is None
        assert isinstance(item["frozen"]["converged"], bool)  # reported
    assert result["linearization_equals_recorded"] is None
