"""Isolated unweighted Doppler diagnostic; never called by runtime initialization."""

import numpy as np

from gnss_imu_fgo.gnss.code_measurement import OMEGA_E, C

L1_HZ = 1575.42e6


def solve_velocity(position, satellites, velocities, clock_drifts, doppler_hz, *, max_condition):
    """Solve ECEF antenna velocity and receiver clock rate in m/s.

    Fixed unrotated transmit-time satellite states; first-order Sagnac range
    derivative. No atmosphere-rate, transmit-time derivative or weighting model.
    Caller owns signal selection, code/ephemeris masks and position provenance.
    A numerical solution is not a physical quality or uncertainty certificate.
    """
    r = np.asarray(position, dtype=float)
    s, vs = (np.asarray(x, dtype=float) for x in (satellites, velocities))
    drift, doppler = (np.asarray(x, dtype=float) for x in (clock_drifts, doppler_hz))
    n = len(doppler)
    if r.shape != (3,) or s.shape != (n, 3) or vs.shape != (n, 3) or drift.shape != (n,):
        raise ValueError("Expected ECEF vectors and aligned satellite arrays")
    if not np.isfinite(max_condition) or max_condition <= 1:
        raise ValueError("Explicit finite max_condition > 1 required")
    if not all(np.all(np.isfinite(x)) for x in (r, s, vs, drift, doppler)):
        raise ValueError("Nonfinite Doppler model input")
    distance = np.linalg.norm(s - r, axis=1)
    if np.any(distance <= 0):
        raise ValueError("Coincident satellite and receiver")
    design = np.column_stack(
        (
            -(s - r) / distance[:, None]
            + OMEGA_E / C * np.column_stack((-s[:, 1], s[:, 0], np.zeros(n))),
            np.ones(n),
        )
    )
    satellite_rate = np.sum((s - r) / distance[:, None] * vs, axis=1) + OMEGA_E / C * (
        vs[:, 0] * r[1] - vs[:, 1] * r[0]
    )
    target = -C / L1_HZ * doppler + C * drift - satellite_rate
    singular = np.linalg.svd(design, compute_uv=False)
    rank = int(np.linalg.matrix_rank(design)) if n else 0
    condition = float(singular[0] / singular[-1]) if rank == 4 else None
    result = {
        "solved": False,
        "reason": "insufficient_satellites",
        "satellites": n,
        "rank": rank,
        "condition_number": condition,
        "singular_values": singular.tolist(),
        "residual_dof": max(0, n - 4),
        "velocity_ecef_mps": None,
        "receiver_clock_rate_mps": None,
        "residuals_mps": None,
        "residual_rms_mps": None,
    }
    if n < 4:
        return result
    if rank < 4:
        return {**result, "reason": "rank_deficient"}
    if condition > max_condition:
        return {**result, "reason": "ill_conditioned"}
    state, _, _, _ = np.linalg.lstsq(design, target, rcond=None)
    residuals = target - design @ state
    if not np.all(np.isfinite(state)) or not np.all(np.isfinite(residuals)):
        return {**result, "reason": "nonfinite_solution"}
    return {
        **result,
        "solved": True,
        "reason": "solved",
        "velocity_ecef_mps": state[:3].tolist(),
        "receiver_clock_rate_mps": float(state[3]),
        "residuals_mps": residuals.tolist(),
        "residual_rms_mps": float(np.sqrt(np.mean(residuals**2))),
    }


def solve_epoch(provider, obs, position, *, max_condition):
    """Refresh code mask at supplied antenna position; retain every rejection."""
    records = provider.records(obs, position)
    evaluated = provider.evaluate(obs, position, 0.0)
    s, vs, drifts, doppler, used, rejected, steps = [], [], [], [], [], {}, []
    seen = set()
    for i, (record, code) in enumerate(zip(records, evaluated, strict=True)):
        if record.satellite in seen:
            raise ValueError("Duplicate satellite")
        seen.add(record.satellite)
        d = float(obs.D[i, 0])
        reason = (
            code.reason
            if not code.usable
            else ("missing_or_nonfinite_doppler" if not np.isfinite(d) or d == 0 else None)
        )
        if reason:
            rejected[reason] = rejected.get(reason, 0) + 1
            continue
        t = provider.gn.timeadd(obs.t, record.transmit_gps_s - record.receive_gps_s)
        eph = provider.eph.seleph(provider.nav, t, int(obs.sat[i]))
        if eph is None:
            raise ValueError("Ephemeris disappeared after code usability check")
        state, _, _ = provider.eph.satpos(t, eph)

        def drift_at(step, t=t, eph=eph):
            plus = provider.eph.satpos(provider.gn.timeadd(t, step), eph)[2]
            minus = provider.eph.satpos(provider.gn.timeadd(t, -step), eph)[2]
            return (plus - minus) / (2 * step)

        drift = drift_at(0.01)
        s.append(state[:3])
        vs.append(state[3:6])
        drifts.append(drift)
        doppler.append(d)
        steps.append(C * abs(drift - drift_at(0.1)))
        used.append(record.satellite)
    solution = solve_velocity(
        position,
        np.asarray(s).reshape(-1, 3),
        np.asarray(vs).reshape(-1, 3),
        drifts,
        doppler,
        max_condition=max_condition,
    )
    return {
        **solution,
        "used_satellites": used,
        "rejections": rejected,
        "max_clock_step_difference_mps": max(steps, default=None),
    }
