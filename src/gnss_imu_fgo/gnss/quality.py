"""Declared classical code uncertainty policies; no truth or learned reliability."""

import numpy as np


def code_variance(
    record, weighting, *, base_variance_m2, cn0_reference_dbhz, cn0_multiplier_bounds
):
    """Return variance and explicit policy/fallback metadata for an admitted code."""
    bounds = np.asarray(cn0_multiplier_bounds, dtype=float)
    if (
        not np.isfinite(base_variance_m2)
        or base_variance_m2 <= 0
        or not np.isfinite(cn0_reference_dbhz)
        or bounds.shape != (2,)
        or not np.isfinite(bounds).all()
        or not 0 < bounds[0] <= 1 <= bounds[1]
    ):
        raise ValueError("Finite positive variance, reference C/N0 and valid bounds required")
    fallback = None
    clipped = False
    if weighting == "uniform":
        multiplier = 1.0
    elif weighting == "elevation":
        elevation = record.elevation_rad
        if not np.isfinite(elevation) or not 0 < elevation <= np.pi / 2:
            raise ValueError("Usable positive elevation required")
        multiplier = 1 / np.sin(elevation) ** 2
    elif weighting == "cn0":
        if record.cn0_dbhz is None:
            multiplier = 1.0
            fallback = "missing_cn0_uniform"
        elif not np.isfinite(record.cn0_dbhz):
            raise ValueError("Nonfinite C/N0 cannot receive a quality weight")
        else:
            # Clip in log space to avoid overflow before applying declared caps.
            power = (cn0_reference_dbhz - record.cn0_dbhz) / 10
            lower, upper = np.log10(bounds)
            clipped = not lower <= power <= upper
            multiplier = float(10 ** np.clip(power, lower, upper))
    else:
        raise ValueError("Unknown classical weighting policy")
    return {
        "variance_m2": float(base_variance_m2 * multiplier),
        "weighting": weighting,
        "variance_multiplier": float(multiplier),
        "fallback": fallback,
        "clipped": clipped,
        "elevation_rad": float(record.elevation_rad),
        "cn0_dbhz": record.cn0_dbhz,
    }


def huber_influence_weight(standardized_residual, k):
    if not np.isfinite([standardized_residual, k]).all() or k <= 0:
        raise ValueError("Finite standardized residual and positive Huber k required")
    value = abs(standardized_residual)
    return float(1.0 if value <= k else k / value)


GOGPS_DEFAULTS = {"A": 30.0, "a": 20.0, "s0": 10.0, "s1": 50.0}


def gogps_multiplier(cn0_dbhz, elevation_rad, *, A=30.0, a=20.0, s0=10.0, s1=50.0):
    """goGPS elevation/C/N0 variance factor (Herrera et al. 2016, GPS Solutions 20).

    q = 1 for C/N0 >= s1; otherwise
    q = (1/sin^2 el) * 10^(-(S-s1)/a) * ((A / 10^(-(s0-s1)/a) - 1) (S-s1)/(s0-s1) + 1),
    which is 1/sin^2 el just below s1 and A/sin^2 el at S = s0. Parameters A, a,
    s0, s1 = 30, 20, 10, 50 dB-Hz as reported for goGPS (pyrtklib, Hu et al. 2024).
    Larger q = larger variance = less weight.
    """
    if not np.isfinite([cn0_dbhz, elevation_rad, A, a, s0, s1]).all():
        raise ValueError("Finite C/N0, elevation and goGPS parameters required")
    if not 0 < elevation_rad <= np.pi / 2 or not s0 < s1 or A <= 0 or a <= 0:
        raise ValueError("Positive elevation, s0 < s1 and positive A, a required")
    if cn0_dbhz >= s1:
        return 1.0
    k1 = -(cn0_dbhz - s1) / a
    k1_s0 = -(s0 - s1) / a
    k2 = (cn0_dbhz - s1) / (s0 - s1)
    q = (10**k1) * ((A / 10**k1_s0 - 1) * k2 + 1) / np.sin(elevation_rad) ** 2
    if not np.isfinite(q) or q <= 0:
        raise ValueError("goGPS factor must be positive; C/N0 far below s0?")
    return float(q)


def shape_multiplier(record, model, params=None):
    """Relative variance factor of one admitted code under a declared classical model.

    Returns (multiplier, fallback). Models: uniform; elevation (1/sin^2 el);
    cn0 (Chen et al. 2023: 10^(max(T - S, 0)/10), T = params['threshold_dbhz']);
    gogps (Herrera et al. 2016). A missing C/N0 falls back to the elevation factor.
    """
    params = params or {}
    elevation = record.elevation_rad
    if model != "uniform" and (not np.isfinite(elevation) or not 0 < elevation <= np.pi / 2):
        raise ValueError("Usable positive elevation required")
    if model == "uniform":
        return 1.0, None
    if model == "elevation":
        return float(1 / np.sin(elevation) ** 2), None
    cn0 = record.cn0_dbhz
    if cn0 is None:
        return float(1 / np.sin(elevation) ** 2), "missing_cn0_elevation_only"
    if not np.isfinite(cn0):
        raise ValueError("Nonfinite C/N0 cannot receive a quality weight")
    if model == "cn0":
        threshold = float(params["threshold_dbhz"])
        return float(10 ** (max(threshold - cn0, 0.0) / 10)), None
    if model == "gogps":
        values = {**GOGPS_DEFAULTS, **params}
        return gogps_multiplier(cn0, elevation, **values), None
    raise ValueError("Unknown classical weighting model")
