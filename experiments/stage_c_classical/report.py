"""Compact table of the classical cases against the frozen baseline (accuracy and D35)."""

import json
import sys
from pathlib import Path


def main():
    out, baseline, cases = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
    base = json.loads((baseline / "summary.json").read_text())["metrics"]
    rows = [("d32_baseline", base["fused_gnss_epochs"]["horizontal_error_m"], None, None)]
    for name in cases:
        summary, cred = out / name / "summary.json", out / name / "credibility.json"
        if not summary.exists() or not cred.exists():
            print(f"{name}: missing outputs")
            continue
        m = json.loads(summary.read_text())["metrics"]["fused_gnss_epochs"]["horizontal_error_m"]
        c = json.loads(cred.read_text())
        rows.append((name, m, c["score"], c.get("comparison")))
    print(
        f"{'case':14} {'H RMSE':>7} {'mean':>6} {'median':>6} {'cov95':>6} {'NLL':>7} {'T1':>5} "
        f"{'T2 vs base':>10} {'T3':>4}  dRMSE vs base [30 s CI]"
    )
    for name, m, score, comp in rows:
        line = f"{name:14} {m['rmse']:7.2f} {m['mean']:6.2f} {m['median']:6.2f}"
        if score is None:
            print(line)
            continue
        primary = score["points"]["imu_point"]["plus_truth_sd"]
        c = comp["imu_point"]["plus_truth_sd"]
        ant = comp["antenna_point"]["plus_truth_sd"]["intervals"][0]["rmse_difference_m"]
        print(
            f"{line} {primary['coverage95']:6.3f} {primary['mean_nll']:7.2f} "
            f"{score['t1_verdict']:>5} {c['t2_more_credible']!s:>10} "
            f"{c['t3_no_accuracy_loss']!s:>4}  {ant['value']:+.2f} "
            f"[{ant['ci95'][0]:+.2f}, {ant['ci95'][1]:+.2f}]"
        )
    print("\nTruth-free residual scaling (D37), IMU point + truth SD:")
    print(f"{'case':14} {'k2_code':>8} {'k2_dop':>7} {'cov95':>6} {'NLL':>7} {'T1':>5}  trigger")
    ranks_raw, ranks_scaled = [], []
    for name in cases:
        cred = out / name / "credibility.json"
        if not cred.exists():
            continue
        score = json.loads(cred.read_text())["score"]
        f, trig = score["variance_factors"], score["iterated_trigger"]
        p = score["points"]["imu_point"]
        sc = p["residual_scaled_plus_truth_sd"]
        ranks_raw.append((p["plus_truth_sd"]["mean_nll"], name))
        ranks_scaled.append((sc["mean_nll"], name))
        print(f"{name:14} {f['k2_code']:8.2f} {f['k2_doppler']:7.2f} {sc['coverage95']:6.3f} "
              f"{sc['mean_nll']:7.2f} {score['t1_verdict_residual_scaled']:>5}  {trig}")
    if ranks_raw:
        raw = [n for _, n in sorted(ranks_raw)]
        scaled = [n for _, n in sorted(ranks_scaled)]
        print(f"NLL order raw {raw}, scaled {scaled}; rank reversal (D37 trigger 2): {raw != scaled}")
    print("Frozen baseline (D35 reference): cov95 0.160, mean NLL 57.86, T1 fail.")
    print("D34 expected horizontal RMSE for gogps: 9.5-10.5 m (investigate if outside).")


if __name__ == "__main__":
    main()
