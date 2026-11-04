"""Post-run diagnostics for Stage C step 4 (reproduces the 4 Nov 2026 review numbers).

    diagnostics.py OUT_DIR PASS0_DIR TRUTH TRUTH_SD [--cases adaptive_m adaptive_f ...]

Reads saved outputs only; runs no solve. Two parts:

1. Truth-free, from graph.json: share of codes the Cauchy loss strongly down-weights
   (weight < 0.5 at k = 2.3849 on r / sigma) and the total code information
   sum(w / sigma^2) relative to pass 0.
2. With truth (scoring only, after the fact): horizontal RMSE per stretch of the drive for
   pass 1 and pass 2 (trajectory.csv, antenna point), and RMSE / 95% coverage / mean NLL /
   median predicted sigma per stretch for pass 2 (IMU point + truth SD, as the D35 scorer).

Stretches: the D34 canyon split (declared before step 4) and four time windows (0-140 s,
140-400 s, 400-556 s, after the gap) chosen AFTER seeing the error plots: exploratory.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np

from gnss_imu_fgo.evaluation.credibility import load_run, load_truth_sd, per_epoch
from gnss_imu_fgo.io.medium import load_ground_truth

CAUCHY_K = 2.3849
CASES = ("adaptive_m", "adaptive_f", "adaptive_mf", "adaptive_mf_w61")
WINDOWS = (
    ("0-140 s", lambda t: t < 140),
    ("140-400 s", lambda t: (t >= 140) & (t < 400)),
    ("400-556 s", lambda t: (t >= 400) & (t < 556)),
    ("after gap", lambda t: t >= 556),
)


def cauchy_stats(graph: dict) -> tuple[float, float]:
    """(share of codes with Cauchy weight < 0.5, total code information sum w / sigma^2)."""
    v = graph["code_variances_m2"]
    low = total = 0.0
    n = 0
    for t, epoch in enumerate(graph["epochs"]):
        for sat, r in epoch["code_residuals_m"].items():
            w = 1.0 / (1.0 + (r / math.sqrt(v[t][sat]) / CAUCHY_K) ** 2)
            low += w < 0.5
            total += w / v[t][sat]
            n += 1
    return low / n, total


def trajectory_rmse(run: Path, t: np.ndarray, gnss: np.ndarray, canyon: np.ndarray) -> dict:
    with open(run / "trajectory.csv") as f:
        e = np.array([float(r["fused_horizontal_m"]) for r in csv.DictReader(f)])
    masks = {"D34 canyon": gnss & canyon, "D34 open": gnss & ~canyon}
    masks.update({name: gnss & sel(t) for name, sel in WINDOWS})
    masks["all GNSS"] = gnss
    return {k: float(np.sqrt(np.mean(e[m] ** 2))) for k, m in masks.items()}


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("pass0", type=Path)
    parser.add_argument("truth", type=Path)
    parser.add_argument("truth_sd", type=Path)
    parser.add_argument("--cases", nargs="+", default=list(CASES))
    args = parser.parse_args(argv)

    g0 = json.loads((args.pass0 / "graph.json").read_text())
    low0, info0 = cauchy_stats(g0)
    print("1. Truth-free (pass 2 graph): Cauchy-down-weighted share, code information vs pass 0")
    print(f"   pass 0             {low0:6.3f}  {1.0:5.2f}")
    for case in args.cases:
        g = json.loads((args.out / case / "pass2" / "graph.json").read_text())
        low, info = cauchy_stats(g)
        print(f"   {case:18} {low:6.3f}  {info / info0:5.2f}")

    with open(args.pass0 / "trajectory.csv") as f:
        rows = list(csv.DictReader(f))
    t = np.array([float(r["gps_s"]) for r in rows])
    t = t - t[0]
    gnss = np.array([r["gnss_epoch"] == "1" for r in rows])
    canyon = ((t >= 0) & (t < 100)) | ((t >= 400) & (t < 520))
    print("\n2a. Horizontal RMSE (m) per stretch, antenna point (time windows: exploratory)")
    runs = [("pass 0", args.pass0)] + [
        (f"{c} {p}", args.out / c / p) for c in args.cases for p in ("pass1", "pass2")
    ]
    header = None
    for name, run in runs:
        res = trajectory_rmse(run, t, gnss, canyon)
        if header is None:
            header = list(res)
            print("   " + f"{'run':22}" + "".join(f"{h:>12}" for h in header))
        print("   " + f"{name:22}" + "".join(f"{res[h]:12.2f}" for h in header))

    truth = load_ground_truth(args.truth)
    sd = load_truth_sd(str(args.truth_sd))
    print("\n2b. Pass 2 per stretch, IMU point + truth SD: RMSE m, cov95, mean NLL, median sigma m")
    for name, run in [("pass 0", args.pass0)] + [(c, args.out / c / "pass2") for c in args.cases]:
        r = load_run(run, truth, sd)
        cols = per_epoch(r["err"]["imu_point"], r["cov"] + r["ref_cov"])
        tt = r["times"] - r["times"][0]
        sigma = np.sqrt(np.trace(r["cov"] + r["ref_cov"], axis1=1, axis2=2) / 2)
        masks = [("D34 canyon", r["canyon"]), ("D34 open", ~r["canyon"])]
        masks += [(label, sel(tt)) for label, sel in WINDOWS]
        print(f"   {name}")
        for label, m in masks:
            print(
                f"     {label:11} n={int(m.sum()):3d}  {math.sqrt(cols['sq_err'][m].mean()):6.2f}"
                f"  {cols['in95'][m].mean():5.2f}  {cols['nll'][m].mean():7.2f}"
                f"  {np.median(sigma[m]):5.2f}"
            )


if __name__ == "__main__":
    main()
