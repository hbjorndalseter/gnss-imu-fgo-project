"""Readers for the UrbanNav HK-Medium Xsens and ground-truth text files."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

IMU_COLUMNS = [
    "utc_unix_s",
    "gps_week",
    "gps_sow",
    "gyro_x",
    "gyro_y",
    "gyro_z",
    "accel_x",
    "accel_y",
    "accel_z",
    "quat_x",
    "quat_y",
    "quat_z",
    "quat_w",
]
GROUND_TRUTH_COLUMNS = [
    "utc_unix_s",
    "gps_week",
    "gps_sow",
    "lat_deg",
    "lat_min",
    "lat_sec",
    "lon_deg",
    "lon_min",
    "lon_sec",
    "height_m",
    "vel_body_x",
    "vel_body_y",
    "vel_body_z",
    "acc_body_x",
    "acc_body_y",
    "acc_body_z",
    "roll_deg",
    "pitch_deg",
    "heading_deg",
    "quality",
]


def dms_to_decimal(degrees: np.ndarray, minutes: np.ndarray, seconds: np.ndarray) -> np.ndarray:
    """Convert separate degree/minute/second fields to signed decimal degrees."""
    degrees = np.asarray(degrees, dtype=float)
    sign = np.where(np.signbit(degrees), -1.0, 1.0)
    return sign * (np.abs(degrees) + np.asarray(minutes) / 60 + np.asarray(seconds) / 3600)


def load_xsens(path: str | Path) -> pd.DataFrame:
    """Load Xsens values; two descriptive header lines precede numeric rows."""
    frame = pd.read_csv(path, sep=r"\s+", skiprows=2, names=IMU_COLUMNS, dtype=float)
    if frame.empty or frame.isna().any().any():
        raise ValueError("Xsens file is empty or contains nonnumeric/missing values")
    return frame


def load_ground_truth(path: str | Path) -> pd.DataFrame:
    """Load the ground-truth trajectory and resolve DMS coordinates."""
    frame = pd.read_csv(path, sep=r"\s+", skiprows=2, names=GROUND_TRUTH_COLUMNS, dtype=float)
    if frame.empty or frame.isna().any().any():
        raise ValueError("Ground-truth file is empty or contains nonnumeric/missing values")
    frame["latitude_deg"] = dms_to_decimal(frame.lat_deg, frame.lat_min, frame.lat_sec)
    frame["longitude_deg"] = dms_to_decimal(frame.lon_deg, frame.lon_min, frame.lon_sec)
    return frame
