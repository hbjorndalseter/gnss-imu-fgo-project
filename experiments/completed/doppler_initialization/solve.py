"""Run isolated Doppler velocity/clock solves on the frozen development selection."""

import argparse
import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import numpy as np
from investigate import selected_indices, sha256

from gnss_imu_fgo.estimation.initialize import initialize_position
from gnss_imu_fgo.evaluation import doppler
from gnss_imu_fgo.evaluation.fused import enu_frame
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.gnss.provider import PIN

LEGACY_INVENTORY_SCRIPT = "c9645f821491c7a702ac7dee734cf74fbef93c3c3bf450864a2c90a3dbfa9c17"


def inventory_script_status(inventory):
    fingerprint = inventory["script_sha256"]
    if fingerprint == sha256(Path(__file__).with_name("investigate.py")):
        return "current_inventory_script"
    if fingerprint == LEGACY_INVENTORY_SCRIPT:
        return "historical_inventory_only; velocity states recomputed with current deterministic provider"
    raise ValueError("Unknown inventory script revision; review provenance before proceeding")


def validate_binding(inventory, hashes, windows, indices):
    if (
        inventory.get("component_revision") != PIN
        or inventory.get("complete") is not True
        or inventory.get("truth_used") is not False
        or inventory.get("seed_changed") is not False
        or inventory.get("input_sha256") != hashes
    ):
        raise ValueError(
            "Require complete truth-free inventory with matching component/input hashes"
        )
    entries = inventory["epochs"]
    if sorted(e["source_index"] for e in entries) != indices:
        raise ValueError("Inventory must contain exactly the frozen development epochs")
    for window in windows:
        for entry in entries:
            if entry["source_index"] in window["source_indices"] and not (
                window["start_gps_s"] - 1e-5 <= entry["gps_s"] <= window["end_gps_s"] + 1e-5
            ):
                raise ValueError("Inventory epoch/time mismatch")


def with_enu(solution, rotation):
    if solution["solved"]:
        solution = {
            **solution,
            "velocity_enu_mps": (rotation.T @ solution["velocity_ecef_mps"]).tolist(),
        }
    return solution


def summarize(epochs):
    primary = [e["primary"] for e in epochs]
    solved = [s for s in primary if s["solved"]]
    return {
        "epochs": len(epochs),
        "primary_status": dict(Counter(s["reason"] for s in primary)),
        "header_status": dict(Counter(e["header_sensitivity"]["reason"] for e in epochs)),
        "first_epoch": {k: v for k, v in epochs[0].items() if k != "position_fix"},
        "max_condition_number": max((s["condition_number"] for s in solved), default=None),
        "max_residual_rms_mps": max((s["residual_rms_mps"] for s in solved), default=None),
        "zero_residual_dof_solutions": sum(s["residual_dof"] == 0 for s in solved),
        "max_primary_minus_header_velocity_norm_mps": max(
            (
                float(np.linalg.norm(e["primary_minus_header_enu_mps"]))
                for e in epochs
                if e.get("primary_minus_header_enu_mps") is not None
            ),
            default=None,
        ),
        "velocity_enu_range_mps": {
            axis: [
                min(s["velocity_enu_mps"][i] for s in solved),
                max(s["velocity_enu_mps"][i] for s in solved),
            ]
            for i, axis in enumerate(("east", "north", "up"))
        }
        if solved
        else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("component", "observations", "navigation", "plan", "inventory", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--max-condition", type=float, required=True)
    parser.add_argument("--code-variance-m2", type=float, required=True)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if not np.isfinite(args.max_condition) or args.max_condition <= 1:
        parser.error("--max-condition must be finite and > 1")
    if not np.isfinite(args.code_variance_m2) or args.code_variance_m2 <= 0:
        parser.error("--code-variance-m2 must be finite and positive")
    inputs = {k: getattr(args, k) for k in ("observations", "navigation", "plan", "inventory")}
    hashes = {k: sha256(p) for k, p in inputs.items()}
    plan = json.loads(args.plan.read_text())
    windows, indices = selected_indices(plan)
    inventory = json.loads(args.inventory.read_text())
    validate_binding(
        inventory, {k: hashes[k] for k in ("observations", "navigation", "plan")}, windows, indices
    )
    inventory_status = inventory_script_status(inventory)
    if args.smoke:
        indices = indices[:1]
    # Output cannot overwrite inputs or be inside the raw/component trees.
    output = args.output.resolve()
    if any(
        output.is_relative_to(p.resolve())
        for p in (
            args.component,
            args.observations.parent,
            args.navigation.parent,
            args.inventory.parent,
            args.plan.parent,
            Path("sources"),
        )
    ) or any(
        p.resolve() in (output / "epochs.json", output / "review.json") for p in inputs.values()
    ):
        raise ValueError("Output overlaps protected inputs")
    if output.exists():
        raise FileExistsError("Choose a new output directory to preserve previous results")
    provider, decoder = load_gps(
        args.component, args.observations, args.navigation, max_epochs=max(indices) + 1
    )
    rotation = enu_frame(decoder.pos)
    entries = {e["source_index"]: e for e in inventory["epochs"]}
    epochs = []
    for index in indices:
        obs = decoder.obslist[index]
        gps_s = provider.absolute(obs.t)
        if abs(gps_s - entries[index]["gps_s"]) > 1e-5:
            raise ValueError("Decoded source index/time mismatch")
        fix = initialize_position(
            lambda p, obs=obs: provider.records(obs, p),
            decoder.pos,
            constant_variance_m2=args.code_variance_m2,
        )
        header = with_enu(
            doppler.solve_epoch(provider, obs, decoder.pos, max_condition=args.max_condition),
            rotation,
        )
        primary = (
            with_enu(
                doppler.solve_epoch(
                    provider, obs, fix.antenna_ecef_m, max_condition=args.max_condition
                ),
                rotation,
            )
            if fix.converged
            else {"solved": False, "reason": "position_" + fix.reason}
        )
        delta = None
        if primary["solved"] and header["solved"]:
            delta = (np.array(primary["velocity_enu_mps"]) - header["velocity_enu_mps"]).tolist()
        epochs.append(
            {
                "source_index": index,
                "gps_s": gps_s,
                "position_fix": asdict(fix),
                "primary": primary,
                "header_sensitivity": header,
                "primary_minus_header_enu_mps": delta,
            }
        )
    if hashes != {k: sha256(p) for k, p in inputs.items()}:
        raise ValueError("Input changed during diagnostic")
    metadata = {
        "schema_version": 1,
        "complete": not args.smoke,
        "truth_used": False,
        "seed_changed": False,
        "fusion_run": False,
        "component_revision": PIN,
        "inventory_script_status": inventory_status,
        "inventory_script_sha256": inventory["script_sha256"],
        "input_sha256": hashes,
        "source_sha256": {
            "solve.py": sha256(Path(__file__)),
            "investigate.py": sha256(Path(__file__).with_name("investigate.py")),
            **{
                str(p.relative_to(Path(doppler.__file__).parents[1])): sha256(p)
                for p in sorted(Path(doppler.__file__).parents[1].rglob("*.py"))
            },
        },
        "policy": {
            "max_condition": args.max_condition,
            "code_variance_m2": args.code_variance_m2,
            "weighting": "unweighted; no calibrated Doppler variance",
            "primary_position": "Separate per-epoch GPS code fix seeded from RINEX header; shares GNSS data",
            "enu_origin_ecef_m": np.asarray(decoder.pos).tolist(),
            "header_sensitivity": "RINEX header position; never a fallback",
            "clock_steps_s": [0.01, 0.1],
        },
        "limits": "First-order fixed-transmit-state rate approximation; no atmosphere-rate, "
        "physical accuracy, covariance or runtime seed acceptance claim. Four-satellite "
        "fits have zero residual degrees of freedom.",
    }
    output.mkdir(parents=True, exist_ok=False)
    detailed = output / "epochs.json"
    detailed.write_text(
        json.dumps({**metadata, "epochs": epochs}, indent=2, allow_nan=False) + "\n"
    )
    summaries = []
    for window in windows:
        selected = [e for e in epochs if e["source_index"] in window["source_indices"]]
        if selected:
            summaries.append({"id": window["id"], **summarize(selected)})
    review = {
        **metadata,
        "epochs": len(epochs),
        "windows": summaries,
        "epochs_sha256": sha256(detailed),
    }
    (output / "review.json").write_text(json.dumps(review, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                "complete": review["complete"],
                "epochs": len(epochs),
                "windows": [
                    {"id": w["id"], "primary_status": w["primary_status"]} for w in summaries
                ],
            }
        )
    )


if __name__ == "__main__":
    main()
