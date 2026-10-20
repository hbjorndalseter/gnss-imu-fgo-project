"""Post-run GNSS/model/initialization audit of frozen development windows.

No fusion, new position solution, calibration, exclusions or parameter search.
Reference-point residuals estimate one common clock only, including 3-code
windows that cannot initialize an unconstrained position/clock solution.
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from gnss_imu_fgo.baseline import dump, sha
from gnss_imu_fgo.evaluation.fused import enu_frame, interpolate_reference
from gnss_imu_fgo.evaluation.investigate import statistics
from gnss_imu_fgo.gnss.code_measurement import OMEGA_E, C, evaluate_code
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.io.medium import load_ground_truth
from gnss_imu_fgo.workflow import fresh, input_files, source_hashes

MODEL_SOURCES = (
    "gnss/provider.py",
    "gnss/code_measurement.py",
    "gnss/load.py",
    "io/medium.py",
    "evaluation/fused.py",
    "workflow.py",
    "estimation/fusion.py",
    "estimation/prepare.py",
    "estimation/initialize.py",
)


def clock_residuals(results):
    usable = [r for r in results if r.usable]
    if not usable:
        return None, {}
    # Position is supplied for evaluation, so one code suffices for clock only.
    clock = float(np.mean([r.terms["residual_m"] for r in usable]))
    return clock, {r.satellite: r.terms["residual_m"] - clock for r in usable}


def geometry(records, position, rotation):
    rows = []
    for r in records:
        sat = np.asarray(r.satellite_ecef_m)
        direction = (position - sat) / np.linalg.norm(position - sat)
        direction += OMEGA_E / C * np.array([-sat[1], sat[0], 0.0])
        rows.append(np.r_[direction, 1.0])
    h = np.asarray(rows).reshape(-1, 4)
    if not len(h):
        return {"codes": 0, "rank": 0, "pdop": None, "vdop": None, "condition": None}
    _, s, vh = np.linalg.svd(h, full_matrices=False)
    tolerance = np.finfo(float).eps * max(h.shape) * s[0]
    rank = int(np.count_nonzero(s > tolerance))
    report = {"codes": len(h), "rank": rank, "pdop": None, "vdop": None, "condition": None}
    if rank == 4:
        cov = (vh.T / s**2) @ vh
        up = rotation[:, 2]
        report.update(
            pdop=float(np.sqrt(np.trace(cov[:3, :3]))),
            vdop=float(np.sqrt(up @ cov[:3, :3] @ up)),
            condition=float(s[0] / s[-1]),
        )
    return report


def phase_change(previous, current):
    if previous is None or any(
        current[k] is None or previous[k] is None for k in ("code_m", "phase_cycles", "lli")
    ):
        return {"status": "first_or_missing", "code_minus_carrier_step_m": None}
    if abs(current["gps_s"] - previous["gps_s"] - 1.0) > 1e-6:
        return {"status": "epoch_gap", "code_minus_carrier_step_m": None}
    if current["lli"] or previous["lli"]:
        return {"status": "lli_flagged", "code_minus_carrier_step_m": None}
    step = (
        current["code_m"]
        - previous["code_m"]
        - (C / 1575.42e6) * (current["phase_cycles"] - previous["phase_cycles"])
    )
    return {"status": "flag_clear_adjacent", "code_minus_carrier_step_m": float(step)}


def raw_channels(obs, stamp, previous):
    def value(array, row):
        try:
            v = float(array[row, 0])
            return v if np.isfinite(v) else None
        except (IndexError, TypeError):
            return None

    channels = {}
    for i, sat in enumerate(obs.sat):
        name = f"G{int(sat):02d}"
        code, phase, lli = value(obs.P, i), value(obs.L, i), value(obs.lli, i)
        current = {
            "gps_s": stamp,
            "code_m": code if code and code > 0 else None,
            "phase_cycles": phase if phase else None,
            "lli": int(lli) if lli is not None else None,
            "doppler_hz": value(obs.D, i),
            "cn0_dbhz": value(obs.S, i),
        }
        channels[name] = {**current, **phase_change(previous.get(name), current)}
        previous[name] = current
    return channels


def point_audit(provider, obs, position, rotation, policy, variance):
    records = provider.records(obs, position)
    results = [
        evaluate_code(
            r,
            position,
            0.0,
            constant_variance_m2=variance,
            min_elevation_rad=np.deg2rad(policy["min_elevation_deg"]),
            max_ephemeris_age_s=policy["max_ephemeris_age_s"],
        )
        for r in records
    ]
    clock, centered = clock_residuals(results)
    admitted = [r for r, v in zip(records, results, strict=True) if v.usable]
    satellites = {}
    for r, result in zip(records, results, strict=True):
        satellites[r.satellite] = {
            "usable": result.usable,
            "reason": result.reason,
            "cn0_dbhz": r.cn0_dbhz,
            "satellite_ecef_m": r.satellite_ecef_m,
            "satellite_clock_s": r.satellite_clock_s,
            "group_delay_s": r.group_delay_s,
            "health": r.health,
            "receive_gps_s": r.receive_gps_s,
            "transmit_gps_s": r.transmit_gps_s,
            "toe_gps_s": r.toe_gps_s,
            "clock_removed_residual_m": centered.get(r.satellite),
            "terms": result.terms,
        }
    return {
        "receiver_ecef_m": np.asarray(position).tolist(),
        "clock_only_m": clock,
        "geometry": geometry(admitted, np.asarray(position), rotation),
        "satellites": satellites,
    }


def verify_workflow(root, raw):
    plan_path, batch_path = root / "plan/plan.json", root / "batch/batch.json"
    plan, batch = json.loads(plan_path.read_text()), json.loads(batch_path.read_text())
    if sha(plan_path) != batch["plan_sha256"] or plan["truth_used_for_selection"] is not False:
        raise ValueError("Frozen selection provenance does not match batch")
    before = {k: sha(p) for k, p in input_files(raw).items()}
    if before != plan["input_sha256"] or before != batch["input_sha256"]:
        raise ValueError("Raw files differ from frozen workflow")
    current = source_hashes()
    if any(current[k] != batch["source_sha256"].get(k) for k in MODEL_SOURCES):
        raise ValueError(
            "GNSS/reference/helper sources changed since run; explicit model comparison required"
        )
    artifacts = {str(plan_path): sha(plan_path), str(batch_path): sha(batch_path)}
    summaries = {}
    windows = {w["id"]: w for w in plan["selected"]}
    if len(windows) != len(plan["selected"]):
        raise ValueError("Duplicate selected window")
    for window in windows.values():
        if Path(window["id"]).name != window["id"] or window["id"] in (".", ".."):
            raise ValueError("Invalid window identifier")
        if (
            window["pool"] != "development"
            or window["end_gps_s"] > plan["split_gps_s"] - plan["policy"]["split_guard_s"]
        ):
            raise ValueError("Reserved windows cannot be audited/scored here")
    for job in batch["jobs"]:
        if (
            job["interval"] not in windows
            or Path(job["template"]).name != job["template"]
            or job["template"] in ("", ".", "..")
        ):
            raise ValueError("Unplanned job or invalid identifier")
        key = (job["interval"], job["template"])
        if key in summaries:
            raise ValueError("Duplicate batch job")
        if "result_sha256" not in job:
            summaries[key] = None
            continue
        path = root / "batch" / f"{job['interval']}_{job['template']}" / "run/summary.json"
        if sha(path) != job["result_sha256"]:
            raise ValueError("Saved job summary changed")
        result = json.loads(path.read_text())
        if (
            result["input_sha256"] != before
            or result["selected_source_indices"] != windows[job["interval"]]["source_indices"]
            or result["source_sha256"] != batch["source_sha256"]
            or result["config_sha256"] != job["config_sha256"]
        ):
            raise ValueError("Saved job provenance differs from batch")
        artifacts[str(path)] = sha(path)
        summaries[key] = result
    return plan, batch, before, summaries, artifacts


def seed_velocity_audit(preparation, truth, start, span, rotation, max_gap):
    refs = interpolate_reference(truth, [start, start + span], max_gap_s=max_gap)
    if any(r["ecef_m"] is None for r in refs):
        return {"status": "reference_incomplete"}
    reference_velocity = rotation.T @ (refs[1]["ecef_m"] - refs[0]["ecef_m"]) / span
    seed = np.asarray(preparation["seed_velocity_enu_mps"])
    return {
        "status": "matched_same_displacement_interval",
        "span_s": span,
        "seed_enu_mps": seed.tolist(),
        "reference_displacement_enu_mps": reference_velocity.tolist(),
        "difference_enu_mps": (seed - reference_velocity).tolist(),
        "qualification": "Both are interval-average displacements at unresolved physical points, not independent instantaneous velocity truth. Evaluation only; no seed is changed.",
    }


def verify_fused_artifacts(directory, saved_case):
    """Require hashes bound by the original saved summary, never create new pins."""
    manifest = saved_case.get("artifact_sha256", {})
    if not {"graph-1.json", "preparation.json"} <= manifest.keys():
        raise ValueError(
            "Legacy/unbound fused artifacts: original manifest required; "
            "preserve the old run, do not retroactively pin or rerun it"
        )
    for name, expected in manifest.items():
        if name not in {"preparation.json", "graph-1.json", "graph-2.json"}:
            raise ValueError("Unknown fused artifact name")
        if sha(directory / name) != expected:
            raise ValueError(f"Saved fused artifact changed: {name}")


def validate_admission(graph):
    """Check serialized residual sets against original frozen graph admission."""
    if graph.get("code_admission_schema") != 1:
        raise ValueError("Missing original code admission schema")
    counts = []
    for epoch in graph["epochs"]:
        admitted, residuals = epoch["admitted_satellites"], epoch["code_residuals_m"]
        if len(set(admitted)) != len(admitted) or set(admitted) != set(residuals):
            raise ValueError("Saved residual set differs from original admission")
        if (
            bool(admitted) != (epoch["clock_m"] is not None)
            or (admitted and not np.isfinite(epoch["clock_m"]))
            or not all(np.isfinite(v) for v in residuals.values())
        ):
            raise ValueError("Invalid saved clock/residual values")
        counts.append(len(admitted))
    return counts


def audit(root, raw, component, smoke=False):
    plan, batch, before, summaries, artifacts = verify_workflow(root, raw)
    files = input_files(raw)
    provider, decoder = load_gps(
        component, files["observations"], files["navigation"], max_epochs=100000
    )
    observations = {i: o for i, o in enumerate(decoder.obslist)}
    truth = load_ground_truth(files["truth"])
    windows = plan["selected"][:1] if smoke else plan["selected"]
    review, detail = [], []
    for window in windows:
        name = window["id"]
        print(f"Auditing {name} (no optimization)", flush=True)
        saved = summaries.get((name, "diagnostic"))
        item = {
            "interval": name,
            "category": window["category"],
            "status": "audited",
            "job_outcomes": [
                {k: j.get(k) for k in ("template", "status", "error")}
                for j in batch["jobs"]
                if j["interval"] == name
            ],
        }
        if saved is None:
            item.update(
                status="audit_failed",
                error="No saved diagnostic summary; original failure/pending job retained",
            )
            review.append(item)
            continue
        try:
            max_gap = saved["config"]["reference"]["max_interpolation_gap_s"]
            indices = window["source_indices"][:2] if smoke else window["source_indices"]
            stamps = [provider.absolute(observations[i].t) for i in indices]
            if not np.allclose(
                stamps, [window["start_gps_s"] + n for n in range(len(indices))], atol=1e-6, rtol=0
            ):
                raise ValueError("Decoded source times differ from frozen selection")
            refs = interpolate_reference(truth, stamps, max_gap_s=max_gap)
            graph, preparation = None, None
            rotation = enu_frame(decoder.pos)
            if saved["status"] == "completed":
                directory = root / "batch" / f"{name}_diagnostic/run/base"
                verify_fused_artifacts(directory, saved["results"]["base"])
                for filename in ("graph-1.json", "preparation.json"):
                    p = directory / filename
                    artifacts[str(p)] = sha(p)
                graph = json.loads((directory / "graph-1.json").read_text())
                preparation = json.loads((directory / "preparation.json").read_text())
                rotation = np.asarray(preparation["enu_to_ecef"])
                if len(graph["epochs"]) != len(window["source_indices"]):
                    raise ValueError("Saved graph epoch count differs from plan")
                replay_counts = validate_admission(graph)
                item["velocity_seed_check"] = seed_velocity_audit(
                    preparation,
                    truth,
                    stamps[0],
                    saved["config"]["initialization"]["velocity_span_s"],
                    rotation,
                    max_gap,
                )
            rows, previous, by_sat, up_fused, up_seed, replay = (
                [],
                {},
                defaultdict(lambda: defaultdict(list)),
                [],
                [],
                [],
            )
            for n, (index, stamp, ref) in enumerate(zip(indices, stamps, refs, strict=True)):
                obs = observations[index]
                row = {
                    "source_index": index,
                    "gps_s": stamp,
                    "reference_status": ref["reason"],
                    "quality": ref["quality"],
                    "raw_channels": raw_channels(obs, stamp, previous),
                }
                if ref["ecef_m"] is None:
                    rows.append(row)
                    continue
                point = point_audit(
                    provider,
                    obs,
                    ref["ecef_m"],
                    rotation,
                    saved["measurement_policy"],
                    saved["config"]["settings"]["code_variance_m2"],
                )
                row["at_reference_point"] = point
                for sat, values in point["satellites"].items():
                    if values["clock_removed_residual_m"] is not None:
                        by_sat[sat]["clock_removed_reference_residual_m"].append(
                            values["clock_removed_residual_m"]
                        )
                        if values["cn0_dbhz"] is not None:
                            by_sat[sat]["cn0_dbhz"].append(values["cn0_dbhz"])
                    step = row["raw_channels"].get(sat, {}).get("code_minus_carrier_step_m")
                    if step is not None:
                        by_sat[sat]["code_minus_carrier_step_m"].append(step)
                if graph is not None:
                    epoch, seed = graph["epochs"][n], graph["initialization"][n]
                    if abs(epoch["gps_s"] - stamp) > 1e-6:
                        raise ValueError("Saved graph timestamps differ from observations")
                    delta = rotation.T @ (np.asarray(epoch["antenna_ecef_m"]) - ref["ecef_m"])
                    row["fused_error_enu_m"] = delta.tolist()
                    up_fused.append(float(delta[2]))
                    if seed["converged"]:
                        delta = rotation.T @ (np.asarray(seed["antenna_ecef_m"]) - ref["ecef_m"])
                        row["gnss_seed_error_enu_m"] = delta.tolist()
                        up_seed.append(float(delta[2]))
                    final = point_audit(
                        provider,
                        obs,
                        epoch["antenna_ecef_m"],
                        rotation,
                        saved["measurement_policy"],
                        saved["config"]["settings"]["code_variance_m2"],
                    )
                    row["at_fused_point"] = final
                    for sat, value in epoch["code_residuals_m"].items():
                        check = final["satellites"][sat]
                        if not check["usable"]:
                            raise ValueError("Saved fused satellite is rejected on replay")
                        replay.append(abs(check["terms"]["residual_m"] - epoch["clock_m"] - value))
                rows.append(row)
            matched = [r for r in rows if "at_reference_point" in r]
            expected_replay = sum(replay_counts[: len(indices)]) if graph is not None else 0
            item.update(
                epochs=len(rows),
                reference_matches=len(matched),
                rank_deficient_epochs=sum(
                    r["at_reference_point"]["geometry"]["rank"] < 4 for r in matched
                ),
                fused_signed_up_m=statistics(up_fused) if up_fused else None,
                gnss_seed_signed_up_m=statistics(up_seed) if up_seed else None,
                fused_residual_replay_max_difference_m=max(replay) if replay else None,
                fused_residual_replay_expected=expected_replay,
                fused_residual_replay_count=len(replay),
                fused_residual_replay_status=(
                    "checked" if graph is not None else "not_applicable_original_failure"
                ),
                satellites={
                    s: {k: statistics(v) for k, v in values.items()} for s, values in by_sat.items()
                },
            )
            if (
                len(matched) != len(rows)
                or len(replay) != expected_replay
                or (graph is not None and not expected_replay)
                or (replay and max(replay) > 1e-5)
            ):
                item.update(
                    status="audit_failed",
                    error="Reference or replay incomplete, or saved fused residual replay differs",
                )
            detail.append({"interval": name, "rows": rows})
        except (ValueError, KeyError, RuntimeError, IndexError, OSError, TypeError) as error:
            item.update(status="audit_failed", error=str(error))
        review.append(item)
    unchanged = before == {k: sha(p) for k, p in files.items()}
    if not unchanged:
        raise ValueError("Raw files changed during audit")
    return {
        "classification": "post_run_development_diagnostic_only",
        "accepted_real_baseline": False,
        "complete": not smoke and all(w["status"] == "audited" for w in review),
        "coverage_complete": not smoke,
        "reserved_count": plan.get("reserved_count"),
        "original_job_counts": {
            status: sum(j["status"] == status for j in batch["jobs"])
            for status in sorted({j["status"] for j in batch["jobs"]})
        },
        "reserved_scored": False,
        "input_sha256": before,
        "source_sha256": source_hashes(),
        "original_source_sha256": batch["source_sha256"],
        "artifact_sha256": artifacts,
        "raw_files_unchanged": unchanged,
        "windows": review,
        "interpretation": "Reference export point versus estimated antenna remains unresolved. Clock-centering couples satellite residuals. Phase changes include ionosphere, tracking errors and ambiguity effects; no obstruction/outlier classification. Velocity comparisons never enter runtime initialization.",
    }, detail


def markdown(review):
    lines = [
        "# Post-run GNSS audit",
        "",
        "Evaluation only; no optimization, calibration or satellite exclusions.",
        "",
        "| Window | Original jobs completed | Rank <4 epochs | Mean signed up m | Seed minus reference average up m/s | Audit |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for window in review["windows"]:
        outcomes = window["job_outcomes"]
        completed = sum(j["status"] == "completed" for j in outcomes)
        up = window.get("fused_signed_up_m")
        velocity = window.get("velocity_seed_check", {}).get("difference_enu_mps")
        up_text = f"{up['mean']:.3f}" if up else "—"
        velocity_text = f"{velocity[2]:.3f}" if velocity is not None else "—"
        lines.append(
            f"| {window['interval']} | {completed}/{len(outcomes)} | "
            f"{window.get('rank_deficient_epochs', '—')} | {up_text} | "
            f"{velocity_text} | {window['status']} |"
        )
    lines += [
        "",
        f"Complete audit: {review['complete']}. Reserved windows scored: false.",
        "",
        (
            "Original failed jobs remain failures even when their residual audit succeeds. "
            "Reference export point versus antenna is unresolved; velocity differences are "
            "same-interval displacement comparisons, not instantaneous velocity truth."
        ),
    ]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("workflow", "raw", "component", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="First selected window, first two epochs; incomplete audit",
    )
    args = parser.parse_args()
    output = fresh(args.output, [args.workflow, args.raw, args.component])
    try:
        review, detail = audit(args.workflow, args.raw, args.component, args.smoke)
        dump(output / "review.json", review)
        (output / "review.md").write_text(markdown(review))
        dump(output / "epochs.json", detail)
        if any(w["status"] == "audit_failed" for w in review["windows"]):
            raise RuntimeError("Audit has failures; retain review.json and epochs.json")
    except Exception as error:
        dump(output / "failure.json", {"status": "failed", "error": str(error)})
        raise
    print(f"Audit saved: {output}", flush=True)


if __name__ == "__main__":
    main()
