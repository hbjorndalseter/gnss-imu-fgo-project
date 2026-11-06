"""Short batch GNSS/IMU graph with explicit calibration and initialization.

Local navigation axes are ENU; Pose3 maps IMU body vectors to ENU. All
continuous densities and priors must be supplied, never inferred from YAML.
"""

import time
from dataclasses import dataclass

import gtsam
import numpy as np

from gnss_imu_fgo.estimation.doppler import antenna_velocity_ecef, range_rate_factor
from gnss_imu_fgo.estimation.marginals import pose_covariances
from gnss_imu_fgo.estimation.sandwich import RowTag, sandwich_position_covariances
from gnss_imu_fgo.estimation.vce import from_graph as vce_from_graph
from gnss_imu_fgo.estimation.vce import from_graph_specs as vce_specs_from_graph
from gnss_imu_fgo.gnss.code_measurement import evaluate_code
from gnss_imu_fgo.gnss.galileo import evaluate_mixed
from gnss_imu_fgo.gnss.range_rate import predict_rate

MODEL_TAG = RowTag("model")


def vector(value, size, name, *, positive=False):
    value = np.asarray(value, dtype=float)
    if value.shape != (size,) or not np.all(np.isfinite(value)):
        raise ValueError(f"{name} must be a finite {size}-vector")
    if positive and np.any(value <= 0):
        raise ValueError(f"{name} must be positive")
    return value


@dataclass(frozen=True)
class Frame:
    origin_ecef_m: np.ndarray
    enu_to_ecef: np.ndarray
    lever_imu_to_antenna_body_m: np.ndarray

    def __post_init__(self):
        vector(self.origin_ecef_m, 3, "origin")
        vector(self.lever_imu_to_antenna_body_m, 3, "lever arm")
        rotation = np.asarray(self.enu_to_ecef)
        if (
            rotation.shape != (3, 3)
            or not np.all(np.isfinite(rotation))
            or not np.allclose(rotation.T @ rotation, np.eye(3), atol=1e-10, rtol=0)
            or not np.isclose(np.linalg.det(rotation), 1.0, atol=1e-10, rtol=0)
        ):
            raise ValueError("ENU-to-ECEF must be a proper rotation")

    def antenna(self, pose):
        return np.asarray(self.origin_ecef_m) + np.asarray(self.enu_to_ecef) @ pose.transformFrom(
            np.asarray(self.lever_imu_to_antenna_body_m)
        )


@dataclass(frozen=True)
class ImuSample:
    dt_s: float
    acceleration_body_mps2: np.ndarray
    angular_rate_body_radps: np.ndarray


@dataclass(frozen=True)
class Epoch:
    gps_s: float
    records_at: object  # callable(antenna_ecef) -> iterable[GpsCode]


@dataclass(frozen=True)
class Seed:
    pose: gtsam.Pose3
    velocity_enu_mps: np.ndarray
    bias: gtsam.imuBias.ConstantBias
    clock_m: float


@dataclass(frozen=True)
class GraphControls:
    """Explicit opt-in controls for separating starting values from the objective.

    Default callers still centre priors/admission/preintegration on their seeds.
    Experiments may pin these independently; no observations are added/dropped.
    """

    prior_seed: Seed
    admitted_satellites: tuple[tuple[str, ...], ...]
    integration_biases: tuple[gtsam.imuBias.ConstantBias, ...]
    code_variances_m2: tuple[dict[str, float], ...] | None = None
    huber_k: float | None = None


@dataclass(frozen=True)
class Settings:
    gravity_mps2: float
    accel_density: float  # (m/s^2)/sqrt(Hz)
    gyro_density: float  # (rad/s)/sqrt(Hz)
    integration_covariance: float  # GTSAM integration covariance, not sensor density
    bias_walk_density: np.ndarray  # accel then gyro bias units / sqrt(s)
    pose_prior_sigmas: np.ndarray  # local rotation rad then translation m
    velocity_prior_sigmas: np.ndarray
    bias_prior_sigmas: np.ndarray  # accel then gyro
    code_variance_m2: float
    max_imu_dt_s: float
    max_iterations: int

    def __post_init__(self):
        for name in (
            "gravity_mps2",
            "accel_density",
            "gyro_density",
            "integration_covariance",
            "code_variance_m2",
            "max_imu_dt_s",
        ):
            if not np.isfinite(getattr(self, name)) or getattr(self, name) <= 0:
                raise ValueError(f"{name} must be finite and positive")
        for name, size in (
            ("bias_walk_density", 6),
            ("pose_prior_sigmas", 6),
            ("velocity_prior_sigmas", 3),
            ("bias_prior_sigmas", 6),
        ):
            vector(getattr(self, name), size, name, positive=True)
        if not isinstance(self.max_iterations, int) or self.max_iterations < 1:
            raise ValueError("max_iterations must be a positive integer")


def preintegrate(samples, duration, bias, settings):
    if not np.isfinite(duration) or duration <= 0:
        raise ValueError("Interval must have positive duration")
    params = gtsam.PreintegrationParams.MakeSharedU(settings.gravity_mps2)
    params.setAccelerometerCovariance(np.eye(3) * settings.accel_density**2)
    params.setGyroscopeCovariance(np.eye(3) * settings.gyro_density**2)
    params.setIntegrationCovariance(np.eye(3) * settings.integration_covariance)
    pim = gtsam.PreintegratedImuMeasurements(params, bias)
    total = 0.0
    for sample in samples:
        if not np.isfinite(sample.dt_s) or not 0 < sample.dt_s <= settings.max_imu_dt_s:
            raise ValueError("Invalid IMU interval or data gap")
        accel = vector(sample.acceleration_body_mps2, 3, "acceleration")
        gyro = vector(sample.angular_rate_body_radps, 3, "angular rate")
        pim.integrateMeasurement(accel, gyro, sample.dt_s)
        total += sample.dt_s
    if abs(total - duration) > 1e-6:
        raise ValueError("IMU samples must cover the exact graph interval")
    return pim


def bias_walk_sigmas(density, duration):
    density = vector(density, 6, "bias walk density", positive=True)
    if not np.isfinite(duration) or duration <= 0:
        raise ValueError("Bias interval must be positive")
    return density * np.sqrt(duration)


def code_factor(
    epoch,
    satellite,
    pose_key,
    clock_key,
    frame,
    variance,
    *,
    huber_k=None,
    cauchy_k=None,
    galileo_offset_key=None,
    beidou_offset_key=None,
):
    """Refresh corrections even at trial poses; finite-difference pose derivative.

    Admission is frozen at the seed. A selected observation becoming invalid
    aborts the solve explicitly rather than silently changing graph topology.
    """

    if galileo_offset_key is not None and not satellite.startswith("E"):
        raise ValueError("Galileo clock offset is restricted to Galileo factors")
    if beidou_offset_key is not None and not satellite.startswith("C"):
        raise ValueError("BeiDou clock offset is restricted to BeiDou factors")
    offset_key = galileo_offset_key if galileo_offset_key is not None else beidou_offset_key

    def residual(pose, clock):
        antenna = frame.antenna(pose)
        records = [r for r in epoch.records_at(antenna) if r.satellite == satellite]
        if len(records) != 1:
            raise ValueError("Selected satellite disappeared or was duplicated")
        record = records[0]
        if abs(record.receive_gps_s - epoch.gps_s) > 1e-6:
            raise ValueError("Measurement epoch does not match graph time")
        evaluator = evaluate_code if offset_key is None else evaluate_mixed
        result = evaluator(record, antenna, clock, constant_variance_m2=variance)
        if not result.usable:
            raise ValueError(f"Selected measurement became invalid: {result.reason}")
        return -result.terms["residual_m"]

    def error(this, values, jacobians):
        pose, clock = values.atPose3(pose_key), values.atDouble(clock_key)
        offset = values.atDouble(offset_key) if offset_key is not None else 0.0
        clock += offset
        value = residual(pose, clock)
        if jacobians is not None:
            derivative = np.empty((1, 6), order="F")
            # Rotation step rad; translation step m. Include position-dependent
            # atmosphere/elevation through the same provider callback.
            for k in range(6):
                step = 1e-4 if k < 3 else 0.1
                tangent = np.eye(6)[k] * step
                derivative[0, k] = (
                    residual(pose.retract(tangent), clock) - residual(pose.retract(-tangent), clock)
                ) / (2 * step)
            jacobians[0], jacobians[1] = derivative, np.ones((1, 1), order="F")
            if offset_key is not None:
                jacobians[2] = np.ones((1, 1), order="F")
        return np.array([value])

    if not np.isfinite(variance) or variance <= 0:
        raise ValueError("Positive finite code variance required")
    noise = gtsam.noiseModel.Isotropic.Variance(1, variance)
    if huber_k is not None and cauchy_k is not None:
        raise ValueError("Choose one robust loss")
    if cauchy_k is not None:
        if not np.isfinite(cauchy_k) or cauchy_k <= 0:
            raise ValueError("Positive finite standardized Cauchy k required")
        noise = gtsam.noiseModel.Robust.Create(
            gtsam.noiseModel.mEstimator.Cauchy.Create(cauchy_k), noise
        )
    if huber_k is not None:
        if not np.isfinite(huber_k) or huber_k <= 0:
            raise ValueError("Positive finite standardized Huber k required")
        noise = gtsam.noiseModel.Robust.Create(
            gtsam.noiseModel.mEstimator.Huber.Create(huber_k), noise
        )
    factor_keys = [pose_key, clock_key]
    if offset_key is not None:
        factor_keys.append(offset_key)
    return gtsam.CustomFactor(noise, factor_keys, error)


def solve_batch(
    epochs,
    imu_intervals,
    seeds,
    frame,
    settings,
    *,
    seed_provenance,
    controls=None,
    doppler=None,
    galileo_offsets_m=None,
    require_marginals=True,
    beidou_offsets_m=None,
    code_variances_m2=None,
    code_loss=None,
    sandwich_specs=None,
    vce_spec=None,
    vce_linearization_path=None,
):
    """Optimize supplied states. No truth access, automatic attitude or tuning.

    Independent epoch clocks have no drift/evolution factor. At code-free epochs
    no clock variable exists; inertial propagation still supplies pose/velocity.
    Numerical optimization/marginals do not certify physical accuracy.
    With require_marginals=False a failed covariance recovery is recorded in the
    report and per-epoch covariances are None, instead of discarding the solution.
    sandwich_specs (D40 probe A) adds output-only sandwich position covariances under
    report["sandwich"]; the estimate and the GTSAM marginals are unchanged.
    vce_spec (VCE feasibility checkpoint, D42 stage 1) adds output-only VCE code variances
    under report["vce"] from the converged quadratic-loss graph; the estimate is unchanged.
    A {name: VceSpec} mapping estimates every spec on the same single linearization and
    reports them under report["vce"]["specs"][name]; vce_linearization_path also saves that
    linear system for the solver check (D51).
    """
    if not seed_provenance or not isinstance(seed_provenance, str):
        raise ValueError("Explicit initialization provenance is required")
    n = len(epochs)
    if code_loss is not None:
        if controls is not None and controls.huber_k is not None:
            raise ValueError("Pass a robust loss either directly or through controls, not both")
        if code_loss[0] not in ("huber", "cauchy") or not (
            np.isfinite(code_loss[1]) and code_loss[1] > 0
        ):
            raise ValueError("code_loss must be ('huber' | 'cauchy', positive k)")
    if code_variances_m2 is not None:
        if controls is not None:
            raise ValueError("Pass code variances either directly or through controls, not both")
        if len(code_variances_m2) != n or any(
            not np.isfinite(v) or v <= 0 for row in code_variances_m2 for v in row.values()
        ):
            raise ValueError("One map of positive finite code variances per epoch required")
    if n < 2 or len(seeds) != n or len(imu_intervals) != n - 1:
        raise ValueError("Need at least two epochs, seeds and one IMU interval per edge")
    if doppler is not None:
        if len(doppler.epochs) != n:
            raise ValueError("Doppler requires matching epoch coverage")
        if np.any(frame.lever_imu_to_antenna_body_m) and any(
            rates and doppler.angular_rate(i) is None for i, rates in enumerate(doppler.epochs)
        ):
            raise ValueError("Doppler with a nonzero lever arm needs an angular rate per epoch")
        if any(
            abs(r.gps_s - e.gps_s) > 1e-6
            for e, rates in zip(epochs, doppler.epochs, strict=True)
            for r in rates
        ):
            raise ValueError("Doppler timestamp mismatch")
    if galileo_offsets_m is not None:
        vector(galileo_offsets_m, n, "Galileo offset seeds")
    if beidou_offsets_m is not None:
        vector(beidou_offsets_m, n, "BeiDou offset seeds")
    mixed = galileo_offsets_m is not None or beidou_offsets_m is not None
    evaluator = evaluate_mixed if mixed else evaluate_code

    def system_offset(i, satellite, source):
        if satellite.startswith("E") and galileo_offsets_m is not None:
            return source(gtsam.symbol("g", i), galileo_offsets_m[i])
        if satellite.startswith("C") and beidou_offsets_m is not None:
            return source(gtsam.symbol("h", i), beidou_offsets_m[i])
        return 0.0

    def direct_variance(i, satellite):
        if code_variances_m2 is None:
            return settings.code_variance_m2
        if satellite not in code_variances_m2[i]:
            raise ValueError(f"No declared code variance for admitted {satellite} at epoch {i}")
        return float(code_variances_m2[i][satellite])

    prior_seed = seeds[0] if controls is None else controls.prior_seed
    if controls is not None:
        if len(controls.admitted_satellites) != n or len(controls.integration_biases) != n - 1:
            raise ValueError("Graph control coverage does not match epochs")
        if any(len(set(sats)) != len(sats) for sats in controls.admitted_satellites):
            raise ValueError("Duplicate satellite in frozen graph controls")
        vector(prior_seed.velocity_enu_mps, 3, "prior velocity")
        vector(prior_seed.bias.vector(), 6, "prior bias")
        if not np.isfinite(prior_seed.pose.matrix()).all():
            raise ValueError("Nonfinite fixed prior pose")
        for bias in controls.integration_biases:
            vector(bias.vector(), 6, "integration bias")
        if controls.huber_k is not None and (
            not np.isfinite(controls.huber_k) or controls.huber_k <= 0
        ):
            raise ValueError("Positive finite standardized Huber k required")
        if controls.code_variances_m2 is not None:
            if len(controls.code_variances_m2) != n:
                raise ValueError("Controlled code variance coverage mismatch")
            for variances, support in zip(
                controls.code_variances_m2, controls.admitted_satellites, strict=True
            ):
                if set(variances) != set(support) or any(
                    not np.isfinite(v) or v <= 0 for v in variances.values()
                ):
                    raise ValueError(
                        "Controlled code variances must match frozen support and be positive"
                    )
    times = np.array([e.gps_s for e in epochs])
    if not np.all(np.isfinite(times)) or np.any(np.diff(times) <= 0):
        raise ValueError("Epoch GPS times must be finite and strictly increasing")
    graph, initial = gtsam.NonlinearFactorGraph(), gtsam.Values()
    tags = []  # one RowTag per factor, in graph order (sandwich covariance, D40)

    def add(factor, tag=MODEL_TAG):
        graph.add(factor)
        tags.append(tag)

    keys = {name: [gtsam.symbol(name, i) for i in range(n)] for name in ("x", "v", "b", "c")}
    admitted, rejected = [], []
    for i, (epoch, seed) in enumerate(zip(epochs, seeds, strict=True)):
        vector(seed.velocity_enu_mps, 3, "seed velocity")
        vector(seed.bias.vector(), 6, "seed bias")
        if not np.all(np.isfinite(seed.pose.matrix())) or not np.isfinite(seed.clock_m):
            raise ValueError("Seed pose and clock must be finite")
        initial.insert(keys["x"][i], seed.pose)
        initial.insert(keys["v"][i], np.asarray(seed.velocity_enu_mps))
        initial.insert(keys["b"][i], seed.bias)
        usable, failures, seen = [], {}, set()
        requested = None if controls is None else set(controls.admitted_satellites[i])
        for record in epoch.records_at(frame.antenna(seed.pose)):
            if record.satellite in seen:
                raise ValueError("Duplicate satellite in graph epoch")
            seen.add(record.satellite)
            if abs(record.receive_gps_s - epoch.gps_s) > 1e-6:
                raise ValueError("Measurement epoch does not match graph time")
            result = evaluator(
                record,
                frame.antenna(seed.pose),
                seed.clock_m + system_offset(i, record.satellite, lambda _key, seed: seed),
                constant_variance_m2=settings.code_variance_m2,
            )
            if requested is not None and record.satellite not in requested:
                continue
            if requested is not None and not result.usable:
                raise ValueError("Frozen graph admission became invalid: " + result.reason)
            if result.usable:
                usable.append(record.satellite)
                add(
                    code_factor(
                        epoch,
                        record.satellite,
                        keys["x"][i],
                        keys["c"][i],
                        frame,
                        controls.code_variances_m2[i][record.satellite]
                        if controls is not None and controls.code_variances_m2 is not None
                        else direct_variance(i, record.satellite),
                        huber_k=controls.huber_k
                        if controls is not None
                        else (code_loss[1] if code_loss and code_loss[0] == "huber" else None),
                        cauchy_k=code_loss[1] if code_loss and code_loss[0] == "cauchy" else None,
                        galileo_offset_key=gtsam.symbol("g", i)
                        if galileo_offsets_m is not None and record.satellite.startswith("E")
                        else None,
                        beidou_offset_key=gtsam.symbol("h", i)
                        if beidou_offsets_m is not None and record.satellite.startswith("C")
                        else None,
                    ),
                    RowTag("code", record.satellite, i),
                )
            else:
                failures[result.reason] = failures.get(result.reason, 0) + 1
        if requested is not None and set(usable) != requested:
            raise ValueError("Frozen graph admission missing from observations")
        if any(s.startswith("E") for s in usable):
            if not any(s.startswith("G") for s in usable):
                raise ValueError(
                    "Galileo offset requires admitted GPS anchor at every Galileo epoch"
                )
            initial.insert(gtsam.symbol("g", i), float(galileo_offsets_m[i]))
        if any(s.startswith("C") for s in usable):
            if not any(s.startswith("G") for s in usable):
                raise ValueError("BeiDou offset requires admitted GPS anchor at every BeiDou epoch")
            initial.insert(gtsam.symbol("h", i), float(beidou_offsets_m[i]))
        admitted.append(usable)
        rejected.append(failures)
        if usable:
            initial.insert(keys["c"][i], seed.clock_m)
    if doppler is not None:
        for i, rates in enumerate(doppler.epochs):
            if not {r.satellite for r in rates}.issubset(admitted[i]):
                raise ValueError("Doppler support must be a subset of admitted code")
            if rates:
                key = gtsam.symbol("d", i)
                initial.insert(key, 0.0)
                for rate in rates:
                    add(
                        range_rate_factor(
                            rate,
                            keys["x"][i],
                            keys["v"][i],
                            key,
                            frame,
                            doppler.sigma_mps,
                            doppler.angular_rate(i),
                        ),
                        RowTag("doppler", rate.satellite, i),
                    )
    add(
        gtsam.PriorFactorPose3(
            keys["x"][0],
            prior_seed.pose,
            gtsam.noiseModel.Diagonal.Sigmas(np.asarray(settings.pose_prior_sigmas)),
        )
    )
    add(
        gtsam.PriorFactorVector(
            keys["v"][0],
            np.asarray(prior_seed.velocity_enu_mps),
            gtsam.noiseModel.Diagonal.Sigmas(np.asarray(settings.velocity_prior_sigmas)),
        )
    )
    add(
        gtsam.PriorFactorConstantBias(
            keys["b"][0],
            prior_seed.bias,
            gtsam.noiseModel.Diagonal.Sigmas(np.asarray(settings.bias_prior_sigmas)),
        )
    )
    for i, samples in enumerate(imu_intervals):
        duration = times[i + 1] - times[i]
        integration_bias = seeds[i].bias if controls is None else controls.integration_biases[i]
        pim = preintegrate(samples, duration, integration_bias, settings)
        add(
            gtsam.ImuFactor(
                keys["x"][i], keys["v"][i], keys["x"][i + 1], keys["v"][i + 1], keys["b"][i], pim
            )
        )
        add(
            gtsam.BetweenFactorConstantBias(
                keys["b"][i],
                keys["b"][i + 1],
                gtsam.imuBias.ConstantBias(),
                gtsam.noiseModel.Diagonal.Sigmas(
                    bias_walk_sigmas(settings.bias_walk_density, duration)
                ),
            )
        )
    params = gtsam.LevenbergMarquardtParams()
    params.setMaxIterations(settings.max_iterations)
    params.setRelativeErrorTol(1e-8)
    params.setAbsoluteErrorTol(1e-8)
    optimizer = gtsam.LevenbergMarquardtOptimizer(graph, initial, params)
    values = optimizer.optimize()
    if not np.isfinite(graph.error(values)):
        raise ValueError("Nonfinite optimized graph cost")
    try:
        covariances, covariance_diagnostics = pose_covariances(graph, values, keys["x"])
    except (RuntimeError, ValueError) as error:
        if not require_marginals:
            covariances = [None] * n
            covariance_diagnostics = {"method": "failed", "error": str(error)}
        else:
            raise RuntimeError(
                f"Marginal covariance calculation failed after optimization: "
                f"iterations={optimizer.iterations()}, final_cost={graph.error(values)}; {error}"
            ) from error
    vce = None
    if vce_spec is not None:
        if code_loss is not None or (controls is not None and controls.huber_k is not None):
            raise ValueError("VCE stage 1 requires the quadratic-loss preliminary solve (D42)")
        if isinstance(vce_spec, dict):  # named specs on one linearization (D48 sensitivity)
            vce = {
                "specs": {
                    name: {"report": rep, "code_variances_m2": maps}
                    for name, (maps, rep) in vce_specs_from_graph(
                        graph, values, tags, vce_spec, n_epochs=n, save_path=vce_linearization_path
                    ).items()
                }
            }
        else:
            vce_started = time.perf_counter()
            maps, vce_report = vce_from_graph(graph, values, tags, vce_spec, n_epochs=n)
            vce_report["runtime_s"] = time.perf_counter() - vce_started
            vce = {"report": vce_report, "code_variances_m2": maps}
    sandwich = None
    if sandwich_specs:
        blocks, sandwich = sandwich_position_covariances(
            graph, values, keys["x"], tags, sandwich_specs
        )
        rotations = [values.atPose3(k).rotation().matrix() for k in keys["x"]]
        sandwich["covariances_enu_m2"] = {
            name: [(r @ c @ r.T).tolist() for r, c in zip(rotations, cs, strict=True)]
            for name, cs in blocks.items()
        }
        if covariances[0] is not None:  # identity check against the GTSAM marginals (D40 check 2)
            sandwich["identity_max_relative_difference"] = max(
                float(np.max(np.abs(c[3:, 3:] - m)) / np.max(np.abs(c[3:, 3:])))
                for c, m in zip(covariances, blocks["model"], strict=True)
            )
    output = []
    for i, epoch in enumerate(epochs):
        pose = values.atPose3(keys["x"][i])
        covariance = covariances[i]
        rotation = pose.rotation().matrix()
        position_covariance = None
        if covariance is not None:
            position_covariance = rotation @ covariance[3:, 3:] @ rotation.T
            if (
                not np.all(np.isfinite(position_covariance))
                or np.min(np.linalg.eigvalsh(position_covariance)) <= 0
            ):
                raise ValueError("Nonfinite or nonpositive IMU-position marginal")
        clock = values.atDouble(keys["c"][i]) if admitted[i] else None
        residuals = {}
        if clock is not None:
            for record in epoch.records_at(frame.antenna(pose)):
                if record.satellite in admitted[i]:
                    result = evaluator(
                        record,
                        frame.antenna(pose),
                        clock
                        + system_offset(
                            i, record.satellite, lambda key, _seed: values.atDouble(key)
                        ),
                        constant_variance_m2=settings.code_variance_m2,
                    )
                    if not result.usable:
                        raise ValueError("Final measurement invalid")
                    residuals[record.satellite] = result.terms["residual_m"]
        if set(residuals) != set(admitted[i]):
            raise ValueError("Final residual set differs from frozen satellite admission")
        output.append(
            {
                "gps_s": epoch.gps_s,
                "imu_position_enu_m": pose.translation().tolist(),
                "rotation_enu_body": rotation.tolist(),
                "antenna_ecef_m": frame.antenna(pose).tolist(),
                "velocity_enu_mps": values.atVector(keys["v"][i]).tolist(),
                "bias_accel_gyro": values.atConstantBias(keys["b"][i]).vector().tolist(),
                "clock_m": clock,
                "code_residuals_m": residuals,
                "admitted_satellites": admitted[i],
                "seed_rejections": rejected[i],
                "imu_position_covariance_enu_m2": None
                if position_covariance is None
                else position_covariance.tolist(),
            }
        )
    if any(any(s.startswith("E") for s in support) for support in admitted):
        for i, row in enumerate(output):
            key = gtsam.symbol("g", i)
            row["galileo_offset_m"] = values.atDouble(key) if values.exists(key) else None
    if any(any(s.startswith("C") for s in support) for support in admitted):
        for i, row in enumerate(output):
            key = gtsam.symbol("h", i)
            row["beidou_offset_m"] = values.atDouble(key) if values.exists(key) else None
    if doppler is not None:
        for i, row in enumerate(output):
            rates = doppler.epochs[i]
            drift = values.atDouble(gtsam.symbol("d", i)) if rates else None
            row["clock_rate_mps"] = drift
            row["doppler_residuals_mps"] = {
                r.satellite: r.observed_mps
                - predict_rate(
                    r,
                    np.asarray(row["antenna_ecef_m"]),
                    antenna_velocity_ecef(
                        frame,
                        np.asarray(row["rotation_enu_body"]),
                        row["velocity_enu_mps"],
                        doppler.angular_rate(i),
                    ),
                    drift,
                )[0]
                for r in rates
            }
            row["admitted_doppler_satellites"] = [r.satellite for r in rates]
    report = {
        "status": "optimized",
        "code_admission_schema": 1,
        "covariance_diagnostics": covariance_diagnostics,
        "iterations": optimizer.iterations(),
        "iteration_limit_reached": optimizer.iterations() >= settings.max_iterations,
        "initial_cost": graph.error(initial),
        "final_cost": graph.error(values),
        "factors": graph.size(),
        "seed_provenance": seed_provenance,
        "epochs": output,
    }

    if controls is not None:
        report["graph_controls"] = {
            "prior_pose": prior_seed.pose.matrix().tolist(),
            "prior_velocity_enu_mps": np.asarray(prior_seed.velocity_enu_mps).tolist(),
            "prior_bias_accel_gyro": prior_seed.bias.vector().tolist(),
            "admitted_satellites": [list(sats) for sats in controls.admitted_satellites],
            "integration_biases": [bias.vector().tolist() for bias in controls.integration_biases],
        }
    if controls is not None and (
        controls.code_variances_m2 is not None or controls.huber_k is not None
    ):
        report["code_noise_schema"] = 1
        report["graph_controls"]["code_variances_m2"] = (
            list(controls.code_variances_m2)
            if controls.code_variances_m2 is not None
            else [{sat: settings.code_variance_m2 for sat in support} for support in admitted]
        )
        report["graph_controls"]["huber_k_standardized"] = controls.huber_k
    if code_loss is not None:
        report["code_loss"] = {"type": code_loss[0], "k_standardized": float(code_loss[1])}
    if code_variances_m2 is not None:
        report["code_noise_schema"] = 1
        report["code_variances_m2"] = [
            {sat: float(code_variances_m2[i][sat]) for sat in support}
            for i, support in enumerate(admitted)
        ]
    if any("galileo_offset_m" in row for row in output):
        report["galileo_code_schema"] = 1
        report["galileo_clock_policy"] = (
            "independent per-epoch offset relative to GPS code clock; no prior or continuity"
        )
    if any("beidou_offset_m" in row for row in output):
        report["beidou_code_schema"] = 1
        report["beidou_clock_policy"] = (
            "independent per-epoch BeiDou-GPS offset (absorbs BDT-GPST and B1I-L1 biases); "
            "no prior or continuity"
        )
    if doppler is not None:
        report["doppler_schema"] = 1
        report["doppler_sigma_mps"] = doppler.sigma_mps
        report["clock_rate_policy"] = (
            "independent per-epoch m/s; no clock bias or continuity coupling"
        )
    if sandwich is not None:
        report["sandwich"] = sandwich
    if vce is not None:
        report["vce"] = vce
    return report
