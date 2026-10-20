"""Analytic synthetic accelerating trajectory; exercises runtime fusion API."""

import argparse
import hashlib
import json
import time
from dataclasses import replace
from pathlib import Path

import gtsam
import numpy as np

from gnss_imu_fgo.estimation.fusion import Epoch, Frame, ImuSample, Seed, Settings, solve_batch
from gnss_imu_fgo.gnss.code_measurement import GpsCode, evaluate_code
from gnss_imu_fgo.io.output import check_new_file, write_new_text


def settings():
    return Settings(
        9.81,
        0.01,
        0.001,
        1e-8,
        np.array([0.001] * 3 + [0.0001] * 3),
        np.array([0.01] * 3 + [0.1] * 3),
        np.ones(3) * 0.1,
        np.ones(6) * 0.001,
        25.0,
        0.02,
        30,
    )


def build_scenario(*, outage=True, sigma_scale=1.0):
    # Equatorial origin: ENU -> ECEF maps east to Y, north to Z and up to X.
    frame = Frame(
        np.array([6378137.0, 0.0, 0.0]),
        np.array([[0.0, 0.0, 1.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]),
        np.array([0.3, 0.8, -0.2]),
    )
    rotation = gtsam.Rot3.Ypr(0.2, 0.1, -0.05)
    acceleration, velocity = np.array([0.5, 0.2, 0.0]), np.array([2.0, 0.5, 0.0])
    bias = gtsam.imuBias.ConstantBias(
        np.array([0.02, -0.01, 0.03]), np.array([0.001, -0.002, 0.0005])
    )
    directions = np.array(
        [[1, 1, 1], [1, -1, 1], [1, 1, -1], [1, -1, -1], [2, 0, 1], [3, 1, 0]], dtype=float
    )
    satellites = (
        frame.origin_ecef_m + directions / np.linalg.norm(directions, axis=1)[:, None] * 2.2e7
    )
    epochs, seeds, truth, intervals = [], [], [], []
    for index in range(4):
        pose = gtsam.Pose3(rotation, velocity * index + 0.5 * acceleration * index**2)
        truth.append(pose.translation())
        antenna = frame.antenna(pose)
        stamp, clock = 1305254000.0 + index, 40.0 + index * 2.0
        records = []
        for j, satellite in enumerate(satellites):
            r = GpsCode(
                f"G{j + 1:02}",
                stamp,
                stamp - 0.08,
                stamp - 1000.0,
                2.4e7,
                35.0,
                tuple(satellite),
                1e-5,
                2e-9,
                2.4,
                0,
                3.0,
                4.0,
                0.7,
                "synthetic",
            )
            # Smooth position-dependent atmosphere, recomputed by callback.
            r = replace(r, troposphere_m=4.0 + pose.translation()[0] * 1e-4)
            code = r.pseudorange_m - evaluate_code(r, antenna, clock).terms["residual_m"]
            records.append(replace(r, pseudorange_m=code))

        def records_at(position, records=tuple(records), index=index):
            if outage and index == 2:
                return []
            east = (frame.enu_to_ecef.T @ (position - frame.origin_ecef_m))[0]
            # Antenna includes a rotated lever arm; remove it for same analytic field.
            east -= rotation.rotate(frame.lever_imu_to_antenna_body_m)[0]
            return [replace(r, troposphere_m=4.0 + east * 1e-4) for r in records]

        epochs.append(Epoch(stamp, records_at))
        if index == 0:
            seeds.append(Seed(pose, velocity, bias, clock + 1.0))
        else:
            seeds.append(
                Seed(
                    pose.retract(np.array([0.002, -0.001, 0.001, 0.2, -0.1, 0.1])),
                    velocity + acceleration * index + 0.02,
                    bias,
                    clock + 2.0,
                )
            )
        if index < 3:
            sample = ImuSample(
                0.01,
                rotation.unrotate(acceleration + np.array([0.0, 0.0, 9.81])) + bias.accelerometer(),
                bias.gyroscope(),
            )
            intervals.append([sample] * 100)
    policy = replace(settings(), code_variance_m2=25.0 * sigma_scale**2)
    return epochs, intervals, seeds, frame, policy, truth, velocity, acceleration, bias


def scenario(*, outage=True, sigma_scale=1.0):
    epochs, intervals, seeds, frame, policy, truth, velocity, acceleration, bias = build_scenario(
        outage=outage, sigma_scale=sigma_scale
    )
    start = time.perf_counter()
    report = solve_batch(
        epochs,
        intervals,
        seeds,
        frame,
        policy,
        seed_provenance="Analytic synthetic first pose/velocity/known bias; "
        "perturbed later poses; no real truth",
    )
    report["runtime_s"] = time.perf_counter() - start
    report["max_position_error_m"] = max(
        np.linalg.norm(np.array(e["imu_position_enu_m"]) - p)
        for e, p in zip(report["epochs"], truth, strict=True)
    )
    report["max_velocity_error_mps"] = max(
        np.linalg.norm(np.array(e["velocity_enu_mps"]) - (velocity + acceleration * i))
        for i, e in enumerate(report["epochs"])
    )
    report["max_bias_error"] = max(
        np.max(np.abs(np.array(e["bias_accel_gyro"]) - bias.vector())) for e in report["epochs"]
    )
    report["outage"], report["code_sigma_m"] = outage, 5.0 * sigma_scale
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output = check_new_file(args.output, inputs=[], protected=[])
    results = [scenario(outage=False), scenario(), scenario(sigma_scale=2.0)]
    for result in results:
        assert result["max_position_error_m"] < 0.001
        assert result["max_velocity_error_mps"] < 0.001
        assert result["max_bias_error"] < 1e-5
        assert not result["iteration_limit_reached"]
    # Repeat without wall time to detect changed numerical results.
    repeat = scenario()
    comparison = [{k: v for k, v in r.items() if k != "runtime_s"} for r in (results[1], repeat)]
    assert comparison[0] == comparison[1]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_new_text(args.output, json.dumps(results, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                "cases": [{k: v for k, v in r.items() if k != "epochs"} for r in results],
                "repeat_identical_without_runtime": True,
                "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
