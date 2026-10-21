"""RTKLIB scoring reports exit-criterion metrics with known geometry."""

import numpy as np
import pandas as pd
import pytest

from gnss_imu_fgo.evaluation.rtklib_reference import load_rtklib_xyz, score
from gnss_imu_fgo.time import gps_week_sow_to_unix_like_seconds

EQUATOR = np.array([6378137.0, 0.0, 0.0])  # lat 0, lon 0, h 0: east=+y, north=+z, up=+x


def truth(sows):
    return pd.DataFrame(
        {
            "gps_week": [2158.0] * len(sows),
            "gps_sow": sows,
            "latitude_deg": [0.0] * len(sows),
            "longitude_deg": [0.0] * len(sows),
            "height_m": [0.0] * len(sows),
        }
    )


def times(sows):
    return gps_week_sow_to_unix_like_seconds(np.full(len(sows), 2158.0), np.asarray(sows))


def test_known_east_north_up_offset_gives_exact_errors():
    offset = np.array([2.0, 3.0, 4.0])  # up 2, east 3, north 4
    result = score(times([10.0]), (EQUATOR + offset)[None, :], np.array([9]), truth([10.0]))
    assert result["horizontal_error_m"]["rmse"] == pytest.approx(5.0, abs=1e-6)
    assert result["vertical_error_m"]["rmse"] == pytest.approx(2.0, abs=1e-6)
    assert result["signed_up_mean_m"] == pytest.approx(2.0, abs=1e-6)
    assert result["three_d_error_m"]["rmse"] == pytest.approx(np.sqrt(29.0), abs=1e-6)


def test_rmse_mean_and_std_differ_as_defined():
    positions = np.array([EQUATOR + [0, 3.0, 0], EQUATOR + [0, 0, 6.0]])  # horizontal 3 and 6
    result = score(times([10.0, 11.0]), positions, np.array([8, 8]), truth([10.0, 11.0]))
    horizontal = result["horizontal_error_m"]
    assert horizontal["mean"] == pytest.approx(4.5, abs=1e-6)
    assert horizontal["rmse"] == pytest.approx(np.sqrt((9 + 36) / 2), abs=1e-6)
    assert horizontal["std"] == pytest.approx(1.5, abs=1e-6)
    assert horizontal["maximum"] == pytest.approx(6.0, abs=1e-6)


def test_availability_counts_matched_truth_epochs_and_ignores_far_solutions():
    positions = np.tile(EQUATOR, (3, 1))
    result = score(
        times([10.0, 11.0, 20.0]), positions, np.array([7, 7, 7]), truth([10.0, 11.0, 12.0, 13.0])
    )
    assert result["truth_epochs"] == 4
    assert result["matched_epochs"] == 2
    assert result["availability"] == 0.5


def test_no_aligned_solution_is_an_error():
    with pytest.raises(ValueError, match="align"):
        score(times([100.0]), EQUATOR[None, :], np.array([5]), truth([10.0]))


def test_reads_rtklib_xyz_rows_and_rejects_other_modes(tmp_path):
    good = tmp_path / "good.pos"
    good.write_text(
        "% header\n2021/05/17 02:33:13.000 -2418.0 5385.0 2405.0 5 9 1 1 1 0 0 0 0 0.0 0.0\n"
    )
    _, p, s = load_rtklib_xyz(good)
    assert p.tolist() == [[-2418.0, 5385.0, 2405.0]] and s.tolist() == [9]
    bad = tmp_path / "bad.pos"
    bad.write_text("2021/05/17 02:33:13.000 1 2 3 1 9 1\n")
    with pytest.raises(ValueError):
        load_rtklib_xyz(bad)
