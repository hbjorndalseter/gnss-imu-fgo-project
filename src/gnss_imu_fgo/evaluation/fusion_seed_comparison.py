"""Controlled bootstrap warm starts versus recentered priors; no truth fitting."""

import argparse
import json
import platform
import re
import sys
import time
from dataclasses import asdict
from itertools import pairwise
from pathlib import Path

import gtsam
import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.estimation.fusion import (
    Epoch,
    Frame,
    GraphControls,
    Seed,
    Settings,
    preintegrate,
    solve_batch,
)
from gnss_imu_fgo.evaluation.selection_impact import verify_plan
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.io.imu import xsens_stream
from gnss_imu_fgo.io.medium import load_xsens
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.workflow import source_hashes

ARMS = ("warm_start_only", "recenter_first_prior")


def dump(path, value):
    write_new_text(path, json.dumps(value, indent=2, allow_nan=False) + "\n")


def stable_hash(value):
    import hashlib

    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def json_settings(settings):
    return {k: v.tolist() if isinstance(v, np.ndarray) else v for k, v in asdict(settings).items()}


def pinned_artifact(audit, path, suffix):
    matches = [value for name, value in audit["artifact_sha256"].items() if name.endswith(suffix)]
    if len(matches) != 1 or sha(path) != matches[0]:
        raise ValueError("Original audit artifact binding mismatch: " + suffix)
    return matches[0]


def reconstruct_control(preparation, archived_graph, config, stream, times):
    """Reconstruct original priors and IMU attitude seeds without a GNSS rerun."""
    settings = Settings(**config["settings"])
    case = config["cases"]["base"]
    if case["noise_density_scale"] != 1.0 or np.any(case["lever_imu_to_antenna_body_m"]):
        raise ValueError("This experiment freezes original diagnostic/base zero-lever policy")
    frame = Frame(
        np.asarray(preparation["origin_ecef_m"]),
        np.asarray(preparation["enu_to_ecef"]),
        np.asarray(case["lever_imu_to_antenna_body_m"]),
    )
    old = preparation["initialization"]
    if (
        len(old) != len(times)
        or len(archived_graph["epochs"]) != len(times)
        or not old[0]["converged"]
    ):
        raise ValueError("Original preparation/graph coverage mismatch")
    if not np.allclose([r["gps_s"] for r in archived_graph["epochs"]], times, atol=1e-6, rtol=0):
        raise ValueError("Original graph times differ from frozen plan")
    bias_vector = np.asarray(config["initialization"]["bias_accel_gyro"], dtype=float)
    bias = gtsam.imuBias.ConstantBias(bias_vector[:3], bias_vector[3:])
    rotation = gtsam.Rot3(np.asarray(preparation["seed_rotation_enu_body"]))
    position = frame.enu_to_ecef.T @ (np.asarray(old[0]["antenna_ecef_m"]) - frame.origin_ecef_m)
    prior = Seed(
        gtsam.Pose3(rotation, position),
        np.asarray(preparation["seed_velocity_enu_mps"]),
        bias,
        old[0]["clock_m"],
    )
    slices = [stream.slice(a, b, max_gap_s=settings.max_imu_dt_s) for a, b in pairwise(times)]
    if [len(s.samples) for s in slices] != preparation["imu_pieces"]:
        raise ValueError("Original/current IMU slice counts differ")
    rotations = [rotation]
    for interval in slices:
        pim = preintegrate(
            interval.samples, interval.end_gps_s - interval.start_gps_s, bias, settings
        )
        predicted = pim.predict(
            gtsam.NavState(gtsam.Pose3(rotations[-1], np.zeros(3)), np.zeros(3)), bias
        )
        rotations.append(predicted.attitude())
    support = tuple(
        tuple(row.get("admitted_satellites", row["code_residuals_m"].keys()))
        for row in archived_graph["epochs"]
    )
    if any(
        set(ids) != set(row["code_residuals_m"])
        for ids, row in zip(support, archived_graph["epochs"], strict=True)
    ):
        raise ValueError("Original graph support/residual mismatch")
    controls = GraphControls(prior, support, tuple(bias for _ in slices))
    return frame, settings, slices, rotations, controls


def replacement_seeds(states, rotations, controls, frame):
    states = np.asarray(states, dtype=float)
    if states.shape != (len(rotations), 8) or not np.isfinite(states).all():
        raise ValueError("Bootstrap state coverage/values invalid")
    return [
        Seed(
            gtsam.Pose3(rotation, frame.enu_to_ecef.T @ (state[:3] - frame.origin_ecef_m)),
            frame.enu_to_ecef.T @ state[3:6],
            controls.prior_seed.bias,
            float(state[6]),
        )
        for state, rotation in zip(states, rotations, strict=True)
    ]


def controls_metadata(controls, frame, settings):
    return {
        "prior_pose": controls.prior_seed.pose.matrix().tolist(),
        "prior_velocity_enu_mps": controls.prior_seed.velocity_enu_mps.tolist(),
        "prior_bias_accel_gyro": controls.prior_seed.bias.vector().tolist(),
        "admitted_satellites": [list(s) for s in controls.admitted_satellites],
        "integration_biases": [b.vector().tolist() for b in controls.integration_biases],
        "frame": {
            "origin_ecef_m": frame.origin_ecef_m.tolist(),
            "enu_to_ecef": frame.enu_to_ecef.tolist(),
            "lever_imu_to_antenna_body_m": frame.lever_imu_to_antenna_body_m.tolist(),
        },
        "settings": json_settings(settings),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("workflow", "audit", "bootstrap", "component", "raw", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    files = {
        "plan": args.workflow / "plan/plan.json",
        "batch": args.workflow / "batch/batch.json",
        "audit_review": args.audit / "review.json",
        "bootstrap_review": args.bootstrap / "review.json",
        "observations": args.raw / "gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs",
        "navigation": args.raw / "gnss/BRDM00DLR_S_20211370000_01D_MN.rnx",
        "imu": args.raw / "imu/xsense_imu_medium_urban1_update.txt",
        "truth": args.raw / "ground_truth/UrbanNav_TST_GT_raw.txt",
    }
    output = check_new_file(
        args.output,
        inputs=files.values(),
        protected=[args.workflow, args.audit, args.bootstrap, args.component, args.raw],
    )
    output.mkdir(parents=True, exist_ok=False)
    try:
        hashes = {k: sha(p) for k, p in files.items()}
        plan, batch, audit, bootstrap = (
            json.loads(files[k].read_text())
            for k in ("plan", "batch", "audit_review", "bootstrap_review")
        )
        sources = source_hashes()
        windows = verify_plan(
            plan,
            batch,
            hashes["plan"],
            {k: hashes[k] for k in ("observations", "navigation")},
            sources,
        )
        if (
            not audit["complete"]
            or audit["reserved_scored"] is not False
            or any(
                audit["input_sha256"][k] != hashes[k] or plan["input_sha256"][k] != hashes[k]
                for k in ("observations", "navigation", "imu", "truth")
            )
        ):
            raise ValueError("Original audit/raw input mismatch")
        pinned_artifact(audit, files["plan"], "/plan/plan.json")
        pinned_artifact(audit, files["batch"], "/batch/batch.json")
        if (
            not bootstrap["complete"]
            or bootstrap["truth_used"] is not False
            or bootstrap["runtime_seed_changed"] is not False
            or bootstrap["input_sha256"]["plan"] != hashes["plan"]
            or any(
                bootstrap["input_sha256"][k] != hashes[k] for k in ("observations", "navigation")
            )
        ):
            raise ValueError("Require complete truth-free bootstrap on original selection")
        for module in (
            "estimation/bootstrap.py",
            "gnss/provider.py",
            "gnss/load.py",
            "gnss/code_measurement.py",
        ):
            if bootstrap["source_sha256"][module] != sources[module]:
                raise ValueError("Bootstrap measurement/solver sources changed")
        if any(re.fullmatch(r"window_[0-9]{4}", w["id"]) is None for w in windows):
            raise ValueError("Unsafe window identity")
        if args.smoke:
            windows = windows[:1]
        provider, decoder = load_gps(
            args.component,
            files["observations"],
            files["navigation"],
            max_epochs=max(i for w in windows for i in w["source_indices"]) + 1,
        )
        stream = xsens_stream(load_xsens(files["imu"]))
        outcomes = []
        bound_inputs = {}
        artifacts = {}
        for window in windows:
            identity = window["id"]
            indices = window["source_indices"]
            times = [provider.absolute(decoder.obslist[i].t) for i in indices]
            if not np.allclose(
                times, np.arange(len(indices)) + window["start_gps_s"], atol=1e-6, rtol=0
            ):
                raise ValueError("Decoded window time mismatch")
            bpath = args.bootstrap / (identity + ".json")
            if sha(bpath) != bootstrap["artifact_sha256"][bpath.name]:
                raise ValueError("Bootstrap window hash mismatch")
            bound_inputs[str(bpath)] = sha(bpath)
            bwindow = json.loads(bpath.read_text())
            if bwindow["source_indices"] != indices or bwindow["id"] != identity:
                raise ValueError("Bootstrap window identity/coverage mismatch")
            cases = bwindow["cases"]
            if [c["motion_sigma_m"] for c in cases] != bootstrap["policy"]["motion_sigma_m"]:
                raise ValueError("Bootstrap sensitivities changed")
            if args.smoke:
                cases = [c for c in cases if c["motion_sigma_m"] == 1.0]
            records = []
            control_data = None
            if any(c["solved"] for c in cases):
                job = args.workflow / "batch" / (identity + "_diagnostic") / "run"
                original_paths = {
                    "summary": job / "summary.json",
                    "preparation": job / "base/preparation.json",
                    "graph": job / "base/graph-1.json",
                }
                for name, path in original_paths.items():
                    suffix = (
                        "/batch/"
                        + identity
                        + "_diagnostic/run/"
                        + ("summary.json" if name == "summary" else "base/" + path.name)
                    )
                    bound_inputs[str(path)] = pinned_artifact(audit, path, suffix)
                summary, preparation, old_graph = (
                    json.loads(original_paths[k].read_text())
                    for k in ("summary", "preparation", "graph")
                )
                if (
                    summary["selected_source_indices"] != indices
                    or summary["status"] != "completed"
                ):
                    raise ValueError("Original job selection/status mismatch")
                config = summary["config"]
                if config["expected_input_sha256"] != {
                    k: hashes[k] for k in ("observations", "navigation", "imu", "truth")
                }:
                    raise ValueError("Original graph configuration raw binding mismatch")
                frame, settings, slices, rotations, original_controls = reconstruct_control(
                    preparation, old_graph, config, stream, times
                )
                if not np.array_equal(frame.origin_ecef_m, np.asarray(decoder.pos)):
                    raise ValueError("Original/current ECEF frame differs")
                control_data = {
                    "original_artifacts": {k: str(v) for k, v in original_paths.items()},
                    "original_final_cost": old_graph["final_cost"],
                    "original_factor_count": old_graph["factors"],
                    **controls_metadata(original_controls, frame, settings),
                }
                dump(output / (identity + "-control.json"), control_data)
                artifacts[identity + "-control.json"] = sha(output / (identity + "-control.json"))
            for case in cases:
                sigma = case["motion_sigma_m"]
                for arm in ARMS:
                    record = {
                        "window": identity,
                        "source_indices": indices,
                        "motion_sigma_m": sigma,
                        "arm": arm,
                        "selected_epochs": len(indices),
                        "status": "bootstrap_failed",
                        "graphs": [],
                    }
                    if not case["solved"]:
                        record["reason"] = case["reason"]
                        records.append(record)
                        continue
                    name = identity + "-motion-" + str(sigma).replace(".", "p") + "-" + arm
                    directory = output / name
                    directory.mkdir()
                    try:
                        seeds = replacement_seeds(
                            case["primary"]["states"], rotations, original_controls, frame
                        )
                        controls = (
                            original_controls
                            if arm == "warm_start_only"
                            else GraphControls(
                                seeds[0],
                                original_controls.admitted_satellites,
                                original_controls.integration_biases,
                            )
                        )
                        metadata = controls_metadata(controls, frame, settings)
                        # Include same observations/time/IMU inputs and implementation in objective binding.
                        objective = {
                            "controls": metadata,
                            "inputs": {k: hashes[k] for k in ("observations", "navigation", "imu")},
                            "times": times,
                            "model_sources": sources,
                        }
                        record["objective_sha256"] = stable_hash(objective)
                        record["prior_centres_changed"] = arm == "recenter_first_prior"
                        record["original_control_sha256"] = stable_hash(control_data)
                        dump(
                            directory / "preparation.json",
                            {
                                "controls": metadata,
                                "source_bootstrap_sigma_m": sigma,
                                "seeds": [
                                    {
                                        "pose": s.pose.matrix().tolist(),
                                        "velocity_enu_mps": s.velocity_enu_mps.tolist(),
                                        "bias": s.bias.vector().tolist(),
                                        "clock_m": s.clock_m,
                                    }
                                    for s in seeds
                                ],
                                "imu_slices": [
                                    {
                                        "start_gps_s": s.start_gps_s,
                                        "end_gps_s": s.end_gps_s,
                                        "pieces": len(s.samples),
                                        "max_source_gap_s": s.max_source_gap_s,
                                    }
                                    for s in slices
                                ],
                            },
                        )
                        record["preparation_sha256"] = sha(directory / "preparation.json")
                        epochs = [
                            Epoch(t, lambda p, obs=decoder.obslist[index]: provider.records(obs, p))
                            for t, index in zip(times, indices, strict=True)
                        ]
                        graphs = []
                        runtimes = []
                        for repeat in range(1 if args.smoke else 2):
                            start = time.perf_counter()
                            graph = solve_batch(
                                epochs,
                                [s.samples for s in slices],
                                seeds,
                                frame,
                                settings,
                                seed_provenance="Frozen GNSS bootstrap; "
                                + arm
                                + "; old AHRS/bias and IMU data retained",
                                controls=controls,
                            )
                            runtimes.append(time.perf_counter() - start)
                            if graph["factors"] != old_graph["factors"] or any(
                                set(row["admitted_satellites"]) != set(support)
                                for row, support in zip(
                                    graph["epochs"],
                                    original_controls.admitted_satellites,
                                    strict=True,
                                )
                            ):
                                raise ValueError("Controlled factor count/support mismatch")
                            path = directory / f"graph-{repeat + 1}.json"
                            dump(path, graph)
                            record["graphs"].append(
                                {"path": str(path.relative_to(output)), "sha256": sha(path)}
                            )
                            graphs.append(graph)
                        record.update(
                            status="iteration_limit"
                            if any(g["iteration_limit_reached"] for g in graphs)
                            else "optimized",
                            repeat_identical=graphs[0] == graphs[-1] if len(graphs) == 2 else None,
                            initial_cost=graphs[0]["initial_cost"],
                            final_cost=graphs[0]["final_cost"],
                            iterations=graphs[0]["iterations"],
                            fusion_epochs=len(graphs[0]["epochs"]),
                            runtime_s=runtimes,
                        )
                        if len(graphs) == 2 and not record["repeat_identical"]:
                            record["status"] = "repeat_mismatch"
                    except Exception as error:  # noqa: BLE001 - preserve every controlled attempt
                        record.update(
                            status="failed", error_type=type(error).__name__, error=str(error)
                        )
                    dump(directory / "result.json", record)
                    artifacts[str((directory / "result.json").relative_to(output))] = sha(
                        directory / "result.json"
                    )
                    records.append(record)
                    print(
                        json.dumps(
                            {
                                k: record.get(k)
                                for k in (
                                    "window",
                                    "motion_sigma_m",
                                    "arm",
                                    "status",
                                    "final_cost",
                                    "error",
                                )
                            }
                        ),
                        flush=True,
                    )
            outcomes.extend(records)
        for window in windows:
            controls = [
                r["objective_sha256"]
                for r in outcomes
                if r["window"] == window["id"]
                and r["arm"] == "warm_start_only"
                and "objective_sha256" in r
            ]
            if len(set(controls)) > 1:
                raise ValueError("Warm-start-only objectives differ across bootstrap scales")
        if hashes != {k: sha(p) for k, p in files.items()} or any(
            sha(Path(p)) != h for p, h in bound_inputs.items()
        ):
            raise ValueError("Comparison input changed")
        dump(
            output / "review.json",
            {
                "complete": not args.smoke,
                "classification": "diagnostic_seed_substitution",
                "accepted_real_baseline": False,
                "truth_loaded": False,
                "truth_hashed_only": True,
                "runtime_default_changed": False,
                "reserved_inspected": False,
                "input_files_unchanged": True,
                "input_paths": {k: str(p.resolve()) for k, p in files.items()},
                "input_sha256": hashes,
                "source_sha256": sources,
                "bound_original_and_bootstrap_artifacts": bound_inputs,
                "artifact_sha256": artifacts,
                "arms": list(ARMS),
                "repeat": 1 if args.smoke else 2,
                "cases": outcomes,
                "command": sys.argv,
                "environment": {"python": platform.python_version(), "numpy": np.__version__},
                "limits": "Original diagnostic/base settings and code support fixed. Warm arm fixes priors and preintegration biases; recentered arm explicitly changes first pose/velocity prior means. No Doppler or bootstrap motion factors added to fusion. GNSS-derived priors remain correlated; no calibrated covariance or accuracy acceptance.",
            },
        )
    except Exception as error:
        dump(
            output / "failure.json",
            {"complete": False, "error_type": type(error).__name__, "error": str(error)},
        )
        raise


if __name__ == "__main__":
    main()
