"""Read saved paired code-only/fused discrepancies; never fit or load raw truth."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

from gnss_imu_fgo.evaluation.fused import error_metrics
from gnss_imu_fgo.io.output import check_new_file, write_new_text


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def metrics(vectors):
    result = error_metrics(vectors)
    if not vectors:
        return result
    a = np.asarray(vectors)
    result["vertical_bias_m"] = float(a[:, 2].mean())
    for key, values in [
        ("horizontal_m", np.linalg.norm(a[:, :2], axis=1)),
        ("vertical_abs_m", np.abs(a[:, 2])),
        ("three_d_m", np.linalg.norm(a, axis=1)),
    ]:
        result[key]["mean"] = float(values.mean())
    return result


def paired(rows):
    times = [r["gps_s"] for r in rows]
    if len(set(times)) != len(times) or any(not np.isfinite(t) for t in times):
        raise ValueError("Duplicate/nonfinite epoch")
    common, fused, code = [], [], []
    for row in rows:
        for key in ("fused_error_enu_m", "gnss_error_enu_m"):
            value = row[key]
            if value is not None and (
                np.asarray(value).shape != (3,) or not np.isfinite(value).all()
            ):
                raise ValueError("Invalid saved error vector")
            if value is not None and row["reference_status"] != "matched":
                raise ValueError("Error on unmatched reference")
        if row["fused_error_enu_m"] is not None:
            fused.append(row["fused_error_enu_m"])
        if row["gnss_error_enu_m"] is not None:
            code.append(row["gnss_error_enu_m"])
        if all(row[k] is not None for k in ("fused_error_enu_m", "gnss_error_enu_m")):
            common.append(row)
    return {
        "paired_epochs": len(common),
        "all_fused": metrics(fused),
        "all_code": metrics(code),
        "paired_fused": metrics([r["fused_error_enu_m"] for r in common]),
        "paired_code": metrics([r["gnss_error_enu_m"] for r in common]),
        "paired_gps_s": [r["gps_s"] for r in common],
        "quality_counts": dict(Counter(str(r["quality"]) for r in common)),
    }


def audit(workflow, control):
    """Bind original plan/summary/preparation/graph; aggregate saved rows only."""
    workflow, control = Path(workflow), Path(control)
    inputs = {}

    def read(path, expected=None):
        path = Path(path)
        h = digest(path)
        if expected is not None and h != expected:
            raise ValueError(f"Artifact hash mismatch: {path}")
        inputs[str(path.resolve())] = h
        return json.loads(path.read_text())

    binding = read(control / "review.json")
    if not binding["complete"] or binding["reserved_inspected"] or binding["truth_loaded"]:
        raise ValueError("Require completed truth-free control binding")
    plan = read(workflow / "plan/plan.json", binding["input_sha256"]["plan"])
    batch = read(workflow / "batch/batch.json", binding["input_sha256"]["batch"])
    if batch["reserved_evaluated"] or batch["plan_sha256"] != digest(workflow / "plan/plan.json"):
        raise ValueError("Reservation/plan binding mismatch")
    jobs = [j for j in batch["jobs"] if j["template"] == "diagnostic"]
    if len(jobs) != len(plan["selected"]) or len({j["interval"] for j in jobs}) != len(jobs):
        raise ValueError("Diagnostic job coverage changed")
    jobs = {j["interval"]: j for j in jobs}
    bound = binding["bound_original_and_bootstrap_artifacts"]
    windows, rows = [], []
    for window in plan["selected"]:
        identity = window["id"]
        if Path(identity).name != identity:
            raise ValueError("Unsafe window identity")
        job = jobs[identity]
        if job["source_indices"] != window["source_indices"]:
            raise ValueError("Selected epoch identities changed")
        output = {
            "id": identity,
            "source_indices": window["source_indices"],
            "selected_epochs": len(window["source_indices"]),
            "status": job["status"],
        }
        if job["status"] != "completed":
            if identity != "window_0210" or job["status"] != "failed":
                raise ValueError("Unexpected unfinished historical job")
            output.update(
                reason="retained original initialization/three-satellite failure",
                comparison=paired([]),
                rows=[],
            )
            windows.append(output)
            continue
        base = workflow / "batch" / (identity + "_diagnostic") / "run"

        def original(path):
            key = str(path.resolve())
            if key not in bound:
                raise ValueError("Missing original artifact binding: " + key)
            return read(path, bound[key])

        summary = original(base / "summary.json")
        if digest(base / "summary.json") != job["result_sha256"]:
            raise ValueError("Batch summary mismatch")
        prep = original(base / "base/preparation.json")
        graph = original(base / "base/graph-1.json")
        report = read(base / "base/report.json")
        if report["graph"] != graph:
            raise ValueError("Report graph differs from bound graph")
        evaluation = report["evaluation"]
        if {k: v for k, v in evaluation.items() if k != "rows"} != summary["results"]["base"][
            "evaluation"
        ]:
            raise ValueError("Report differs from bound summary")
        if summary["selected_source_indices"] != window["source_indices"]:
            raise ValueError("Summary selection changed")
        r = evaluation["rows"]
        expected_times = [window["start_gps_s"] + i for i in range(len(window["source_indices"]))]
        if len(r) != len(expected_times) or not np.allclose(
            [e["gps_s"] for e in r], expected_times, rtol=0, atol=1e-6
        ):
            raise ValueError("Saved row epoch mismatch")
        result = paired(r)
        for label, key in [
            ("paired_fused", "common_epoch_fused"),
            ("paired_code", "common_epoch_gnss"),
        ]:
            for axis in ("horizontal_m", "vertical_abs_m", "three_d_m"):
                if not np.isclose(
                    result[label][axis]["rmse"],
                    evaluation[key][axis]["rmse"],
                    rtol=1e-12,
                    atol=1e-9,
                ):
                    raise ValueError("Saved-row RMSE parity failure")
        qualified = not graph["iteration_limit_reached"] and graph["status"] == "optimized"
        span = r[-1]["gps_s"] - r[0]["gps_s"]
        vertical_error_rate = (r[-1]["fused_error_enu_m"][2] - r[0]["fused_error_enu_m"][2]) / span
        output.update(
            comparison=result,
            rows=r,
            convergence_qualified=qualified,
            iterations=graph["iterations"],
            repeat_identical=report["repeat_identical"],
            seed_velocity_enu_mps=prep["seed_velocity_enu_mps"],
            fused_vertical_error_endpoint_rate_mps=vertical_error_rate,
            fused_velocity_up_endpoints_mps=[
                graph["epochs"][i]["velocity_enu_mps"][2] for i in (0, -1)
            ],
            initializer_usable=[e["usable"] for e in graph["initialization"]],
            fused_code_counts=[len(e["code_residuals_m"]) for e in graph["epochs"]],
            reference_policy=evaluation["reference_point_policy"],
            measurement_policy=summary["measurement_policy"],
            solve_runtime_s=report["solve_runtime_s"],
        )
        windows.append(output)
        rows.extend(dict(e, window=identity, convergence_qualified=qualified) for e in r)
    # Recheck only the files read; no raw data/reference reads or model replay.
    if any(digest(p) != h for p, h in inputs.items()):
        raise ValueError("Input changed during audit")
    return {
        "complete": True,
        "classification": "saved_artifact_system_contrast_not_imu_ablation",
        "accepted_real_baseline": False,
        "fit_recomputed": False,
        "raw_truth_loaded": False,
        "reserved_scored": False,
        "selected_epochs": sum(w["selected_epochs"] for w in windows),
        "input_sha256": inputs,
        "windows": windows,
        "pooled": paired(rows),
        "convergence_qualified": paired([r for r in rows if r["convergence_qualified"]]),
        "leave_one_window_out": {
            w["id"]: paired([r for r in rows if r["window"] != w["id"]])
            for w in windows
            if w["rows"]
        },
        "limits": [
            (
                "Contrast of full fused system with per-epoch code-only initialization; "
                "not a causal IMU-only ablation."
            ),
            (
                "Shared GPS model/variance/reference; original initialization refreshes "
                "admission, graph freezes it at seeds. Exact final initializer satellite "
                "identities were not saved; counts alone cannot certify equal admission."
            ),
            (
                "Fusion adds first-state priors, AHRS-seeded attitude, GNSS-derived velocity, "
                "IMU preintegration and bias model. Truth-point/noise/timing remain unresolved."
            ),
            (
                "Historical artifacts retain historical provenance; hash/metric checks "
                "do not retroactively certify residual replay or physical acceptance."
            ),
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow", type=Path, required=True)
    parser.add_argument("--control", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = check_new_file(args.output, protected=[args.workflow, args.control])
    report = audit(args.workflow, args.control)
    report["script_sha256"] = digest(__file__)
    write_new_text(output, json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                "selected_epochs": report["selected_epochs"],
                "paired_epochs": report["pooled"]["paired_epochs"],
                "output": str(output),
            }
        )
    )


if __name__ == "__main__":
    main()
