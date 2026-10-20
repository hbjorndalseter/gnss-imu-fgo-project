"""Declared synthetic continuous densities, not UrbanNav YAML interpretations."""

import gtsam
import numpy as np
import pytest


def integrate(rate, density_scale=1.0):
    parameters = gtsam.PreintegrationParams.MakeSharedU(9.81)
    parameters.setAccelerometerCovariance(np.eye(3) * (0.01 * density_scale) ** 2)
    parameters.setGyroscopeCovariance(np.eye(3) * (0.001 * density_scale) ** 2)
    parameters.setIntegrationCovariance(np.eye(3) * 1e-12 * density_scale**2)
    measurements = gtsam.PreintegratedImuMeasurements(parameters, gtsam.imuBias.ConstantBias())
    for _ in range(rate):
        measurements.integrateMeasurement(np.array([0.0, 0.0, 9.81]), np.zeros(3), 1.0 / rate)
    state = measurements.predict(
        gtsam.NavState(gtsam.Pose3(), np.zeros(3)), gtsam.imuBias.ConstantBias()
    )
    return state, measurements.preintMeasCov()


def test_stationary_gravity_noise_density_and_sampling_rate():
    # accel density: m/s^2 / sqrt(Hz); gyro density: rad/s / sqrt(Hz).
    state, covariance = integrate(100)
    np.testing.assert_allclose(state.position(), 0.0, atol=1e-10)
    np.testing.assert_allclose(state.velocity(), 0.0, atol=1e-10)
    _, faster = integrate(400)
    _, doubled_density = integrate(100, 2.0)
    np.testing.assert_allclose(doubled_density, covariance * 4.0, rtol=1e-10, atol=1e-14)
    # Continuous noise accumulation over the same second is nearly rate invariant.
    assert np.trace(faster) == pytest.approx(np.trace(covariance), rel=0.01)
    assert np.min(np.linalg.eigvalsh(covariance)) > 0
