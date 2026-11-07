"""Full-sequence runner building blocks: grid, record cache, seeds, config."""

from pathlib import Path
from types import SimpleNamespace

import gtsam
import numpy as np
import pytest

from gnss_imu_fgo.estimation.fusion import Frame
from gnss_imu_fgo.full_sequence import (
    CachedRecords,
    build_seeds,
    epoch_grid,
    epoch_time_report,
    load_config,
)

CONFIG = Path(__file__).parents[1] / "config/medium_full_sequence.yaml"


def test_grid_keeps_receiver_gap_as_imu_only_epochs_and_clips_to_imu_support():
    gnss = [9.005, 10.005, 11.005, 15.005, 16.005]  # 9.005 is before IMU support
    grid = epoch_grid(gnss, imu_start_s=9.5, imu_end_s=16.5, step_s=1.0)
    assert [round(t, 3) for t, _ in grid] == [
        10.005,
        11.005,
        12.005,
        13.005,
        14.005,
        15.005,
        16.005,
    ]
    assert [j for _, j in grid] == [1, 2, None, None, None, 3, 4]


def test_grid_rejects_off_grid_or_duplicate_gnss_epochs():
    with pytest.raises(ValueError, match="regular grid"):
        epoch_grid([10.0, 11.0, 11.5, 12.0], 0.0, 20.0, 1.0)
    with pytest.raises(ValueError, match="Fewer than two"):
        epoch_grid([10.0, 11.0], 10.5, 20.0, 1.0)


def test_grid_keeps_recorded_times_through_a_1ms_phase_change():
    # HK-Deep F9P tags move from .004 to .005 s (D56 T1): nothing is snapped.
    week = 2158 * 604800.0
    gnss = [week + 455346.004 + k for k in range(3)] + [week + 455349.005 + k for k in range(3)]
    grid = epoch_grid(gnss, imu_start_s=gnss[0] - 1, imu_end_s=gnss[-1] + 1, step_s=1.0)
    assert [t for t, _ in grid] == gnss
    assert [j for _, j in grid] == list(range(6))
    report = epoch_time_report(grid, 1.0)
    assert len(report["phase_changes"]) == 1
    change = report["phase_changes"][0]
    assert change["epoch"] == 3 and change["gps_s"] == gnss[3]
    assert change["offset_after_s"] - change["offset_before_s"] == pytest.approx(1e-3, abs=1e-6)
    assert report["max_abs_offset_from_first_phase_s"] == pytest.approx(1e-3, abs=1e-6)


def test_grid_fills_a_gap_after_a_phase_change_at_the_first_epoch_phase():
    gnss = [10.004, 11.005, 14.005]
    grid = epoch_grid(gnss, imu_start_s=0.0, imu_end_s=20.0, step_s=1.0)
    assert [t for t, _ in grid] == [10.004, 11.005, 10.004 + 2, 10.004 + 3, 14.005]
    assert [j for _, j in grid] == [0, 1, None, None, 2]


def test_grid_on_phase_is_bit_identical_to_the_former_snapped_grid():
    # Medium: every recorded time equals t0 + k * step exactly, so states do not move.
    t0 = 2158 * 604800.0 + 95594.005
    gnss = [t0 + k for k in (0, 1, 2, 5, 6)]
    grid = epoch_grid(gnss, imu_start_s=t0, imu_end_s=t0 + 10, step_s=1.0)
    assert [t for t, _ in grid] == [t0 + k for k in range(7)]
    assert epoch_time_report(grid, 1.0)["phase_changes"] == []


def test_grid_rejects_an_epoch_far_from_its_slot():
    with pytest.raises(ValueError, match="regular grid"):
        epoch_grid([10.0, 11.0, 12.2], 0.0, 20.0, 1.0)
    assert len(epoch_grid([10.0, 11.0, 12.09], 0.0, 20.0, 1.0)) == 3


def test_cached_records_are_exact_per_antenna_and_can_drop_galileo():
    calls = []

    def fetch(p):
        calls.append(tuple(p))
        return [SimpleNamespace(satellite="G01", x=p[0]), SimpleNamespace(satellite="E05", x=p[0])]

    cached = CachedRecords(fetch, drop_systems=("E",), size=2)
    a = cached(np.array([1.0, 2.0, 3.0]))
    assert [r.satellite for r in a] == ["G01"]
    assert cached([1.0, 2.0, 3.0]) is a and len(calls) == 1
    cached([1.0, 2.0, 3.1])
    cached([1.0, 2.0, 3.2])  # evicts the oldest entry
    cached([1.0, 2.0, 3.0])
    assert len(calls) == 4 and cached.misses == 4


def test_seeds_interpolate_missing_fixes_and_differentiate_velocity():
    frame = Frame(np.array([6378137.0, 0, 0]), np.eye(3), np.zeros(3))
    times = np.arange(6.0)
    fix = lambda x: SimpleNamespace(
        converged=True, antenna_ecef_m=(6378137.0 + x, 0.0, 0.0), clock_m=x
    )
    fixes = [fix(0), fix(2), None, None, fix(8), fix(10)]
    rotations = [gtsam.Rot3()] * 6
    seeds, ok = build_seeds(times, fixes, rotations, frame, velocity_window=1)
    assert ok.tolist() == [True, True, False, False, True, True]
    np.testing.assert_allclose([s.pose.translation()[0] for s in seeds], [0, 2, 4, 6, 8, 10])
    np.testing.assert_allclose([s.velocity_enu_mps[0] for s in seeds], [2] * 6)
    np.testing.assert_allclose([s.clock_m for s in seeds], [0, 2, 4, 6, 8, 10])
    with pytest.raises(ValueError, match="two converged"):
        build_seeds(times, [None] * 5 + [fix(1)], rotations, frame, 1)


def test_committed_config_is_valid_and_targets_the_ordinary_f9p():
    config, settings = load_config(CONFIG)
    assert config["receiver"] == "ublox.f9p"
    assert config["constellations"] == ["GPS", "Galileo", "BeiDou"]
    assert settings.code_variance_m2 == 100.0
    assert config["velocity_median_window"] % 2 == 1


def test_dataset_key_selects_a_declared_layout_and_defaults_to_medium(tmp_path):
    from gnss_imu_fgo.full_sequence import DATASETS, NAVIGATION_FILE, RECEIVER_FILES

    config, _ = load_config(CONFIG)
    assert "dataset" not in config  # Medium configs are unchanged (D56)
    assert DATASETS["HK-Medium-Urban-1"]["receivers"] is RECEIVER_FILES
    assert DATASETS["HK-Medium-Urban-1"]["navigation"] == NAVIGATION_FILE
    text = CONFIG.read_text()
    for name, ok in (("HK-Deep-Urban-1", True), ("HK-Harsh-Urban-1", False)):
        path = tmp_path / f"{name}.yaml"
        path.write_text(text + f"dataset: {name}\n")
        if ok:
            assert load_config(path)[0]["dataset"] == name
        else:
            with pytest.raises(ValueError, match="Dataset must be one of"):
                load_config(path)


def test_held_out_dataset_refuses_a_run_that_would_read_truth(tmp_path):
    import json

    from gnss_imu_fgo.full_sequence import main

    path = tmp_path / "deep.yaml"
    path.write_text(CONFIG.read_text() + "dataset: HK-Deep-Urban-1\n")
    out = tmp_path / "run"
    with pytest.raises(SystemExit):
        main(
            [
                "--config",
                str(path),
                "--raw",
                str(tmp_path),
                "--component",
                str(tmp_path),
                "--output",
                str(out),
            ]
        )
    summary = json.loads((out / "summary.json").read_text())
    assert summary["status"] == "failed" and "held out" in summary["error"]
    assert "input_sha256" not in summary  # stopped before touching any input


DEEP_CONFIGS = {
    "u_l2.yaml": "config/medium_full_sequence.yaml",
    "u_cauchy.yaml": "experiments/stage_c_robust/configs/uniform_cauchy.yaml",
    "gogps_l2.yaml": "experiments/stage_c_classical/configs/gogps.yaml",
    "gogps_cauchy.yaml": "experiments/stage_c_robust/configs/gogps_cauchy.yaml",
    "final_l2.yaml": "experiments/uncertainty_model_comparison/configs/final_l2.yaml",
    "final_cauchy.yaml": "experiments/uncertainty_model_comparison/configs/final_cauchy.yaml",
}


@pytest.mark.parametrize("deep_name", sorted(DEEP_CONFIGS))
def test_deep_configs_differ_from_medium_only_in_dataset_inputs_and_citation(deep_name):
    repo = Path(__file__).parents[1]
    deep, deep_settings = load_config(
        repo / "experiments/uncertainty_model_comparison/configs/deep" / deep_name
    )
    medium, medium_settings = load_config(repo / DEEP_CONFIGS[deep_name])
    assert deep.pop("dataset") == "HK-Deep-Urban-1"
    assert deep.pop("expected_input_sha256") != medium.pop("expected_input_sha256")
    assert "HK-Deep-Urban-1/extrinsic.yaml" in deep.pop("lever_source")
    medium.pop("lever_source")
    assert deep == medium
    assert repr(deep_settings) == repr(medium_settings)
