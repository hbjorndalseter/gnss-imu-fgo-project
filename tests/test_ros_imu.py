"""ROS /imu CSV reader (D56): header-stamp time, integer-ns GPS conversion, same layout."""

import numpy as np
import pytest

from gnss_imu_fgo.io.medium import IMU_COLUMNS
from gnss_imu_fgo.io.ros_imu import gps_week_sow_from_utc_ns, load_ros_imu_csv

HEADER = (
    "%time,field.header.seq,field.header.stamp,field.header.frame_id,"
    "field.orientation.x,field.orientation.y,field.orientation.z,field.orientation.w,"
    "field.angular_velocity.x,field.angular_velocity.y,field.angular_velocity.z,"
    "field.linear_acceleration.x,field.linear_acceleration.y,field.linear_acceleration.z"
)


def write(tmp_path, rows):
    path = tmp_path / "imu.csv"
    path.write_text(HEADER + "\n" + "\n".join(rows) + "\n")
    return path


def row(receive_ns, stamp_ns, frame="/imu"):
    return f"{receive_ns},1,{stamp_ns},{frame},0.1,0.2,0.3,0.9,0.01,0.02,0.03,0.4,0.5,9.7"


def test_header_stamp_not_receive_time_and_exact_gps_conversion(tmp_path):
    # 2021-05-21 06:28:44.125611066 UTC (first Deep sample) -> GPS week 2158, SOW 455342.125611066
    stamp = 1621578524125611066
    frame = load_ros_imu_csv(
        write(tmp_path, [row(stamp + 233749, stamp), row(stamp + 2700000, stamp + 2493859)]),
        gps_minus_utc_s=18,
    )
    assert list(frame.columns) == IMU_COLUMNS
    assert frame.gps_week.tolist() == [2158.0, 2158.0]
    assert frame.gps_sow.iloc[0] == pytest.approx(455342.125611066, abs=1e-9)
    assert frame.gps_sow.iloc[1] - frame.gps_sow.iloc[0] == pytest.approx(0.002493859, abs=1e-9)
    assert frame.utc_unix_s.iloc[0] == pytest.approx(1621578524.125611066, abs=1e-6)
    np.testing.assert_array_equal(
        frame[["gyro_x", "accel_z", "quat_w"]].to_numpy()[0], [0.01, 9.7, 0.9]
    )


def test_week_rollover_and_leap_seconds_are_integer_arithmetic():
    # One nanosecond before and exactly at the start of GPS week 2159, in UTC Unix ns
    boundary_utc_ns = (315964800 + 2159 * 604800 - 18) * 10**9
    week, sow = gps_week_sow_from_utc_ns(np.array([boundary_utc_ns - 1, boundary_utc_ns]), 18)
    assert week.tolist() == [2158, 2159]
    assert sow[1] == 0.0 and sow[0] == pytest.approx(604800 - 1e-9, abs=1e-9)
    with pytest.raises(TypeError, match="whole number"):
        gps_week_sow_from_utc_ns(np.array([boundary_utc_ns]), 18.0)


def test_rejects_disordered_stamps_mixed_frames_and_missing_values(tmp_path):
    s = 1621578524125611066
    with pytest.raises(ValueError, match="strictly increasing"):
        load_ros_imu_csv(write(tmp_path, [row(s, s), row(s + 1, s)]), gps_minus_utc_s=18)
    with pytest.raises(ValueError, match="mixes frames"):
        load_ros_imu_csv(
            write(tmp_path, [row(s, s), row(s + 9, s + 9, "/other")]), gps_minus_utc_s=18
        )
    bad = row(s + 9, s + 9).replace("9.7", "")
    with pytest.raises(ValueError, match="nonnumeric or missing"):
        load_ros_imu_csv(write(tmp_path, [row(s, s), bad]), gps_minus_utc_s=18)
