"""Fit staged GNSS bootstraps on frozen windows using saved isolated seeds."""

import argparse
import json
import platform
import re
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.estimation.bootstrap import (
    BootstrapEpoch,
    BootstrapPolicy,
    RateObservation,
    solve_bootstrap,
)
from gnss_imu_fgo.evaluation.doppler import L1_HZ
from gnss_imu_fgo.evaluation.fused import enu_frame
from gnss_imu_fgo.evaluation.selection_impact import verify_plan
from gnss_imu_fgo.gnss.code_measurement import C, evaluate_code
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.gnss.provider import PIN
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.workflow import source_hashes


def validate_seeds(review, detail, detail_hash, hashes, windows, sources):
    if review.get("epochs_sha256") != detail_hash:
        raise ValueError("Saved isolated-seed detail hash mismatch")
    for obj in (review, detail):
        if (
            obj.get("complete") is not True
            or obj.get("truth_used") is not False
            or obj.get("seed_changed") is not False
            or obj.get("component_revision") != PIN
            or any(obj["input_sha256"].get(k) != v for k, v in hashes.items())
        ):
            raise ValueError("Saved seed scope/input/component mismatch")
        for name in ("gnss/load.py", "gnss/code_measurement.py", "estimation/initialize.py"):
            if obj["source_sha256"].get(name) != sources.get(name):
                raise ValueError("Saved seed loader/code/initializer model changed")
    wanted = {i for w in windows for i in w["source_indices"]}
    rows = detail["epochs"]
    if len(rows) != len(wanted) or {r["source_index"] for r in rows} != wanted:
        raise ValueError("Saved seeds must cover every frozen epoch exactly once")
    entries = {r["source_index"]: r for r in rows}
    for w in windows:
        for offset, index in enumerate(w["source_indices"]):
            if abs(entries[index]["gps_s"] - w["start_gps_s"] - offset) > 1e-6:
                raise ValueError("Saved seed time/index mismatch")
    return entries


def prepare_epochs(provider, observations, indices, entries):
    epochs, states = [], []
    for index in indices:
        entry = entries[index]
        obs = observations[index]
        fix, velocity = entry["position_fix"], entry["primary"]
        if not fix["converged"] or not velocity["solved"]:
            return (
                None,
                None,
                {
                    "source_index": index,
                    "reason": "saved_isolated_seed_unavailable",
                    "position_reason": fix["reason"],
                    "velocity_reason": velocity["reason"],
                },
            )
        if abs(provider.absolute(obs.t) - entry["gps_s"]) > 1e-6:
            raise ValueError("Current observation time differs from saved seed")
        position = fix["antenna_ecef_m"]
        records = provider.records(obs, position)
        codes = tuple(
            r.satellite for r in records if evaluate_code(r, position, fix["clock_m"]).usable
        )
        rates = []
        for i, record in enumerate(records):
            d = float(obs.D[i, 0])
            if record.satellite not in codes or not np.isfinite(d) or d == 0:
                continue
            tx, eph, state, _ = provider.satellite_state(obs, i)
            if eph is None:
                raise ValueError("Admitted rate ephemeris missing")
            plus = provider.eph.satpos(provider.gn.timeadd(tx, 0.01), eph)[2]
            minus = provider.eph.satpos(provider.gn.timeadd(tx, -0.01), eph)[2]
            rates.append(
                RateObservation(
                    record.satellite,
                    np.array(state[:3]),
                    np.array(state[3:6]),
                    (plus - minus) / 0.02,
                    -C / L1_HZ * d,
                )
            )
        if {r.satellite for r in rates} != set(velocity["used_satellites"]):
            raise ValueError("Current rate admission differs from saved isolated seed")
        epochs.append(
            BootstrapEpoch(
                entry["gps_s"], lambda p, obs=obs: provider.records(obs, p), codes, tuple(rates)
            )
        )
        states.append(
            [
                *position,
                *velocity["velocity_ecef_mps"],
                fix["clock_m"],
                velocity["receiver_clock_rate_mps"],
            ]
        )
    return epochs, np.asarray(states), None


def describe(result, epochs, rotation, origin):
    if "states" not in result:
        return result
    states = np.asarray(result["states"])
    first_velocity = rotation.T @ states[0, 3:6]
    residual = np.asarray(result["whitened_residuals"])
    code, rate = [], []
    offset = 0
    for epoch in epochs:
        count = len(epoch.code_satellites)
        code.extend(residual[offset : offset + count])
        offset += count
        count = len(epoch.rates)
        rate.extend(residual[offset : offset + count])
        offset += count

    def rms(values):
        return float(np.sqrt(np.mean(np.asarray(values) ** 2))) if len(values) else None

    return {
        **result,
        "first_velocity_enu_mps": first_velocity.tolist(),
        "positions_enu_m": ((states[:, :3] - origin) @ rotation).tolist(),
        "velocities_enu_mps": (states[:, 3:6] @ rotation).tolist(),
        "whitened_rms": {"code": rms(code), "rate": rms(rate), "motion": rms(residual[offset:])},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "workflow",
        "doppler",
        "component",
        "observations",
        "navigation",
        "config",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    files = {
        "plan": args.workflow / "plan/plan.json",
        "overview": args.workflow / "plan/overview.json",
        "batch": args.workflow / "batch/batch.json",
        "seed_review": args.doppler / "review.json",
        "seed_epochs": args.doppler / "epochs.json",
        "observations": args.observations,
        "navigation": args.navigation,
        "config": args.config,
    }
    output = check_new_file(
        args.output,
        inputs=files.values(),
        protected=[
            args.workflow,
            args.doppler,
            args.component,
            args.observations.parent,
            args.navigation.parent,
        ],
    )
    output.mkdir(parents=True, exist_ok=False)
    try:
        hashes = {k: sha(p) for k, p in files.items()}
        plan, batch = (json.loads(files[k].read_text()) for k in ("plan", "batch"))
        sources = source_hashes()
        windows = verify_plan(
            plan,
            batch,
            hashes["plan"],
            {k: hashes[k] for k in ("observations", "navigation")},
            sources,
        )
        if any(re.fullmatch(r"window_[0-9]{4}", w["id"]) is None for w in windows):
            raise ValueError("Unsafe frozen window artifact identity")
        overview = json.loads(files["overview"].read_text())
        if overview["selected"] != windows or overview["split_gps_s"] != plan["split_gps_s"]:
            raise ValueError("Original compact selection differs from full frozen plan")
        review, detail = (json.loads(files[k].read_text()) for k in ("seed_review", "seed_epochs"))
        entries = validate_seeds(
            review,
            detail,
            hashes["seed_epochs"],
            {
                "plan": hashes["overview"],
                "observations": hashes["observations"],
                "navigation": hashes["navigation"],
            },
            windows,
            sources,
        )
        config = json.loads(args.config.read_text())
        if (
            config["accepted_real_baseline"] is not False
            or config["classification"] != "development_initialization_sensitivity_only"
        ):
            raise ValueError("Diagnostic initialization policy required")
        scales = config["motion_sigma_m"]
        if len(scales) != 3 or len(set(scales)) != 3:
            raise ValueError("Exactly three declared motion sensitivities required")
        policies = [
            BootstrapPolicy(
                config["code_sigma_m"],
                config["rate_sigma_mps"],
                sigma,
                config["max_condition"],
                config["max_iterations"],
                config["increment_tolerance"],
            )
            for sigma in scales
        ]
        perturb = np.asarray(config["perturbation_ecef_position_velocity_clock_rate"], dtype=float)
        if perturb.shape != (8,) or not np.isfinite(perturb).all():
            raise ValueError("Finite explicit eight-state perturbation required")
        provider, decoder = load_gps(
            args.component, args.observations, args.navigation, max_epochs=max(entries) + 1
        )
        for index, entry in entries.items():
            if abs(provider.absolute(decoder.obslist[index].t) - entry["gps_s"]) > 1e-6:
                raise ValueError("Decoded coverage/time differs from saved selection")
        origin = np.asarray(decoder.pos)
        rotation = enu_frame(origin)
        outcomes = []
        for window in windows:
            indices = window["source_indices"]
            epochs, initial, failure = prepare_epochs(provider, decoder.obslist, indices, entries)
            item = {
                "id": window["id"],
                "source_indices": indices,
                "epochs": len(indices),
                "preparation_failure": failure,
                "cases": [],
            }
            if failure:
                item["cases"] = [
                    {
                        "motion_sigma_m": p.motion_sigma_m,
                        "solved": False,
                        "reason": failure["reason"],
                    }
                    for p in policies
                ]
            else:
                times = np.array([e.gps_s for e in epochs])
                end = int(np.argmin(abs(times - times[0] - 5)))
                item["saved_displacement_seed_span_s"] = float(times[end] - times[0])
                item["saved_five_second_displacement_seed_enu_mps"] = (
                    rotation.T @ (initial[end, :3] - initial[0, :3]) / (times[end] - times[0])
                ).tolist()
                item["saved_isolated_first_velocity_enu_mps"] = (
                    rotation.T @ initial[0, 3:6]
                ).tolist()
                item["admitted_code_satellites"] = [list(e.code_satellites) for e in epochs]
                for policy in policies:
                    try:
                        result = describe(
                            solve_bootstrap(epochs, initial, policy), epochs, rotation, origin
                        )
                        alternate = describe(
                            solve_bootstrap(epochs, initial + perturb, policy),
                            epochs,
                            rotation,
                            origin,
                        )
                        pdelta = vdelta = None
                        if result["solved"] and alternate["solved"]:
                            a, b = np.asarray(result["states"]), np.asarray(alternate["states"])
                            pdelta = float(np.max(np.linalg.norm(a[:, :3] - b[:, :3], axis=1)))
                            vdelta = float(np.max(np.linalg.norm(a[:, 3:6] - b[:, 3:6], axis=1)))
                        case = {
                            "motion_sigma_m": policy.motion_sigma_m,
                            "policy": asdict(policy),
                            "solved": result["solved"],
                            "reason": result["reason"],
                            "primary": result,
                            "perturbed_start": alternate,
                            "max_start_position_difference_m": pdelta,
                            "max_start_velocity_difference_mps": vdelta,
                        }
                    except ValueError as error:
                        case = {
                            "motion_sigma_m": policy.motion_sigma_m,
                            "solved": False,
                            "reason": "invalid_admitted_model",
                            "error": str(error),
                        }
                    item["cases"].append(case)
            outcomes.append(item)
            write_new_text(
                output / (window["id"] + ".json"),
                json.dumps(item, indent=2, allow_nan=False) + "\n",
            )
            print(
                json.dumps(
                    {
                        "window": window["id"],
                        "cases": [
                            {"sigma": c["motion_sigma_m"], "reason": c["reason"]}
                            for c in item["cases"]
                        ],
                    }
                ),
                flush=True,
            )
        if hashes != {k: sha(p) for k, p in files.items()}:
            raise ValueError("Bootstrap input changed")
        summaries = []
        for w in outcomes:
            cases = []
            for c in w["cases"]:
                cases.append(
                    {k: v for k, v in c.items() if k not in ("primary", "perturbed_start")}
                )
                if "primary" in c:
                    cases[-1]["primary_summary"] = {
                        k: c["primary"][k]
                        for k in (
                            "first_velocity_enu_mps",
                            "rank",
                            "unknowns",
                            "condition_number",
                            "initial_cost",
                            "final_cost",
                            "whitened_rms",
                            "per_epoch_code_dof",
                            "per_epoch_rate_dof",
                        )
                    }
                    cases[-1]["perturbed_start_reason"] = c["perturbed_start"]["reason"]
            summaries.append(
                {
                    **{
                        k: v for k, v in w.items() if k not in ("cases", "admitted_code_satellites")
                    },
                    "cases": cases,
                }
            )
        metadata = {
            "complete": True,
            "accepted_real_baseline": False,
            "truth_used": False,
            "imu_loaded": False,
            "fusion_run": False,
            "runtime_seed_changed": False,
            "reserved_inspected": False,
            "input_files_unchanged": True,
            "epochs": sum(len(w["source_indices"]) for w in windows),
            "source_sha256": sources,
            "input_sha256": hashes,
            "component_revision": PIN,
            "saved_seed_source_sha256": detail["source_sha256"],
            "seed_provenance": "Historical isolated fits used only as starting values. Current states/code are recomputed; historical artifacts are not recertified.",
            "policy": config,
            "environment": {"python": platform.python_version(), "numpy": np.__version__},
            "command": sys.argv,
            "windows": summaries,
            "coverage_by_motion_sigma": [
                {
                    "motion_sigma_m": sigma,
                    "solved_windows": sum(
                        c["solved"]
                        for w in outcomes
                        for c in w["cases"]
                        if c["motion_sigma_m"] == sigma
                    ),
                    "solved_epochs": sum(
                        w["epochs"]
                        for w in outcomes
                        for c in w["cases"]
                        if c["motion_sigma_m"] == sigma and c["solved"]
                    ),
                    "selected_epochs": sum(w["epochs"] for w in outcomes),
                }
                for sigma in scales
            ],
            "case_status": dict(Counter(c["reason"] for w in outcomes for c in w["cases"])),
            "artifact_sha256": {
                w["id"] + ".json": sha(output / (w["id"] + ".json")) for w in windows
            },
            "limits": "Diagnostic GNSS-only offline bootstrap. Scales are uncalibrated; motion constraints can reduce apparent noise without improving accuracy. No uncertainty, runtime seed acceptance or truth-based selection. Independent per-epoch clock bias/rate, no clock continuity. GNSS-derived bootstrap is not an independent prior on reused GNSS factors.",
        }
        write_new_text(
            output / "review.json", json.dumps(metadata, indent=2, allow_nan=False) + "\n"
        )
    except Exception as error:
        write_new_text(
            output / "failure.json", json.dumps({"complete": False, "error": str(error)}) + "\n"
        )
        raise


if __name__ == "__main__":
    main()
