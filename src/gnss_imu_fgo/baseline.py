"""Runnable, explicitly qualified Medium real-data fusion diagnostic.

Truth is loaded only after optimization. Published uncertain calibration is
never silently converted into runtime parameters. Outputs always say diagnostic.
"""

import argparse
import csv
import hashlib
import json
import os
import platform
import subprocess
import time
from dataclasses import replace
from importlib.metadata import version
from pathlib import Path

import gtsam
import numpy as np
import yaml
from scipy.spatial.transform import Rotation, Slerp

from gnss_imu_fgo.estimation.fusion import Epoch, Frame, Settings
from gnss_imu_fgo.estimation.initialize import initialize_position
from gnss_imu_fgo.estimation.prepare import InitialConditions, prepare_batch, solve_prepared
from gnss_imu_fgo.evaluation.fused import enu_frame, evaluate_fused
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.gnss.provider import PIN
from gnss_imu_fgo.io.imu import xsens_stream
from gnss_imu_fgo.io.medium import load_ground_truth, load_xsens


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_config(path):
    config = yaml.safe_load(path.read_text())
    if not isinstance(config, dict) or config.get("mode") != "diagnostic":
        raise ValueError(
            "Only explicit diagnostic mode is supported; no calibrated baseline claimed"
        )
    if config.get("receiver") != "ublox.f9p.splitter":
        raise ValueError("This frozen protocol requires the declared splitter receiver")
    allowed = {
        "mode",
        "receiver",
        "segment",
        "initialization",
        "settings",
        "reference",
        "assumptions",
        "cases",
        "expected_input_sha256",
    }
    if set(config) != allowed:
        raise ValueError(f"Configuration keys must be exactly {sorted(allowed)}")
    segment = config["segment"]
    if (
        not isinstance(segment["gps_week"], int)
        or segment["gps_week"] < 0
        or not 0 <= segment["start_sow"] < segment["end_sow"] < 604800
        or not isinstance(segment["expected_epochs"], int)
        or segment["expected_epochs"] < 2
        or not str(segment["purpose"]).strip()
    ):
        raise ValueError("Invalid frozen segment")
    settings = Settings(**config["settings"])
    initialization = config["initialization"]
    if initialization["attitude"] != "xsens_ahrs_seed_only":
        raise ValueError("Unsupported attitude policy")
    for name in ("attitude_source", "velocity_source", "bias_source"):
        if not isinstance(initialization[name], str) or not initialization[name].strip():
            raise ValueError("Initialization provenance required")
    if not 0 < initialization["velocity_span_s"] <= segment["end_sow"] - segment["start_sow"]:
        raise ValueError("Velocity seed interval must lie inside frozen segment")
    bias = np.asarray(initialization["bias_accel_gyro"], dtype=float)
    if bias.shape != (6,) or not np.all(np.isfinite(bias)):
        raise ValueError("Six finite accel/gyro bias components required")
    reference = config["reference"]
    if (
        not str(reference["policy"]).strip()
        or not np.isfinite(reference["max_interpolation_gap_s"])
        or reference["max_interpolation_gap_s"] <= 0
    ):
        raise ValueError("Explicit reference policy and positive gap required")
    if not config["assumptions"] or any(not str(v).strip() for v in config["assumptions"].values()):
        raise ValueError("Explicit diagnostic assumptions required")
    if not config["cases"]:
        raise ValueError("At least one declared sensitivity case required")
    expected = config["expected_input_sha256"]
    if set(expected) != {"observations", "navigation", "imu", "truth"} or any(
        not isinstance(v, str) or len(v) != 64 or any(c not in "0123456789abcdef" for c in v)
        for v in expected.values()
    ):
        raise ValueError("Exact SHA-256 for all four frozen inputs required")
    for name, case in config["cases"].items():
        if set(case) != {"lever_imu_to_antenna_body_m", "lever_source", "noise_density_scale"}:
            raise ValueError("Unknown or missing sensitivity-case field")
        if not name or Path(name).name != name or name in (".", ".."):
            raise ValueError("Invalid case name")
        lever = np.asarray(case["lever_imu_to_antenna_body_m"], dtype=float)
        scale = case["noise_density_scale"]
        if (
            lever.shape != (3,)
            or not np.all(np.isfinite(lever))
            or not np.isfinite(scale)
            or scale <= 0
            or not str(case["lever_source"]).strip()
        ):
            raise ValueError("Invalid sensitivity case or missing lever provenance")
    return config, settings


def select_observations(decoder, provider, segment):
    start = segment["gps_week"] * 604800.0 + segment["start_sow"]
    end = segment["gps_week"] * 604800.0 + segment["end_sow"]
    selected = [
        (i, obs)
        for i, obs in enumerate(decoder.obslist)
        if start - 1e-6 <= provider.absolute(obs.t) <= end + 1e-6
    ]
    if len(selected) != segment["expected_epochs"]:
        raise ValueError("Frozen segment epoch count mismatch; no silent dropping or reselection")
    times = np.array([provider.absolute(obs.t) for _, obs in selected])
    if not np.allclose(times, np.linspace(start, end, len(times)), atol=1e-6, rtol=0):
        raise ValueError("Frozen segment boundaries/cadence mismatch")
    return selected


def attitude_seed(imu, stamp):
    times = imu.gps_week.to_numpy() * 604800.0 + imu.gps_sow.to_numpy()
    index = int(np.searchsorted(times, stamp))
    if index == 0 or index >= len(times):
        raise ValueError("AHRS initialization is outside interpolation support")
    quats = imu.iloc[index - 1 : index + 1][["quat_x", "quat_y", "quat_z", "quat_w"]].to_numpy()
    if not np.all(np.isfinite(quats)) or np.any(abs(np.linalg.norm(quats, axis=1) - 1.0) > 0.01):
        raise ValueError("Invalid AHRS initialization quaternion")
    return gtsam.Rot3(
        Slerp(times[index - 1 : index + 1], Rotation.from_quat(quats))([stamp]).as_matrix()[0]
    )


def prepare_case(config, settings, case, selected, provider, decoder, imu, stream):
    scale = case["noise_density_scale"]
    settings = replace(
        settings,
        accel_density=settings.accel_density * scale,
        gyro_density=settings.gyro_density * scale,
        bias_walk_density=np.asarray(settings.bias_walk_density) * scale,
    )
    frame = Frame(
        np.asarray(decoder.pos),
        enu_frame(decoder.pos),
        np.asarray(case["lever_imu_to_antenna_body_m"]),
    )
    epochs = [
        Epoch(provider.absolute(obs.t), lambda p, obs=obs: provider.records(obs, p))
        for _, obs in selected
    ]
    first = initialize_position(
        epochs[0].records_at, decoder.pos, constant_variance_m2=settings.code_variance_m2
    )
    if not first.converged:
        raise ValueError(f"Initial GNSS position failed: {first.reason}")
    target = epochs[0].gps_s + config["initialization"]["velocity_span_s"]
    later = next((e for e in epochs if abs(e.gps_s - target) <= 1e-6), None)
    if later is None:
        raise ValueError("Velocity seed endpoint must match a frozen GNSS epoch")
    last = initialize_position(
        later.records_at, first.antenna_ecef_m, constant_variance_m2=settings.code_variance_m2
    )
    if not last.converged:
        raise ValueError(f"GNSS velocity seed endpoint failed: {last.reason}")
    velocity = (
        frame.enu_to_ecef.T
        @ (np.asarray(last.antenna_ecef_m) - np.asarray(first.antenna_ecef_m))
        / (later.gps_s - epochs[0].gps_s)
    )
    bias = np.asarray(config["initialization"]["bias_accel_gyro"])
    policy = config["initialization"]
    initial = InitialConditions(
        np.asarray(first.antenna_ecef_m),
        attitude_seed(imu, epochs[0].gps_s),
        velocity,
        gtsam.imuBias.ConstantBias(bias[:3], bias[3:]),
        first.clock_m,
        policy["attitude_source"],
        policy["velocity_source"],
        policy["bias_source"],
        "RINEX header then checked GNSS initializer",
    )
    prepared = prepare_batch(epochs, stream, frame, settings, initial)
    return epochs, prepared, frame, settings


def save_products(directory, report):
    os.environ.setdefault("MPLCONFIGDIR", str((directory / "plot_cache").resolve()))
    os.environ.setdefault("XDG_CACHE_HOME", str((directory / "cache").resolve()))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    epochs = report["graph"]["epochs"]
    evaluation = report["evaluation"]
    with (directory / "trajectory.csv").open("w", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(
            [
                "gps_s",
                "imu_east_m",
                "imu_north_m",
                "imu_up_m",
                "antenna_x_m",
                "antenna_y_m",
                "antenna_z_m",
                "clock_m",
                "code_count",
            ]
        )
        for e in epochs:
            writer.writerow(
                [
                    e["gps_s"],
                    *e["imu_position_enu_m"],
                    *e["antenna_ecef_m"],
                    e["clock_m"],
                    len(e["code_residuals_m"]),
                ]
            )
    with (directory / "errors.csv").open("w", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(["gps_s", "reference_status", "quality", "east_m", "north_m", "up_m"])
        for e in evaluation["rows"]:
            writer.writerow(
                [
                    e["gps_s"],
                    e["reference_status"],
                    e["quality"],
                    *(e["fused_error_enu_m"] or [None] * 3),
                ]
            )
    positions = np.array([e["imu_position_enu_m"] for e in epochs])
    stamps = np.array([e["gps_s"] for e in epochs]) - epochs[0]["gps_s"]
    fig, axes = plt.subplots(1, 3, figsize=(15, 4), constrained_layout=True)
    axes[0].plot(positions[:, 0], positions[:, 1], ".-", label="fused IMU")
    axes[0].set(xlabel="Local east (m)", ylabel="Local north (m)", title="Diagnostic trajectory")
    axes[0].axis("equal")
    for label, field in (("fused", "fused_error_enu_m"), ("GNSS seed", "gnss_error_enu_m")):
        values = [
            np.linalg.norm(e[field][:2]) if e[field] is not None else np.nan
            for e in evaluation["rows"]
        ]
        axes[1].plot(stamps, values, ".-", label=label)
    axes[1].set(
        xlabel="Elapsed GPS seconds",
        ylabel="Horizontal discrepancy (m)",
        title="Raw reference point; offsets unresolved",
    )
    axes[1].legend()
    for i, e in enumerate(epochs):
        axes[2].scatter(
            [stamps[i]] * len(e["code_residuals_m"]),
            list(e["code_residuals_m"].values()),
            s=8,
            color="tab:blue",
        )
    axes[2].set(
        xlabel="Elapsed GPS seconds", ylabel="Code residual (m)", title="Post-fit residuals"
    )
    fig.suptitle(
        "DIAGNOSTIC — unverified calibration / initialization; no covariance credibility claim"
    )
    fig.savefig(directory / "diagnostics.png", dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/medium_diagnostic.yaml"))
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--component", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--case", default="base", help="Declared case name or all")
    parser.add_argument("--repeat", type=int, choices=(1, 2), default=1)
    parser.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    directory = args.output.resolve()
    if any(
        directory.is_relative_to(p.resolve()) for p in (args.raw, args.component, Path("sources"))
    ):
        parser.error("Outputs must be outside immutable raw data, component checkout and sources")
    if directory.exists():
        parser.error(
            "Output directory already exists; choose a fresh directory to preserve evidence"
        )
    directory.mkdir(parents=True)
    phase, start = "configuration", time.perf_counter()
    report = {
        "classification": "diagnostic_only",
        "accepted_real_baseline": False,
        "status": "started",
        "phase": phase,
        "config_path": str(args.config.resolve()),
    }
    try:
        config, settings = load_config(args.config)
        names = list(config["cases"]) if args.case == "all" else [args.case]
        if any(name not in config["cases"] for name in names):
            raise ValueError("Unknown case; use a declared name or all")
        files = {
            "observations": args.raw / "gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs",
            "navigation": args.raw / "gnss/BRDM00DLR_S_20211370000_01D_MN.rnx",
            "imu": args.raw / "imu/xsense_imu_medium_urban1_update.txt",
            "truth": args.raw / "ground_truth/UrbanNav_TST_GT_raw.txt",
        }
        phase = "input_integrity"
        before = {name: sha(path) for name, path in files.items()}
        report.update(
            {
                "config": config,
                "config_sha256": sha(args.config),
                "input_sha256": before,
                "component_revision": PIN,
                "environment": {
                    "python": platform.python_version(),
                    "platform": platform.platform(),
                    "gtsam": version("gtsam"),
                    "numpy": version("numpy"),
                },
            }
        )
        try:
            report["code_revision"] = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip()
            report["working_tree_status"] = subprocess.check_output(
                ["git", "status", "--porcelain"], text=True
            )
        except subprocess.CalledProcessError:
            report["code_revision"] = "unavailable"
        if before != config["expected_input_sha256"]:
            raise ValueError("Input SHA-256 mismatch against frozen protocol; inspect paths/config")
        report["source_sha256"] = {
            str(p.relative_to(Path(__file__).parent)): sha(p)
            for p in sorted(Path(__file__).parent.rglob("*.py"))
        }
        report["measurement_policy"] = {
            "signal": "GPS C1C",
            "min_elevation_deg": 10.0,
            "max_ephemeris_age_s": 7200.0,
        }
        phase = "input_loading"
        provider, decoder = load_gps(
            args.component, files["observations"], files["navigation"], max_epochs=100000
        )
        imu = load_xsens(files["imu"])
        stream = xsens_stream(imu)
        selected = select_observations(decoder, provider, config["segment"])
        report["selected_source_indices"] = [i for i, _ in selected]
        report["results"] = {}
        for name in names:
            phase = f"prepare:{name}"
            print(f"Preparing {name}: frozen {len(selected)} epochs", flush=True)
            prepared_at = time.perf_counter()
            epochs, prepared, frame, policy = prepare_case(
                config, settings, config["cases"][name], selected, provider, decoder, imu, stream
            )
            case_dir = directory / name
            case_dir.mkdir()
            dump(
                case_dir / "preparation.json",
                {
                    "initialization": list(prepared.initialization),
                    "provenance": prepared.provenance,
                    "seed_velocity_enu_mps": prepared.seeds[0].velocity_enu_mps.tolist(),
                    "seed_rotation_enu_body": prepared.seeds[0].pose.rotation().matrix().tolist(),
                    "origin_ecef_m": frame.origin_ecef_m.tolist(),
                    "enu_to_ecef": frame.enu_to_ecef.tolist(),
                    "imu_pieces": [len(s.samples) for s in prepared.slices],
                },
            )
            if args.preflight:
                result = {
                    "status": "preflight_passed",
                    "initialization": list(prepared.initialization),
                    "provenance": prepared.provenance,
                    "imu_pieces": [len(s.samples) for s in prepared.slices],
                }
            else:
                repeated, solve_times = [], []
                for repeat in range(args.repeat):
                    phase = f"fusion:{name}:{repeat + 1}"
                    print(f"Optimizing {name} ({repeat + 1}/{args.repeat})", flush=True)
                    solve_at = time.perf_counter()
                    graph = solve_prepared(epochs, prepared, frame, policy)
                    solve_times.append(time.perf_counter() - solve_at)
                    repeated.append(graph)
                    dump(case_dir / f"graph-{repeat + 1}.json", graph)
                result = {
                    "status": "iteration_limit"
                    if graph["iteration_limit_reached"]
                    else "optimized",
                    "graph": graph,
                    "solve_runtime_s": solve_times,
                    "repeat_identical": repeated[0] == repeated[-1] if args.repeat == 2 else None,
                    "artifact_sha256": {
                        filename: sha(case_dir / filename)
                        for filename in [
                            "preparation.json",
                            *(f"graph-{i + 1}.json" for i in range(args.repeat)),
                        ]
                    },
                }
                result["fusion_output_epochs"] = len(graph["epochs"])
                result["selected_epoch_availability"] = len(graph["epochs"]) / len(selected)
                phase = f"evaluation:{name}"
                # Deliberately after optimization: no truth used to initialize or fit.
                truth = load_ground_truth(files["truth"])
                result["evaluation"] = evaluate_fused(
                    graph["epochs"],
                    graph["initialization"],
                    truth,
                    frame.enu_to_ecef,
                    max_gap_s=config["reference"]["max_interpolation_gap_s"],
                    reference_policy=config["reference"]["policy"],
                )
                if result["evaluation"]["matched_truth_epochs"] != len(epochs):
                    result["status"] = "reference_incomplete"
                save_products(case_dir, result)
                if args.repeat == 2 and not result["repeat_identical"]:
                    result["status"] = "repeat_mismatch"
            result["case_runtime_s"] = time.perf_counter() - prepared_at
            result["classification"] = "diagnostic_only"
            result["assumptions"] = {**config["assumptions"], **config["cases"][name]}
            dump(case_dir / "report.json", result)
            report["results"][name] = {
                k: v
                for k, v in result.items()
                if k not in ("graph", "initialization", "evaluation")
            }
            if "evaluation" in result:
                report["results"][name]["evaluation"] = {
                    k: v for k, v in result["evaluation"].items() if k != "rows"
                }
        report["raw_files_unchanged"] = before == {name: sha(path) for name, path in files.items()}
        statuses = [value["status"] for value in report["results"].values()]
        report["status"] = (
            ("preflight_passed" if args.preflight else "completed")
            if all(s in ("preflight_passed", "optimized") for s in statuses)
            else "checks_failed"
        )
        if not report["raw_files_unchanged"]:
            raise ValueError("Raw input hashes changed during run")
    except Exception as error:  # noqa: BLE001 - CLI boundary preserves failed-run evidence
        report.update(
            {
                "status": "failed",
                "phase": phase,
                "error_type": type(error).__name__,
                "error": str(error),
            }
        )
    if "input_sha256" in report:
        try:
            report["raw_files_unchanged"] = report["input_sha256"] == {
                name: sha(path) for name, path in files.items()
            }
        except OSError as error:
            report["raw_files_unchanged"] = None
            report["integrity_check_error"] = str(error)
        if report["raw_files_unchanged"] is not True and report["status"] != "failed":
            report["status"] = "failed"
            report["error"] = "Post-run raw integrity check failed"
    report["phase"] = phase if report["status"] == "failed" else "complete"
    report["runtime_s"] = time.perf_counter() - start
    dump(directory / "summary.json", report)
    print(
        json.dumps(
            {k: report.get(k) for k in ("status", "classification", "phase", "error", "runtime_s")},
            indent=2,
        )
    )
    if report["status"] not in ("completed", "preflight_passed"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
