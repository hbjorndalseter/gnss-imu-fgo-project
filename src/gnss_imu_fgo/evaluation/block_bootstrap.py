"""Moving-block bootstrap for horizontal RMSE and paired RMSE differences.

Errors are correlated over about a minute (Stage B review), so epochs are resampled
in contiguous blocks. With sample times given, a block never spans a jump in recording
time (e.g. the 130 s receiver gap): only start positions whose block lies inside one
continuous segment are drawn. Used for the D32 criterion 3a paired test and every Stage C
comparison. Usage:

    python -m gnss_imu_fgo.evaluation.block_bootstrap results/.../trajectory.csv
"""

from __future__ import annotations

import argparse
import csv
import json

import numpy as np


def rmse(values):
    return float(np.sqrt(np.mean(np.square(values))))


def block_starts(n, block, times=None, max_step_s=1.5):
    """Allowed block start indices; with times, blocks may not cross a time jump."""
    if times is None:
        return np.arange(n - block + 1)
    times = np.asarray(times, dtype=float)
    if times.shape != (n,) or not np.all(np.diff(times) > 0):
        raise ValueError("Strictly increasing times, one per sample, required")
    segment = np.concatenate([[0], np.cumsum(np.diff(times) > max_step_s)])
    starts = np.arange(n - block + 1)
    starts = starts[segment[starts] == segment[starts + block - 1]]
    if len(starts) == 0:
        raise ValueError("No continuous segment is one block long")
    return starts


def bootstrap_statistics(columns, statistics, block, *, times=None, draws=4000, seed=0):
    """Point value and 95% interval of each statistic under the moving-block bootstrap.

    `columns` maps names to equal-length per-epoch arrays (first axis = epoch);
    `statistics` maps names to functions of a dict of resampled columns. All
    statistics share the same resampled drives, so paired differences are exact.
    """
    columns = {k: np.asarray(v, dtype=float) for k, v in columns.items()}
    lengths = {len(v) for v in columns.values()}
    if len(lengths) != 1:
        raise ValueError("Columns must have equal length")
    n = lengths.pop()
    if n < block or block < 1:
        raise ValueError("Series at least one block long required")
    allowed = block_starts(n, block, times)
    rng = np.random.default_rng(seed)
    blocks = int(np.ceil(n / block))
    samples = {name: np.empty(draws) for name in statistics}
    for k in range(draws):
        starts = allowed[rng.integers(0, len(allowed), blocks)]
        idx = (starts[:, None] + np.arange(block)).ravel()[:n]
        drawn = {name: v[idx] for name, v in columns.items()}
        for name, fn in statistics.items():
            samples[name][k] = fn(drawn)
    out = {
        "block_s": block,
        "draws": draws,
        "seed": seed,
        "epochs": n,
        "gap_aware": times is not None,
        "allowed_starts": len(allowed),
    }
    for name, fn in statistics.items():
        low, high = np.percentile(samples[name], [2.5, 97.5])
        out[name] = {
            "value": float(fn(columns)),
            "ci95": [float(low), float(high)],
            "share_below_zero": float(np.mean(samples[name] < 0)),
        }
    return out


def paired_block_bootstrap(a, b, block, *, draws=4000, seed=0, times=None):
    """RMSE of a, of b and of RMSE(a)-RMSE(b), with 95% intervals, on paired epochs."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    n = len(a)
    if a.shape != b.shape or a.ndim != 1 or n < block or block < 1:
        raise ValueError("Paired 1-D series at least one block long required")
    if not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        raise ValueError("Finite errors required")
    allowed = block_starts(n, block, times)
    rng = np.random.default_rng(seed)
    blocks = int(np.ceil(n / block))
    samples = np.empty((draws, 3))
    for k in range(draws):
        starts = allowed[rng.integers(0, len(allowed), blocks)]
        idx = (starts[:, None] + np.arange(block)).ravel()[:n]
        samples[k] = rmse(a[idx]), rmse(b[idx]), rmse(a[idx]) - rmse(b[idx])

    def summary(point, column):
        low, high = np.percentile(samples[:, column], [2.5, 97.5])
        return {"value": point, "ci95": [float(low), float(high)]}

    return {
        "block_s": block,
        "draws": draws,
        "seed": seed,
        "epochs": n,
        "gap_aware": times is not None,
        "allowed_starts": len(allowed),
        "a_rmse": summary(rmse(a), 0),
        "b_rmse": summary(rmse(b), 1),
        "difference": summary(rmse(a) - rmse(b), 2),
        "p_a_better": float(np.mean(samples[:, 2] < 0)),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("trajectory", help="trajectory.csv from gnss_imu_fgo.full_sequence")
    parser.add_argument("--blocks", type=int, nargs="+", default=[30, 60])
    args = parser.parse_args(argv)
    with open(args.trajectory) as handle:
        rows = [r for r in csv.DictReader(handle) if r["rtklib_horizontal_m"]]
    times = [float(r["gps_s"]) for r in rows]
    fused = [float(r["fused_horizontal_m"]) for r in rows]
    rtklib = [float(r["rtklib_horizontal_m"]) for r in rows]
    report = {"a": "fused", "b": "rtklib"}
    report["results"] = [
        paired_block_bootstrap(fused, rtklib, block, times=times) for block in args.blocks
    ]
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
