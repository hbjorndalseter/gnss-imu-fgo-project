"""Time conversions used by the UrbanNav input pipeline.

RINEX observation calendar stamps in this dataset are in GPS time. The paired
Unix timestamps in the IMU and ground truth are UTC. Keep the two scales
explicit instead of relying on local time-zone conversion.
"""

from __future__ import annotations

import numpy as np

GPS_EPOCH_UNIX_SECONDS = 315964800.0
SECONDS_PER_WEEK = 604800.0


def gps_week_sow_to_unix_like_seconds(week: np.ndarray, sow: np.ndarray) -> np.ndarray:
    """Return GPS calendar seconds measured from the Unix epoch.

    These are not UTC Unix timestamps: GPS-UTC leap seconds remain included.
    """
    return GPS_EPOCH_UNIX_SECONDS + np.asarray(week) * SECONDS_PER_WEEK + np.asarray(sow)


def gps_minus_utc_seconds(
    week: np.ndarray, sow: np.ndarray, utc_unix_seconds: np.ndarray
) -> np.ndarray:
    """Measure the GPS-UTC offset represented by paired dataset timestamps."""
    return gps_week_sow_to_unix_like_seconds(week, sow) - np.asarray(utc_unix_seconds)


def rinex_gps_sow(times: np.ndarray, week: int) -> np.ndarray:
    """Convert RINEX GPS-calendar timestamps to seconds of a specified GPS week."""
    epoch = np.datetime64("1980-01-06T00:00:00", "ns")
    week_start = epoch + np.timedelta64(int(week) * 7, "D")
    return (np.asarray(times, dtype="datetime64[ns]") - week_start) / np.timedelta64(1, "s")
