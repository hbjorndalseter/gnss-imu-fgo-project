"""Synthetic linear GNSS/IMU-like problems with known code variances (VCE feasibility checks).

States per epoch: position (3) and receiver clock (1). Positions follow a random walk whose
increments are observed as zero with a fixed sigma (an inertial-link stand-in, "model" rows,
fixed covariance); a prior anchors the first position. Code rows: y = u·p + c + e with slowly
rotating unit line-of-sight u per satellite and visibility windows. Errors: white, AR(1) with
the same marginal variance, plus an optional constant bias. Truth is synthetic and used only to
generate data and to score the checks; nothing here touches real data.
"""

from dataclasses import dataclass

import numpy as np
from scipy import sparse

from gnss_imu_fgo.estimation.sandwich import RowTag


@dataclass(frozen=True)
class Satellite:
    name: str
    variance_m2: float
    first: int
    last: int  # inclusive
    rho: float = 0.0  # AR(1) coefficient of the code error
    bias_m: float = 0.0


def code_errors(sat, rng):
    """Stationary AR(1) code errors (marginal variance sat.variance_m2) plus the constant bias."""
    length = sat.last - sat.first + 1
    noise = np.empty(length)
    sd = np.sqrt(sat.variance_m2)
    noise[0] = rng.normal(0.0, sd)
    innovation = sd * np.sqrt(1.0 - sat.rho**2)
    for t in range(1, length):
        noise[t] = sat.rho * noise[t - 1] + rng.normal(0.0, innovation)
    return noise + sat.bias_m


def problem(
    satellites,
    epochs,
    *,
    rng,
    walk_sigma_m=0.5,
    prior_sigma_m=30.0,
    start_m2=None,
    offset_prefixes=(),
):
    """Whitened (a, b, row_tags, code_rows, sigma0_m2) at linearization point zero.

    start_m2: callable(satellite, epoch) -> start variance (default 100 m², the uniform baseline).
    offset_prefixes: constellations with an independent per-epoch clock offset (as the graph's
    Galileo/BeiDou offsets); their columns follow the 4 * epochs position/clock columns.
    """
    offset_column = {
        (prefix, e): 4 * epochs + j * epochs + e
        for j, prefix in enumerate(offset_prefixes)
        for e in range(epochs)
    }
    n_states = 4 * epochs + len(offset_prefixes) * epochs
    rows, cols, data, rhs, tags = [], [], [], [], []
    row = 0

    def add(entries, b, tag):
        nonlocal row
        for c, v in entries:
            rows.append(row)
            cols.append(c)
            data.append(v)
        rhs.append(b)
        tags.append(tag)
        row += 1

    position = np.cumsum(rng.normal(0.0, walk_sigma_m, (epochs, 3)), axis=0)
    position += rng.normal(0.0, prior_sigma_m, 3)
    clock = rng.normal(0.0, 100.0, epochs)
    for k in range(3):  # prior on the first position, measured value 0
        add([(k, 1.0 / prior_sigma_m)], (0.0 - 0.0) / prior_sigma_m, RowTag("model"))
    # Model rows are linearized at zero with zero measured increments; consistent with truth
    # because the error (truth increment) has exactly the declared sigma.
    for e in range(epochs - 1):
        for k in range(3):
            add(
                [(4 * e + k, -1.0 / walk_sigma_m), (4 * (e + 1) + k, 1.0 / walk_sigma_m)],
                0.0,
                RowTag("model"),
            )
    code_rows, sigma0 = [], []
    names = list(dict.fromkeys(sat.name for sat in satellites))  # geometry follows the name
    for sat in satellites:
        s_index = names.index(sat.name)
        noise = code_errors(sat, rng)
        azimuth0 = 2 * np.pi * s_index / max(len(names), 1)
        elevation = np.deg2rad(15 + 60 * (s_index % 5) / 4)
        for t, e in enumerate(range(sat.first, sat.last + 1)):
            azimuth = azimuth0 + 2e-3 * e
            u = np.array(
                [
                    np.cos(elevation) * np.sin(azimuth),
                    np.cos(elevation) * np.cos(azimuth),
                    np.sin(elevation),
                ]
            )
            y = float(u @ position[e] + clock[e] + noise[t])
            v0 = 100.0 if start_m2 is None else float(start_m2(sat, e))
            s0 = np.sqrt(v0)
            entries = [(4 * e + k, u[k] / s0) for k in range(3)] + [(4 * e + 3, 1.0 / s0)]
            if (sat.name[0], e) in offset_column:
                entries.append((offset_column[sat.name[0], e], 1.0 / s0))
            code_rows.append(row)
            sigma0.append(v0)
            add(entries, y / s0, RowTag("code", sat.name, e))
    a = sparse.csr_matrix((data, (rows, cols)), shape=(row, n_states))
    return a, np.asarray(rhs), tags, np.asarray(code_rows), np.asarray(sigma0)


def standard_constellation(epochs, variances_m2, *, short=(), rho=0.0, bias=None):
    """Full-length satellites G01.. with the given variances, plus short tracks (name, len, var)."""
    sats = [
        Satellite(f"G{k + 1:02d}", v, 0, epochs - 1, rho, (bias or {}).get(f"G{k + 1:02d}", 0.0))
        for k, v in enumerate(variances_m2)
    ]
    for k, (length, variance) in enumerate(short):
        start = (17 * (k + 1)) % max(epochs - length, 1)
        sats.append(Satellite(f"E{k + 1:02d}", variance, start, start + length - 1, rho))
    return sats
