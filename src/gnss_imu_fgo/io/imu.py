"""Strict timestamped specific-force/angular-rate slicing; no extrapolation."""

from dataclasses import dataclass

import numpy as np

from gnss_imu_fgo.estimation.fusion import ImuSample


@dataclass(frozen=True)
class ImuSlice:
    start_gps_s: float
    end_gps_s: float
    samples: tuple[ImuSample, ...]
    source_indices: tuple[int, ...]
    max_source_gap_s: float


class ImuStream:
    """Left-held samples on [t_i,t_i+1); last timestamp bounds support.

    Original gaps are checked before clipping, so a short requested interval
    inside a long source gap cannot masquerade as a short valid sample.
    """

    def __init__(self, gps_s, acceleration_body_mps2, angular_rate_body_radps):
        self.times = np.asarray(gps_s, dtype=float).copy()
        self.acceleration = np.asarray(acceleration_body_mps2, dtype=float).copy()
        self.gyro = np.asarray(angular_rate_body_radps, dtype=float).copy()
        n = len(self.times) if self.times.ndim == 1 else 0
        if (
            n < 2
            or self.acceleration.shape != (n, 3)
            or self.gyro.shape != (n, 3)
            or not all(np.all(np.isfinite(x)) for x in (self.times, self.acceleration, self.gyro))
            or np.any(np.diff(self.times) <= 0)
        ):
            raise ValueError("IMU requires finite values and strictly increasing unique timestamps")
        for array in (self.times, self.acceleration, self.gyro):
            array.flags.writeable = False

    def slice(self, start_gps_s, end_gps_s, *, max_gap_s):
        if (
            not np.all(np.isfinite([start_gps_s, end_gps_s, max_gap_s]))
            or end_gps_s <= start_gps_s
            or max_gap_s <= 0
        ):
            raise ValueError("Invalid slice boundaries or gap policy")
        if start_gps_s < self.times[0] or end_gps_s > self.times[-1]:
            raise ValueError("Requested interval is outside IMU support; extrapolation forbidden")
        index = int(np.searchsorted(self.times, start_gps_s, side="right") - 1)
        samples, indices, gaps = [], [], []
        cursor = float(start_gps_s)
        while cursor < end_gps_s:
            gap = float(self.times[index + 1] - self.times[index])
            if gap > max_gap_s:
                raise ValueError(f"IMU source gap at index {index}: {gap:.9f} s exceeds policy")
            right = min(float(self.times[index + 1]), float(end_gps_s))
            samples.append(ImuSample(right - cursor, self.acceleration[index], self.gyro[index]))
            indices.append(index)
            gaps.append(gap)
            cursor, index = right, index + 1
        return ImuSlice(
            float(start_gps_s), float(end_gps_s), tuple(samples), tuple(indices), max(gaps)
        )


def xsens_stream(frame):
    """Use recorded GPS week/SOW, never host receipt or UTC timestamps.

    Does not use AHRS quaternion columns. Units/physical mounting remain the
    caller's responsibility under the dataset contract.
    """
    week, sow = frame.gps_week.to_numpy(), frame.gps_sow.to_numpy()
    if (
        not np.all(np.isfinite(week))
        or not np.all(np.isfinite(sow))
        or np.any(week < 0)
        or np.any(week != np.floor(week))
        or np.any(sow < 0)
        or np.any(sow >= 604800)
    ):
        raise ValueError("Invalid GPS week/SOW in IMU stream")
    return ImuStream(
        week * 604800.0 + sow,
        frame[["accel_x", "accel_y", "accel_z"]].to_numpy(),
        frame[["gyro_x", "gyro_y", "gyro_z"]].to_numpy(),
    )
