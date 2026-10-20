"""Explicit fixed-transmit-state GPS L1 range-rate observation boundary."""

from dataclasses import dataclass

import numpy as np

from gnss_imu_fgo.gnss.code_measurement import OMEGA_E, C

L1_HZ = 1575.42e6


@dataclass(frozen=True)
class RangeRate:
    satellite: str
    gps_s: float
    satellite_ecef_m: np.ndarray
    satellite_velocity_ecef_mps: np.ndarray
    satellite_clock_drift_sps: float
    observed_mps: float

    def __post_init__(self):
        if (
            not self.satellite
            or not np.isfinite(
                [self.gps_s, self.satellite_clock_drift_sps, self.observed_mps]
            ).all()
        ):
            raise ValueError("Finite timestamp/rate/clock drift and satellite required")
        for name in ("satellite_ecef_m", "satellite_velocity_ecef_mps"):
            value = np.array(getattr(self, name), dtype=float, copy=True)
            if value.shape != (3,) or not np.isfinite(value).all():
                raise ValueError("Finite satellite ECEF 3-vectors required")
            value.flags.writeable = False
            object.__setattr__(self, name, value)


def predict_rate(observation, position_ecef_m, velocity_ecef_mps, clock_rate_mps):
    """Prediction and ECEF position/velocity derivatives; clock derivative +1."""
    p, v = np.asarray(position_ecef_m), np.asarray(velocity_ecef_mps)
    if p.shape != (3,) or v.shape != (3,) or not np.isfinite(np.r_[p, v, clock_rate_mps]).all():
        raise ValueError("Finite receiver ECEF state required")
    s, vs = observation.satellite_ecef_m, observation.satellite_velocity_ecef_mps
    distance = np.linalg.norm(s - p)
    if distance <= 0:
        raise ValueError("Coincident satellite and receiver")
    los, relative = (s - p) / distance, vs - v
    rotation = OMEGA_E / C * (vs[0] * p[1] + s[0] * v[1] - vs[1] * p[0] - s[1] * v[0])
    predicted = (
        los @ relative + rotation + clock_rate_mps - C * observation.satellite_clock_drift_sps
    )
    dp = -(relative - los * (los @ relative)) / distance + OMEGA_E / C * np.array(
        [-vs[1], vs[0], 0]
    )
    dv = -los + OMEGA_E / C * np.array([-s[1], s[0], 0])
    return float(predicted), dp, dv


def collect_rates(provider, obs, antenna_ecef, code_support):
    """Freeze rates only on the caller's admitted code support; no rate solve."""
    support = set(code_support)
    if len(support) != len(code_support):
        raise ValueError("Duplicate code support")
    records = provider.records(obs, antenna_ecef)
    if len({r.satellite for r in records}) != len(records):
        raise ValueError("Duplicate rate input satellite")
    rates, rejected, found = [], {}, set()
    for i, record in enumerate(records):
        if record.satellite not in support:
            continue
        found.add(record.satellite)
        d = float(obs.D[i, 0])
        if not np.isfinite(d) or d == 0:
            rejected[record.satellite] = "missing_or_nonfinite_doppler"
            continue
        tx, eph, state, _ = provider.satellite_state(obs, i)
        if eph is None:
            raise ValueError("Admitted rate ephemeris missing")
        plus = provider.eph.satpos(provider.gn.timeadd(tx, 0.01), eph)[2]
        minus = provider.eph.satpos(provider.gn.timeadd(tx, -0.01), eph)[2]
        rates.append(
            RangeRate(
                record.satellite,
                provider.absolute(obs.t),
                state[:3],
                state[3:6],
                (plus - minus) / 0.02,
                -C / L1_HZ * d,
            )
        )
    if found != support:
        raise ValueError("Frozen code support missing from rate observations")
    return tuple(rates), rejected
