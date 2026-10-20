"""Position/clock initialization using refreshed normalized GPS measurements."""

from dataclasses import dataclass

import numpy as np

from gnss_imu_fgo.gnss.code_measurement import OMEGA_E, C, evaluate_code


@dataclass(frozen=True)
class Initialization:
    converged: bool
    reason: str
    antenna_ecef_m: tuple[float, float, float]
    clock_m: float
    iterations: int
    usable: int
    rejections: dict[str, int]
    residual_rms_m: float | None


def initialize_position(
    records_at,
    seed_ecef_m,
    *,
    seed_clock_m=0.0,
    constant_variance_m2,
    max_iterations=15,
    tolerance_m=1e-3,
):
    """Solve four unknowns from a caller-supplied approximate antenna position.

    records_at(position) must refresh atmosphere/elevation at every call. Seed
    provenance belongs to the caller; this is not an Earth-centre cold start.
    Convergence is numerical, not a GNSS quality or calibrated-covariance claim.
    Rank loss, insufficient satellites and exhaustion are explicit failures.
    """
    state = np.r_[np.asarray(seed_ecef_m, dtype=float), seed_clock_m]
    if state.shape != (4,) or not np.all(np.isfinite(state)) or np.linalg.norm(state[:3]) < 6e6:
        raise ValueError("A finite approximate antenna ECEF seed and clock are required")
    if (
        not isinstance(max_iterations, int)
        or max_iterations < 1
        or not np.isfinite(tolerance_m)
        or tolerance_m <= 0
        or not np.isfinite(constant_variance_m2)
        or constant_variance_m2 <= 0
    ):
        raise ValueError("Invalid initialization policy")

    def linearize():
        rows, residuals, rejections, seen = [], [], {}, set()
        for record in records_at(state[:3].copy()):
            if record.satellite in seen:
                raise ValueError("Duplicate satellite in initialization epoch")
            seen.add(record.satellite)
            result = evaluate_code(
                record, state[:3], state[3], constant_variance_m2=constant_variance_m2
            )
            if not result.usable:
                rejections[result.reason] = rejections.get(result.reason, 0) + 1
                continue
            sat = np.asarray(record.satellite_ecef_m)
            direction = (state[:3] - sat) / np.linalg.norm(state[:3] - sat)
            # Exact derivative of the boundary's first-order Earth rotation term.
            direction += OMEGA_E / C * np.array([-sat[1], sat[0], 0.0])
            rows.append(np.r_[direction, 1.0])
            residuals.append(result.terms["residual_m"])
        return np.asarray(rows).reshape(-1, 4), np.asarray(residuals), rejections

    def finish(reason, iteration, residuals, rejections):
        return Initialization(
            reason == "converged",
            reason,
            tuple(state[:3]),
            float(state[3]),
            iteration,
            len(residuals),
            rejections,
            float(np.sqrt(np.mean(residuals**2))) if len(residuals) else None,
        )

    for iteration in range(1, max_iterations + 1):
        design, residuals, rejections = linearize()
        if len(residuals) < 4:
            return finish("insufficient_satellites", iteration, residuals, rejections)
        update, _, rank, _ = np.linalg.lstsq(design, residuals, rcond=None)
        if rank < 4:
            return finish("rank_deficient", iteration, residuals, rejections)
        if not np.all(np.isfinite(update)):
            return finish("nonfinite_update", iteration, residuals, rejections)
        state += update
        if not np.all(np.isfinite(state)) or np.linalg.norm(state[:3]) < 6e6:
            return finish("invalid_position", iteration, residuals, rejections)
        if np.linalg.norm(update) <= tolerance_m:
            # Re-evaluate at the returned position, including final geometry.
            design, residuals, rejections = linearize()
            if len(residuals) < 4:
                return finish("insufficient_satellites", iteration, residuals, rejections)
            if np.linalg.matrix_rank(design) < 4:
                return finish("rank_deficient", iteration, residuals, rejections)
            return finish("converged", iteration, residuals, rejections)
    _, residuals, rejections = linearize()
    return finish("iteration_limit", max_iterations, residuals, rejections)
