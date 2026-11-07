"""Frozen scoring of the uncertainty-model comparison (D53, sprint 03 Gate 2).

Implements the evaluation the owner froze before any accuracy was read
(docs/decisions.md D53; declaration in the protocol's `scoring` section):

- one scorer: `credibility.load_run` (interpolated truth, GNSS epochs only, so the receiver
  gap is excluded) for every accuracy and credibility number; accuracy at the antenna point,
  credibility at the IMU point;
- paired contrasts (first cell minus second) of horizontal RMSE with the gap-aware
  moving-block bootstrap at 30 s and 60 s blocks; claim classes 'better' / 'worse' /
  'not_resolved' only when both block lengths agree;
- a cross-check of each contrast against the `summary.json` scorer (nearest truth epoch);
- the start-sensitivity reading of P1/P2 (D53 G2-5).

Everything here is a function of already loaded runs, so it can be tested on synthetic data.
Truth is read only by the caller (`uncertainty_comparison score`), after every solve.
"""

from __future__ import annotations

import numpy as np

from gnss_imu_fgo.evaluation.credibility import compare_runs, score_run

ACCURACY_POINT = "antenna_point"
CREDIBILITY_POINT = "imu_point"


def claim_class(intervals, statistic="rmse_difference_m") -> str:
    """'better' if every 95% interval lies below zero, 'worse' if above, else 'not_resolved'."""
    bounds = [r[statistic]["ci95"] for r in intervals]
    if not bounds:
        raise ValueError("At least one bootstrap block length required")
    if all(high < 0 for _, high in bounds):
        return "better"
    if all(low > 0 for low, _ in bounds):
        return "worse"
    return "not_resolved"


def horizontal_accuracy(err, canyon, quality=None) -> dict:
    """Horizontal error statistics; canyon/open columns are None without a split (D56 E1),
    and `quality` adds per-quality-code strata (diagnostic, D56 R1)."""
    norm = np.linalg.norm(err, axis=1)
    rmse = lambda v: float(np.sqrt(np.mean(np.square(v)))) if len(v) else None
    out = {
        "epochs": len(norm),
        "rmse_m": rmse(norm),
        "mean_m": float(np.mean(norm)),
        "median_m": float(np.median(norm)),
        "p95_m": float(np.percentile(norm, 95)),
        "canyon_rmse_m": None if canyon is None else rmse(norm[canyon]),
        "open_rmse_m": None if canyon is None else rmse(norm[~canyon]),
    }
    if quality is not None:
        quality = np.asarray(quality)
        out["quality_strata"] = {
            str(int(q)): {"epochs": int((quality == q).sum()), "rmse_m": rmse(norm[quality == q])}
            for q in np.unique(quality)
        }
    return out


def summary_rmse(summary, block) -> float | None:
    metrics = summary.get("metrics", {}).get(block)
    return None if metrics is None else float(metrics["horizontal_error_m"]["rmse"])


def accuracy(run, summary, *, q_strata=False) -> dict:
    """Frozen accuracy (antenna point) plus the declared secondary and continuity values."""
    ant = run["err"][ACCURACY_POINT]
    up = np.asarray(run["up"][ACCURACY_POINT])
    out = {
        "frozen": horizontal_accuracy(ant, run["canyon"], run["quality"] if q_strata else None),
        "vertical": {
            "mean_up_m": float(np.mean(up)),
            "rmse_up_m": float(np.sqrt(np.mean(up**2))),
        },
        "three_d_rmse_m": float(np.sqrt(np.mean(np.sum(ant**2, axis=1) + up**2))),
        "imu_point_sensitivity": horizontal_accuracy(run["err"][CREDIBILITY_POINT], run["canyon"]),
        "imu_only_gap_diagnostic": run.get("imu_only_gap"),
    }
    out["continuity_summary_scorer"] = {
        "label": "summary.json scorer: nearest truth epoch within 0.5 s, antenna point (D32/D34)",
        "gnss_epochs_rmse_m": summary_rmse(summary, "fused_gnss_epochs"),
        "full_drive_rmse_m": summary_rmse(summary, "fused_all_epochs"),
        "receiver_gap_rmse_m": summary_rmse(summary, "fused_no_gnss_epochs"),
        "rtklib_common_epochs_rmse_m": summary_rmse(summary, "rtklib_on_common_epochs"),
        "fused_on_rtklib_epochs_rmse_m": summary_rmse(summary, "fused_on_rtklib_epochs"),
    }
    return out


def credibility(run) -> dict:
    report = score_run(run)
    report.pop("iterated_trigger", None)  # D37 iterated trigger retired (D53 G2-3)
    report["t1_label"] = "legacy diagnostic (D35 option B bands), not pass/fail (D53 G2-3)"
    return report


def t2_reading(comparison, variant) -> str:
    """T2 at the IMU point; undetermined if the antenna point disagrees (D35)."""
    imu = comparison[CREDIBILITY_POINT][variant]["t2_more_credible"]
    ant = comparison[ACCURACY_POINT][variant]["t2_more_credible"]
    if imu != ant:
        return "undetermined"
    return "more_credible" if imu else "not_more_credible"


def contrast(run_a, run_b, summary_a, summary_b, scoring) -> dict:
    """Paired comparison 'a minus b' as frozen by D53."""
    comparison = compare_runs(run_a, run_b)

    def accuracy_of(point):
        intervals = comparison[point]["predicted"]["intervals"]
        return {
            "rmse_difference_m": intervals[0]["rmse_difference_m"]["value"],
            "intervals": [
                {
                    "block_s": r["block_s"],
                    "ci95": r["rmse_difference_m"]["ci95"],
                    "share_below_zero": r["rmse_difference_m"]["share_below_zero"],
                }
                for r in intervals
            ],
            "class": claim_class(intervals),
        }

    frozen = accuracy_of(ACCURACY_POINT)
    out = {
        "accuracy": frozen,
        "accuracy_imu_point_sensitivity": accuracy_of(CREDIBILITY_POINT),
        "credibility": {},
    }
    for variant in scoring["credibility_variants"]:
        item = comparison[CREDIBILITY_POINT][variant]
        out["credibility"][variant] = {
            "t2": t2_reading(comparison, variant),
            "nll_difference": item["intervals"][0]["nll_difference"]["value"],
            "nll_intervals": [
                {"block_s": r["block_s"], "ci95": r["nll_difference"]["ci95"]}
                for r in item["intervals"]
            ],
        }
    a, b = (
        summary_rmse(summary_a, "fused_gnss_epochs"),
        summary_rmse(summary_b, "fused_gnss_epochs"),
    )
    if a is None or b is None:
        out["cross_check"] = {"agrees": None, "note": "summary.json metrics missing"}
    else:
        gap = abs((a - b) - frozen["rmse_difference_m"])
        out["cross_check"] = {
            "summary_rmse_difference_m": a - b,
            "absolute_gap_m": gap,
            "tolerance_m": scoring["cross_check_tolerance_m"],
            "agrees": bool(gap <= scoring["cross_check_tolerance_m"]),
        }
    return out


def start_reading(contrasts, scoring) -> dict | None:
    """D53 G2-5: do P1/P2 keep their class with the start-sensitivity cells? None if not
    declared (Deep runs no start-sensitivity cells)."""
    if "start_reading" not in scoring:
        return None
    pairs = {}
    for primary, sensitivity in scoring["start_reading"].items():
        p, s = contrasts.get(primary), contrasts.get(sensitivity)
        if p is None or s is None or "accuracy" not in p or "accuracy" not in s:
            pairs[primary] = {"sensitivity": sensitivity, "same_class": None}
            continue
        pairs[primary] = {
            "sensitivity": sensitivity,
            "classes": [p["accuracy"]["class"], s["accuracy"]["class"]],
            "same_class": p["accuracy"]["class"] == s["accuracy"]["class"],
        }
    known = [v["same_class"] for v in pairs.values()]
    if any(v is None for v in known):
        verdict = "incomplete"
    else:
        verdict = "robust_to_start" if all(known) else "start_dependent"
    return {"pairs": pairs, "verdict": verdict, "rule": scoring["start_rule"]}


def ablation_reading(contrasts, scoring) -> dict | None:
    """D54: is the gain carried by the dominant tracks? None if not declared."""
    declared = scoring.get("ablation_reading")
    if declared is None:
        return None
    item = contrasts.get(declared["contrast"], {})
    if "accuracy" not in item:
        verdict, cls = "incomplete", None
    else:
        cls = item["accuracy"]["class"]
        verdict = (
            "gain_not_only_dominant_tracks" if cls == "better" else "gain_rests_on_dominant_tracks"
        )
    return {
        "contrast": declared["contrast"],
        "class": cls,
        "verdict": verdict,
        "rule": declared["rule"],
    }


def score_cells(runs, summaries, scoring, failed=()) -> dict:
    """All frozen numbers of one root. `runs` and `summaries` are keyed by cell name;
    `failed` lists declared cells without a valid solve (reported, never dropped)."""
    times = {cell: tuple(np.asarray(run["times"]).tolist()) for cell, run in runs.items()}
    if len(set(times.values())) > 1:
        raise ValueError("Cells are not scored on identical epochs")
    cells = {
        cell: {
            "accuracy": accuracy(run, summaries[cell], q_strata=bool(scoring.get("q_strata"))),
            "credibility": credibility(run),
            "dropped_without_truth": run["dropped_without_truth"],
        }
        for cell, run in runs.items()
    }
    contrasts = {}
    for family in ("primary", "exploratory"):
        for name, (a, b) in scoring[family].items():
            if a not in runs or b not in runs:
                missing = [c for c in (a, b) if c not in runs]
                contrasts[name] = {"cells": [a, b], "family": family, "missing": missing}
                continue
            contrasts[name] = {
                "cells": [a, b],
                "family": family,
                **contrast(runs[a], runs[b], summaries[a], summaries[b], scoring),
            }
    flagged = [n for n, c in contrasts.items() if c.get("cross_check", {}).get("agrees") is False]
    return {
        "decision": scoring["decision"],
        "epochs": len(next(iter(times.values()))) if times else 0,
        "cells": cells,
        "failed_or_missing_cells": sorted(failed),
        "contrasts": contrasts,
        "cross_check_flagged": flagged,
        "start_reading": start_reading(contrasts, scoring),
        "ablation_reading": ablation_reading(contrasts, scoring),
        "claim_rule": scoring["claim_rule"],
        "credibility_rule": scoring["credibility_rule"],
    }


def tables(report) -> str:
    """Compact Markdown tables of the frozen numbers (the JSON report is authoritative)."""
    lines = [
        f"# Frozen scores (D53), {report['epochs']} GNSS epochs with interpolated truth",
        "",
        "## Cells (antenna point, horizontal)",
        "",
        "| cell | RMSE m | mean | median | p95 | canyon | open | summary-scorer RMSE |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    fmt = lambda v: "–" if v is None else f"{v:.2f}"
    for cell, item in report["cells"].items():
        a = item["accuracy"]["frozen"]
        c = item["accuracy"]["continuity_summary_scorer"]["gnss_epochs_rmse_m"]
        lines.append(
            f"| {cell} | {fmt(a['rmse_m'])} | {fmt(a['mean_m'])} | {fmt(a['median_m'])} | "
            f"{fmt(a['p95_m'])} | {fmt(a['canyon_rmse_m'])} | {fmt(a['open_rmse_m'])} | {fmt(c)} |"
        )
    lines += [
        "",
        "## Contrasts (first minus second; horizontal RMSE, antenna point)",
        "",
        (
            "| id | family | contrast | Δ m | 95% CI 30 s | 95% CI 60 s | class | cross-check | "
            "T2 raw | T2 scaled |"
        ),
        "| --- | --- | --- | ---: | --- | --- | --- | --- | --- | --- |",
    ]
    for name, c in report["contrasts"].items():
        label = f"{c['cells'][0]} − {c['cells'][1]}"
        if "missing" in c:
            lines.append(f"| {name} | {c['family']} | {label} | missing: {c['missing']} |||||||")
            continue
        acc = c["accuracy"]
        ci = [f"[{lo:+.2f}, {hi:+.2f}]" for lo, hi in (r["ci95"] for r in acc["intervals"])]
        cred = c["credibility"]
        t2 = [cred[v]["t2"] for v in cred]
        check = c["cross_check"]["agrees"]
        lines.append(
            f"| {name} | {c['family']} | {label} | {acc['rmse_difference_m']:+.2f} | "
            f"{' | '.join(ci)} | {acc['class']} | {'ok' if check else 'FLAG'} | "
            f"{' | '.join(t2)} |"
        )
    reading = report["start_reading"]
    lines.append("")
    if reading:
        lines.append(f"Start reading (D53 G2-5): **{reading['verdict']}**.")
    if report.get("ablation_reading"):
        lines.append(f"Ablation reading (D54): **{report['ablation_reading']['verdict']}**.")
    if report["cross_check_flagged"]:
        lines.append(f"Cross-check flagged (investigate first): {report['cross_check_flagged']}.")
    if report["failed_or_missing_cells"]:
        lines.append(f"Failed or missing cells: {report['failed_or_missing_cells']}.")
    return "\n".join(lines) + "\n"
