"""Diagnostic F (D40): are post-fit code residuals blind to the slow errors?

Truth-labelled and diagnostic only: nothing computed here enters any weighting or covariance.

For each admitted code of a saved run, three normalized quantities (all divided by the goGPS
sigma the graph used):

- post-fit: the saved residual (estimated antenna, estimated clock and system offsets);
- true, median clock (primary): residual of the same code model at the truth antenna position
  with clock 0, minus the median over that epoch's admitted satellites of the same system
  (absorbs common-mode error, so it understates the true error);
- true, estimated clock (variant): residual at the truth antenna with the estimated clock and
  offsets (contains the clock-estimation error instead).

Reported: RMS and the ratio post-fit/true; pooled pair-normalized autocorrelation per track at
lags 1..60 and its 1/e time; the same per stretch (canyon 0-100 s and 400-520 s, open, D34); and
per stretch the horizontal error against the predicted sigma of the model and sandwich
covariances (probe A). Reading declared in advance (README section 3): blindness supported if
the RMS ratio is <= 0.7 or the post-fit 1/e time is <= 0.5 of the true one, with the effect
larger in the canyons.

    python -m gnss_imu_fgo.evaluation.blindness --config CONFIG --raw RAW --component RTKLIB_PY
        --run RUN_DIR --sandwich-base BASE_DIR --truth TRUTH --output OUT_DIR
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from gnss_imu_fgo.estimation.sandwich import RowTag, pooled_autocorrelation, tracks
from gnss_imu_fgo.evaluation.credibility import CANYONS_S, frame_origin
from gnss_imu_fgo.evaluation.fused import interpolate_reference

MAX_LAG = 60
RMS_RATIO_THRESHOLD = 0.7
TAU_RATIO_THRESHOLD = 0.5
RECONSTRUCTION_TOLERANCE_M = 1e-6
E_MINUS_1 = float(np.exp(-1.0))


def system(satellite):
    return satellite[0]


def remove_system_median(values_by_satellite):
    """Subtract, per GNSS system, the median over that system's satellites at one epoch."""
    out = {}
    for prefix in {system(s) for s in values_by_satellite}:
        group = {s: v for s, v in values_by_satellite.items() if system(s) == prefix}
        median = float(np.median(list(group.values())))
        out.update({s: v - median for s, v in group.items()})
    return out


def efolding_lag(rho, threshold=E_MINUS_1):
    """First lag (1-based) with autocorrelation <= threshold, or None if not reached."""
    below = np.flatnonzero(np.asarray(rho) <= threshold)
    return int(below[0] + 1) if below.size else None


def stretch_of(relative_s):
    return "canyon" if any(a <= relative_s < b for a, b in CANYONS_S) else "open"


def series_statistics(rows, key, mask=None, max_lag=MAX_LAG):
    """RMS, pooled pair-normalized autocorrelation and 1/e time of rows[key] on tracks.

    rows: list of dicts with satellite, epoch and the normalized values; mask selects rows
    (tracks are re-split so a stretch never joins samples across its boundary).
    """
    selected = [
        r for r, keep in zip(rows, mask if mask is not None else [True] * len(rows)) if keep
    ]
    if not selected:
        return None
    tags = [RowTag("code", r["satellite"], r["epoch"]) for r in selected]
    values = np.array([r[key] for r in selected])
    groups = tracks(tags, "code")
    rho, pairs = pooled_autocorrelation([values[g] for g in groups], max_lag)
    return {
        "codes": len(selected),
        "rms": float(np.sqrt(np.mean(values**2))),
        "autocorrelation": [None if not np.isfinite(v) else float(v) for v in rho],
        "pairs": pairs.tolist(),
        "efolding_lag": efolding_lag(rho),
    }


def compare(post, true):
    """Ratios used by the declared reading; 1/e times beyond MAX_LAG are reported as None."""
    rms_ratio = post["rms"] / true["rms"]
    tau_post, tau_true = post["efolding_lag"], true["efolding_lag"]
    if tau_post is None:
        tau_ratio = None  # post-fit correlation persists beyond the window: not shorter
    elif tau_true is None:
        tau_ratio = tau_post / MAX_LAG  # upper bound: true time is longer than the window
    else:
        tau_ratio = tau_post / tau_true
    return {
        "rms_ratio": float(rms_ratio),
        "efolding_lag_post": tau_post,
        "efolding_lag_true": tau_true,
        "efolding_ratio": None if tau_ratio is None else float(tau_ratio),
        "efolding_ratio_is_upper_bound": tau_post is not None and tau_true is None,
        "blind": bool(
            rms_ratio <= RMS_RATIO_THRESHOLD
            or (tau_ratio is not None and tau_ratio <= TAU_RATIO_THRESHOLD)
        ),
    }


def reading(by_stretch):
    """Declared reading: blindness overall, and larger in the canyons than in the open."""
    overall = by_stretch["all"]
    canyon, open_ = by_stretch["canyon"], by_stretch["open"]
    larger_in_canyon = canyon["rms_ratio"] < open_["rms_ratio"] or (
        canyon["efolding_ratio"] is not None
        and open_["efolding_ratio"] is not None
        and canyon["efolding_ratio"] < open_["efolding_ratio"]
    )
    return {
        "blindness_supported": bool(overall["blind"] and larger_in_canyon),
        "blind_overall": overall["blind"],
        "effect_larger_in_canyon": bool(larger_in_canyon),
    }


def position_need(epochs, covariances, truth_ecef, origin, frame, relative, gnss_mask):
    """Per stretch: horizontal RMSE per axis against the median predicted horizontal sigma."""
    out = {}
    err = []
    for e, t in zip(epochs, truth_ecef, strict=True):
        if t is None:
            err.append(None)
            continue
        imu = origin + frame @ np.asarray(e["imu_position_enu_m"])
        err.append(((imu - t) @ frame)[:2])
    for stretch in ("all", "canyon", "open"):
        idx = [
            i
            for i in range(len(epochs))
            if gnss_mask[i]
            and err[i] is not None
            and (stretch == "all" or stretch_of(relative[i]) == stretch)
        ]
        if not idx:
            out[stretch] = None
            continue
        e2 = np.array([err[i] for i in idx])
        rmse_axis = float(np.sqrt(np.mean(e2**2)))
        row = {"epochs": len(idx), "rmse_per_axis_m": rmse_axis}
        for name, covs in covariances.items():
            sigma = np.median([np.sqrt((covs[i][0][0] + covs[i][1][1]) / 2) for i in idx])
            row[name] = {"median_sigma_m": float(sigma), "needed_inflation": rmse_axis / sigma}
        out[stretch] = row
    return out


def main(argv=None):  # pragma: no cover - needs the raw data and the pinned component
    from gnss_imu_fgo.full_sequence import (
        NAVIGATION_FILE,
        RECEIVER_FILES,
        TRUTH_FILE,
        load_config,
        sha,
    )
    from gnss_imu_fgo.gnss.galileo import evaluate_mixed
    from gnss_imu_fgo.gnss.load import load_gps_galileo, load_gps_galileo_beidou
    from gnss_imu_fgo.io.medium import load_ground_truth

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--component", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True, help="saved goGPS + Cauchy run")
    parser.add_argument("--sandwich-base", type=Path, required=True, help="probe A base run")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--reconstruction-only",
        action="store_true",
        help="truth-free smoke check: reproduce the post-fit residuals, then stop",
    )
    args = parser.parse_args(argv)
    out = args.output
    if out.exists():
        parser.error("Output directory exists; choose a fresh one to preserve evidence")
    config, _settings = load_config(args.config)
    files = {
        "observations": args.raw / RECEIVER_FILES[config["receiver"]],
        "navigation": args.raw / NAVIGATION_FILE,
        "truth": args.raw / TRUTH_FILE,
    }
    for name, path in files.items():
        if sha(path) != config["expected_input_sha256"][name]:
            raise SystemExit(f"Input SHA-256 mismatch: {name}")
    graph = json.loads((args.run / "graph.json").read_text())
    summary = json.loads((args.run / "summary.json").read_text())
    base = json.loads((args.sandwich_base / "graph.json").read_text())
    epochs = graph["epochs"]
    if [e["imu_position_enu_m"] for e in epochs] != [
        e["imu_position_enu_m"] for e in base["epochs"]
    ]:
        raise SystemExit("Sandwich base and run differ in positions (null check failed)")
    lever = np.asarray(summary["config"]["lever_imu_to_antenna_body_m"], dtype=float)
    origin, frame, spread = frame_origin(epochs, lever)
    if spread > 1e-3:
        raise SystemExit(f"Inconsistent run frame (origin spread {spread:.3g} m)")

    loader = load_gps_galileo_beidou if "BeiDou" in config["constellations"] else load_gps_galileo
    provider, decoder = loader(
        args.component, files["observations"], files["navigation"], max_epochs=100000
    )
    by_time = {round(provider.absolute(obs.t), 3): obs for obs in decoder.obslist}
    times = np.array([e["gps_s"] for e in epochs])
    if args.reconstruction_only:
        truth_ecef = [None] * len(epochs)
    else:
        reference = interpolate_reference(load_ground_truth(files["truth"]), times, max_gap_s=1.5)
        truth_ecef = [r["ecef_m"] for r in reference]
    relative = times - times[0]
    variances = graph["code_variances_m2"]

    rows, skipped, worst_reconstruction = [], {"no_truth": 0, "unusable_at_truth": 0}, 0.0
    for i, e in enumerate(epochs):
        if e["clock_m"] is None:
            continue
        if truth_ecef[i] is None and not args.reconstruction_only:
            skipped["no_truth"] += len(e["admitted_satellites"])
            continue
        obs = by_time[round(e["gps_s"], 3)]
        rotation = np.asarray(e["rotation_enu_body"])
        offsets = {
            "G": 0.0,
            "E": e.get("galileo_offset_m") or 0.0,
            "C": e.get("beidou_offset_m") or 0.0,
        }
        estimated = np.asarray(e["antenna_ecef_m"])
        records_est = {r.satellite: r for r in provider.records(obs, estimated)}
        if args.reconstruction_only:
            for sat in e["admitted_satellites"]:
                clock = e["clock_m"] + offsets[system(sat)]
                check = evaluate_mixed(records_est[sat], estimated, clock, constant_variance_m2=1.0)
                worst_reconstruction = max(
                    worst_reconstruction,
                    abs(check.terms["residual_m"] - e["code_residuals_m"][sat]),
                )
            continue
        at_truth = np.asarray(truth_ecef[i]) + frame @ (rotation @ lever)
        records_true = {r.satellite: r for r in provider.records(obs, at_truth)}
        zero_clock, estimated_clock = {}, {}
        for sat in e["admitted_satellites"]:
            clock = e["clock_m"] + offsets[system(sat)]
            check = evaluate_mixed(records_est[sat], estimated, clock, constant_variance_m2=1.0)
            worst_reconstruction = max(
                worst_reconstruction, abs(check.terms["residual_m"] - e["code_residuals_m"][sat])
            )
            if sat not in records_true:
                skipped["unusable_at_truth"] += 1
                continue
            a = evaluate_mixed(records_true[sat], at_truth, 0.0, constant_variance_m2=1.0)
            b = evaluate_mixed(records_true[sat], at_truth, clock, constant_variance_m2=1.0)
            if not (a.usable and b.usable):
                skipped["unusable_at_truth"] += 1
                continue
            zero_clock[sat] = a.terms["residual_m"]
            estimated_clock[sat] = b.terms["residual_m"]
        median_clock = remove_system_median(zero_clock)
        groups = {}
        for sat in zero_clock:
            groups[system(sat)] = groups.get(system(sat), 0) + 1
        for sat in zero_clock:
            sigma = float(np.sqrt(variances[i][sat]))
            rows.append(
                {
                    "satellite": sat,
                    "epoch": i,
                    "stretch": stretch_of(relative[i]),
                    "system_count": groups[system(sat)],
                    "post": e["code_residuals_m"][sat] / sigma,
                    "true_median_clock": median_clock[sat] / sigma,
                    "true_estimated_clock": estimated_clock[sat] / sigma,
                }
            )
    if worst_reconstruction > RECONSTRUCTION_TOLERANCE_M:
        raise SystemExit(
            f"Reconstruction check failed: post-fit residuals reproduced to {worst_reconstruction} m"
        )
    if args.reconstruction_only:
        print(f"Reconstruction check passed: max {worst_reconstruction:.2e} m (truth not read)")
        return

    report = {
        "decision": "D40 diagnostic F (truth-labelled, diagnostic only)",
        "run": str(args.run),
        "reconstruction_max_abs_m": worst_reconstruction,
        "skipped": skipped,
        "codes": len(rows),
        "codes_in_system_groups_below_3": sum(r["system_count"] < 3 for r in rows),
        "thresholds": {"rms_ratio": RMS_RATIO_THRESHOLD, "efolding_ratio": TAU_RATIO_THRESHOLD},
        "max_lag": MAX_LAG,
        "variants": {},
    }
    masks = {
        "all": None,
        "canyon": [r["stretch"] == "canyon" for r in rows],
        "open": [r["stretch"] == "open" for r in rows],
    }
    for variant in ("true_median_clock", "true_estimated_clock"):
        stats, comparisons = {}, {}
        for stretch, mask in masks.items():
            post = series_statistics(rows, "post", mask)
            true = series_statistics(rows, variant, mask)
            stats[stretch] = {"post": post, "true": true}
            comparisons[stretch] = compare(post, true)
        report["variants"][variant] = {
            "statistics": stats,
            "comparison": comparisons,
            "reading": reading(comparisons),
        }
    gnss = [e["clock_m"] is not None for e in epochs]
    covariances = {
        "model": [e["imu_position_covariance_enu_m2"] for e in epochs],
        "sandwich_track": base["sandwich"]["covariances_enu_m2"]["sandwich_track"],
    }
    report["position_need"] = position_need(
        epochs, covariances, truth_ecef, origin, frame, relative, gnss
    )
    out.mkdir(parents=True)
    (out / "blindness.json").write_text(json.dumps(report, indent=2) + "\n")
    print_report(report)


def print_report(report):  # pragma: no cover - formatting only
    print("Diagnostic F (D40), truth-labelled, diagnostic only. goGPS + Cauchy, GNSS epochs.")
    print(
        f"Reconstruction of post-fit residuals: max {report['reconstruction_max_abs_m']:.1e} m; "
        f"codes {report['codes']}; skipped {report['skipped']}; codes in system groups of "
        f"fewer than 3 satellites {report['codes_in_system_groups_below_3']}.\n"
    )
    for variant, v in report["variants"].items():
        print(f"[{variant}]" + ("  (primary)" if variant == "true_median_clock" else ""))
        print(
            f"  {'stretch':7} {'codes':>6} {'RMS post':>9} {'RMS true':>9} {'ratio':>6} "
            f"{'1/e post':>8} {'1/e true':>8} {'ratio':>6} {'blind':>6}"
        )
        for stretch in ("all", "canyon", "open"):
            s, c = v["statistics"][stretch], v["comparison"][stretch]
            tr = "-" if c["efolding_ratio"] is None else f"{c['efolding_ratio']:.2f}"
            if c["efolding_ratio_is_upper_bound"]:
                tr = "<=" + tr
            fmt = lambda x: ">60" if x is None else str(x)
            print(
                f"  {stretch:7} {s['post']['codes']:6d} {s['post']['rms']:9.3f} "
                f"{s['true']['rms']:9.3f} {c['rms_ratio']:6.2f} {fmt(c['efolding_lag_post']):>8} "
                f"{fmt(c['efolding_lag_true']):>8} {tr:>6} {c['blind']!s:>6}"
            )
        lags = (1, 5, 10, 20, 30, 60)
        for side in ("post", "true"):
            rho = v["statistics"]["all"][side]["autocorrelation"]
            print(
                f"  autocorrelation {side:4} at lags {lags}: "
                + ", ".join("-" if rho[l - 1] is None else f"{rho[l - 1]:.2f}" for l in lags)
            )
        r = v["reading"]
        print(
            f"  Reading: blind overall {r['blind_overall']}; larger in canyons "
            f"{r['effect_larger_in_canyon']}; blindness supported {r['blindness_supported']}\n"
        )
    print("Position: horizontal RMSE per axis against median predicted sigma (needed inflation):")
    for stretch, row in report["position_need"].items():
        if row is None:
            continue
        parts = [
            f"{n} sigma {row[n]['median_sigma_m']:.2f} m -> x{row[n]['needed_inflation']:.1f}"
            for n in ("model", "sandwich_track")
        ]
        print(
            f"  {stretch:7} epochs {row['epochs']:4d}  RMSE/axis {row['rmse_per_axis_m']:.2f} m; "
            + "; ".join(parts)
        )


if __name__ == "__main__":  # pragma: no cover
    main()
