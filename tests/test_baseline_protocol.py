"""Frozen selection, explicit assumptions, seed interpolation and failure evidence."""

import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import yaml

from gnss_imu_fgo.baseline import attitude_seed, load_config, main, select_observations

CONFIG = Path(__file__).parents[1] / "config/medium_diagnostic.yaml"


def test_diagnostic_configuration_and_frozen_selection(tmp_path):
    config, settings = load_config(CONFIG)
    assert config["mode"] == "diagnostic" and settings.code_variance_m2 > 0
    segment = {"gps_week": 0, "start_sow": 10.0, "end_sow": 12.0, "expected_epochs": 3}
    decoder = SimpleNamespace(obslist=[SimpleNamespace(t=x) for x in [9.0, 10.0, 11.0, 12.0, 13.0]])
    provider = SimpleNamespace(absolute=lambda t: t)
    assert [i for i, _ in select_observations(decoder, provider, segment)] == [1, 2, 3]
    with pytest.raises(ValueError, match="count mismatch"):
        select_observations(decoder, provider, {**segment, "expected_epochs": 4})
    bad = yaml.safe_load(CONFIG.read_text())
    bad["mode"] = "validated"
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(bad))
    with pytest.raises(ValueError, match="diagnostic mode"):
        load_config(path)
    with pytest.raises(ValueError):
        replace(settings, code_variance_m2=0.0)


def test_ahrs_is_only_interpolated_inside_support():
    frame = pd.DataFrame(
        {
            "gps_week": [0.0, 0.0],
            "gps_sow": [10.0, 11.0],
            "quat_x": [0.0, 0.0],
            "quat_y": [0.0, 0.0],
            "quat_z": [0.0, np.sin(0.1)],
            "quat_w": [1.0, np.cos(0.1)],
        }
    )
    assert attitude_seed(frame, 10.5).yaw() == pytest.approx(0.1)
    with pytest.raises(ValueError, match="support"):
        attitude_seed(frame, 12.0)


def test_cli_writes_failed_run_evidence_without_overwriting(monkeypatch, tmp_path):
    config = tmp_path / "bad.yaml"
    config.write_text("mode: validated\n")
    output = tmp_path / "output"
    argv = [
        "baseline",
        "--config",
        str(config),
        "--raw",
        str(tmp_path / "raw"),
        "--component",
        str(tmp_path / "component"),
        "--output",
        str(output),
    ]
    monkeypatch.setattr("sys.argv", argv)
    with pytest.raises(SystemExit):
        main()
    report = json.loads((output / "summary.json").read_text())
    assert report["status"] == "failed" and report["accepted_real_baseline"] is False
    before = (output / "summary.json").read_bytes()
    with pytest.raises(SystemExit):
        main()
    assert (output / "summary.json").read_bytes() == before


def test_wrong_frozen_input_hash_fails_before_loading_provider(monkeypatch, tmp_path):
    raw = tmp_path / "raw"
    for relative in [
        "gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs",
        "gnss/BRDM00DLR_S_20211370000_01D_MN.rnx",
        "imu/xsense_imu_medium_urban1_update.txt",
        "ground_truth/UrbanNav_TST_GT_raw.txt",
    ]:
        path = raw / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("wrong fixture\n")
    output = tmp_path / "hash_failure"
    monkeypatch.setattr(
        "sys.argv",
        [
            "baseline",
            "--config",
            str(CONFIG),
            "--raw",
            str(raw),
            "--component",
            str(tmp_path / "component"),
            "--output",
            str(output),
        ],
    )
    with pytest.raises(SystemExit):
        main()
    report = json.loads((output / "summary.json").read_text())
    assert "SHA-256 mismatch" in report["error"]
    assert report["phase"] == "input_integrity" and report["raw_files_unchanged"] is True


def test_completed_cli_binds_preparation_and_both_graphs_in_summary(monkeypatch, tmp_path):
    import runpy

    from gnss_imu_fgo import baseline
    from gnss_imu_fgo.estimation.prepare import prepare_batch
    from gnss_imu_fgo.evaluation.batch_audit import verify_fused_artifacts

    build = runpy.run_path(str(CONFIG.parents[1] / "experiments/completed/prepared_fusion/run.py"))[
        "build_inputs"
    ]
    epochs, stream, frame, settings, initial, _ = build()
    prepared = prepare_batch(epochs, stream, frame, settings, initial)
    config, _ = baseline.load_config(CONFIG)
    week = int(epochs[0].gps_s // 604800)
    config["segment"].update(
        gps_week=week,
        start_sow=epochs[0].gps_s - week * 604800,
        end_sow=epochs[-1].gps_s - week * 604800,
        expected_epochs=len(epochs),
    )
    raw = tmp_path / "raw"
    paths = {
        "observations": raw / "gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs",
        "navigation": raw / "gnss/BRDM00DLR_S_20211370000_01D_MN.rnx",
        "imu": raw / "imu/xsense_imu_medium_urban1_update.txt",
        "truth": raw / "ground_truth/UrbanNav_TST_GT_raw.txt",
    }
    for p in paths.values():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("disposable bytes; decoded inputs replaced by synthetic fixture")
    config["expected_input_sha256"] = {k: baseline.sha(p) for k, p in paths.items()}
    monkeypatch.setattr(baseline, "load_config", lambda p: (config, settings))
    monkeypatch.setattr(
        baseline,
        "load_gps",
        lambda *a, **k: (
            SimpleNamespace(absolute=lambda t: t),
            SimpleNamespace(obslist=[SimpleNamespace(t=e.gps_s) for e in epochs]),
        ),
    )
    monkeypatch.setattr(baseline, "load_xsens", lambda *a: None)
    monkeypatch.setattr(baseline, "xsens_stream", lambda *a: stream)
    monkeypatch.setattr(baseline, "prepare_case", lambda *a: (epochs, prepared, frame, settings))
    monkeypatch.setattr(baseline, "load_ground_truth", lambda *a: None)
    monkeypatch.setattr(
        baseline, "evaluate_fused", lambda *a, **k: {"matched_truth_epochs": len(epochs)}
    )
    monkeypatch.setattr(baseline, "save_products", lambda *a: None)
    output = tmp_path / "run"
    monkeypatch.setattr(
        "sys.argv",
        [
            "baseline",
            "--config",
            str(CONFIG),
            "--raw",
            str(raw),
            "--component",
            str(tmp_path / "component"),
            "--output",
            str(output),
            "--repeat",
            "2",
        ],
    )
    baseline.main()
    summary = json.loads((output / "summary.json").read_text())
    assert summary["status"] == "completed"
    case = summary["results"]["base"]
    assert case["repeat_identical"]
    assert set(case["artifact_sha256"]) == {"preparation.json", "graph-1.json", "graph-2.json"}
    verify_fused_artifacts(output / "base", case)
    graph = json.loads((output / "base/graph-1.json").read_text())
    assert graph["code_admission_schema"] == 1
    assert all(set(e["admitted_satellites"]) == set(e["code_residuals_m"]) for e in graph["epochs"])
    path = output / "base/preparation.json"
    path.write_text(path.read_text() + "\n")
    with pytest.raises(ValueError, match="artifact changed"):
        verify_fused_artifacts(output / "base", case)
