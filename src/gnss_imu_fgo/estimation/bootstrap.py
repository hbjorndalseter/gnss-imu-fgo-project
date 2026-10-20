"""Truth-free offline GNSS position/velocity bootstrap; not a runtime initializer.

Equal per-observable scales and a declared trapezoidal position/velocity model.
No robust losses, satellite deletion, clock continuity, attitude, IMU or priors.
"""

from dataclasses import dataclass

import numpy as np

from gnss_imu_fgo.gnss.code_measurement import OMEGA_E, C, evaluate_code


@dataclass(frozen=True)
class RateObservation:
    satellite: str
    position_ecef_m: np.ndarray
    velocity_ecef_mps: np.ndarray
    clock_drift_sps: float
    observed_rate_mps: float


@dataclass(frozen=True)
class BootstrapEpoch:
    gps_s: float
    records_at: object
    code_satellites: tuple[str, ...]
    rates: tuple[RateObservation, ...]


@dataclass(frozen=True)
class BootstrapPolicy:
    code_sigma_m: float
    rate_sigma_mps: float
    motion_sigma_m: float
    max_condition: float
    max_iterations: int = 30
    increment_tolerance: float = 1e-3

    def __post_init__(self):
        values = (
            self.code_sigma_m,
            self.rate_sigma_mps,
            self.motion_sigma_m,
            self.max_condition,
            self.increment_tolerance,
        )
        if not np.isfinite(values).all() or min(values) <= 0 or self.max_condition <= 1:
            raise ValueError("Explicit finite positive scales and condition > 1 required")
        if type(self.max_iterations) is not int or self.max_iterations < 1:
            raise ValueError("Positive iteration bound required")


def linearize(epochs, states, policy, *, derivatives=True):
    """State columns: antenna ECEF p(3), v(3), clock m, clock rate m/s.

    Freeze admissions at the saved initial solution. Refresh code atmosphere at
    each trial position. Code derivatives use symmetric 0.1 m differences; rate
    derivatives are analytic for the checked fixed-transmit-state model.
    """
    residuals, rows, counts = [], [], {"code": 0, "rate": 0, "motion": 3 * (len(epochs) - 1)}
    n = len(epochs)
    if np.asarray(states).shape != (n, 8) or not np.isfinite(states).all():
        raise ValueError("Finite n-by-8 states required")
    for index, (epoch, state) in enumerate(zip(epochs, states, strict=True)):

        def codes(position, epoch=epoch, state=state):
            records = list(epoch.records_at(position))
            by_id = {r.satellite: r for r in records}
            if len(by_id) != len(records):
                raise ValueError("Duplicate code satellite")
            values = []
            for satellite in epoch.code_satellites:
                if satellite not in by_id:
                    raise ValueError("Admitted code satellite disappeared")
                record = by_id[satellite]
                if abs(record.receive_gps_s - epoch.gps_s) > 1e-6:
                    raise ValueError("Code timestamp mismatch")
                result = evaluate_code(record, position, state[6])
                if not result.usable:
                    raise ValueError("Admitted code became unusable: " + result.reason)
                values.append(-result.terms["residual_m"])
            return np.array(values)

        code = codes(state[:3])
        code_jac = np.zeros((len(code), 3))
        if derivatives:
            for axis in range(3):
                step = np.eye(3)[axis] * 0.1
                code_jac[:, axis] = (codes(state[:3] + step) - codes(state[:3] - step)) / 0.2
        for offset, value in enumerate(code):
            residuals.append(value / policy.code_sigma_m)
            row = np.zeros(8 * n)
            row[8 * index : 8 * index + 3] = code_jac[offset] / policy.code_sigma_m
            row[8 * index + 6] = 1 / policy.code_sigma_m
            rows.append(row)
        counts["code"] += len(code)
        for rate in epoch.rates:
            p, velocity = state[:3], state[3:6]
            s, vs = np.asarray(rate.position_ecef_m), np.asarray(rate.velocity_ecef_mps)
            if (
                s.shape != (3,)
                or vs.shape != (3,)
                or not np.isfinite(np.r_[s, vs, rate.clock_drift_sps, rate.observed_rate_mps]).all()
            ):
                raise ValueError("Nonfinite/invalid rate observation")
            distance = np.linalg.norm(s - p)
            if distance <= 0:
                raise ValueError("Coincident satellite and receiver")
            los = (s - p) / distance
            relative = vs - velocity
            rotation = (
                OMEGA_E
                / C
                * (vs[0] * p[1] + s[0] * velocity[1] - vs[1] * p[0] - s[1] * velocity[0])
            )
            predicted = los @ relative + rotation + state[7] - C * rate.clock_drift_sps
            residuals.append((predicted - rate.observed_rate_mps) / policy.rate_sigma_mps)
            row = np.zeros(8 * n)
            row[8 * index : 8 * index + 3] = (
                -(relative - los * (los @ relative)) / distance
                + OMEGA_E / C * np.array([-vs[1], vs[0], 0])
            ) / policy.rate_sigma_mps
            row[8 * index + 3 : 8 * index + 6] = (
                -los + OMEGA_E / C * np.array([-s[1], s[0], 0])
            ) / policy.rate_sigma_mps
            row[8 * index + 7] = 1 / policy.rate_sigma_mps
            rows.append(row)
        counts["rate"] += len(epoch.rates)
    for i in range(n - 1):
        dt = epochs[i + 1].gps_s - epochs[i].gps_s
        error = (
            states[i + 1, :3] - states[i, :3] - dt / 2 * (states[i, 3:6] + states[i + 1, 3:6])
        ) / policy.motion_sigma_m
        for axis in range(3):
            residuals.append(error[axis])
            row = np.zeros(8 * n)
            row[8 * i + axis] = -1 / policy.motion_sigma_m
            row[8 * (i + 1) + axis] = 1 / policy.motion_sigma_m
            row[8 * i + 3 + axis] = row[8 * (i + 1) + 3 + axis] = -dt / (2 * policy.motion_sigma_m)
            rows.append(row)
    return np.asarray(residuals), np.asarray(rows).reshape(-1, 8 * n), counts


def solve_bootstrap(epochs, initial, policy):
    """Backtracked Gauss–Newton, with rank/conditioning and coverage reported.

    No accuracy gate or covariance is inferred from residuals. First-epoch code
    geometry must independently observe position/clock; motion never fabricates
    a solution in the known three-satellite window.
    """
    if not 2 <= len(epochs) <= 16:
        raise ValueError("Bounded bootstrap requires 2..16 epochs")
    times = np.array([e.gps_s for e in epochs])
    if not np.isfinite(times).all() or np.any(np.diff(times) <= 0):
        raise ValueError("Finite increasing times required")
    for epoch in epochs:
        if (
            len(set(epoch.code_satellites)) != len(epoch.code_satellites)
            or len({r.satellite for r in epoch.rates}) != len(epoch.rates)
            or not {r.satellite for r in epoch.rates}.issubset(epoch.code_satellites)
        ):
            raise ValueError("Duplicate or unbound measurement admissions")
    state = np.asarray(initial, dtype=float).copy()
    residual, jac, _counts = linearize(epochs, state, policy)
    initial_cost = float(residual @ residual / 2)
    first = jac[: len(epochs[0].code_satellites), :][:, [0, 1, 2, 6]]
    history = []

    def finish(reason, iteration):
        r, j, counts = linearize(epochs, state, policy)
        singular = np.linalg.svd(j, compute_uv=False)
        rank = int(np.linalg.matrix_rank(j))
        return {
            "solved": reason == "converged",
            "reason": reason,
            "iterations": iteration,
            "initial_cost": initial_cost,
            "final_cost": float(r @ r / 2),
            "history": history,
            "states": state.tolist(),
            "rank": rank,
            "unknowns": 8 * len(epochs),
            "condition_number": float(singular[0] / singular[-1]) if rank == j.shape[1] else None,
            "singular_values": singular.tolist(),
            "residual_counts": counts,
            "model_residual_dof": len(r) - rank,
            "whitened_residuals": r.tolist(),
            "per_epoch_code_dof": [max(0, len(e.code_satellites) - 4) for e in epochs],
            "per_epoch_rate_dof": [max(0, len(e.rates) - 4) for e in epochs],
            "quality_accepted": False,
            "covariance_calibrated": False,
        }

    if len(epochs[0].code_satellites) < 4 or np.linalg.matrix_rank(first) < 4:
        return finish("insufficient_initial_code_geometry", 0)
    for iteration in range(1, policy.max_iterations + 1):
        residual, jac, _counts = linearize(epochs, state, policy)
        step, _, rank, singular = np.linalg.lstsq(jac, -residual, rcond=None)
        if rank < state.size:
            return finish("rank_deficient", iteration)
        if singular[0] / singular[-1] > policy.max_condition:
            return finish("ill_conditioned", iteration)
        cost = float(residual @ residual / 2)
        if np.max(np.abs(step)) <= policy.increment_tolerance:
            return finish("converged", iteration)
        accepted = False
        for scale in (1, 0.5, 0.25, 0.125, 0.0625, 0.03125):
            trial = state + scale * step.reshape(state.shape)
            trial_residual, _, _ = linearize(epochs, trial, policy, derivatives=False)
            trial_cost = float(trial_residual @ trial_residual / 2)
            if trial_cost < cost:
                state = trial
                history.append(
                    {
                        "iteration": iteration,
                        "cost": trial_cost,
                        "step_scale": scale,
                        "max_increment": float(np.max(np.abs(scale * step))),
                    }
                )
                accepted = True
                break
        if not accepted:
            return finish("no_descent", iteration)
    return finish("iteration_limit", policy.max_iterations)
