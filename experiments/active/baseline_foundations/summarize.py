"""Summarize bound saved-residual diagnostics; no raw inputs, fitting or scoring."""

import argparse
import json
from pathlib import Path

import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.io.output import check_new_file, write_new_text


def summarize(rows):
    result = []
    for row in rows:
        design = np.array(row["design_enu"])
        systems = np.array(row["systems"])
        residual = np.array(row["reference_projection"]["profiled_residual_m"])
        groups = {}
        for system in ("G", "E"):
            mask = systems == system
            a = design[mask] - design[mask].mean(axis=0)
            r = residual[mask]
            rank = int(np.linalg.matrix_rank(a))
            up = a[:, 2]
            groups[system] = {
                "observations": int(mask.sum()),
                "clock_projected_spatial_rank": rank,
                "reference_profiled_residual_rms_m": float(np.sqrt(np.mean(r**2))),
                "conditional_up_projection_m": float(up @ r / (up @ up)),
                "linear_enu_projection_m": (np.linalg.pinv(a) @ r).tolist() if rank == 3 else None,
            }
        sat = row["per_satellite"]
        anchor = sat["G07"]["reference_profiled_residual_m"]
        pairs = {
            s: v["reference_profiled_residual_m"] - anchor
            for s, v in sat.items()
            if s.startswith("G")
        }
        result.append(
            {
                "source_index": row["source_index"],
                "groups": groups,
                "gps_reference_residual_minus_G07_m": pairs,
                "saved_up_discrepancy_m": row["saved_discrepancy_enu_m"][2],
                "mixed_linear_up_projection_m": row["reference_projection"][
                    "linear_position_projection_enu_m"
                ][2],
            }
        )
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--review", type=Path, required=True)
    p.add_argument("--expected-sha256", required=True)
    p.add_argument("--native-review", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    if sha(a.review) != a.expected_sha256:
        raise ValueError("Review binding mismatch")
    d = json.loads(a.review.read_text())
    native = json.loads(a.native_review.read_text())
    if not d["complete"] or d["optimization_run"] or d["reserved_inspected"]:
        raise ValueError("Scope mismatch")
    if not native["complete"] or native["reserved_inspected"]:
        raise ValueError("Native scope mismatch")
    inputs = {
        str(a.review.resolve()): sha(a.review),
        str(a.native_review.resolve()): sha(a.native_review),
    }
    out = check_new_file(a.output, protected=[a.review.parent, a.native_review.parent])
    n = native["windows"]["window_0480"]
    report = {
        "input_sha256": inputs,
        "script_sha256": sha(Path(__file__)),
        "rows": summarize(d["rows"]),
        "native_historical_context": {
            k: n[k] for k in ("c_native_accepted", "c_native_rejection_reasons")
        },
        "native_limits": "Historical GPS native policy is a different weighted solve/acceptance model, not mixed-fit acceptance or a new accuracy score.",
        "optimization_run": False,
        "new_trajectory_scoring": False,
        "reserved_inspected": False,
    }
    if any(sha(Path(p)) != h for p, h in inputs.items()):
        raise ValueError("Input changed")
    write_new_text(out, json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                "native": report["native_historical_context"],
                "first": report["rows"][0],
                "last": report["rows"][-1],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
