"""Explicit GPS C1C measurement boundary; no ephemeris loader or fusion defaults.

Provider supplies transmit-time ECEF satellite state and atmosphere evaluated at
this receiver position. Satellite state has NOT been Earth-rotation corrected.
All times are continuous GPS seconds since GPS epoch, not UTC or bare SOW.
"""

from dataclasses import dataclass

import numpy as np

C = 299792458.0
OMEGA_E = 7.2921151467e-5


@dataclass(frozen=True)
class GpsCode:
    satellite: str
    receive_gps_s: float
    transmit_gps_s: float
    toe_gps_s: float
    pseudorange_m: float
    cn0_dbhz: float | None
    satellite_ecef_m: tuple[float, float, float] | None
    satellite_clock_s: float
    group_delay_s: float
    rinex_accuracy_m: float
    health: int
    ionosphere_m: float
    troposphere_m: float
    elevation_rad: float
    provenance: str


@dataclass(frozen=True)
class CodeResult:
    satellite: str
    usable: bool
    reason: str
    terms: dict[str, float]


def gps_accuracy_variance(accuracy_m: float) -> float:
    """Pinned reference's GPS RINEX accuracy-metres upper-bound convention."""
    bounds = np.array(
        [
            2.4,
            3.4,
            4.85,
            6.85,
            9.65,
            13.65,
            24.0,
            48.0,
            96.0,
            192.0,
            384.0,
            768.0,
            1536.0,
            3072.0,
            6144.0,
        ]
    )
    if not np.isfinite(accuracy_m) or accuracy_m < 0 or accuracy_m > bounds[-1]:
        raise ValueError("unsupported GPS accuracy")
    return float(bounds[np.searchsorted(bounds, accuracy_m)] ** 2)


def evaluate_code(
    record: GpsCode,
    receiver_ecef_m,
    receiver_clock_m: float,
    *,
    constant_variance_m2: float | None = None,
    min_elevation_rad: float = np.deg2rad(10.0),
    max_ephemeris_age_s: float = 7200.0,
) -> CodeResult:
    return _evaluate_code(
        record,
        receiver_ecef_m,
        receiver_clock_m,
        constant_variance_m2=constant_variance_m2,
        min_elevation_rad=min_elevation_rad,
        max_ephemeris_age_s=max_ephemeris_age_s,
    )


def _evaluate_code(
    record,
    receiver_ecef_m,
    receiver_clock_m,
    *,
    constant_variance_m2=None,
    min_elevation_rad: float = np.deg2rad(10.0),
    max_ephemeris_age_s=7200.0,
    system="G",
    max_prn=32,
    accuracy_variance=gps_accuracy_variance,
):
    """Return a residual and explicit rejection, not a position-solution status.

    Reference variance reproduces the pinned diagnostic contract; supplying a
    positive constant changes only variance. Neither mode certifies credibility.
    No antenna/IMU transformation is applied: receiver_ecef_m is antenna position.
    """

    def reject(reason):
        return CodeResult(record.satellite, False, reason, {})

    if not (
        0 <= min_elevation_rad < np.pi / 2
        and np.isfinite(max_ephemeris_age_s)
        and max_ephemeris_age_s > 0
    ):
        raise ValueError("invalid measurement policy")
    if constant_variance_m2 is not None and (
        not np.isfinite(constant_variance_m2) or constant_variance_m2 <= 0
    ):
        raise ValueError("variance must be finite and positive")
    if not record.satellite.startswith(system) or len(record.satellite) != 3:
        return reject("unsupported_satellite")
    if not record.satellite[1:].isdigit() or not 1 <= int(record.satellite[1:]) <= max_prn:
        return reject("unsupported_satellite")
    if not np.isfinite(record.pseudorange_m):
        return reject("nonfinite_input")
    if record.pseudorange_m <= 0:
        return reject("missing_code")
    if record.satellite_ecef_m is None:
        return reject("missing_ephemeris")
    receiver = np.asarray(receiver_ecef_m, dtype=float)
    satellite = np.asarray(record.satellite_ecef_m, dtype=float)
    if receiver.shape != (3,) or satellite.shape != (3,):
        return reject("invalid_position")
    scalars = [
        record.receive_gps_s,
        record.transmit_gps_s,
        record.toe_gps_s,
        record.pseudorange_m,
        record.satellite_clock_s,
        record.group_delay_s,
        record.rinex_accuracy_m,
        record.ionosphere_m,
        record.troposphere_m,
        record.elevation_rad,
        receiver_clock_m,
    ]
    if not np.all(np.isfinite(scalars)) or not np.all(np.isfinite([receiver, satellite])):
        return reject("nonfinite_input")
    if record.cn0_dbhz is not None and not np.isfinite(record.cn0_dbhz):
        return reject("nonfinite_cn0")
    if not record.provenance:
        return reject("missing_provenance")
    if record.health != 0:
        return reject("unhealthy_ephemeris")
    travel = record.receive_gps_s - record.transmit_gps_s
    if not 0 < travel < 1.0:
        return reject("invalid_transmit_time")
    age = abs(record.transmit_gps_s - record.toe_gps_s)
    if age > max_ephemeris_age_s:
        return reject("stale_ephemeris")
    if not -np.pi / 2 <= record.elevation_rad <= np.pi / 2:
        return reject("invalid_elevation")
    if record.elevation_rad < min_elevation_rad:
        return reject("below_elevation_mask")
    if np.linalg.norm(satellite) < 6.378137e6 or np.linalg.norm(receiver) < 6e6:
        return reject("invalid_position")
    distance = float(np.linalg.norm(satellite - receiver))
    rotation = OMEGA_E / C * (satellite[0] * receiver[1] - satellite[1] * receiver[0])
    corrected = record.pseudorange_m - C * record.group_delay_s
    predicted = (
        distance
        + rotation
        + receiver_clock_m
        - C * record.satellite_clock_s
        + record.ionosphere_m
        + record.troposphere_m
    )
    try:
        ephemeris = accuracy_variance(record.rinex_accuracy_m)
    except ValueError:
        return reject("unsupported_accuracy")
    sine = np.sin(record.elevation_rad)
    if sine <= 0:
        return reject("below_horizon")
    reference = (
        0.09 * (1 + 1 / sine)
        + ephemeris
        + 0.3**2
        + (0.5 * record.ionosphere_m) ** 2
        + (0.3 / (sine + 0.1)) ** 2
    )
    return CodeResult(
        record.satellite,
        True,
        "usable",
        {
            "raw_code_m": record.pseudorange_m,
            "corrected_code_m": corrected,
            "geometric_range_m": distance,
            "earth_rotation_m": float(rotation),
            "satellite_clock_correction_m": -C * record.satellite_clock_s,
            "group_delay_correction_m": -C * record.group_delay_s,
            "ionosphere_m": record.ionosphere_m,
            "troposphere_m": record.troposphere_m,
            "predicted_code_m": float(predicted),
            "residual_m": float(corrected - predicted),
            "variance_m2": float(
                reference if constant_variance_m2 is None else constant_variance_m2
            ),
            "reference_variance_m2": float(reference),
            "ephemeris_age_s": float(age),
            "elevation_rad": record.elevation_rad,
        },
    )
