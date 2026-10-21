"""Synthetic raw-code/IMU graph with antenna lever arm; no real-data claims."""

import argparse
import json
from pathlib import Path

import gtsam
import numpy as np

from gnss_imu_fgo.io.output import check_new_file, write_new_text

LEVER = np.array([0.3, 0.8, -0.2])


def code_factor(pose_key, clock_key, satellite, measured, sigma):
    """Clock is in metres; satellite corrections already belong in measured code."""

    def error(this, values, jacobians):
        pose = values.atPose3(pose_key)
        antenna = pose.transformFrom(LEVER)
        delta = antenna - satellite
        distance = np.linalg.norm(delta)
        if jacobians is not None:
            x, y, z = LEVER
            skew = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
            jacobians[0] = np.asfortranarray(
                (delta / distance) @ pose.rotation().matrix() @ np.column_stack((-skew, np.eye(3)))
            ).reshape(1, 6)
            jacobians[1] = np.ones((1, 1), order="F")
        return np.array([distance + values.atDouble(clock_key) - measured])

    return gtsam.CustomFactor(
        gtsam.noiseModel.Isotropic.Sigma(1, sigma), [pose_key, clock_key], error
    ), error


def run(sigma):
    keys = {name: [gtsam.symbol(name, i) for i in range(2)] for name in ["x", "v", "b", "c"]}
    rotation = gtsam.Rot3.Ypr(0.2, 0.1, -0.05)
    poses = [gtsam.Pose3(rotation, np.array([i, 0.0, 0.0])) for i in range(2)]
    velocity = np.array([1.0, 0.0, 0.0])
    bias = gtsam.imuBias.ConstantBias()
    params = gtsam.PreintegrationParams.MakeSharedU(9.81)
    params.setAccelerometerCovariance(np.eye(3) * 0.01**2)
    params.setGyroscopeCovariance(np.eye(3) * 0.001**2)
    params.setIntegrationCovariance(np.eye(3) * 1e-8)
    pim = gtsam.PreintegratedImuMeasurements(params, bias)
    for _ in range(100):
        pim.integrateMeasurement(rotation.unrotate(np.array([0.0, 0.0, 9.81])), np.zeros(3), 0.01)
    graph, values = gtsam.NonlinearFactorGraph(), gtsam.Values()
    graph.add(
        gtsam.PriorFactorPose3(
            keys["x"][0],
            poses[0],
            gtsam.noiseModel.Diagonal.Sigmas(np.array([0.01] * 3 + [0.5] * 3)),
        )
    )
    graph.add(
        gtsam.PriorFactorVector(keys["v"][0], velocity, gtsam.noiseModel.Isotropic.Sigma(3, 0.1))
    )
    graph.add(
        gtsam.PriorFactorConstantBias(
            keys["b"][0], bias, gtsam.noiseModel.Isotropic.Sigma(6, 0.001)
        )
    )
    graph.add(
        gtsam.BetweenFactorConstantBias(
            keys["b"][0], keys["b"][1], bias, gtsam.noiseModel.Isotropic.Sigma(6, 0.001)
        )
    )
    graph.add(
        gtsam.ImuFactor(keys["x"][0], keys["v"][0], keys["x"][1], keys["v"][1], keys["b"][0], pim)
    )
    directions = np.array(
        [
            [1, 0, 1],
            [-1, 0, 1],
            [0, 1, 1],
            [0, -1, 1],
            [1, 1, 0.3],
            [-1, 1, 0.4],
            [1, -1, 0.5],
            [-1, -1, 0.6],
        ],
        dtype=float,
    )
    satellites = directions / np.linalg.norm(directions, axis=1)[:, None] * 2.2e7
    jac_error = 0.0
    for i in range(2):
        values.insert(
            keys["x"][i], poses[i].retract(np.array([0.002, -0.001, 0.001, 0.2, -0.1, 0.1]))
        )
        values.insert(keys["v"][i], velocity + 0.01)
        values.insert(keys["b"][i], bias)
        values.insert(keys["c"][i], 42.0)
        for sat in satellites:
            observed = np.linalg.norm(poses[i].transformFrom(LEVER) - sat) + 40.0
            factor, callback = code_factor(keys["x"][i], keys["c"][i], sat, observed, sigma)
            graph.add(factor)
            hs = [None, None]
            callback(None, values, hs)
            numerical = np.zeros((1, 6))
            for k in range(6):
                step = np.eye(6)[k] * 1e-3
                pair = []
                for sign in [1, -1]:
                    v = gtsam.Values(values)
                    v.update(keys["x"][i], values.atPose3(keys["x"][i]).retract(sign * step))
                    pair.append(callback(None, v, None)[0])
                numerical[0, k] = (pair[0] - pair[1]) / 0.002
            jac_error = max(jac_error, float(np.max(abs(numerical - hs[0]))))
            shifted = gtsam.Values(values)
            shifted.update(keys["c"][i], values.atDouble(keys["c"][i]) + 1.0)
            assert (
                abs(callback(None, shifted, None)[0] - callback(None, values, None)[0] - 1.0) < 1e-6
            )
    assert jac_error < 1e-5, jac_error
    optimizer = gtsam.LevenbergMarquardtOptimizer(graph, values)
    result = optimizer.optimize()
    position_error = max(
        np.linalg.norm(result.atPose3(keys["x"][i]).translation() - poses[i].translation())
        for i in range(2)
    )
    clock_error = max(abs(result.atDouble(k) - 40.0) for k in keys["c"])
    assert position_error < 1e-4, position_error
    assert clock_error < 1e-4, clock_error
    covariance = gtsam.Marginals(graph, result).marginalCovariance(keys["x"][1])
    # Pose3 tangent translation is local: rotate its block to navigation coordinates.
    r = result.atPose3(keys["x"][1]).rotation().matrix()
    position_cov = r @ covariance[3:6, 3:6] @ r.T
    eigenvalues = np.linalg.eigvalsh(position_cov)
    assert np.all(np.isfinite(position_cov)) and np.all(eigenvalues > 0)
    return {
        "sigma_m": sigma,
        "position_error_m": float(position_error),
        "clock_error_m": clock_error,
        "max_pose_jacobian_error": jac_error,
        "position_covariance_nav_m2": position_cov.tolist(),
        "position_covariance_trace_m2": float(np.trace(position_cov)),
        "final_cost": graph.error(result),
        "factors": graph.size(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output = check_new_file(args.output, inputs=[], protected=[])
    results = [run(sigma) for sigma in [1.0, 10.0]]
    assert results[1]["position_covariance_trace_m2"] > results[0]["position_covariance_trace_m2"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_new_text(args.output, json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
