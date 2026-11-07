"""Reader for UrbanNav Xsens IMU exports in ROS CSV form (`rostopic echo -p /imu`), D56.

HK-Deep-Urban-1 ships its Xsens stream only as this CSV. The reader returns the same
columns as `io.medium.load_xsens`, so the runner's downstream code is unchanged:

- time is `field.header.stamp` (sensor message header, UTC Unix nanoseconds), not the
  `%time` receive column (calibration contract: "Use sensor header time, not CSV receive
  time"); GPS week/SOW are derived in integer nanoseconds with the dataset's GPS-UTC
  leap-second count, so no time is rounded;
- gyro rad/s, specific force m/s^2 and the AHRS quaternion x/y/z/w are taken as recorded.

Medium's own `xsense_imu_medium_urban1.csv` and the `_update.txt` export the Medium runs
use come from the same topic; `experiments/uncertainty_model_comparison/check_ros_imu_reader.py`
checks that this reader reproduces that export. The file is only read.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from gnss_imu_fgo.io.medium import IMU_COLUMNS

STAMP = "field.header.stamp"
FRAME_ID = "field.header.frame_id"
VALUE_COLUMNS = {
    "gyro_x": "field.angular_velocity.x",
    "gyro_y": "field.angular_velocity.y",
    "gyro_z": "field.angular_velocity.z",
    "accel_x": "field.linear_acceleration.x",
    "accel_y": "field.linear_acceleration.y",
    "accel_z": "field.linear_acceleration.z",
    "quat_x": "field.orientation.x",
    "quat_y": "field.orientation.y",
    "quat_z": "field.orientation.z",
    "quat_w": "field.orientation.w",
}
GPS_EPOCH_UNIX_NS = 315_964_800 * 10**9
WEEK_NS = 604_800 * 10**9


def gps_week_sow_from_utc_ns(utc_ns: np.ndarray, gps_minus_utc_s: int):
    """Integer-nanosecond UTC Unix stamps to (GPS week, SOW in s); exact before the final divide."""
    if isinstance(gps_minus_utc_s, bool) or not isinstance(gps_minus_utc_s, (int, np.integer)):
        raise TypeError("GPS-UTC must be a whole number of leap seconds")
    gps_ns = np.asarray(utc_ns, dtype=np.int64) - GPS_EPOCH_UNIX_NS + int(gps_minus_utc_s) * 10**9
    if np.any(gps_ns < 0):
        raise ValueError("Stamp precedes the GPS epoch")
    week = gps_ns // WEEK_NS
    return week, (gps_ns - week * WEEK_NS) / 1e9


def load_ros_imu_csv(path: str | Path, *, gps_minus_utc_s: int) -> pd.DataFrame:
    """Load a ROS `/imu` CSV into the `IMU_COLUMNS` layout, in file order."""
    raw = pd.read_csv(
        path, usecols=[STAMP, FRAME_ID, *VALUE_COLUMNS.values()], dtype={STAMP: "int64"}
    )
    if raw.empty:
        raise ValueError("ROS IMU CSV has no rows")
    frames = raw[FRAME_ID].unique()
    if len(frames) != 1:
        raise ValueError(f"ROS IMU CSV mixes frames: {list(frames)}")
    stamps = raw[STAMP].to_numpy(dtype=np.int64)
    if np.any(np.diff(stamps) <= 0):
        raise ValueError("ROS IMU header stamps must be strictly increasing")
    week, sow = gps_week_sow_from_utc_ns(stamps, gps_minus_utc_s)
    frame = pd.DataFrame(
        {
            "utc_unix_s": stamps / 1e9,
            "gps_week": week.astype(float),
            "gps_sow": sow,
            **{name: raw[column].to_numpy(dtype=float) for name, column in VALUE_COLUMNS.items()},
        },
        columns=IMU_COLUMNS,
    )
    if not np.all(np.isfinite(frame.to_numpy())):
        raise ValueError("ROS IMU CSV contains nonnumeric or missing values")
    return frame
