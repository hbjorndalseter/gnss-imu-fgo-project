"""Compact report of the Stage C step 4 cases (D39; README sections 4, 6 and 7).

    report.py OUT_DIR CASE [CASE ...] [--pass0 DIR] [--uniform DIR]

Reads, per case, pass2/summary.json, pass2/credibility_vs_gogps_cauchy.json,
pass2/credibility_vs_uniform_cauchy.json, both passes' graph.json and both maps reports.
Prints accuracy at the GNSS epochs, the receiver gap and full drive as outage diagnostics
(D38), raw and residual-scaled credibility, T1, T2 and T3 against both comparators, the
change between passes, the declared expectations and the window-sensitivity and D37
statements. Judges nothing new: thresholds and rules come from D35, D37 and the README.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

RAW, SCALED = "plus_truth_sd", "residual_scaled_plus_truth_sd"
COMPARATORS = ("gogps_cauchy", "uniform_cauchy")
# Declared expectations, README section 6 (adaptive_m re-declared, amendment 10):
# (H RMSE at the GNSS epochs in m, raw 95% coverage, raw mean NLL), inclusive ranges.
EXPECTATIONS = {
    "adaptive_m": ((6.0, 7.0), (0.20, 0.40), (11.0, 17.0)),
    "adaptive_f": ((6.0, 7.5), (0.40, 0.75), (7.0, 13.0)),
    "adaptive_mf": ((6.0, 7.5), (0.45, 0.80), (6.0, 12.0)),
    "adaptive_mf_w61": ((6.0, 7.5), (0.45, 0.80), (6.0, 12.0)),
}
PASS_CHANGE_LIMIT = math.log(1.5)  # README section 4: flag, investigate, do not add passes


def read(path: Path):
    return json.loads(Path(path).read_text())


def pass_change(graph1: dict, graph2: dict) -> float:
    """Median |log(var_pass2 / var_pass1)| over all admitted codes."""
    a, b = graph1["code_variances_m2"], graph2["code_variances_m2"]
    if len(a) != len(b) or any(set(x) != set(y) for x, y in zip(a, b, strict=True)):
        raise ValueError("Passes differ in admitted codes; same graph required")
    values = [abs(math.log(y[s] / x[s])) for x, y in zip(a, b, strict=True) for s in x]
    return float(np.median(values))


def expectation_misses(case: str, rmse: float, c95: float, nll: float) -> list[str]:
    if case not in EXPECTATIONS:
        return []
    misses = []
    for label, value, (lo, hi) in zip(
        ("H RMSE", "raw cov95", "raw NLL"), (rmse, c95, nll), EXPECTATIONS[case], strict=True
    ):
        if not lo <= value <= hi:
            misses.append(f"{label} {value:.3g} outside declared {lo:g}-{hi:g}")
    return misses


def verdicts(case: dict) -> dict:
    """The judged outcomes of one case, as booleans and strings (README section 7)."""
    out = {"T1 raw": case["t1_raw"], "T1 scaled": case["t1_scaled"]}
    for comp in COMPARATORS:
        for variant, label in ((RAW, "raw"), (SCALED, "scaled")):
            c = case["comparison"][comp][variant]
            out[f"T2 {label} vs {comp}"] = c["t2_more_credible"]
            out[f"T3 {label} vs {comp}"] = c["t3_no_accuracy_loss"]
    return out


def window_disagreements(a: dict, b: dict) -> list[str]:
    va, vb = verdicts(a), verdicts(b)
    return [k for k in va if va[k] != vb[k]]


def d37_trigger(case: dict) -> bool:
    """T2 raw (vs goGPS + Cauchy) and T2 scaled (vs uniform + Cauchy) disagree (D37)."""
    raw = case["comparison"]["gogps_cauchy"][RAW]["t2_more_credible"]
    scaled = case["comparison"]["uniform_cauchy"][SCALED]["t2_more_credible"]
    return raw != scaled


def load_case(out: Path, name: str) -> dict:
    d = out / name
    p2 = d / "pass2"
    needed = [
        p2 / "summary.json",
        p2 / "graph.json",
        d / "pass1" / "graph.json",
        d / "pass1_maps_report.json",
        d / "pass2_maps_report.json",
    ] + [p2 / f"credibility_vs_{c}.json" for c in COMPARATORS]
    missing = [str(p) for p in needed if not p.exists()]
    if missing:
        return {"name": name, "missing": missing}
    summary = read(p2 / "summary.json")
    creds = {c: read(p2 / f"credibility_vs_{c}.json") for c in COMPARATORS}
    score = creds["gogps_cauchy"]["score"]
    imu = score["points"]["imu_point"]
    m = summary["metrics"]
    return {
        "name": name,
        "status": summary["status"],
        "case_recorded": (summary.get("code_variances_file") or {}).get("case"),
        "rmse": m["fused_gnss_epochs"]["horizontal_error_m"]["rmse"],
        "canyon": imu[RAW]["split"]["canyon"]["horizontal_rmse_m"],
        "open": imu[RAW]["split"]["open"]["horizontal_rmse_m"],
        "gap": (m.get("fused_no_gnss_epochs") or {}).get("horizontal_error_m", {}).get("rmse"),
        "full": m["fused_all_epochs"]["horizontal_error_m"]["rmse"],
        "c95_raw": imu[RAW]["coverage95"],
        "nll_raw": imu[RAW]["mean_nll"],
        "c95_scaled": imu[SCALED]["coverage95"],
        "nll_scaled": imu[SCALED]["mean_nll"],
        "sigma_raw": imu[RAW]["median_predicted_sigma_m"],
        "k2_code": score["variance_factors"]["k2_code"],
        "t1_raw": score["t1_verdict"],
        "t1_scaled": score.get("t1_verdict_residual_scaled"),
        "comparison": {c: creds[c]["comparison"]["imu_point"] for c in COMPARATORS},
        "pass_change": pass_change(read(d / "pass1" / "graph.json"), read(p2 / "graph.json")),
        "maps": {p: read(d / f"{p}_maps_report.json") for p in ("pass1", "pass2")},
    }


def interval(c: dict, key: str, block: int = 0) -> str:
    r = c["intervals"][block][key]
    return f"{r['value']:+.2f} [{r['ci95'][0]:+.2f}, {r['ci95'][1]:+.2f}]"


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("cases", nargs="+")
    parser.add_argument("--pass0", type=Path, default=Path(
        "results/full_sequence/stage_c_robust/gogps_cauchy"))  # fmt: skip
    args = parser.parse_args(argv)
    rows = [load_case(args.out, name) for name in args.cases]

    print("Stage C step 4 (D39). Comparisons at the GNSS epochs; IMU point + truth SD unless")
    print("stated. Gap and full drive are outage diagnostics (D38), not comparison metrics.\n")
    base = read(args.pass0 / "summary.json")["metrics"]
    print(
        f"Comparator goGPS + Cauchy (pass 0): H RMSE "
        f"{base['fused_gnss_epochs']['horizontal_error_m']['rmse']:.2f} m; declared raw cov95 "
        "0.27, raw NLL 14.3; uniform + Cauchy scaled NLL 7.9.\n"
    )
    header = (
        f"{'case':16} {'H RMSE':>6} {'canyon':>6} {'open':>5} {'gap*':>6} {'full*':>6} "
        f"{'cov95':>5} {'NLL':>6} {'sig':>5} {'k2':>5} {'cov95s':>6} {'NLLs':>6} "
        f"{'T1':>4} {'T1s':>4} {'dPass':>5}"
    )
    print(header)
    good = []
    for r in rows:
        if "missing" in r:
            print(f"{r['name']:16} missing outputs: {', '.join(r['missing'])}")
            continue
        good.append(r)
        gap = f"{r['gap']:6.1f}" if r["gap"] is not None else f"{'-':>6}"
        print(
            f"{r['name']:16} {r['rmse']:6.2f} {r['canyon']:6.2f} {r['open']:5.2f} {gap} "
            f"{r['full']:6.1f} {r['c95_raw']:5.3f} {r['nll_raw']:6.2f} {r['sigma_raw']:5.2f} "
            f"{r['k2_code']:5.2f} {r['c95_scaled']:6.3f} {r['nll_scaled']:6.2f} "
            f"{r['t1_raw']:>4} {r['t1_scaled']!s:>4} {r['pass_change']:5.3f}"
        )
    print("* outage diagnostics (D38). sig: median predicted horizontal sigma (m), raw.")
    print(
        "k2: residual-scaling factor (D37); s: residual-scaled. dPass: median |log(var2/var1)|.\n"
    )

    print("T2 (paired NLL, run minus comparator, 30 s blocks) and T3 (paired RMSE, m):")
    for r in good:
        for comp in COMPARATORS:
            for variant, label in ((RAW, "raw"), (SCALED, "scaled")):
                c = r["comparison"][comp][variant]
                print(
                    f"  {r['name']:16} {label:6} vs {comp:14} T2 {c['t2_more_credible']!s:5} "
                    f"dNLL {interval(c, 'nll_difference')}  T3 {c['t3_no_accuracy_loss']!s:5} "
                    f"dRMSE {interval(c, 'rmse_difference_m')}"
                )
    print("  Declared pairing: raw vs gogps_cauchy, scaled vs uniform_cauchy; all four reported.\n")

    print("Factors (maps reports; pass 1 / pass 2):")
    for r in good:
        parts = []
        for p in ("pass1", "pass2"):
            mp = r["maps"][p]
            sb = mp["share_at_bounds"]
            parts.append(
                f"{p}: W {mp['window']}, m med {mp['m_percentiles'][2]:.2f} "
                f"(floor {sb['m_lower']:.2f}, cap {sb['m_upper']:.2f}), f med "
                f"{mp['f_percentiles'][2]:.2f} (cap {sb['f_upper']:.2f}), short-track "
                f"{mp['fallbacks']['short_track']}/{mp['observations']} "
                f"(m {mp['short_track']['m'] or float('nan'):.2f}, "
                f"f {mp['short_track']['f'] or float('nan'):.2f})"
            )
        print(f"  {r['name']}")
        for part in parts:
            print(f"    {part}")
    print()

    print("Checks:")
    flagged = False
    for r in good:
        notes = []
        if r["status"] != "optimized":
            notes.append(f"pass-2 status {r['status']}")
        if r["case_recorded"] != r["name"]:
            notes.append(f"summary records case {r['case_recorded']!r}")
        if r["pass_change"] > PASS_CHANGE_LIMIT:
            notes.append(
                f"pass change {r['pass_change']:.3f} > log(1.5) = {PASS_CHANGE_LIMIT:.3f}: "
                "investigate before believing the result (no further passes)"
            )
        notes += expectation_misses(r["name"], r["rmse"], r["c95_raw"], r["nll_raw"])
        if d37_trigger(r):
            notes.append(
                "D37 trigger: T2 raw and T2 scaled disagree; run the iterated "
                "variance-component comparator before drawing conclusions (expected for "
                "f and mf, README section 8 item 12)"
            )
        for note in notes:
            flagged = True
            print(f"  {r['name']}: {note}")
    by_name = {r["name"]: r for r in good}
    if "adaptive_mf" in by_name and "adaptive_mf_w61" in by_name:
        diff = window_disagreements(by_name["adaptive_mf"], by_name["adaptive_mf_w61"])
        if diff:
            flagged = True
            print(
                "  Window sensitivity: adaptive_mf and adaptive_mf_w61 disagree on "
                + ", ".join(diff)
                + ". The conclusion depends on the window."
            )
        else:
            print("  Window sensitivity: adaptive_mf and adaptive_mf_w61 agree on T1, T2, T3.")
    if not flagged:
        print("  none")
    print("\nA result outside a declared expectation is investigated before it is believed.")


if __name__ == "__main__":
    main()
