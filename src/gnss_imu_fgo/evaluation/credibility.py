"""Uncertainty credibility of a fused run against truth (Stage C check 3, D35).

Scores the predicted horizontal (East-North) covariance at the GNSS epochs:
chi-square(2) coverage at 68/95/99%, Gaussian NLL, energy score, axis-wise
1/3-sigma coverage and NEES, with moving-block bootstrap intervals that never
cross a recording gap. Primary pairing: IMU-point error with the graph's
IMU-position covariance; sensitivity: antenna-point error. Each is scored with
and without the truth's reported SDEast/SDNorth and a 0.6 m per-axis allowance
for the unconfirmed truth reference point. Truth is read only here, after the
run; nothing in this module feeds back into estimation.

    python -m gnss_imu_fgo.evaluation.credibility RUN_DIR TRUTH TRUTH_WITH_STD \\
        [--compare OTHER_RUN_DIR] [--output report.json]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.stats import chi2

from gnss_imu_fgo.evaluation.block_bootstrap import bootstrap_statistics
from gnss_imu_fgo.evaluation.fused import enu_frame, interpolate_reference
from gnss_imu_fgo.io.medium import load_ground_truth

LEVELS = (0.6827, 0.95, 0.99)
LEVEL_NAMES = {0.6827: "in68", 0.95: "in95", 0.99: "in99"}
Q2 = {level: float(chi2.ppf(level, 2)) for level in LEVELS}  # 2.30, 5.99, 9.21
POINT_ALLOWANCE_M = 0.6
CANYONS_S = ((0.0, 100.0), (400.0, 520.0))  # D34 street-canyon stretches
BLOCKS_S = (30, 60)
T1 = {"c95_min": 0.85, "c68_min": 0.45, "c68_max": 0.88}  # D35 option B
ITERATED_TRIGGER = {"c95_near_t1": 0.75, "code_doppler_ratio": 4.0}  # D37


# ---------------------------------------------------------------- metrics


def nees(err, cov):
    """e^T S^-1 e per epoch for (n, 2) errors and (n, 2, 2) covariances."""
    return np.einsum("ni,ni->n", err, np.linalg.solve(cov, err[..., None])[..., 0])


def gaussian_nll(err, cov):
    """0.5 (ln|S| + NEES + 2 ln 2 pi) per epoch, natural log (CredibleDFGO Eq. 21)."""
    return 0.5 * (np.log(np.linalg.det(cov)) + nees(err, cov) + 2 * np.log(2 * np.pi))


def energy_score(err, cov, *, samples=1000, seed=0):
    """Monte Carlo energy score per epoch: E|X-y| - 0.5 E|X-X'|, X ~ N(0, S), y = err."""
    rng = np.random.default_rng(seed)
    chol = np.linalg.cholesky(cov)
    z1 = rng.standard_normal((len(err), samples, 2))
    z2 = rng.standard_normal((len(err), samples, 2))
    x1 = np.einsum("nij,nsj->nsi", chol, z1)
    x2 = np.einsum("nij,nsj->nsi", chol, z2)
    term1 = np.linalg.norm(x1 - err[:, None, :], axis=2).mean(1)
    term2 = np.linalg.norm(x1 - x2, axis=2).mean(1)
    return term1 - 0.5 * term2


def per_epoch(err, cov):
    """Per-epoch columns from which every reported statistic is a mean."""
    q = nees(err, cov)
    sd = np.sqrt(np.stack([cov[:, 0, 0], cov[:, 1, 1]], axis=1))
    z = np.abs(err) / sd
    cols = {LEVEL_NAMES[level]: (q <= Q2[level]).astype(float) for level in LEVELS}
    cols.update(
        nees=q,
        nll=gaussian_nll(err, cov),
        es=energy_score(err, cov),
        sq_err=np.sum(err**2, axis=1),
        east_in1=(z[:, 0] <= 1).astype(float),
        north_in1=(z[:, 1] <= 1).astype(float),
        east_out3=(z[:, 0] > 3).astype(float),
        north_out3=(z[:, 1] > 3).astype(float),
    )
    return cols


def summarize(cols, times):
    """Point values for all metrics, bootstrap intervals for the gated ones."""
    point = {
        "epochs": len(times),
        "coverage68": float(cols["in68"].mean()),
        "coverage95": float(cols["in95"].mean()),
        "coverage99": float(cols["in99"].mean()),
        "mean_nll": float(cols["nll"].mean()),
        "mean_energy_score_m": float(cols["es"].mean()),
        "mean_nees": float(cols["nees"].mean()),
        "median_nees": float(np.median(cols["nees"])),
        "horizontal_rmse_m": float(np.sqrt(cols["sq_err"].mean())),
        "axis_within_1sigma": {
            "east": float(cols["east_in1"].mean()),
            "north": float(cols["north_in1"].mean()),
        },
        "axis_beyond_3sigma": {
            "east": float(cols["east_out3"].mean()),
            "north": float(cols["north_out3"].mean()),
        },
    }
    stats = {
        "coverage68": lambda d: d["in68"].mean(),
        "coverage95": lambda d: d["in95"].mean(),
        "mean_nll": lambda d: d["nll"].mean(),
        "horizontal_rmse_m": lambda d: np.sqrt(d["sq_err"].mean()),
    }
    point["intervals"] = [bootstrap_statistics(cols, stats, b, times=times) for b in BLOCKS_S]
    point["t1_calibrated"] = bool(
        point["coverage95"] >= T1["c95_min"]
        and T1["c68_min"] <= point["coverage68"] <= T1["c68_max"]
    )
    point["direction"] = (
        "overconfident" if point["coverage95"] < 0.95 else "underconfident or calibrated"
    )
    return point


# ---------------------------------------------------------------- run loading


def frame_origin(epochs, lever):
    """Recover the run's local ENU origin from antenna ECEF and IMU ENU positions.

    antenna_ecef = origin + E(origin) (p_imu + R lever). Two fixed-point passes;
    the spread over epochs is returned as a consistency check.
    """
    ant = np.array([e["antenna_ecef_m"] for e in epochs])
    local = np.array(
        [
            np.asarray(e["imu_position_enu_m"]) + np.asarray(e["rotation_enu_body"]) @ lever
            for e in epochs
        ]
    )
    origin = ant[0]
    for _ in range(3):
        frame = enu_frame(origin)
        candidates = ant - local @ frame.T
        origin = candidates.mean(axis=0)
    spread = float(np.max(np.linalg.norm(candidates - origin, axis=1)))
    return origin, enu_frame(origin), spread


def check_sd_covers_truth(truth_sd, truth):
    """Refuse reference SDs that do not span the truth epochs (np.interp would clamp; D56 R2)."""
    sd_t = truth_sd[0]
    truth_t = truth.gps_week.to_numpy() * 604800.0 + truth.gps_sow.to_numpy()
    if sd_t[0] > truth_t[0] or sd_t[-1] < truth_t[-1]:
        raise ValueError(
            f"Reference SDs cover GPS s {sd_t[0]:.0f}-{sd_t[-1]:.0f}, truth "
            f"{truth_t[0]:.0f}-{truth_t[-1]:.0f}: not this drive's export"
        )


def load_truth_sd(path):
    """Per-epoch reported SDNorth/SDEast (m) from the maintainers' export (issue #53)."""
    rows = []
    for line in Path(path).read_text().splitlines():
        parts = line.split()
        if len(parts) == 30 and parts[0].replace(".", "", 1).isdigit():
            week, sow = float(parts[1]), float(parts[2])
            rows.append((week * 604800.0 + sow, float(parts[20]), float(parts[21])))
    if len(rows) < 2:
        raise ValueError("No standard-deviation rows found")
    table = np.array(rows)
    return table[:, 0], table[:, 1], table[:, 2]


def load_run(run_dir, truth, truth_sd, *, max_gap_s=1.5, canyons=CANYONS_S):
    """Errors and covariances at the GNSS epochs of one run, for both scoring points.

    `truth_sd` None means no reference SDs (zero reference covariance; Deep, D56 R2).
    `canyons` empty means no canyon/open split (`canyon` None; Deep, D56 E1). `quality` is the
    reference quality code of each scored epoch (the worse of the two bracketing truth rows).
    """
    run_dir = Path(run_dir)
    graph = json.loads((run_dir / "graph.json").read_text())
    summary = json.loads((run_dir / "summary.json").read_text())
    lever = np.asarray(summary["config"]["lever_imu_to_antenna_body_m"], dtype=float)
    epochs = graph["epochs"]
    origin, frame, spread = frame_origin(epochs, lever)
    if spread > 1e-3:
        raise ValueError(f"Inconsistent run frame (origin spread {spread:.3g} m)")
    first = epochs[0]["gps_s"]
    gap = imu_only_diagnostics(
        [e for e in epochs if e["clock_m"] is None], truth, origin, frame, max_gap_s
    )
    gnss = [e for e in epochs if e["clock_m"] is not None]
    if any(e["imu_position_covariance_enu_m2"] is None for e in gnss):
        raise ValueError("Run has no recovered covariance at every GNSS epoch")
    times = np.array([e["gps_s"] for e in gnss])
    reference = interpolate_reference(truth, times, max_gap_s=max_gap_s)
    keep = np.array([r["ecef_m"] is not None for r in reference])
    ref = np.array([r["ecef_m"] for r, k in zip(reference, keep) if k])
    quality = np.array([r["quality"] for r, k in zip(reference, keep) if k], dtype=int)
    gnss = [e for e, k in zip(gnss, keep) if k]
    times = times[keep]
    imu_ecef = np.array([origin + frame @ np.asarray(e["imu_position_enu_m"]) for e in gnss])
    ant_ecef = np.array([e["antenna_ecef_m"] for e in gnss])
    enu_imu = (imu_ecef - ref) @ frame
    enu_ant = (ant_ecef - ref) @ frame
    err_imu, err_ant = enu_imu[:, :2], enu_ant[:, :2]
    var_up = np.array([np.asarray(e["imu_position_covariance_enu_m2"])[2][2] for e in gnss])
    cov = np.array([np.asarray(e["imu_position_covariance_enu_m2"])[:2, :2] for e in gnss])
    ref_cov = np.zeros_like(cov)
    if truth_sd is not None:
        sd_t, sd_n, sd_e = truth_sd
        ref_cov[:, 0, 0] = np.interp(times, sd_t, sd_e) ** 2
        ref_cov[:, 1, 1] = np.interp(times, sd_t, sd_n) ** 2
    rel = times - first
    canyon = None
    if canyons:
        canyon = np.zeros(len(times), bool)
        for a, b in canyons:
            canyon |= (rel >= a) & (rel < b)
    return {
        "variance_factors": residual_variance_factors(graph, summary),
        "times": times,
        "canyon": canyon,
        "quality": quality,
        "cov": cov,
        "ref_cov": ref_cov,
        "err": {"imu_point": err_imu, "antenna_point": err_ant},
        "up": {"imu_point": enu_imu[:, 2], "antenna_point": enu_ant[:, 2], "var": var_up},
        "imu_only_gap": gap,
        "frame_origin_ecef_m": origin.tolist(),
        "origin_spread_m": spread,
        "dropped_without_truth": int((~keep).sum()),
    }


def imu_only_diagnostics(epochs, truth, origin, frame, max_gap_s):
    """Reported, not gated: horizontal coverage and RMSE at IMU-only epochs (IMU point)."""
    epochs = [e for e in epochs if e["imu_position_covariance_enu_m2"] is not None]
    if not epochs:
        return None
    times = np.array([e["gps_s"] for e in epochs])
    reference = interpolate_reference(truth, times, max_gap_s=max_gap_s)
    pairs = [(e, r["ecef_m"]) for e, r in zip(epochs, reference) if r["ecef_m"] is not None]
    if not pairs:
        return None
    imu = np.array([origin + frame @ np.asarray(e["imu_position_enu_m"]) for e, _ in pairs])
    err = ((imu - np.array([r for _, r in pairs])) @ frame)[:, :2]
    cov = np.array([np.asarray(e["imu_position_covariance_enu_m2"])[:2, :2] for e, _ in pairs])
    cols = per_epoch(err, cov)
    return {
        "epochs": len(pairs),
        "coverage68": float(cols["in68"].mean()),
        "coverage95": float(cols["in95"].mean()),
        "horizontal_rmse_m": float(np.sqrt(cols["sq_err"].mean())),
        "median_predicted_sigma_m": float(np.median(np.sqrt(np.trace(cov, axis1=1, axis2=2) / 2))),
    }


def vertical_diagnostics(up_err, var_up):
    """Reported, not gated: 1D coverage of the predicted vertical sigma."""
    z = np.abs(up_err) / np.sqrt(var_up)
    return {
        "within_1sigma": float((z <= 1).mean()),
        "within_2sigma": float((z <= 1.96).mean()),
        "mean_up_error_m": float(np.mean(up_err)),
        "median_predicted_sigma_m": float(np.median(np.sqrt(var_up))),
    }


def residual_variance_factors(graph, summary):
    """Truth-free post-fit variance factors (D37).

    k2_code = mean over all admitted codes at GNSS epochs of (residual / sigma)^2, with
    sigma the variance the graph used (per observation when recorded, else the constant);
    k2_doppler likewise for Doppler. No degrees-of-freedom correction: with IMU coupling
    the effective number of parameters is not defined, and residuals of a smoother
    understate correlated errors, so k2 is expected to be biased low.
    """
    settings = summary["config"]["settings"]
    maps = graph.get("code_variances_m2")
    code, doppler = [], []
    sigma_d = float(graph.get("doppler_sigma_mps", summary["config"]["doppler_sigma_mps"]))
    for i, epoch in enumerate(graph["epochs"]):
        for sat, r in epoch["code_residuals_m"].items():
            var = maps[i][sat] if maps is not None else settings["code_variance_m2"]
            code.append(r * r / var)
        for d in (epoch.get("doppler_residuals_mps") or {}).values():
            doppler.append((d / sigma_d) ** 2)
    if not code:
        raise ValueError("No code residuals for the post-fit variance factor")
    return {
        "k2_code": float(np.mean(code)),
        "k2_doppler": float(np.mean(doppler)) if doppler else None,
        "code_residuals": len(code),
        "doppler_residuals": len(doppler),
    }


def variants(run):
    """Covariance variants: as predicted, + truth SD, + truth SD + point allowance, and
    the same two with the covariance scaled by the truth-free factor k2_code (D37)."""
    allowance = np.eye(2) * POINT_ALLOWANCE_M**2
    out = {
        "predicted": run["cov"],
        "plus_truth_sd": run["cov"] + run["ref_cov"],
        "plus_truth_sd_and_point_allowance": run["cov"] + run["ref_cov"] + allowance,
    }
    factors = run.get("variance_factors")
    if factors is not None:
        scaled = run["cov"] * factors["k2_code"]
        out["residual_scaled_plus_truth_sd"] = scaled + run["ref_cov"]
        out["residual_scaled_plus_truth_sd_and_point_allowance"] = (
            scaled + run["ref_cov"] + allowance
        )
    return out


def score_run(run):
    report = {
        "epochs": len(run["times"]),
        "frame_origin_ecef_m": run["frame_origin_ecef_m"],
        "dropped_without_truth": run["dropped_without_truth"],
        "imu_only_gap": run.get("imu_only_gap"),
        "points": {},
    }
    for point, err in run["err"].items():
        report["points"][point] = {}
        for name, cov in variants(run).items():
            cols = per_epoch(err, cov)
            entry = summarize(cols, run["times"])
            entry["split"] = (
                None
                if run["canyon"] is None
                else {
                    part: {
                        "epochs": int(mask.sum()),
                        "coverage95": float(cols["in95"][mask].mean()),
                        "mean_nll": float(cols["nll"][mask].mean()),
                        "horizontal_rmse_m": float(np.sqrt(cols["sq_err"][mask].mean())),
                    }
                    for part, mask in (("canyon", run["canyon"]), ("open", ~run["canyon"]))
                }
            )
            entry["median_predicted_sigma_m"] = float(
                np.median(np.sqrt(np.trace(cov, axis1=1, axis2=2) / 2))
            )
            report["points"][point][name] = entry
        if "up" in run:
            report["points"][point]["vertical_predicted"] = vertical_diagnostics(
                run["up"][point], run["up"]["var"]
            )
    report["variance_factors"] = run.get("variance_factors")
    scaled_names = (
        "residual_scaled_plus_truth_sd",
        "residual_scaled_plus_truth_sd_and_point_allowance",
    )
    scaled = [
        v["t1_calibrated"]
        for p in report["points"].values()
        for n, v in p.items()
        if n in scaled_names
    ]
    if scaled:
        report["t1_verdict_residual_scaled"] = (
            "pass" if all(scaled) else ("fail" if not any(scaled) else "undetermined")
        )
        factors = run["variance_factors"]
        c95 = report["points"]["imu_point"]["residual_scaled_plus_truth_sd"]["coverage95"]
        ratio = (
            max(factors["k2_code"], factors["k2_doppler"])
            / min(factors["k2_code"], factors["k2_doppler"])
            if factors["k2_doppler"]
            else None
        )
        report["iterated_trigger"] = {
            "scaled_coverage95_near_t1": bool(
                ITERATED_TRIGGER["c95_near_t1"] <= c95 < T1["c95_min"]
            ),
            "code_doppler_factor_ratio": ratio,
            "code_doppler_imbalance": bool(
                ratio is not None and ratio > ITERATED_TRIGGER["code_doppler_ratio"]
            ),
        }
    t1 = [
        v["t1_calibrated"]
        for p in report["points"].values()
        for name, v in p.items()
        if name in ("plus_truth_sd", "plus_truth_sd_and_point_allowance")
    ]
    # Primary = IMU point + truth SD; must agree with the antenna point and the 0.6 m allowance.
    report["t1_verdict"] = "pass" if all(t1) else ("fail" if not any(t1) else "undetermined")
    return report


def compare_runs(a, b):
    """T2/T3 inputs: paired NLL and RMSE differences (a minus b), identical epochs."""
    if not np.array_equal(a["times"], b["times"]):
        raise ValueError("Runs must be scored on identical epochs")
    out = {}
    for point in a["err"]:
        out[point] = {}
        for name in variants(a):
            ca = per_epoch(a["err"][point], variants(a)[name])
            cb = per_epoch(b["err"][point], variants(b)[name])
            cols = {
                "nll_a": ca["nll"],
                "nll_b": cb["nll"],
                "sq_a": ca["sq_err"],
                "sq_b": cb["sq_err"],
                "in95_a": ca["in95"],
                "in95_b": cb["in95"],
            }
            stats = {
                "nll_difference": lambda d: d["nll_a"].mean() - d["nll_b"].mean(),
                "rmse_difference_m": lambda d: (
                    np.sqrt(d["sq_a"].mean()) - np.sqrt(d["sq_b"].mean())
                ),
            }
            res = [bootstrap_statistics(cols, stats, blk, times=a["times"]) for blk in BLOCKS_S]
            gap_a = abs(ca["in95"].mean() - 0.95)
            gap_b = abs(cb["in95"].mean() - 0.95)
            out[point][name] = {
                "intervals": res,
                "t2_more_credible": bool(
                    all(r["nll_difference"]["ci95"][1] < 0 for r in res) and gap_a <= gap_b
                ),
                "t3_no_accuracy_loss": bool(
                    all(r["rmse_difference_m"]["ci95"][0] <= 0 for r in res)
                ),
            }
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("run", help="run directory with graph.json and summary.json")
    parser.add_argument("truth", help="UrbanNav_TST_GT_raw.txt")
    parser.add_argument("truth_sd", help="maintainers' export with SDNorth/SDEast (issue #53)")
    parser.add_argument("--compare", help="comparator run directory (T2/T3: run minus comparator)")
    parser.add_argument("--output", help="write the JSON report here (must not exist)")
    args = parser.parse_args(argv)
    truth = load_ground_truth(Path(args.truth))
    truth_sd = load_truth_sd(args.truth_sd)
    run = load_run(args.run, truth, truth_sd)
    report = {
        "run": str(args.run),
        "decision": "D35",
        "levels": LEVELS,
        "t1_band": T1,
        "point_allowance_m": POINT_ALLOWANCE_M,
        "score": score_run(run),
    }
    if args.compare:
        report["comparison"] = compare_runs(run, load_run(args.compare, truth, truth_sd))
    text = json.dumps(report, indent=2)
    if args.output:
        out = Path(args.output)
        if out.exists():
            raise FileExistsError(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
