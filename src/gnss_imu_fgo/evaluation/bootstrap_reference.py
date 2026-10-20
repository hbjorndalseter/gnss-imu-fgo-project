"""Post-fit raw-reference diagnostics for frozen bootstrap outputs; no fitting."""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.evaluation.fused import enu_frame, error_metrics, interpolate_reference
from gnss_imu_fgo.io.medium import load_ground_truth
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.workflow import source_hashes


def compare_window(window, entries, refs, rotation):
    """Equal-support position comparisons; no instantaneous velocity-truth claim."""
    rows = []
    for case in window["cases"]:
        output = {
            "motion_sigma_m": case["motion_sigma_m"],
            "solved": case["solved"],
            "reason": case["reason"],
            "selected_epochs": len(refs),
            "matched_reference_epochs": sum(r["ecef_m"] is not None for r in refs),
            "fit_epochs": len(refs) if case["solved"] else 0,
            "rows": [],
        }
        if not case["solved"]:
            output["position_discrepancy"] = error_metrics([])
            output["saved_code_position_discrepancy"] = error_metrics([])
            rows.append(output)
            continue
        state = np.asarray(case["primary"]["states"])
        if state.shape != (len(refs), 8) or not np.isfinite(state).all():
            raise ValueError("Saved bootstrap state coverage invalid")
        errors, old_errors = [], []
        for index, ref, estimated in zip(window["source_indices"], refs, state, strict=True):
            row = {
                "source_index": index,
                "reference_status": ref["reason"],
                "quality": ref["quality"],
                "bootstrap_discrepancy_enu_m": None,
                "saved_code_discrepancy_enu_m": None,
            }
            if ref["ecef_m"] is not None:
                old = entries[index]["position_fix"]
                if not old["converged"]:
                    raise ValueError("Paired support lost original code position")
                delta = rotation.T @ (estimated[:3] - ref["ecef_m"])
                old_delta = rotation.T @ (np.asarray(old["antenna_ecef_m"]) - ref["ecef_m"])
                errors.append(delta)
                old_errors.append(old_delta)
                row.update(
                    bootstrap_discrepancy_enu_m=delta.tolist(),
                    saved_code_discrepancy_enu_m=old_delta.tolist(),
                )
            output["rows"].append(row)
        output["position_discrepancy"] = error_metrics(errors)
        output["saved_code_position_discrepancy"] = error_metrics(old_errors)
        times = np.array([entries[i]["gps_s"] for i in window["source_indices"]])
        if refs[0]["ecef_m"] is not None and refs[-1]["ecef_m"] is not None:
            span = times[-1] - times[0]
            output["reference_endpoint_average_enu_mps"] = (
                rotation.T @ (refs[-1]["ecef_m"] - refs[0]["ecef_m"]) / span
            ).tolist()
            output["bootstrap_trapezoidal_average_enu_mps"] = (
                rotation.T @ (np.trapezoid(state[:, 3:6], x=times, axis=0) / span)
            ).tolist()
            output["average_span_s"] = float(span)
        output["quality_counts"] = dict(
            Counter(
                str(r["quality"])
                for r in output["rows"]
                if r["bootstrap_discrepancy_enu_m"] is not None
            )
        )
        rows.append(output)
    return {"id": window["id"], "cases": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bootstrap", "workflow", "doppler", "truth", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--max-reference-gap-s", type=float, required=True)
    args = parser.parse_args()
    inputs = {
        "bootstrap_review": args.bootstrap / "review.json",
        "plan": args.workflow / "plan/plan.json",
        "seed_epochs": args.doppler / "epochs.json",
        "truth": args.truth,
    }
    output = check_new_file(
        args.output,
        inputs=inputs.values(),
        protected=[args.bootstrap, args.workflow, args.doppler, args.truth.parent],
    )
    output.mkdir(parents=True, exist_ok=False)
    try:
        hashes = {k: sha(p) for k, p in inputs.items()}
        review, plan, detail = (
            json.loads(inputs[k].read_text()) for k in ("bootstrap_review", "plan", "seed_epochs")
        )
        if (
            review["complete"] is not True
            or review["truth_used"] is not False
            or review["input_sha256"]["plan"] != hashes["plan"]
            or review["input_sha256"]["seed_epochs"] != hashes["seed_epochs"]
            or plan["input_sha256"]["truth"] != hashes["truth"]
            or review["reserved_inspected"] is not False
        ):
            raise ValueError(
                "Require frozen truth-free fit and original plan/reference/seed binding"
            )
        entries = {r["source_index"]: r for r in detail["epochs"]}
        # Load truth only after every fitting artifact has been frozen and bound.
        windows = []
        artifact_hashes = {}
        for window in plan["selected"]:
            path = args.bootstrap / (window["id"] + ".json")
            if not path.resolve().is_relative_to(args.bootstrap.resolve()):
                raise ValueError("Unsafe artifact identity")
            digest = sha(path)
            if review["artifact_sha256"].get(path.name) != digest:
                raise ValueError("Bootstrap window artifact hash mismatch")
            artifact_hashes[path.name] = digest
            data = json.loads(path.read_text())
            if data["source_indices"] != window["source_indices"] or data["id"] != window["id"]:
                raise ValueError("Bootstrap selection changed")
            windows.append(data)
        truth = load_ground_truth(args.truth)
        origin = np.asarray(detail["policy"]["enu_origin_ecef_m"])
        rotation = enu_frame(origin)
        results = []
        for window in windows:
            times = [entries[i]["gps_s"] for i in window["source_indices"]]
            refs = interpolate_reference(truth, times, max_gap_s=args.max_reference_gap_s)
            results.append(compare_window(window, entries, refs, rotation))
        if hashes != {k: sha(p) for k, p in inputs.items()}:
            raise ValueError("Post-fit input changed")
        write_new_text(
            output / "windows.json", json.dumps(results, indent=2, allow_nan=False) + "\n"
        )
        compact = []
        for w in results:
            compact.append(
                {
                    "id": w["id"],
                    "cases": [{k: v for k, v in c.items() if k != "rows"} for c in w["cases"]],
                }
            )
        write_new_text(
            output / "review.json",
            json.dumps(
                {
                    "complete": True,
                    "fit_recomputed": False,
                    "truth_used_for_fitting": False,
                    "truth_used_for_evaluation": True,
                    "reserved_scored": False,
                    "case_selected": False,
                    "accepted_real_baseline": False,
                    "input_sha256": hashes,
                    "frozen_fit_artifact_sha256": artifact_hashes,
                    "source_sha256": source_hashes(),
                    "windows_sha256": sha(output / "windows.json"),
                    "max_reference_gap_s": args.max_reference_gap_s,
                    "windows": compact,
                    "reference_policy": "Estimated GNSS antenna versus raw exported truth point; physical point offset and reference uncertainty unresolved. All Q retained. Interval-average reference displacement is not instantaneous velocity truth. Report all motion sensitivities; no case selection or configuration updates.",
                },
                indent=2,
                allow_nan=False,
            )
            + "\n",
        )
        print(json.dumps({"complete": True, "fit_recomputed": False, "windows": len(results)}))
    except Exception as error:
        write_new_text(
            output / "failure.json", json.dumps({"complete": False, "error": str(error)}) + "\n"
        )
        raise


if __name__ == "__main__":
    main()
