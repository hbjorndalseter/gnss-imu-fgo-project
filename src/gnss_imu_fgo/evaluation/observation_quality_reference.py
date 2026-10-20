"""Post-fit paired evaluation of all classical observation-quality policies."""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.evaluation.fused import error_metrics, interpolate_reference
from gnss_imu_fgo.evaluation.fusion_seed_comparison import dump
from gnss_imu_fgo.evaluation.fusion_seed_reference import compare_positions
from gnss_imu_fgo.io.medium import load_ground_truth
from gnss_imu_fgo.io.output import check_new_file
from gnss_imu_fgo.workflow import source_hashes


def bound_file(root, relative, expected):
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or sha(path) != expected:
        raise ValueError("Quality artifact hash/path mismatch")
    return path


def load_case_artifacts(root, case):
    """Verify partial failed attempts without requiring unwritten final products."""
    loaded = []
    for artifact in case["graphs"]:
        path = bound_file(root, artifact["path"], artifact["sha256"])
        loaded.append(json.loads(path.read_text()))
    directory = (
        Path(case["graphs"][0]["path"]).parent
        if case["graphs"]
        else Path(case["window"] + "-" + case["case"])
    )
    if "weights_sha256" not in case:
        if loaded:
            raise ValueError("Controlled graph has no bound weights")
        return loaded, None
    path = bound_file(root, directory / "weights.json", case["weights_sha256"])
    weights = json.loads(path.read_text())
    if "residual_quality_sha256" in case:
        bound_file(root, directory / "residual-quality.json", case["residual_quality_sha256"])
    return loaded, weights


def summarize_groups(results, policies):
    groups = []
    for policy in policies:
        cases = [c for c in results if c["case"] == policy["name"]]

        def paired(cases):
            return [
                r
                for c in cases
                for r in c["comparison"]["rows"]
                if r["new_discrepancy_enu_m"] is not None
                and r["archived_discrepancy_enu_m"] is not None
            ]

        common = paired(cases)
        converged = paired([c for c in cases if c["status"] == "optimized"])
        groups.append(
            {
                "case": policy["name"],
                "weighting": policy["weighting"],
                "loss": policy["loss"],
                "status_counts": dict(Counter(c["status"] for c in cases)),
                "selected_epochs": sum(c["selected_epochs"] for c in cases),
                "fusion_epochs": sum(c["comparison"]["new_fusion_epochs"] for c in cases),
                "converged_fusion_epochs": sum(
                    c["comparison"]["new_fusion_epochs"]
                    for c in cases
                    if c["status"] == "optimized"
                ),
                "paired_policy": error_metrics([r["new_discrepancy_enu_m"] for r in common]),
                "paired_uniform_l2": error_metrics(
                    [r["archived_discrepancy_enu_m"] for r in common]
                ),
                "converged_paired_policy": error_metrics(
                    [r["new_discrepancy_enu_m"] for r in converged]
                ),
                "converged_paired_uniform_l2": error_metrics(
                    [r["archived_discrepancy_enu_m"] for r in converged]
                ),
                "huber_downweighted": sum(
                    c.get("residual_quality", {}).get("huber_downweighted", 0) for c in cases
                ),
            }
        )
    return groups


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
        review_hash, truth_hash = sha(review_path), sha(args.truth)
        review = json.loads(review_path.read_text())
        if (
            review["complete"] is not True
            or review["truth_loaded"] is not False
            or review["reserved_inspected"] is not False
            or truth_hash != review["input_sha256"]["truth"]
        ):
            raise ValueError("Require frozen truth-free quality fits and original reference")
        for path, digest in review["bound_inputs"].items():
            if sha(Path(path)) != digest:
                raise ValueError("Bound quality input changed")
        for relative, digest in review["artifact_sha256"].items():
            bound_file(args.comparison, relative, digest)
        graphs = {}
        frames = {}
        for case in review["cases"]:
            if not case["graphs"]:
                continue
            loaded, weights = load_case_artifacts(args.comparison, case)
            frames[case["window"]] = np.asarray(
                weights["fixed_nonquality_controls"]["controls"]["frame"]["enu_to_ecef"]
            )
            if case["status"] in ("optimized", "iteration_limit", "repeat_mismatch"):
                graphs[(case["window"], case["case"])] = loaded[0]
        control_path = Path(review["input_paths"]["control_review"])
        if sha(control_path) != review["input_sha256"]["control_review"]:
            raise ValueError("Control review changed")
        control = json.loads(control_path.read_text())
        plan_path = Path(control["input_paths"]["plan"])
        if sha(plan_path) != control["input_sha256"]["plan"]:
            raise ValueError("Original plan changed")
        plan = json.loads(plan_path.read_text())
        # Fitting/configuration/all artifacts are frozen and verified before parsing truth.
        truth = load_ground_truth(args.truth)
        refs = {}
        times = {}
        for window in plan["selected"]:
            t = np.arange(len(window["source_indices"])) + window["start_gps_s"]
            times[window["id"]] = t.tolist()
            refs[window["id"]] = interpolate_reference(truth, t, max_gap_s=1.1)
        results = []
        for case in review["cases"]:
            identity = case["window"]
            graph = graphs.get((identity, case["case"]))
            baseline = graphs.get((identity, "uniform_l2"))
            comparison = compare_positions(
                graph["epochs"] if graph else None,
                baseline["epochs"] if baseline else None,
                refs[identity],
                frames.get(identity),
                times[identity],
            )
            results.append({**case, "comparison": comparison})
        dump(output / "cases.json", results)
        groups = summarize_groups(results, review["policy"]["cases"])
        if sha(review_path) != review_hash or sha(args.truth) != truth_hash:
            raise ValueError("Reference inputs changed")
        compact = []
        for case in results:
            compact.append({k: v for k, v in case.items() if k not in ("comparison", "graphs")})
            compact[-1]["comparison"] = {k: v for k, v in case["comparison"].items() if k != "rows"}
        dump(
            output / "review.json",
            {
                "complete": True,
                "truth_used_for_fitting": False,
                "fit_recomputed": False,
                "reserved_scored": False,
                "case_selected": False,
                "accepted_real_baseline": False,
                "fit_review_sha256": review_hash,
                "truth_sha256": truth_hash,
                "source_sha256": source_hashes(),
                "cases_sha256": sha(output / "cases.json"),
                "groups": groups,
                "cases": compact,
                "reference_policy": "Paired support versus reused uniform/L2 trajectory, all Q retained, original 1.1 s interpolation limit. Antenna/export point and reference uncertainty unresolved. All declared policies/failures reported; no reference tuning or case selection. Robust local marginals are not calibrated uncertainty; standardized postfit residuals are not innovations.",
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
