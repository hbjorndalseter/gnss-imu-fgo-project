"""Local code-to-ENU/clock sensitivity from a bound saved diagnosis; no fitting."""

import argparse
import json
from pathlib import Path

import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.io.output import check_new_file, write_new_text


def sensitivity(design, target_up):
    """Positive observation perturbations b imply local state shift pinv(A) b."""
    a = np.asarray(design, dtype=float)
    if (
        a.ndim != 2
        or a.shape[1] != 4
        or len(a) < 4
        or not np.isfinite(a).all()
        or not np.isfinite(target_up)
        or not np.allclose(a[:, 3], 1, atol=1e-12, rtol=0)
        or np.linalg.matrix_rank(a) != 4
    ):
        raise ValueError("Finite full-rank ENU/unit-clock design and target required")
    inverse = np.linalg.pinv(a)
    height = inverse[2]
    minimum = target_up * height / (height @ height)
    return inverse, minimum


def analyze(row):
    a = np.asarray(row["design_enu_clock"], dtype=float)
    sats = list(row["satellites"])
    if len(sats) != len(a):
        raise ValueError("Satellite/design count mismatch")
    target = float(row["new_error_enu_m"][2])
    inverse, minimum = sensitivity(a, target)
    rf = np.array([row["satellites"][s]["profiled_fitted_residual_m"] for s in sats])
    rr = np.array([row["satellites"][s]["profiled_reference_point_residual_m"] for s in sats])
    if not np.isfinite(np.r_[rf, rr]).all():
        raise ValueError("Finite saved residuals required")
    displacement = np.asarray(row["new_error_enu_m"])
    predicted = a[:, :3] @ displacement
    predicted -= predicted.mean()
    measured = rr - rf
    linear_error = float(np.max(np.abs(measured - predicted)))
    if linear_error > 0.01:
        raise ValueError("Saved finite-displacement linearization exceeds 1 cm")
    return {
        "source_index": row["source_index"],
        "gps_s": row["gps_s"],
        "target_up_m": target,
        "common_1m_code_shift_enu_clock_m": (inverse @ np.ones(len(a))).tolist(),
        "height_gain_l2": float(np.linalg.norm(inverse[2])),
        "minimum_pattern_l2_m": float(np.linalg.norm(minimum)),
        "minimum_pattern_rms_m": float(np.sqrt(np.mean(minimum**2))),
        "minimum_pattern_state_shift_enu_clock_m": (inverse @ minimum).tolist(),
        "reference_residual_local_code_only_shift_enu_clock_m": (inverse @ rr).tolist(),
        "fitted_residual_local_code_only_shift_enu_clock_m": (inverse @ rf).tolist(),
        "reference_minus_fitted_local_shift_enu_clock_m": (inverse @ measured).tolist(),
        "finite_displacement_linearization_max_m": linear_error,
        "satellites": {
            s: {
                "positive_1m_code_shift_enu_clock_m": inverse[:, j].tolist(),
                "minimum_pattern_code_m": float(minimum[j]),
                "profiled_reference_residual_m": float(rr[j]),
                "signed_height_projection_of_reference_residual_m": float(inverse[2, j] * rr[j]),
            }
            for j, s in enumerate(sats)
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diagnosis", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if sha(args.diagnosis) != args.expected_sha256:
        raise ValueError("Diagnosis hash mismatch")
    saved = json.loads(args.diagnosis.read_text())
    if (
        not saved["complete"]
        or saved["window"] != "window_0300"
        or saved["optimization_run"]
        or saved["reserved_scored"]
        or [r["source_index"] for r in saved["rows"]] != list(range(300, 310))
    ):
        raise ValueError("Require completed frozen window-0300 diagnosis")
    output = check_new_file(args.output, protected=[args.diagnosis.parent])
    rows = [analyze(r) for r in saved["rows"]]
    if sha(args.diagnosis) != args.expected_sha256:
        raise ValueError("Diagnosis changed during analysis")
    result = {
        "complete": True,
        "diagnosis_sha256": args.expected_sha256,
        "script_sha256": sha(Path(__file__)),
        "rows": rows,
        "optimization_run": False,
        "raw_data_loaded": False,
        "reserved_scored": False,
        "limits": "Equal-weight per-epoch code-only linear sensitivity at saved fitted positions, not a fused-graph response, new position estimate, fault attribution or correction. Minimum pattern minimizes Euclidean code-error norm while permitting East/North/clock shifts. Reference residuals are diagnostic disagreements, not known satellite errors. All satellites remain admitted.",
    }
    write_new_text(output, json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                "epochs": len(rows),
                "minimum_pattern_rms_range_m": [
                    min(r["minimum_pattern_rms_m"] for r in rows),
                    max(r["minimum_pattern_rms_m"] for r in rows),
                ],
                "max_linearization_error_m": max(
                    r["finite_displacement_linearization_max_m"] for r in rows
                ),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
