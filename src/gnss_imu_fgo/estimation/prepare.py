"""Explicit GNSS position plus inertial seed policy; no AHRS or truth access."""

from dataclasses import asdict, dataclass
from itertools import pairwise

import gtsam
import numpy as np

from gnss_imu_fgo.estimation.fusion import Seed, preintegrate, solve_batch, vector
from gnss_imu_fgo.estimation.initialize import initialize_position


@dataclass(frozen=True)
class InitialConditions:
    approximate_antenna_ecef_m: np.ndarray
    rotation_enu_body: gtsam.Rot3
    velocity_enu_mps: np.ndarray
    bias: gtsam.imuBias.ConstantBias
    clock_m: float
    attitude_source: str
    velocity_source: str
    bias_source: str
    antenna_seed_source: str

    def __post_init__(self):
        vector(self.approximate_antenna_ecef_m, 3, "approximate antenna position")
        vector(self.velocity_enu_mps, 3, "initial velocity")
        vector(self.bias.vector(), 6, "initial bias")
        if not np.isfinite(self.clock_m) or not np.all(
            np.isfinite(self.rotation_enu_body.matrix())
        ):
            raise ValueError("Initial attitude and clock must be finite")
        for source in (
            self.attitude_source,
            self.velocity_source,
            self.bias_source,
            self.antenna_seed_source,
        ):
            if not isinstance(source, str) or not source.strip():
                raise ValueError("Attitude, velocity, bias and antenna seed provenance required")


@dataclass(frozen=True)
class PreparedBatch:
    seeds: tuple[Seed, ...]
    slices: tuple
    initialization: tuple[dict, ...]
    provenance: str


def prepare_batch(epochs, stream, frame, settings, initial):
    """First GNSS fix required; later insufficient fixes retain inertial seeds.

    Supplied attitude/velocity/bias are explicit assumptions/estimates, not
    inferred from accelerometer gravity or GNSS differencing. Their sources and
    uncertainties must be justified before trusting a real fused result.
    """
    if len(epochs) < 2:
        raise ValueError("At least two epochs required")
    times = np.array([epoch.gps_s for epoch in epochs])
    if not np.all(np.isfinite(times)) or np.any(np.diff(times) <= 0):
        raise ValueError("Epoch times must be finite and strictly increasing")
    # Validate all support/gaps before attempting GNSS initialization.
    slices = tuple(stream.slice(a, b, max_gap_s=settings.max_imu_dt_s) for a, b in pairwise(times))

    def records_for(epoch, position):
        records = list(epoch.records_at(position))
        if any(
            not np.isfinite(r.receive_gps_s) or abs(r.receive_gps_s - epoch.gps_s) > 1e-6
            for r in records
        ):
            raise ValueError("Measurement epoch does not match preparation time")
        return records

    first = initialize_position(
        lambda p: records_for(epochs[0], p),
        initial.approximate_antenna_ecef_m,
        seed_clock_m=initial.clock_m,
        constant_variance_m2=settings.code_variance_m2,
    )
    if not first.converged:
        raise ValueError(f"First GNSS initialization failed: {first.reason}")
    rotation = initial.rotation_enu_body
    position = np.asarray(frame.enu_to_ecef).T @ (
        np.asarray(first.antenna_ecef_m) - np.asarray(frame.origin_ecef_m)
    )
    position -= rotation.rotate(np.asarray(frame.lever_imu_to_antenna_body_m))
    seeds = [
        Seed(
            gtsam.Pose3(rotation, position),
            np.asarray(initial.velocity_enu_mps),
            initial.bias,
            first.clock_m,
        )
    ]
    diagnostics = [{"mode": "gnss_position_supplied_attitude_velocity_bias", **asdict(first)}]
    for i, interval in enumerate(slices):
        previous = seeds[-1]
        pim = preintegrate(interval.samples, times[i + 1] - times[i], previous.bias, settings)
        predicted = pim.predict(
            gtsam.NavState(previous.pose, previous.velocity_enu_mps), previous.bias
        )
        fix = initialize_position(
            lambda p, epoch=epochs[i + 1]: records_for(epoch, p),
            frame.antenna(predicted.pose()),
            seed_clock_m=previous.clock_m,
            constant_variance_m2=settings.code_variance_m2,
        )
        pose, clock, mode = (
            predicted.pose(),
            previous.clock_m,
            "inertial_prediction_clock_seed_carried",
        )
        if fix.converged:
            position = np.asarray(frame.enu_to_ecef).T @ (
                np.asarray(fix.antenna_ecef_m) - np.asarray(frame.origin_ecef_m)
            )
            position -= predicted.attitude().rotate(np.asarray(frame.lever_imu_to_antenna_body_m))
            pose, clock, mode = (
                gtsam.Pose3(predicted.attitude(), position),
                fix.clock_m,
                "gnss_position_inertial_attitude_velocity_bias",
            )
        elif fix.reason != "insufficient_satellites":
            raise ValueError(f"GNSS seed failed at epoch {i + 1}: {fix.reason}")
        seeds.append(Seed(pose, predicted.velocity(), previous.bias, clock))
        diagnostics.append({"mode": mode, **asdict(fix)})
    provenance = "; ".join(
        (
            f"antenna seed: {initial.antenna_seed_source}",
            f"attitude: {initial.attitude_source}",
            f"velocity: {initial.velocity_source}",
            f"bias: {initial.bias_source}",
            "later GNSS position updates and inertial prediction; no clock prior",
        )
    )
    return PreparedBatch(tuple(seeds), slices, tuple(diagnostics), provenance)


def solve_prepared(epochs, prepared, frame, settings):
    if len(epochs) != len(prepared.seeds) or len(prepared.slices) != len(epochs) - 1:
        raise ValueError("Prepared batch size does not match epochs")
    for i, interval in enumerate(prepared.slices):
        if interval.start_gps_s != epochs[i].gps_s or interval.end_gps_s != epochs[i + 1].gps_s:
            raise ValueError("Prepared slice times do not match epochs")
    report = solve_batch(
        epochs,
        [s.samples for s in prepared.slices],
        prepared.seeds,
        frame,
        settings,
        seed_provenance=prepared.provenance,
    )
    report["initialization"] = list(prepared.initialization)
    report["imu_slicing"] = [
        {
            "start_gps_s": s.start_gps_s,
            "end_gps_s": s.end_gps_s,
            "pieces": len(s.samples),
            "first_source_index": s.source_indices[0],
            "last_source_index": s.source_indices[-1],
            "max_source_gap_s": s.max_source_gap_s,
        }
        for s in prepared.slices
    ]
    return report
