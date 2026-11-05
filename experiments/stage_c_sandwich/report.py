"""Compact report of the D40 probe A cases (README section 2; method.md).

    report.py OUT_DIR CASE [CASE ...]

Reads OUT_DIR/checks.json and, per case, credibility_vs_gogps_cauchy.json and
credibility_vs_uniform_cauchy_scaled.json. Prints the checks, predicted sigma, coverage and NLL
(IMU point + truth SD, raw: sandwich cases are not residual-scaled), T1, and T2/T3 against
goGPS + Cauchy (raw) and uniform + Cauchy (residual-scaled), with the antenna-point and 0.6 m
allowance agreement and the declared expectations. Judges nothing new.
"""

import argparse
import json
from pathlib import Path

PRIMARY = "plus_truth_sd"
SENSITIVITY = ("plus_truth_sd_and_point_allowance",)
COMPARATORS = ("gogps_cauchy", "uniform_cauchy_scaled")
# Declared before any run (README section 2, amended 5 Nov 2026): inclusive ranges.
EXPECTATIONS = {
    "median sigma (m)": (1.8, 2.6),
    "cov95": (0.45, 0.65),
    "cov68": (0.20, 0.42),
    "mean NLL": (6.5, 11.0),
}
EXPECTED_T2 = {"gogps_cauchy": True, "uniform_cauchy_scaled": False}
COMPARATOR_REFERENCE = "goGPS + Cauchy raw: sigma 1.28 m, cov95 0.27, cov68 0.14, NLL 14.2"


def read(path):
    return json.loads(Path(path).read_text())


def interval(c, key, block):
    r = c["intervals"][block][key]
    return f"{r['value']:+.2f} [{r['ci95'][0]:+.2f}, {r['ci95'][1]:+.2f}]"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("cases", nargs="+")
    args = parser.parse_args(argv)
    checks = read(args.out / "checks.json")
    print("Stage C probe A (D40), exploratory. GNSS epochs, gap excluded (D38).")
    print(
        f"Null re-solve identical: {checks['null_resolve']['identical']}; identity max rel diff "
        f"{checks['identity']['gnss_max_relative_difference']:.1e} at "
        f"{checks['identity']['gnss_epochs']} GNSS epochs (gap, not scored: "
        f"{checks['identity']['gap_max_relative_difference']:.1e}); lag rule L = "
        f"{checks['lag_rule']['lag']}; uniform + Cauchy k2_code {checks['uniform_cauchy_k2_code']:.3f}"
    )
    print(f"Comparator {COMPARATOR_REFERENCE}.\n")
    print(
        f"{'case':20} {'sigma':>6} {'cov68':>6} {'cov95':>6} {'cov99':>6} {'NLL':>6} "
        f"{'canyon NLL':>10} {'open NLL':>8} {'T1':>5}"
    )
    rows = {}
    for name in args.cases:
        creds = {c: read(args.out / name / f"credibility_vs_{c}.json") for c in COMPARATORS}
        score = creds["gogps_cauchy"]["score"]
        p = score["points"]["imu_point"][PRIMARY]
        rows[name] = (p, creds, score)
        print(
            f"{name:20} {p['median_predicted_sigma_m']:6.2f} {p['coverage68']:6.3f} "
            f"{p['coverage95']:6.3f} {p['coverage99']:6.3f} {p['mean_nll']:6.2f} "
            f"{p['split']['canyon']['mean_nll']:10.2f} {p['split']['open']['mean_nll']:8.2f} "
            f"{score['t1_verdict']:>5}"
        )
    print("sigma: median predicted horizontal sigma (m). T1 must agree at both points and with")
    print("the 0.6 m allowance, otherwise 'undetermined' (D35).\n")

    print("T2 (paired NLL, case minus comparator) and T3 (paired RMSE, m); 30 s | 60 s blocks:")
    for name, (_p, creds, _s) in rows.items():
        for comp in COMPARATORS:
            for point in ("imu_point", "antenna_point"):
                c = creds[comp]["comparison"][point][PRIMARY]
                extra = [
                    creds[comp]["comparison"][point][v]["t2_more_credible"] for v in SENSITIVITY
                ]
                print(
                    f"  {name:20} vs {comp:22} {point:13} T2 {c['t2_more_credible']!s:5} "
                    f"(allowance {extra[0]!s:5}) dNLL {interval(c, 'nll_difference', 0)} | "
                    f"{interval(c, 'nll_difference', 1)}  T3 {c['t3_no_accuracy_loss']!s:5}"
                )
    print("  T3 holds by construction (identical positions); it is not evidence.\n")

    print("Declared expectations (primary case sandwich_track):")
    if "sandwich_track" in rows:
        p, creds, _ = rows["sandwich_track"]
        values = {
            "median sigma (m)": p["median_predicted_sigma_m"],
            "cov95": p["coverage95"],
            "cov68": p["coverage68"],
            "mean NLL": p["mean_nll"],
        }
        for key, (lo, hi) in EXPECTATIONS.items():
            flag = "inside" if lo <= values[key] <= hi else "OUTSIDE: investigate before believing"
            print(f"  {key:16} {values[key]:7.3f}  declared {lo:g}-{hi:g}  {flag}")
        for comp, expected in EXPECTED_T2.items():
            got = creds[comp]["comparison"]["imu_point"][PRIMARY]["t2_more_credible"]
            note = "as declared" if got == expected else "differs from the declared expectation"
            print(f"  T2 vs {comp:22} {got!s:5} expected {expected!s:5} {note}")
        wrong = p["coverage95"] < 0.45
        print(f"  'What would make it wrong' (cov95 < 0.45): {'MET' if wrong else 'not met'}")


if __name__ == "__main__":
    main()
