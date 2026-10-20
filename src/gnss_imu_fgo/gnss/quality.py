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
