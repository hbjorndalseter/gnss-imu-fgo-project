"""Boundary partition, no extrapolation, gap accounting and GPS rollover."""

import numpy as np
import pandas as pd
import pytest

from gnss_imu_fgo.io.imu import ImuStream, xsens_stream


def test_exact_boundary_partition_preserves_piecewise_integral():
    stream = ImuStream(
        [0.0, 0.3, 0.7, 1.0],
        [[1.0, 0.0, 0.0], [2.0, 0.0, 0.0], [3.0, 0.0, 0.0], [4.0, 0.0, 0.0]],
        np.zeros((4, 3)),
    )
    left = stream.slice(0.1, 0.5, max_gap_s=0.5)
    right = stream.slice(0.5, 0.9, max_gap_s=0.5)
    whole = stream.slice(0.1, 0.9, max_gap_s=0.5)
    integral = lambda s: sum(x.dt_s * x.acceleration_body_mps2[0] for x in s.samples)
    assert integral(left) + integral(right) == pytest.approx(integral(whole))
    assert left.source_indices == (0, 1) and right.source_indices == (1, 2)
    assert sum(s.dt_s for s in left.samples) == pytest.approx(0.4)
    exact = stream.slice(0.3, 0.7, max_gap_s=0.5)
    assert exact.source_indices == (1,)
    assert len(stream.slice(0.0, 1.0, max_gap_s=0.5).samples) == 3


@pytest.mark.parametrize("times", [[0.0, 0.0, 1.0], [0.0, 2.0, 1.0], [0.0, np.nan, 1.0]])
def test_rejects_invalid_original_timestamps(times):
    with pytest.raises(ValueError):
        ImuStream(times, np.zeros((3, 3)), np.zeros((3, 3)))


def test_rejects_original_gap_even_when_clipped_piece_is_short():
    stream = ImuStream([0.0, 1.0, 2.0], np.zeros((3, 3)), np.zeros((3, 3)))
    with pytest.raises(ValueError, match="source gap"):
        stream.slice(0.1, 0.11, max_gap_s=0.02)
    for start, end in ((-0.1, 0.1), (1.9, 2.1)):
        with pytest.raises(ValueError, match="extrapolation"):
            stream.slice(start, end, max_gap_s=2.0)


def test_gps_week_rollover_and_utc_not_used():
    frame = pd.DataFrame(
        {"gps_week": [2158.0, 2159.0], "gps_sow": [604799.99, 0.01], "utc_unix_s": [-1.0, -99.0]}
    )
    for col in ["accel_x", "accel_y", "accel_z", "gyro_x", "gyro_y", "gyro_z"]:
        frame[col] = 0.0
    stream = xsens_stream(frame)
    assert stream.times[1] - stream.times[0] == pytest.approx(0.02, abs=3e-7)
    result = stream.slice(stream.times[0], stream.times[1], max_gap_s=0.03)
    assert len(result.samples) == 1
    frame.loc[0, "gps_sow"] = 604800.0
    with pytest.raises(ValueError):
        xsens_stream(frame)
