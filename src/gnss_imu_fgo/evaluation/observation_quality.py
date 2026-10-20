"""Frozen classical variance × robust-loss fusion comparison; no truth fitting."""

import argparse
import json
import sys
import time
from collections import Counter
from dataclasses import replace
from pathlib import Path

import gtsam
import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.estimation.fusion import Epoch, Seed, solve_batch
from gnss_imu_fgo.evaluation.fusion_seed_comparison import (
    controls_metadata,
    dump,
    reconstruct_control,
    stable_hash,
)
from gnss_imu_fgo.gnss.code_measurement import evaluate_code
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.gnss.quality import code_variance, huber_influence_weight
from gnss_imu_fgo.io.imu import xsens_stream
from gnss_imu_fgo.io.medium import load_xsens
from gnss_imu_fgo.io.output import check_new_file
from gnss_imu_fgo.workflow import source_hashes


def validate_policy(policy):
    expected = {
        (weight, loss) for weight in ("uniform", "elevation", "cn0") for loss in ("l2", "huber")
    }
    actual = {(c["weighting"], c["loss"]) for c in policy["cases"]}
    if (
        policy["classification"] != "development_classical_quality_baselines"
        or policy["accepted_real_baseline"] is not False
        or len(policy["cases"]) != 6
        or actual != expected
        or {c["name"] for c in policy["cases"]} != {w + "_" + l for w, l in expected}
        or any(c["name"] != c["weighting"] + "_" + c["loss"] for c in policy["cases"])
        or not np.isfinite(policy["huber_k_standardized"])
        or policy["huber_k_standardized"] <= 0
    ):
        raise ValueError("Require complete fixed classical weighting/loss factorial")


def seed_from_json(row):
    matrix = np.asarray(row["pose"])
    bias = np.asarray(row["bias"])
    return Seed(
        gtsam.Pose3(gtsam.Rot3(matrix[:3, :3]), matrix[:3, 3]),
        np.asarray(row["velocity_enu_mps"]),
        gtsam.imuBias.ConstantBias(bias[:3], bias[3:]),
        float(row["clock_m"]),
    )


def freeze_variances(epochs, original_initialization, support, policy, weighting):
    maps = []
    details = []
    for epoch, initial, ids in zip(epochs, original_initialization, support, strict=True):
        if not initial["converged"]:
            raise ValueError("Original quality-freezing position unavailable")
        position = initial["antenna_ecef_m"]
        records = list(epoch.records_at(position))
        by_id = {r.satellite: r for r in records}
        if len(by_id) != len(records):
            raise ValueError("Duplicate quality input satellite")
        weights = {}
        for satellite in ids:
            if satellite not in by_id:
                raise ValueError("Controlled quality satellite disappeared")
            record = by_id[satellite]
            result = evaluate_code(record, position, initial["clock_m"])
            if not result.usable:
                raise ValueError("Controlled quality input invalid: " + result.reason)
            weights[satellite] = code_variance(
                record,
                weighting,
                base_variance_m2=policy["base_variance_m2"],
                cn0_reference_dbhz=policy["cn0_reference_dbhz"],
                cn0_multiplier_bounds=policy["cn0_variance_multiplier_bounds"],
            )
        maps.append({sat: value["variance_m2"] for sat, value in weights.items()})
        details.append(
            {"gps_s": epoch.gps_s, "freezing_antenna_ecef_m": position, "satellites": weights}
        )
    return tuple(maps), details


def residual_quality(graph, variances, huber_k):
    rows = []
    for epoch, weights in zip(graph["epochs"], variances, strict=True):
        if set(epoch["code_residuals_m"]) != set(weights):
            raise ValueError("Final quality support mismatch")
        values = {}
        for sat, residual in epoch["code_residuals_m"].items():
            normalized = residual / np.sqrt(weights[sat])
            values[sat] = {
                "residual_m": residual,
                "variance_m2": weights[sat],
                "standardized_postfit_residual": float(normalized),
                "huber_influence_weight": huber_influence_weight(normalized, huber_k)
                if huber_k
                else 1.0,
            }
        rows.append({"gps_s": epoch["gps_s"], "satellites": values})
    flat = [v for row in rows for v in row["satellites"].values()]
    return rows, {
        "measurements": len(flat),
        "huber_downweighted": sum(v["huber_influence_weight"] < 1 for v in flat),
        "minimum_huber_weight": min((v["huber_influence_weight"] for v in flat), default=None),
        "max_absolute_standardized_postfit_residual": max(
            (abs(v["standardized_postfit_residual"]) for v in flat), default=None
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("control-comparison", "component", "raw", "config", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    files = {
        "control_review": args.control_comparison / "review.json",
        "config": args.config,
        "observations": args.raw / "gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs",
        "navigation": args.raw / "gnss/BRDM00DLR_S_20211370000_01D_MN.rnx",
        "imu": args.raw / "imu/xsense_imu_medium_urban1_update.txt",
        "truth": args.raw / "ground_truth/UrbanNav_TST_GT_raw.txt",
    }
    output = check_new_file(
        args.output,
        inputs=files.values(),
        protected=[args.control_comparison, args.component, args.raw],
    )
    output.mkdir(parents=True, exist_ok=False)
    outcomes = []
    run_context = {}
    try:
        hashes = {k: sha(p) for k, p in files.items()}
        bound_inputs = {}
        control = json.loads(files["control_review"].read_text())
        policy = json.loads(args.config.read_text())
        run_context = {
            "policy": policy,
            "input_sha256": hashes,
            "command": sys.argv,
            "source_sha256": source_hashes(),
        }
        dump(output / "protocol.json", {"complete": False, **run_context})
        validate_policy(policy)
        if (
            control["complete"] is not True
            or control["truth_loaded"] is not False
            or control["reserved_inspected"] is not False
        ):
            raise ValueError("Require complete truth-free controlled comparison")
        if any(
            control["input_sha256"][k] != hashes[k]
            for k in ("observations", "navigation", "imu", "truth")
        ):
            raise ValueError("Original input hashes changed")
        sources = source_hashes()
        for module in ("gnss/provider.py", "gnss/load.py", "gnss/code_measurement.py", "io/imu.py"):
            if sources[module] != control["source_sha256"][module]:
                raise ValueError("Original measurement/slicing implementation changed")
        for name, digest in control["artifact_sha256"].items():
            path = (args.control_comparison / name).resolve()
            if not path.is_relative_to(args.control_comparison.resolve()) or sha(path) != digest:
                raise ValueError("Controlled artifact hash mismatch")
            bound_inputs[str(path)] = digest
        for name, digest in control["bound_original_and_bootstrap_artifacts"].items():
            if sha(Path(name)) != digest:
                raise ValueError("Bound historical input changed")
            bound_inputs[name] = digest
        plan_path = Path(control["input_paths"]["plan"])
        if sha(plan_path) != control["input_sha256"]["plan"]:
            raise ValueError("Frozen plan changed")
        bound_inputs[str(plan_path)] = sha(plan_path)
        plan = json.loads(plan_path.read_text())
        provider, decoder = load_gps(
            args.component,
            files["observations"],
            files["navigation"],
            max_epochs=max(i for w in plan["selected"] for i in w["source_indices"]) + 1,
        )
        imu_stream = xsens_stream(load_xsens(files["imu"]))
        outcomes = []
        artifacts = {}
        for window in plan["selected"]:
            identity = window["id"]
            indices = window["source_indices"]
            if (
                not identity.startswith("window_")
                or not identity[7:].isdigit()
                or len(identity) != 11
            ):
                raise ValueError("Unsafe window identity")
            times = [provider.absolute(decoder.obslist[i].t) for i in indices]
            if not np.allclose(
                times, np.arange(len(indices)) + window["start_gps_s"], atol=1e-6, rtol=0
            ):
                raise ValueError("Frozen window time mismatch")
            matches = [
                c
                for c in control["cases"]
                if c["window"] == identity
                and c["arm"] == "warm_start_only"
                and c["motion_sigma_m"] == 1.0
            ]
            if len(matches) != 1:
                raise ValueError("Missing unique fixed-control seed case")
            baseline = matches[0]
            if baseline["status"] != "optimized":
                for case in policy["cases"]:
                    outcomes.append(
                        {
                            "window": identity,
                            "case": case["name"],
                            "status": "original_geometry_failed",
                            "reason": baseline.get("reason", baseline["status"]),
                            "source_indices": indices,
                            "selected_epochs": len(indices),
                            "graphs": [],
                        }
                    )
                continue
            original_control_path = args.control_comparison / (identity + "-control.json")
            original_control = json.loads(original_control_path.read_text())
            original_paths = {k: Path(v) for k, v in original_control["original_artifacts"].items()}
            summary, preparation, archived = (
                json.loads(original_paths[k].read_text())
                for k in ("summary", "preparation", "graph")
            )
            frame, settings, slices, _rotations, controls = reconstruct_control(
                preparation, archived, summary["config"], imu_stream, times
            )
            if settings.code_variance_m2 != policy["base_variance_m2"]:
                raise ValueError("Base variance differs from frozen original diagnostic")
            source_graph_paths = []
            for artifact in baseline["graphs"]:
                path = (args.control_comparison / artifact["path"]).resolve()
                if (
                    not path.is_relative_to(args.control_comparison.resolve())
                    or sha(path) != artifact["sha256"]
                ):
                    raise ValueError("Bound uniform baseline graph changed")
                bound_inputs[str(path)] = artifact["sha256"]
                source_graph_paths.append(path)
            if (
                len(source_graph_paths) != 2
                or source_graph_paths[0].read_bytes() != source_graph_paths[1].read_bytes()
            ):
                raise ValueError("Require original uniform baseline exact repeat equality")
            seed_path = source_graph_paths[0].parent / "preparation.json"
            if sha(seed_path) != baseline["preparation_sha256"]:
                raise ValueError("Fixed seed preparation changed")
            bound_inputs[str(seed_path)] = sha(seed_path)
            seed_data = json.loads(seed_path.read_text())
            if controls_metadata(controls, frame, settings) != seed_data["controls"]:
                raise ValueError("Original graph controls differ from seed comparison")
            seeds = [seed_from_json(r) for r in seed_data["seeds"]]
            if len(seeds) != len(times):
                raise ValueError("Fixed initial state coverage changed")
            epochs = [
                Epoch(t, lambda p, obs=decoder.obslist[index]: provider.records(obs, p))
                for t, index in zip(times, indices, strict=True)
            ]
            fixed_metadata = {
                "controls": controls_metadata(controls, frame, settings),
                "seeds": seed_data["seeds"],
                "times": times,
                "raw_inputs": {k: hashes[k] for k in ("observations", "navigation", "imu")},
            }
            fixed_sha = stable_hash(fixed_metadata)
            for case in policy["cases"]:
                name = identity + "-" + case["name"]
                directory = output / name
                directory.mkdir()
                record = {
                    "window": identity,
                    "case": case["name"],
                    "weighting": case["weighting"],
                    "loss": case["loss"],
                    "source_indices": indices,
                    "selected_epochs": len(indices),
                    "graphs": [],
                    "fixed_nonquality_controls_sha256": fixed_sha,
                    "status": "started",
                }
                try:
                    variances, weights = freeze_variances(
                        epochs,
                        preparation["initialization"],
                        controls.admitted_satellites,
                        policy,
                        case["weighting"],
                    )
                    huber = policy["huber_k_standardized"] if case["loss"] == "huber" else None
                    active = replace(controls, code_variances_m2=variances, huber_k=huber)
                    dump(
                        directory / "weights.json",
                        {
                            "weighting": case["weighting"],
                            "loss": case["loss"],
                            "huber_k_standardized": huber,
                            "epochs": weights,
                            "fixed_nonquality_controls": fixed_metadata,
                        },
                    )
                    record["weights_sha256"] = sha(directory / "weights.json")
                    record["weight_fallbacks"] = dict(
                        Counter(
                            v["fallback"]
                            for e in weights
                            for v in e["satellites"].values()
                            if v["fallback"]
                        )
                    )
                    record["clipped_variances"] = sum(
                        v["clipped"] for e in weights for v in e["satellites"].values()
                    )
                    graphs = []
                    runtime = []
                    for repeat in range(2):
                        path = directory / f"graph-{repeat + 1}.json"
                        if case["name"] == "uniform_l2":
                            with path.open("xb") as copy_output:
                                copy_output.write(source_graph_paths[repeat].read_bytes())
                            graph = json.loads(path.read_text())
                            runtime.append(0.0)
                            record["execution"] = "reused_bound_identical_uniform_baseline"
                        else:
                            started = time.perf_counter()
                            graph = solve_batch(
                                epochs,
                                [s.samples for s in slices],
                                seeds,
                                frame,
                                settings,
                                seed_provenance="Fixed original objective priors/support; fixed staged warm start; classical "
                                + case["name"],
                                controls=active,
                            )
                            runtime.append(time.perf_counter() - started)
                            dump(path, graph)
                            record["execution"] = "new_fusion"
                        if graph["factors"] != archived["factors"] or any(
                            set(r["admitted_satellites"]) != set(s)
                            for r, s in zip(
                                graph["epochs"], controls.admitted_satellites, strict=True
                            )
                        ):
                            raise ValueError("Factor/support change outside declared noise policy")
                        graphs.append(graph)
                        record["graphs"].append(
                            {"path": str(path.relative_to(output)), "sha256": sha(path)}
                        )
                    record.update(
                        status="iteration_limit"
                        if any(g["iteration_limit_reached"] for g in graphs)
                        else "optimized",
                        repeat_identical=graphs[0] == graphs[1],
                        initial_cost=graphs[0]["initial_cost"],
                        final_cost=graphs[0]["final_cost"],
                        iterations=graphs[0]["iterations"],
                        fusion_epochs=len(graphs[0]["epochs"]),
                        runtime_s=runtime,
                    )
                    if not record["repeat_identical"]:
                        record["status"] = "repeat_mismatch"
                    residuals, statistics = residual_quality(graphs[0], variances, huber)
                    dump(
                        directory / "residual-quality.json",
                        {
                            "epochs": residuals,
                            "summary": statistics,
                            "limits": "Post-fit standardized residuals and Huber influence, not innovations, NIS or independent NLOS labels.",
                        },
                    )
                    record["residual_quality"] = statistics
                    record["residual_quality_sha256"] = sha(directory / "residual-quality.json")
                except Exception as error:  # noqa: BLE001 - retain every policy attempt
                    record.update(
                        status="failed", error_type=type(error).__name__, error=str(error)
                    )
                dump(directory / "result.json", record)
                artifacts[str((directory / "result.json").relative_to(output))] = sha(
                    directory / "result.json"
                )
                outcomes.append(record)
                print(
                    json.dumps({k: record.get(k) for k in ("window", "case", "status", "error")}),
                    flush=True,
                )
        if hashes != {k: sha(p) for k, p in files.items()} or any(
            sha(Path(p)) != h for p, h in bound_inputs.items()
        ):
            raise ValueError("Quality comparison inputs changed")
        dump(
            output / "review.json",
            {
                "complete": True,
                "classification": "development_classical_quality_baselines",
                "accepted_real_baseline": False,
                "truth_loaded": False,
                "truth_hashed_only": True,
                "reserved_inspected": False,
                "runtime_default_changed": False,
                "case_selected": False,
                "input_files_unchanged": True,
                "input_paths": {k: str(p.resolve()) for k, p in files.items()},
                "input_sha256": hashes,
                "source_sha256": sources,
                "bound_inputs": bound_inputs,
                "policy": policy,
                "command": sys.argv,
                "cases": outcomes,
                "artifact_sha256": artifacts,
                "status_counts": dict(Counter(c["status"] for c in outcomes)),
                "limits": "Classical declared engineering weights and robust loss only. Original support, priors, initial states and IMU fixed. Uniform L2 reuses bound prior repeat outputs. No calibrated measurement covariance, adaptive/learned weights, hard rejection, new geometry recovery or reference-based tuning.",
            },
        )
    except Exception as error:
        dump(
            output / "failure.json",
            {
                "complete": False,
                "error_type": type(error).__name__,
                "error": str(error),
                "protocol": run_context,
                "completed_cases": outcomes,
            },
        )
        raise


if __name__ == "__main__":
    main()
