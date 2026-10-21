"""Moving-block bootstrap for horizontal RMSE and paired RMSE differences.

Errors are correlated over about a minute (Stage B review), so epochs are resampled
in contiguous blocks. Used for the D32 criterion 3a paired test and every Stage C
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


def paired_block_bootstrap(a, b, block, *, draws=4000, seed=0):
    """RMSE of a, of b and of RMSE(a)-RMSE(b), with 95% intervals, on paired epochs."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    n = len(a)
    if a.shape != b.shape or a.ndim != 1 or n < block or block < 1:
        raise ValueError("Paired 1-D series at least one block long required")
    if not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        raise ValueError("Finite errors required")
    rng = np.random.default_rng(seed)
    blocks = int(np.ceil(n / block))
    samples = np.empty((draws, 3))
    for k in range(draws):
        starts = rng.integers(0, n - block + 1, blocks)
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
    fused = [float(r["fused_horizontal_m"]) for r in rows]
    rtklib = [float(r["rtklib_horizontal_m"]) for r in rows]
    report = {"a": "fused", "b": "rtklib"}
    report["results"] = [paired_block_bootstrap(fused, rtklib, block) for block in args.blocks]
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
