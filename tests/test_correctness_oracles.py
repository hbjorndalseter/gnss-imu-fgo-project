"""Independent mathematical observables, avoiding runtime-generated observations."""

import gtsam
import numpy as np
import pytest

from gnss_imu_fgo.estimation.doppler import range_rate_factor
from gnss_imu_fgo.estimation.fusion import Epoch, Frame, code_factor
from gnss_imu_fgo.gnss.code_measurement import GpsCode, evaluate_code
from gnss_imu_fgo.gnss.range_rate import RangeRate, predict_rate

# Literal physical constants and an independently written scalar observable.
LIGHT_SPEED = 299792458.0
EARTH_RATE = 7.2921151467e-5


def scalar_range(p, s, clock, sat_clock, ion=0.0, trop=0.0):
    euclidean = np.sqrt(sum((float(s[k]) - float(p[k])) ** 2 for k in range(3)))
    sagnac = EARTH_RATE / LIGHT_SPEED * (float(s[0]) * float(p[1]) - float(s[1]) * float(p[0]))
    return euclidean + sagnac + clock - LIGHT_SPEED * sat_clock + ion + trop


@pytest.mark.parametrize("seed", range(8))
def test_moving_scalar_range_oracle_and_rotated_factor_jacobians(seed):
    rng = np.random.default_rng(1900 + seed)
    origin = np.array([-2.4e6, 5.4e6, 2.4e6])
    rotation = gtsam.Rot3.Expmap(rng.normal(size=3)).matrix()
    body = gtsam.Rot3.Expmap(rng.normal(size=3))
    frame = Frame(origin, rotation, np.zeros(3))
    pose = gtsam.Pose3(body, rng.normal(size=3) * 100)
    p = frame.antenna(pose)
    direction = rng.normal(size=3)
    direction /= np.linalg.norm(direction)
    s = p + direction * 2.1e7
    vs = rng.normal(size=3) * 2000
    v = rng.normal(size=3) * 20
    clock = 1e6 + seed * 1000
    drift = 100.0 - seed * 13
    sat_clock = 2e-5
    sat_drift = -2e-11
    # Differentiate the scalar code observable along satellite/receiver paths.
    h = 0.01
    measured = (
        scalar_range(p + v * h, s + vs * h, clock + drift * h, sat_clock + sat_drift * h)
        - scalar_range(p - v * h, s - vs * h, clock - drift * h, sat_clock - sat_drift * h)
    ) / (2 * h)
    rate = RangeRate("G01", 1305254000, s, vs, sat_drift, measured)
    prediction, _, _ = predict_rate(rate, p, v, drift)
    assert prediction == pytest.approx(measured, abs=2e-6)
    ion, trop, tgd = 3.2, 2.4, 2e-9
    observed = scalar_range(p, s, clock, sat_clock, ion, trop) + LIGHT_SPEED * tgd
    record = GpsCode(
        "G01",
        rate.gps_s,
        rate.gps_s - 0.08,
        rate.gps_s - 1000,
        observed,
        40,
        tuple(s),
        sat_clock,
        tgd,
        2.4,
        0,
        ion,
        trop,
        0.7,
        "independent scalar oracle",
    )
    assert evaluate_code(record, p, clock, constant_variance_m2=100).terms[
        "residual_m"
    ] == pytest.approx(0, abs=1e-8)
    epoch = Epoch(rate.gps_s, lambda position: [record])
    factors = [
        code_factor(epoch, "G01", 1, 4, frame, 100),
        range_rate_factor(rate, 1, 2, 3, frame, 1),
    ]

    def values(pose=pose, vel=rotation.T @ v, d=drift, c=clock):
        out = gtsam.Values()
        out.insert(1, pose)
        out.insert(2, np.asarray(vel))
        out.insert(3, float(d))
        out.insert(4, float(c))
        return out

    initial = values()
    for factor in factors:
        linear = factor.linearize(initial)
        analytic = np.array(linear.getA(), copy=True)[0]
        numerical = []
        keys = list(factor.keys())
        for key in keys:
            dims = 6 if key == 1 else 3 if key == 2 else 1
            for k in range(dims):
                step = 1e-4 if key == 1 and k < 3 else 0.2
                if key == 1:
                    delta = np.eye(6)[k] * step
                    plus, minus = (
                        values(pose=pose.retract(delta)),
                        values(pose=pose.retract(-delta)),
                    )
                elif key == 2:
                    delta = np.eye(3)[k] * step
                    plus, minus = (
                        values(vel=rotation.T @ v + delta),
                        values(vel=rotation.T @ v - delta),
                    )
                elif key == 3:
                    plus, minus = values(d=drift + step), values(d=drift - step)
                else:
                    plus, minus = values(c=clock + step), values(c=clock - step)
                numerical.append(
                    (factor.whitenedError(plus)[0] - factor.whitenedError(minus)[0]) / (2 * step)
                )
        np.testing.assert_allclose(analytic, numerical, rtol=0, atol=5e-8)


def test_independent_turning_accelerating_code_rate_imu_recovery():
    from gnss_imu_fgo.estimation.doppler import DopplerControls
    from gnss_imu_fgo.estimation.fusion import ImuSample, Seed, Settings, solve_batch

    lat, lon = 0.4, 1.2
    nav = np.array(
        [
            [-np.sin(lon), -np.sin(lat) * np.cos(lon), np.cos(lat) * np.cos(lon)],
            [np.cos(lon), -np.sin(lat) * np.sin(lon), np.cos(lat) * np.sin(lon)],
            [0, np.cos(lat), np.sin(lat)],
        ]
    )
    frame = Frame(np.array([2.2e6, 5.6e6, 2.5e6]), nav, np.zeros(3))
    a = np.array([0.3, -0.2, 0.05])
    v0 = np.array([4.0, 2.0, 0.4])
    omega = 0.2
    tilt = gtsam.Rot3.RzRyRx(0.15, -0.1, 0.3)
    known_bias = gtsam.imuBias.ConstantBias(
        np.array([0.01, -0.02, 0.03]), np.array([0.001, 0.002, -0.001])
    )
    policy = Settings(
        9.81,
        0.01,
        0.001,
        1e-8,
        np.array([0.001] * 3 + [0.0001] * 3),
        np.array([0.01] * 3 + [0.1] * 3),
        np.ones(3) * 0.1,
        np.ones(6) * 0.001,
        25,
        0.02,
        30,
    )
    epochs, seeds, rates, intervals, truth = [], [], [], [], []
    for i in range(4):
        pos = v0 * i + 0.5 * a * i * i
        velocity = v0 + a * i
        orientation = gtsam.Rot3.Yaw(omega * i).compose(tilt)
        p = frame.origin_ecef_m + nav @ pos
        v = nav @ velocity
        clock = 40 + 3 * i
        records, rr = [], []
        for j in range(8):
            az = 2 * np.pi * j / 8
            el = 0.3 + 0.1 * j
            direction = nav @ np.array(
                [np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)]
            )
            vs = np.array([1200 + j * 20, -800 + j * 15, 500 - j * 10])
            sat = frame.origin_ecef_m + 2.1e7 * direction + vs * i
            sc = 1e-5 + j * 1e-7
            sd = 1e-11 * j
            observed = scalar_range(p, sat, clock, sc + sd * i)
            record = GpsCode(
                f"G{j + 1:02}",
                1305254000 + i,
                1305253999.92 + i,
                1305253000,
                observed,
                40,
                tuple(sat),
                sc + sd * i,
                0,
                2.4,
                0,
                0,
                0,
                el,
                "independent motion oracle",
            )
            records.append(record)
            h = 0.01
            acc = nav @ a
            observed_rate = (
                scalar_range(
                    p + v * h + 0.5 * acc * h * h, sat + vs * h, clock + 3 * h, sc + sd * (i + h)
                )
                - scalar_range(
                    p - v * h + 0.5 * acc * h * h, sat - vs * h, clock - 3 * h, sc + sd * (i - h)
                )
            ) / (2 * h)
            rr.append(RangeRate(record.satellite, record.receive_gps_s, sat, vs, sd, observed_rate))
        epochs.append(Epoch(1305254000 + i, lambda p, records=tuple(records): list(records)))
        rates.append(tuple(rr))
        truth.append((pos, velocity, orientation))
        perturb = np.zeros(6) if i == 0 else np.array([0.001, -0.001, 0.002, 0.2, -0.1, 0.1])
        seeds.append(
            Seed(
                gtsam.Pose3(orientation, pos).retract(perturb),
                velocity + 0.01 * (i > 0),
                known_bias,
                clock + 1,
            )
        )
        if i < 3:
            samples = []
            for k in range(100):
                t = i + (k + 0.5) * 0.01
                rot = gtsam.Rot3.Yaw(omega * t).compose(tilt)
                samples.append(
                    ImuSample(
                        0.01,
                        rot.unrotate(a + [0, 0, 9.81]) + known_bias.accelerometer(),
                        tilt.unrotate(np.array([0, 0, omega])) + known_bias.gyroscope(),
                    )
                )
            intervals.append(samples)
    out = solve_batch(
        epochs,
        intervals,
        seeds,
        frame,
        policy,
        seed_provenance="Independent ideal motion, known first state and bias; no real calibration claim",
        doppler=DopplerControls(tuple(rates), 0.1),
    )
    assert not out["iteration_limit_reached"]
    for row, (pos, velocity, orientation) in zip(out["epochs"], truth, strict=True):
        np.testing.assert_allclose(row["imu_position_enu_m"], pos, atol=0.001)
        np.testing.assert_allclose(row["velocity_enu_mps"], velocity, atol=0.001)
        np.testing.assert_allclose(row["rotation_enu_body"], orientation.matrix(), atol=0.0001)
        assert row["clock_rate_mps"] == pytest.approx(3, abs=0.001)
