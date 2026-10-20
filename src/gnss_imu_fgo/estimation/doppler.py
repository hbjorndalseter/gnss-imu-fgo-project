"""Opt-in direct pseudorange-rate factors for zero-lever GNSS/IMU diagnostics."""

from dataclasses import dataclass

import gtsam
import numpy as np

from gnss_imu_fgo.gnss.range_rate import RangeRate, predict_rate


@dataclass(frozen=True)
class DopplerControls:
    epochs: tuple[tuple[RangeRate, ...], ...]
    sigma_mps: float

    def __post_init__(self):
        if not np.isfinite(self.sigma_mps) or self.sigma_mps <= 0:
            raise ValueError("Positive finite Doppler sigma required")
        if any(len({r.satellite for r in rates}) != len(rates) for rates in self.epochs):
            raise ValueError("Duplicate Doppler satellite")


def range_rate_factor(rate, pose_key, velocity_key, drift_key, frame, sigma_mps):
    if np.any(frame.lever_imu_to_antenna_body_m):
        raise ValueError("Doppler currently requires explicit zero lever arm")
    if not np.isfinite(sigma_mps) or sigma_mps <= 0:
        raise ValueError("Positive finite Doppler sigma required")

    def error(this, values, jacobians):
        pose = values.atPose3(pose_key)
        velocity = frame.enu_to_ecef @ values.atVector(velocity_key)
        predicted, dp, dv = predict_rate(
            rate, frame.antenna(pose), velocity, values.atDouble(drift_key)
        )
        if jacobians is not None:
            pose_jac = np.zeros((1, 6), order="F")
            pose_jac[0, 3:] = dp @ frame.enu_to_ecef @ pose.rotation().matrix()
            jacobians[0] = pose_jac
            jacobians[1] = np.array((dv @ frame.enu_to_ecef).reshape(1, 3), order="F")
            jacobians[2] = np.ones((1, 1), order="F")
        return np.array([predicted - rate.observed_mps])

    return gtsam.CustomFactor(
        gtsam.noiseModel.Isotropic.Sigma(1, sigma_mps), [pose_key, velocity_key, drift_key], error
    )
