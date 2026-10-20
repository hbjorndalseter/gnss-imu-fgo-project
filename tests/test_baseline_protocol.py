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
