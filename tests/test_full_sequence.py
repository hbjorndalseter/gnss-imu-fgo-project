"""Full-sequence runner building blocks: grid, record cache, seeds, config."""

from pathlib import Path
from types import SimpleNamespace

import gtsam
import numpy as np
import pytest

from gnss_imu_fgo.estimation.fusion import Frame
from gnss_imu_fgo.full_sequence import CachedRecords, build_seeds, epoch_grid, load_config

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
