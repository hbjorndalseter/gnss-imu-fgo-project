"""Separate post-fit evaluation of every controlled fusion arm and sensitivity."""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.evaluation.fused import error_metrics, interpolate_reference
from gnss_imu_fgo.evaluation.fusion_seed_comparison import ARMS, dump
from gnss_imu_fgo.io.medium import load_ground_truth
from gnss_imu_fgo.io.output import check_new_file
from gnss_imu_fgo.workflow import source_hashes


def compare_positions(new, old, refs, rotation, times):
    """Keep common support separate from all-reference coverage and failures."""
    if old is not None and (
        len(old) != len(times)
        or not np.allclose([r["gps_s"] for r in old], times, atol=1e-6, rtol=0)
    ):
        raise ValueError("Archived fusion coverage/time mismatch")
    if new is not None and (
        len(new) != len(times)
        or not np.allclose([r["gps_s"] for r in new], times, atol=1e-6, rtol=0)
    ):
        raise ValueError("New fusion coverage/time mismatch")
    rows = []
    old_all = []
    new_all = []
    paired_old = []
    paired_new = []
    trajectory_delta = []
    for index, (stamp, ref) in enumerate(zip(times, refs, strict=True)):
        a = np.asarray(new[index]["antenna_ecef_m"]) if new is not None else None
        b = np.asarray(old[index]["antenna_ecef_m"]) if old is not None else None
        row = {
            "gps_s": stamp,
            "reference_status": ref["reason"],
            "quality": ref["quality"],
            "new_discrepancy_enu_m": None,
            "archived_discrepancy_enu_m": None,
        }
        if a is not None and b is not None:
            trajectory_delta.append(float(np.linalg.norm(a - b)))
        if ref["ecef_m"] is not None:
            if a is not None:
                da = rotation.T @ (a - ref["ecef_m"])
                new_all.append(da)
                row["new_discrepancy_enu_m"] = da.tolist()
            if b is not None:
                db = rotation.T @ (b - ref["ecef_m"])
                old_all.append(db)
                row["archived_discrepancy_enu_m"] = db.tolist()
            if a is not None and b is not None:
                paired_new.append(da)
                paired_old.append(db)
        rows.append(row)
    return {
        "selected_epochs": len(times),
        "new_fusion_epochs": len(new) if new is not None else 0,
        "archived_fusion_epochs": len(old) if old is not None else 0,
        "matched_reference_epochs": sum(r["ecef_m"] is not None for r in refs),
        "new_all_reference": error_metrics(new_all),
        "archived_all_reference": error_metrics(old_all),
        "paired_new": error_metrics(paired_new),
        "paired_archived": error_metrics(paired_old),
        "max_trajectory_difference_m": max(trajectory_delta, default=None),
        "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("comparison", "truth", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    review_path = args.comparison / "review.json"
    output = check_new_file(
        args.output,
        inputs=[review_path, args.truth],
        protected=[args.comparison, args.truth.parent],
    )
    output.mkdir(parents=True, exist_ok=False)
    try:
        review_hash = sha(review_path)
        truth_hash = sha(args.truth)
        review = json.loads(review_path.read_text())
        if (
            review["complete"] is not True
            or review["truth_loaded"] is not False
            or review["reserved_inspected"] is not False
        ):
            raise ValueError("Require full frozen truth-free fusion comparison")
        if truth_hash != review["input_sha256"]["truth"]:
            raise ValueError("Original reference hash mismatch")
        plan_path = Path(review["input_paths"]["plan"])
        if sha(plan_path) != review["input_sha256"]["plan"]:
            raise ValueError("Original plan changed")
        plan = json.loads(plan_path.read_text())
        for path, digest in review["bound_original_and_bootstrap_artifacts"].items():
            if sha(Path(path)) != digest:
                raise ValueError("Bound original/bootstrap artifact changed")
        for name, digest in review["artifact_sha256"].items():
            path = (args.comparison / name).resolve()
            if not path.is_relative_to(args.comparison.resolve()) or sha(path) != digest:
                raise ValueError("Controlled comparison artifact changed")
        for case in review["cases"]:
            for artifact in case["graphs"]:
                path = (args.comparison / artifact["path"]).resolve()
                if (
                    not path.is_relative_to(args.comparison.resolve())
                    or sha(path) != artifact["sha256"]
                ):
                    raise ValueError("Controlled graph hash mismatch")
            if case["graphs"]:
                prep = (args.comparison / case["graphs"][0]["path"]).parent / "preparation.json"
                if sha(prep) != case["preparation_sha256"]:
                    raise ValueError("Controlled preparation hash mismatch")
        # All configurations/graphs are frozen and verified before reference loading.
        truth = load_ground_truth(args.truth)
        old_graphs = {}
        frames = {}
        references = {}
        times_by_window = {}
        for window in plan["selected"]:
            identity = window["id"]
            times = np.arange(len(window["source_indices"])) + window["start_gps_s"]
            times_by_window[identity] = times.tolist()
            references[identity] = interpolate_reference(truth, times, max_gap_s=1.1)
            path = args.comparison / (identity + "-control.json")
            if path.exists():
                control = json.loads(path.read_text())
                old_graphs[identity] = json.loads(
                    Path(control["original_artifacts"]["graph"]).read_text()
                )
                frames[identity] = np.asarray(control["frame"]["enu_to_ecef"])
        fallback = next(iter(frames.values()), None)
        results = []
        for case in review["cases"]:
            identity = case["window"]
            old = old_graphs.get(identity)
            graph = None
            if case["graphs"] and case["status"] in (
                "optimized",
                "iteration_limit",
                "repeat_mismatch",
            ):
                for artifact in case["graphs"]:
                    path = (args.comparison / artifact["path"]).resolve()
                    if (
                        not path.is_relative_to(args.comparison.resolve())
                        or sha(path) != artifact["sha256"]
                    ):
                        raise ValueError("Controlled graph hash mismatch")
                graph = json.loads((args.comparison / case["graphs"][0]["path"]).read_text())
            comparison = compare_positions(
                graph["epochs"] if graph else None,
                old["epochs"] if old else None,
                references[identity],
                frames.get(identity, fallback),
                times_by_window[identity],
            )
            results.append(
                {
                    **case,
                    "comparison": comparison,
                    "archived_final_cost": old["final_cost"] if old else None,
                    "common_objective_cost_difference": graph["final_cost"] - old["final_cost"]
                    if graph and old and case["arm"] == "warm_start_only"
                    else None,
                }
            )
        dump(output / "cases.json", results)
        groups = []
        sigmas = sorted({c["motion_sigma_m"] for c in results})
        for arm in ARMS:
            for sigma in sigmas:
                selected = [c for c in results if c["arm"] == arm and c["motion_sigma_m"] == sigma]
                common = [
                    r
                    for c in selected
                    for r in c["comparison"]["rows"]
                    if r["new_discrepancy_enu_m"] is not None
                    and r["archived_discrepancy_enu_m"] is not None
                ]
                groups.append(
                    {
                        "arm": arm,
                        "motion_sigma_m": sigma,
                        "status_counts": dict(Counter(c["status"] for c in selected)),
                        "selected_epochs": sum(
                            c["comparison"]["selected_epochs"] for c in selected
                        ),
                        "new_fusion_epochs": sum(
                            c["comparison"]["new_fusion_epochs"] for c in selected
                        ),
                        "paired_new": error_metrics([r["new_discrepancy_enu_m"] for r in common]),
                        "paired_archived": error_metrics(
                            [r["archived_discrepancy_enu_m"] for r in common]
                        ),
                        "max_archived_trajectory_difference_m": max(
                            (
                                c["comparison"]["max_trajectory_difference_m"]
                                for c in selected
                                if c["comparison"]["max_trajectory_difference_m"] is not None
                            ),
                            default=None,
                        ),
                    }
                )
        if sha(review_path) != review_hash or sha(args.truth) != truth_hash:
            raise ValueError("Post-fit comparison inputs changed")
        compact = []
        for c in results:
            compact.append({k: v for k, v in c.items() if k not in ("comparison", "graphs")})
            compact[-1]["comparison"] = {k: v for k, v in c["comparison"].items() if k != "rows"}
        dump(
            output / "review.json",
            {
                "complete": True,
                "truth_used_for_fitting": False,
                "fit_recomputed": False,
                "reserved_scored": False,
                "case_selected": False,
                "accepted_real_baseline": False,
                "comparison_review_sha256": review_hash,
                "truth_sha256": truth_hash,
                "source_sha256": source_hashes(),
                "cases_sha256": sha(output / "cases.json"),
                "groups": groups,
                "cases": compact,
                "reference_policy": "Fixed 1.1 s interpolation limit from original diagnostic. All Q retained. Antenna versus raw exported reference point and reference uncertainty unresolved. Warm arm keeps objective fixed; recentered arm changes prior means, so cross-arm final costs do not share an objective. All sensitivities/failures retained; no case selection.",
            },
        )
        print(json.dumps({"complete": True, "cases": len(results), "fit_recomputed": False}))
    except Exception as error:
        dump(
            output / "failure.json",
            {"complete": False, "error_type": type(error).__name__, "error": str(error)},
        )
        raise


if __name__ == "__main__":
    main()
