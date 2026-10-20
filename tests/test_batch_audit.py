import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from gnss_imu_fgo.evaluation import batch_audit as a
from gnss_imu_fgo.gnss.code_measurement import CodeResult, GpsCode, evaluate_code


def test_clock_only_allows_three_codes_without_claiming_position_solution():
    results = [
        CodeResult(f"G{i:02}", True, "usable", {"residual_m": value})
        for i, value in enumerate([100.0, 110.0, 90.0], 1)
    ]
    clock, centered = a.clock_residuals(results)
    assert clock == 100.0
    assert centered == {"G01": 0.0, "G02": 10.0, "G03": -10.0}
    assert a.clock_residuals([]) == (None, {})


def test_phase_steps_reset_on_gaps_flags_and_missing_values():
    previous = {"gps_s": 1.0, "code_m": 100.0, "phase_cycles": 10.0, "lli": 0}
    current = {**previous, "gps_s": 2.0, "code_m": 103.0, "phase_cycles": 20.0}
    assert a.phase_change(previous, current)["code_minus_carrier_step_m"] == pytest.approx(
        3 - 10 * a.C / 1575.42e6
    )
    for p, c, status in [
        (None, current, "first_or_missing"),
        (previous, {**current, "phase_cycles": None}, "first_or_missing"),
        (previous, {**current, "gps_s": 4.0}, "epoch_gap"),
        (previous, {**current, "lli": 1}, "lli_flagged"),
        ({**previous, "lli": 2}, current, "lli_flagged"),
    ]:
        result = a.phase_change(p, c)
        assert result["status"] == status and result["code_minus_carrier_step_m"] is None


def records(stamp=10.0):
    return [
        GpsCode(
            f"G{i + 1:02}",
            stamp,
            stamp - 0.08,
            0.0,
            2.1e7 + 10 * i,
            30.0,
            tuple(p),
            1e-5,
            2e-9,
            2.4,
            0,
            3.0,
            2.0,
            np.deg2rad(40),
            "synthetic",
        )
        for i, p in enumerate(
            [[2.5e7, 1e7, 1e7], [2.5e7, -1e7, 1e7], [2.5e7, 1e7, -1e7], [2.1e7, 0.0, 0.0]]
        )
    ]


def test_geometry_distinguishes_insufficient_codes_and_full_rank():
    p = np.array([6378137.0, 0.0, 0.0])
    rotation = a.enu_frame(p)
    assert a.geometry(records()[:3], p, rotation)["rank"] == 3
    assert a.geometry(records()[:3], p, rotation)["vdop"] is None
    full = a.geometry(records(), p, rotation)
    assert full["rank"] == 4 and full["vdop"] > 0 and full["pdop"] > 0


def truth(moving=False):
    return pd.DataFrame(
        {
            "gps_week": [0.0] * 6,
            "gps_sow": np.arange(10.0, 16.0),
            "longitude_deg": [0.0] * 6,
            "latitude_deg": [0.0] * 6,
            "height_m": np.arange(6.0) if moving else np.zeros(6),
            "quality": [2.0] * 6,
        }
    )


def test_seed_velocity_check_uses_same_displacement_interval_only():
    p = np.array([6378137.0, 0.0, 0.0])
    result = a.seed_velocity_audit(
        {"seed_velocity_enu_mps": [0.0, 0.0, 2.0]}, truth(True), 10.0, 5.0, a.enu_frame(p), 1.1
    )
    np.testing.assert_allclose(result["reference_displacement_enu_mps"], [0.0, 0.0, 1.0])
    np.testing.assert_allclose(result["difference_enu_mps"], [0.0, 0.0, 1.0])
    result = a.seed_velocity_audit(
        {"seed_velocity_enu_mps": [0.0, 0.0, 2.0]}, truth(True), 10.0, 6.0, a.enu_frame(p), 1.1
    )
    assert result["status"] == "reference_incomplete"


def audit_fixture(tmp_path, monkeypatch, completed=False, tampered=False):
    p = np.array([6378137.0, 0.0, 0.0])
    window = {
        "id": "window_0000",
        "category": "weaker_reception",
        "source_indices": list(range(6)),
        "start_gps_s": 10.0,
        "end_gps_s": 15.0,
    }
    plan = {"selected": [window]}
    batch = {
        "source_sha256": {},
        "jobs": [
            {
                "interval": "window_0000",
                "template": "diagnostic",
                "status": "completed" if completed else "failed",
            }
        ],
    }
    saved = {
        "status": "completed" if completed else "failed",
        "config": {
            "settings": {"code_variance_m2": 100.0},
            "reference": {"max_interpolation_gap_s": 1.1},
            "initialization": {"velocity_span_s": 5.0},
        },
        "measurement_policy": {"min_elevation_deg": 10.0, "max_ephemeris_age_s": 7200.0},
    }
    files = {k: tmp_path / k for k in ("observations", "navigation", "imu", "truth")}
    before = {k: "pin" for k in files}
    monkeypatch.setattr(
        a,
        "verify_workflow",
        lambda *args: (plan, batch, before, {("window_0000", "diagnostic"): saved}, {}),
    )
    monkeypatch.setattr(a, "input_files", lambda *args: files)
    monkeypatch.setattr(a, "sha", lambda *args: "pin")
    obs = [
        SimpleNamespace(
            t=t,
            sat=np.array([1, 2, 3]),
            P=np.ones((3, 1)) * 2.1e7,
            L=np.ones((3, 1)) * 1e8,
            S=np.ones((3, 1)) * 30,
            D=np.zeros((3, 1)),
            lli=np.zeros((3, 1)),
        )
        for t in range(10, 16)
    ]
    provider = SimpleNamespace(absolute=lambda t: float(t), records=lambda o, p: records(o.t)[:3])
    monkeypatch.setattr(
        a, "load_gps", lambda *args, **kwargs: (provider, SimpleNamespace(pos=p, obslist=obs))
    )
    monkeypatch.setattr(a, "load_ground_truth", lambda *args: truth())
    if completed:
        directory = tmp_path / "batch/window_0000_diagnostic/run/base"
        directory.mkdir(parents=True)
        graph = {"code_admission_schema": 1, "epochs": [], "initialization": []}
        for o in obs:
            residuals = {
                r.satellite: evaluate_code(r, p, 0.0, constant_variance_m2=100.0).terms[
                    "residual_m"
                ]
                for r in records(o.t)[:3]
            }
            if tampered:
                residuals["G01"] += 1.0
            graph["epochs"].append(
                {
                    "gps_s": float(o.t),
                    "antenna_ecef_m": p.tolist(),
                    "clock_m": 0.0,
                    "code_residuals_m": residuals,
                    "admitted_satellites": list(residuals),
                }
            )
            graph["initialization"].append({"converged": True, "antenna_ecef_m": p.tolist()})
        (directory / "graph-1.json").write_text(json.dumps(graph))
        (directory / "preparation.json").write_text(
            json.dumps(
                {"enu_to_ecef": a.enu_frame(p).tolist(), "seed_velocity_enu_mps": [0.0, 0.0, 1.0]}
            )
        )
        saved["results"] = {
            "base": {"artifact_sha256": {"preparation.json": "pin", "graph-1.json": "pin"}}
        }
    return tmp_path


def test_failed_three_satellite_window_is_audited_without_rerunning_fit(tmp_path, monkeypatch):
    root = audit_fixture(tmp_path, monkeypatch)
    review, details = a.audit(root, root / "raw", root / "component")
    item = review["windows"][0]
    assert item["status"] == "audited"
    assert item["job_outcomes"][0]["status"] == "failed"
    assert item["rank_deficient_epochs"] == 6
    assert item["fused_signed_up_m"] is None
    assert review["reserved_scored"] is False and review["raw_files_unchanged"]
    assert len(details[0]["rows"]) == 6
    assert details[0]["rows"][0]["at_reference_point"]["clock_only_m"] is not None


@pytest.mark.parametrize("tampered", [False, True])
def test_saved_residual_replay_detects_mismatch(tmp_path, monkeypatch, tampered):
    root = audit_fixture(tmp_path, monkeypatch, completed=True, tampered=tampered)
    review, details = a.audit(root, root / "raw", root / "component")
    item = review["windows"][0]
    assert item["status"] == ("audit_failed" if tampered else "audited")
    assert item["fused_residual_replay_max_difference_m"] == pytest.approx(1.0 if tampered else 0.0)
    assert item["velocity_seed_check"]["difference_enu_mps"] == [0.0, 0.0, 1.0]
    assert len(details[0]["rows"]) == 6


def test_smoke_never_claims_complete_audit(tmp_path, monkeypatch):
    root = audit_fixture(tmp_path, monkeypatch)
    review, details = a.audit(root, root / "raw", root / "component", smoke=True)
    assert review["complete"] is False
    assert len(details[0]["rows"]) == 2


def test_frozen_plan_and_reserved_guard(tmp_path, monkeypatch):
    (tmp_path / "plan").mkdir()
    (tmp_path / "batch").mkdir()
    monkeypatch.setattr(a, "input_files", lambda *args: {})
    window = {
        "id": "window_0000",
        "pool": "reserved",
        "start_gps_s": 10.0,
        "end_gps_s": 15.0,
        "source_indices": list(range(6)),
    }
    plan = {
        "selected": [window],
        "truth_used_for_selection": False,
        "input_sha256": {},
        "split_gps_s": 20.0,
        "policy": {"split_guard_s": 1.0},
    }
    plan_path = tmp_path / "plan/plan.json"
    plan_path.write_text(json.dumps(plan))
    batch = {
        "plan_sha256": a.sha(plan_path),
        "input_sha256": {},
        "source_sha256": a.source_hashes(),
        "jobs": [],
    }
    (tmp_path / "batch/batch.json").write_text(json.dumps(batch))
    with pytest.raises(ValueError, match="Reserved windows"):
        a.verify_workflow(tmp_path, tmp_path / "raw")
    plan["selected"][0]["pool"] = "development"
    plan_path.write_text(json.dumps(plan))
    with pytest.raises(ValueError, match="selection provenance"):
        a.verify_workflow(tmp_path, tmp_path / "raw")


def test_saved_summary_and_model_changes_are_rejected(tmp_path, monkeypatch):
    (tmp_path / "plan").mkdir()
    directory = tmp_path / "batch/window_0000_diagnostic/run"
    directory.mkdir(parents=True)
    monkeypatch.setattr(a, "input_files", lambda *args: {})
    sources = a.source_hashes()
    plan = {
        "selected": [
            {
                "id": "window_0000",
                "pool": "development",
                "end_gps_s": 15.0,
                "source_indices": [0, 1],
            }
        ],
        "truth_used_for_selection": False,
        "input_sha256": {},
        "split_gps_s": 20.0,
        "policy": {"split_guard_s": 1.0},
    }
    plan_path = tmp_path / "plan/plan.json"
    plan_path.write_text(json.dumps(plan))
    result = {
        "input_sha256": {},
        "source_sha256": sources,
        "config_sha256": "config",
        "selected_source_indices": [0, 1],
        "status": "failed",
    }
    summary = directory / "summary.json"
    summary.write_text(json.dumps(result))
    batch = {
        "plan_sha256": a.sha(plan_path),
        "input_sha256": {},
        "source_sha256": sources,
        "jobs": [
            {
                "interval": "window_0000",
                "template": "diagnostic",
                "result_sha256": a.sha(summary),
                "config_sha256": "config",
            }
        ],
    }
    (tmp_path / "batch/batch.json").write_text(json.dumps(batch))
    a.verify_workflow(tmp_path, tmp_path / "raw")
    summary.write_text(json.dumps({**result, "status": "completed"}))
    with pytest.raises(ValueError, match="summary changed"):
        a.verify_workflow(tmp_path, tmp_path / "raw")
    monkeypatch.setattr(a, "source_hashes", lambda: {**sources, "gnss/provider.py": "changed"})
    with pytest.raises(ValueError, match="sources changed"):
        a.verify_workflow(tmp_path, tmp_path / "raw")
