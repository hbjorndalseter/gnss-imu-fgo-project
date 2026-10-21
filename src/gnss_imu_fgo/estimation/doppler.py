"""Direct pseudorange-rate factors for GNSS/IMU fusion, with an optional lever arm."""

from dataclasses import dataclass

import gtsam
import numpy as np

from gnss_imu_fgo.gnss.range_rate import RangeRate, predict_rate

ROTATION_STEP_RAD = 1e-4  # same central-difference step as the code factor


@dataclass(frozen=True)
class DopplerControls:
    """Frozen per-epoch rates. `angular_rates_body_radps` (one gyro 3-vector or None
    per epoch) is required whenever the lever arm is nonzero and an epoch has rates."""

    epochs: tuple[tuple[RangeRate, ...], ...]
    sigma_mps: float
    angular_rates_body_radps: tuple | None = None

    def __post_init__(self):
        if not np.isfinite(self.sigma_mps) or self.sigma_mps <= 0:
            raise ValueError("Positive finite Doppler sigma required")
        if any(len({r.satellite for r in rates}) != len(rates) for rates in self.epochs):
            raise ValueError("Duplicate Doppler satellite")
        if self.angular_rates_body_radps is not None:
            if len(self.angular_rates_body_radps) != len(self.epochs):
                raise ValueError("Angular-rate coverage must match Doppler epochs")
            for rate in self.angular_rates_body_radps:
                if rate is not None and (
                    np.shape(rate) != (3,) or not np.all(np.isfinite(rate))
                ):
                    raise ValueError("Finite body angular-rate 3-vectors required")

    def angular_rate(self, i):
        if self.angular_rates_body_radps is None:
            return None
        return self.angular_rates_body_radps[i]


def antenna_velocity_ecef(frame, rotation, velocity_enu, angular_rate_body):
    """v_ANT = v_IMU + R_ENU_BODY (omega_body x lever), rotated to ECEF.

    The gyro rate is the measured rate at the epoch; its bias (about 1e-4 rad/s
    here) changes the lever term by under 1e-3 m/s and is not modelled.
    """
    lever = np.asarray(frame.lever_imu_to_antenna_body_m)
    velocity = np.asarray(velocity_enu, dtype=float)
    if np.any(lever):
        if angular_rate_body is None:
            raise ValueError("Nonzero lever arm requires the body angular rate")
        velocity = velocity + rotation @ np.cross(np.asarray(angular_rate_body), lever)
    return frame.enu_to_ecef @ velocity


def range_rate_factor(
    rate, pose_key, velocity_key, drift_key, frame, sigma_mps, angular_rate_body=None
):
    lever = np.any(frame.lever_imu_to_antenna_body_m)
    if lever and angular_rate_body is None:
        raise ValueError("Doppler with a nonzero lever arm requires the body angular rate")
    if not np.isfinite(sigma_mps) or sigma_mps <= 0:
        raise ValueError("Positive finite Doppler sigma required")

    def predict(pose, velocity_enu, drift):
        velocity = antenna_velocity_ecef(
            frame, pose.rotation().matrix(), velocity_enu, angular_rate_body
        )
        return predict_rate(rate, frame.antenna(pose), velocity, drift)

    def error(this, values, jacobians):
        pose = values.atPose3(pose_key)
        velocity_enu = values.atVector(velocity_key)
        drift = values.atDouble(drift_key)
        predicted, dp, dv = predict(pose, velocity_enu, drift)
        if jacobians is not None:
            pose_jac = np.zeros((1, 6), order="F")
            # translation: antenna = t + R l, so a body-frame step moves it by R step
            pose_jac[0, 3:] = dp @ frame.enu_to_ecef @ pose.rotation().matrix()
            if lever:  # rotation moves the antenna and the lever velocity term
                for k in range(3):
                    step = np.zeros(6)
                    step[k] = ROTATION_STEP_RAD
                    plus = predict(pose.retract(step), velocity_enu, drift)[0]
                    minus = predict(pose.retract(-step), velocity_enu, drift)[0]
                    pose_jac[0, k] = (plus - minus) / (2 * ROTATION_STEP_RAD)
            jacobians[0] = pose_jac
            jacobians[1] = np.array((dv @ frame.enu_to_ecef).reshape(1, 3), order="F")
            jacobians[2] = np.ones((1, 1), order="F")
        return np.array([predicted - rate.observed_mps])

    return gtsam.CustomFactor(
        gtsam.noiseModel.Isotropic.Sigma(1, sigma_mps), [pose_key, velocity_key, drift_key], error
    )
