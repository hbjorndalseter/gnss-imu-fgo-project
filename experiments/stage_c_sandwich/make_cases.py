"""D40 probe A: check the base re-solve, then write one scorer-compatible folder per case.

    make_cases.py BASE_RUN PASS0_RUN UNIFORM_RUN --out OUT_DIR

BASE_RUN is the goGPS + Cauchy re-solve with --sandwich; PASS0_RUN the saved goGPS + Cauchy run
(stage_c_robust/gogps_cauchy); UNIFORM_RUN the saved uniform + Cauchy run. Truth-free: reads
graph.json and summary.json only.

Checks (README section 2; method.md section 5), each stops the run when it fails:
1. null re-solve: same final cost, positions and GTSAM covariances as PASS0_RUN (exact);
2. identity: sandwich with model meat equals the GTSAM marginals, relative 1e-6 at the scored
   GNSS epochs (D38 evaluation set); the IMU-only gap epochs are reported and must stay below a
   1e-4 sanity bound (amendment 5, user-accepted 5 Nov 2026: the gap is badly conditioned and two
   correct solvers agree there only to about 5e-6).

Writes OUT_DIR/<case>/{graph.json, summary.json} with imu_position_covariance_enu_m2 replaced
by the case's sandwich covariance, and OUT_DIR/uniform_cauchy_scaled/ (uniform + Cauchy with its
covariance times its own truth-free k2_code, D37), so the declared T2 pairing "sandwich raw vs
uniform + Cauchy residual-scaled" is scored by evaluation.credibility unchanged. Plus
OUT_DIR/checks.json.
"""

import argparse
import json
import shutil
from pathlib import Path

import numpy as np

from gnss_imu_fgo.evaluation.credibility import residual_variance_factors

IDENTITY_TOLERANCE = 1e-6  # scored GNSS epochs
GAP_SANITY_BOUND = 1e-4  # IMU-only gap epochs, not scored (D38); catches gross faults only


def identity_differences(graph):
    """Max relative difference |model - GTSAM| / max|GTSAM| per epoch, ENU blocks."""
    model = graph["sandwich"]["covariances_enu_m2"]["model"]
    gnss, gap = [], []
    for epoch, m in zip(graph["epochs"], model, strict=True):
        c = np.asarray(epoch["imu_position_covariance_enu_m2"])
        rel = float(np.max(np.abs(c - np.asarray(m))) / np.max(np.abs(c)))
        (gnss if epoch["clock_m"] is not None else gap).append(rel)
    return gnss, gap


def read(path):
    return json.loads(Path(path).read_text())


def write_case(source, graph, out, name, covariances, note):
    target = out / name
    target.mkdir(parents=True)
    case = dict(graph)
    case.pop("sandwich", None)
    case["epochs"] = [dict(e) for e in graph["epochs"]]
    for epoch, cov in zip(case["epochs"], covariances, strict=True):
        epoch["imu_position_covariance_enu_m2"] = cov
    case["covariance_source"] = note
    (target / "graph.json").write_text(json.dumps(case, allow_nan=False) + "\n")
    shutil.copy(source / "summary.json", target / "summary.json")


def null_check(base, pass0):
    if base["final_cost"] != pass0["final_cost"]:
        raise SystemExit(
            f"Null check failed: final cost {base['final_cost']} vs {pass0['final_cost']}"
        )
    for i, (a, b) in enumerate(zip(base["epochs"], pass0["epochs"], strict=True)):
        for key in ("imu_position_enu_m", "imu_position_covariance_enu_m2", "admitted_satellites"):
            if a[key] != b[key]:
                raise SystemExit(f"Null check failed: {key} differs at epoch {i}")
    return {"final_cost": base["final_cost"], "epochs": len(base["epochs"]), "identical": True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("base", type=Path)
    parser.add_argument("pass0", type=Path)
    parser.add_argument("uniform", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    base, pass0 = read(args.base / "graph.json"), read(args.pass0 / "graph.json")
    if "sandwich" not in base:
        raise SystemExit("Base run has no sandwich output (run full_sequence with --sandwich)")
    sandwich = base["sandwich"]
    checks = {"null_resolve": null_check(base, pass0)}
    gnss, gap = identity_differences(base)
    identity = {
        "gnss_epochs": len(gnss),
        "gnss_max_relative_difference": max(gnss),
        "gnss_tolerance": IDENTITY_TOLERANCE,
        "gap_epochs": len(gap),
        "gap_max_relative_difference": max(gap) if gap else None,
        "gap_median_relative_difference": float(np.median(gap)) if gap else None,
        "gap_sanity_bound": GAP_SANITY_BOUND,
        "solve_batch_all_epochs_tangent": sandwich.get("identity_max_relative_difference"),
    }
    checks["identity"] = identity
    if not max(gnss) <= IDENTITY_TOLERANCE:
        raise SystemExit(f"Identity check failed at the GNSS epochs: {max(gnss)}")
    if gap and not max(gap) <= GAP_SANITY_BOUND:
        raise SystemExit(f"Identity sanity bound exceeded in the gap: {max(gap)}")
    checks["lag_rule"] = {k: sandwich["lag_rule"][k] for k in ("lag", "threshold", "statistic")}
    checks["specs"] = sandwich["specs"]
    checks["rows"] = sandwich["rows"]

    for spec in sandwich["specs"]:
        covs = sandwich["covariances_enu_m2"][spec["name"]]
        write_case(
            args.base,
            base,
            args.out,
            spec["name"],
            covs,
            f"sandwich covariance, D40 probe A: {spec}",
        )

    uniform = read(args.uniform / "graph.json")
    k2 = residual_variance_factors(uniform, read(args.uniform / "summary.json"))["k2_code"]
    scaled = [
        None
        if e["imu_position_covariance_enu_m2"] is None
        else (np.asarray(e["imu_position_covariance_enu_m2"]) * k2).tolist()
        for e in uniform["epochs"]
    ]
    write_case(
        args.uniform,
        uniform,
        args.out,
        "uniform_cauchy_scaled",
        scaled,
        f"uniform + Cauchy covariance times its truth-free k2_code = {k2:.6g} (D37)",
    )
    checks["uniform_cauchy_k2_code"] = k2

    sigma = {
        name: float(
            np.median(
                [
                    np.sqrt((c[0][0] + c[1][1]) / 2)
                    for c, e in zip(covs, base["epochs"])
                    if e["clock_m"] is not None
                ]
            )
        )
        for name, covs in sandwich["covariances_enu_m2"].items()
    }
    checks["median_horizontal_sigma_gnss_epochs_m"] = sigma  # truth-free
    (args.out / "checks.json").write_text(json.dumps(checks, indent=2) + "\n")
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    main()
