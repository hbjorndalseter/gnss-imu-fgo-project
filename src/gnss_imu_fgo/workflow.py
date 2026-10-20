"""Truth-independent survey/plan, frozen development batches, compact review.

Run each command in a fresh process for the external GNSS loader. Reserved
intervals are surveyed but never fused or truth-scored. No full-drive graph.
"""

import argparse
import csv
import json
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import yaml

from gnss_imu_fgo.baseline import dump, load_config, sha
from gnss_imu_fgo.estimation.initialize import initialize_position
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.io.imu import xsens_stream
from gnss_imu_fgo.io.medium import load_xsens

TEMPLATES = {
    "diagnostic": Path("config/medium_diagnostic.yaml"),
    "manufacturer": Path("config/medium_manufacturer_noise.yaml"),
}
CATEGORIES = (
    "stronger_reception",
    "weaker_reception",
    "reception_transition",
    "higher_rotation",
    "quieter_imu",
    "larger_gnss_displacement",
)


def input_files(raw):
    return {
        "observations": raw / "gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs",
        "navigation": raw / "gnss/BRDM00DLR_S_20211370000_01D_MN.rnx",
        "imu": raw / "imu/xsense_imu_medium_urban1_update.txt",
        "truth": raw / "ground_truth/UrbanNav_TST_GT_raw.txt",
    }


def source_hashes():
    root = Path(__file__).parent
    return {str(p.relative_to(root)): sha(p) for p in sorted(root.rglob("*.py"))}


def fresh(path, protected=()):
    path = path.resolve()
    if any(path.is_relative_to(p.resolve()) for p in (*protected, Path("sources"))):
        raise ValueError(
            "Output must be outside input, component, prior artifact and sources folders"
        )
    path.mkdir(parents=True, exist_ok=False)
    return path


def policy_read(path):
    policy = yaml.safe_load(path.read_text())
    expected = {
        "schema_version",
        "window_epochs",
        "stride_epochs",
        "temporal_bins",
        "reserve_fraction",
        "split_guard_s",
        "max_imu_gap_s",
        "discovery_exclusion_gps_s",
        "discovery_guard_s",
        "categories",
    }
    if set(policy) != expected or policy["schema_version"] != 1:
        raise ValueError("Unknown workflow policy")
    if any(
        not isinstance(policy[k], int) or isinstance(policy[k], bool) or not 6 <= policy[k] <= 16
        for k in ("window_epochs", "stride_epochs")
    ):
        raise ValueError("Window and stride must be 6..16 epochs for bounded short graphs")
    if not 0 < policy["reserve_fraction"] < 1 or any(
        not np.isfinite(policy[k]) or policy[k] < 0 for k in ("split_guard_s", "discovery_guard_s")
    ):
        raise ValueError("Invalid reservation/guard policy")
    if not np.isfinite(policy["max_imu_gap_s"]) or policy["max_imu_gap_s"] <= 0:
        raise ValueError("Invalid IMU gap policy")
    if (
        not isinstance(policy["temporal_bins"], int)
        or isinstance(policy["temporal_bins"], bool)
        or not 1 <= policy["temporal_bins"] <= 6
    ):
        raise ValueError("Temporal bins must be 1..6")
    interval = policy["discovery_exclusion_gps_s"]
    if len(interval) != 2 or not np.all(np.isfinite(interval)) or interval[1] < interval[0]:
        raise ValueError("Invalid discovery exclusion")
    if (
        not policy["categories"]
        or len(set(policy["categories"])) != len(policy["categories"])
        or any(c not in CATEGORIES for c in policy["categories"])
    ):
        raise ValueError("Unknown or duplicated selection category")
    return policy


def geometry_pdop(records, position):
    directions = [np.asarray(r.satellite_ecef_m) - position for r in records]
    if len(directions) < 4:
        return None
    h = np.array([np.r_[-d / np.linalg.norm(d), 1.0] for d in directions])
    _, s, vh = np.linalg.svd(h, full_matrices=False)
    if s[-1] <= np.finfo(float).eps * max(h.shape) * s[0]:
        return None
    covariance = (vh.T / s**2) @ vh
    return float(np.sqrt(np.trace(covariance[:3, :3])))


def survey(raw, component, limit=None):
    files = input_files(raw)
    before = {k: sha(p) for k, p in files.items()}
    config, settings = load_config(TEMPLATES["diagnostic"])
    if before != config["expected_input_sha256"]:
        raise ValueError("Raw hashes do not match the Medium protocol")
    provider, decoder = load_gps(
        component, files["observations"], files["navigation"], max_epochs=limit or 100000
    )
    stream = xsens_stream(load_xsens(files["imu"]))
    rows, seed = [], np.asarray(decoder.pos)
    for index, obs in enumerate(decoder.obslist):
        stamp = provider.absolute(obs.t)
        row = {
            "source_index": index,
            "gps_s": stamp,
            "observed_satellites": len(obs.sat),
            "status": "failed",
            "usable_satellites": 0,
            "median_cn0_dbhz": None,
            "residual_rms_m": None,
            "pdop": None,
            "position_ecef_m": None,
        }
        cn0 = [float(x) for x in obs.S[:, 0] if np.isfinite(x) and x > 0]
        row["median_cn0_dbhz"] = float(np.median(cn0)) if cn0 else None
        try:
            fit = initialize_position(
                lambda p, obs=obs: provider.records(obs, p),
                seed,
                constant_variance_m2=settings.code_variance_m2,
            )
            row.update(
                {
                    "initializer": asdict(fit),
                    "usable_satellites": fit.usable,
                    "status": "converged" if fit.converged else fit.reason,
                }
            )
            position = np.asarray(fit.antenna_ecef_m) if fit.converged else seed
            records = provider.records(obs, position)
            results = provider.evaluate(
                obs, position, fit.clock_m, constant_variance_m2=settings.code_variance_m2
            )
            admitted = {r.satellite: r for r in results if r.usable}
            row["pdop"] = geometry_pdop([r for r in records if r.satellite in admitted], position)
            row["satellites"] = [
                {
                    "satellite": r.satellite,
                    "cn0_dbhz": r.cn0_dbhz,
                    "elevation_deg": float(np.rad2deg(r.elevation_rad)),
                    "usable": result.usable,
                    "reason": result.reason,
                    "residual_m": result.terms["residual_m"]
                    if result.usable and fit.converged
                    else None,
                }
                for r, result in zip(records, results, strict=True)
            ]
            if fit.converged:
                row.update(position_ecef_m=position.tolist(), residual_rms_m=fit.residual_rms_m)
                seed = position
        except (ValueError, RuntimeError, np.linalg.LinAlgError) as error:
            row.update(status="survey_error", error=str(error), position_ecef_m=None)
        rows.append(row)
        if index % 100 == 0:
            print(f"Surveyed {index + 1} epochs", flush=True)
    if limit is None and len(rows) >= 100000:
        raise ValueError("Survey decoder limit reached; refusing a truncated full survey")
    times = np.array([r["gps_s"] for r in rows])
    if len(times) < 2 or np.any(np.diff(times) <= 0):
        raise ValueError("At least two strictly increasing GNSS epochs required")
    unchanged = before == {k: sha(p) for k, p in files.items()}
    if not unchanged:
        raise ValueError("Raw hashes changed during survey")
    # Hashing truth bytes is an integrity check; no truth fields are parsed here.
    return {
        "schema_version": 1,
        "stage": "survey",
        "complete": limit is None,
        "truth_used": False,
        "input_sha256": before,
        "source_sha256": source_hashes(),
        "raw_files_unchanged": unchanged,
        "protected_roots": [str(raw.resolve()), str(component.resolve())],
        "rows": rows,
        "imu": {
            "times": stream.times.tolist(),
            "gyro_norm_radps": np.linalg.norm(stream.gyro, axis=1).tolist(),
            "accel_norm_mps2": np.linalg.norm(stream.acceleration, axis=1).tolist(),
        },
        "interpretation": "Reception/motion proxies, not obstruction labels or calibrated accuracy. No truth-based selection. No sky-mask interpretation assumed.",
    }


def quality(row):
    # Predeclared engineering ranking only. Failed initialization is NOT filtered.
    cn0 = row["median_cn0_dbhz"] if row["median_cn0_dbhz"] is not None else 0.0
    rms = row["residual_rms_m"] if row["residual_rms_m"] is not None else 100.0
    pdop = row["pdop"] if row["pdop"] is not None else 100.0
    return float(cn0 + 2 * row["usable_satellites"] - min(rms, 100.0) / 5 - min(pdop, 100.0))


def make_plan(survey_data, policy, templates):
    if not survey_data["complete"] or survey_data.get("truth_used") is not False:
        raise ValueError(
            "Selection requires a complete truth-independent survey; smoke surveys cannot select"
        )
    rows, imu = survey_data["rows"], survey_data["imu"]
    cutoff = rows[0]["gps_s"] + (rows[-1]["gps_s"] - rows[0]["gps_s"]) * (
        1 - policy["reserve_fraction"]
    )
    times = np.asarray(imu["times"])
    gyro, accel = np.asarray(imu["gyro_norm_radps"]), np.asarray(imu["accel_norm_mps2"])
    if (
        times.ndim != 1
        or len(times) < 2
        or gyro.shape != times.shape
        or accel.shape != times.shape
        or not np.all(np.isfinite([times, gyro, accel]))
        or np.any(np.diff(times) <= 0)
    ):
        raise ValueError("Survey IMU indicators must be finite, aligned and strictly increasing")
    candidates = []
    for start in range(0, len(rows), policy["stride_epochs"]):
        block = rows[start : start + policy["window_epochs"]]
        first, last = block[0]["gps_s"], block[-1]["gps_s"]
        candidate = {
            "id": f"window_{start:04d}",
            "start_gps_s": first,
            "end_gps_s": last,
            "source_indices": [r["source_index"] for r in block],
            "pool": "excluded",
        }
        reason = None
        if len(block) != policy["window_epochs"]:
            reason = "incomplete_window"
        elif not np.allclose(np.diff([r["gps_s"] for r in block]), 1.0, rtol=0, atol=1e-6):
            reason = "non_1hz_gnss_cadence"
        elif first <= times[0] or last > times[-1]:
            reason = "imu_or_ahrs_support"
        else:
            lo = np.searchsorted(times, first, side="right")
            hi = np.searchsorted(times, last, side="left")
            support = times[lo - 1 : hi + 1]
            if len(support) < 2 or np.max(np.diff(support)) > policy["max_imu_gap_s"]:
                reason = "imu_gap"
        if reason is None:
            # Temporal reservation precedes every quality/motion ranking.
            if first >= cutoff + policy["split_guard_s"]:
                candidate["pool"] = "reserved"
            elif last <= cutoff - policy["split_guard_s"]:
                candidate["pool"] = "development"
            else:
                reason = "split_guard"
            a, b = policy["discovery_exclusion_gps_s"]
            if first <= b + policy["discovery_guard_s"] and last >= a - policy["discovery_guard_s"]:
                reason = "previously_inspected_discovery"
        if reason is not None:
            candidate.update(pool="excluded", reason=reason)
        else:
            mask = (times >= first) & (times <= last)
            scores = [quality(r) for r in block]
            displacement = None
            if block[0]["position_ecef_m"] is not None and block[-1]["position_ecef_m"] is not None:
                displacement = float(
                    np.linalg.norm(
                        np.array(block[-1]["position_ecef_m"]) - block[0]["position_ecef_m"]
                    )
                )
            candidate["indicators"] = {
                "reception_score": float(np.median(scores)),
                "reception_variation": float(np.std(scores)),
                "gyro_rms_radps": float(np.sqrt(np.mean(gyro[mask] ** 2))),
                "accel_norm_std_mps2": float(np.std(accel[mask])),
                "gnss_displacement_m": displacement,
                "initializer_failures": sum(r["status"] != "converged" for r in block),
            }
        candidates.append(candidate)
    ranks = {
        "stronger_reception": lambda x: x["reception_score"],
        "weaker_reception": lambda x: -x["reception_score"],
        "reception_transition": lambda x: x["reception_variation"],
        "higher_rotation": lambda x: x["gyro_rms_radps"],
        "quieter_imu": lambda x: -x["accel_norm_std_mps2"] - 10 * x["gyro_rms_radps"],
        "larger_gnss_displacement": lambda x: (
            x["gnss_displacement_m"] if x["gnss_displacement_m"] is not None else -1.0
        ),
    }
    selected, missing = [], []
    development_span = cutoff - policy["split_guard_s"] - rows[0]["gps_s"]
    if development_span <= 0:
        raise ValueError("No development duration after temporal guard")
    for candidate in candidates:
        if candidate["pool"] == "development":
            midpoint = (candidate["start_gps_s"] + candidate["end_gps_s"]) / 2
            candidate["temporal_bin"] = min(
                policy["temporal_bins"] - 1,
                int((midpoint - rows[0]["gps_s"]) / development_span * policy["temporal_bins"]),
            )
    for category_index, category in enumerate(policy["categories"]):
        temporal_bin = category_index % policy["temporal_bins"]
        eligible = [
            c
            for c in candidates
            if c["pool"] == "development"
            and c["temporal_bin"] == temporal_bin
            and all(
                c["end_gps_s"] < s["start_gps_s"] or c["start_gps_s"] > s["end_gps_s"]
                for s in selected
            )
        ]
        if category == "larger_gnss_displacement":
            eligible = [c for c in eligible if c["indicators"]["gnss_displacement_m"] is not None]
        if not eligible:
            missing.append(category)
            continue
        best = max(eligible, key=lambda c: (ranks[category](c["indicators"]), -c["start_gps_s"]))
        selected.append({**best, "category": category})
    if not any(c["pool"] == "reserved" for c in candidates):
        raise ValueError("No technically supported reserved windows; revise policy explicitly")
    return {
        "schema_version": 1,
        "stage": "plan",
        "classification": "development_diagnostic_only",
        "truth_used_for_selection": False,
        "policy": policy,
        "split_gps_s": cutoff,
        "input_sha256": survey_data["input_sha256"],
        "source_sha256": survey_data["source_sha256"],
        "protected_roots": survey_data.get("protected_roots", []),
        "templates": templates,
        "candidates": candidates,
        "selected": selected,
        "unfilled_categories": missing,
        "reserved_count": sum(c["pool"] == "reserved" for c in candidates),
        "reservation_policy": "Workflow-local temporal reserve never run/scored here; historical inspection is not ruled out. Final evaluation requires a provenance audit, scientific gates and a separate explicit protocol.",
    }


def write_csv(path, rows):
    if not rows:
        path.write_text("")
        return
    with path.open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def compact(batch):
    lines = [
        "# Medium development batch",
        "",
        "Diagnostic only. Reserved intervals were surveyed but not fused or truth-scored. No calibrated uncertainty or method gain is claimed.",
        "",
        "| Interval / category | Configuration | Status | All fused H RMSE m | All fused V RMSE m | All fused 3D RMSE m | Paired epochs | Paired fused H RMSE m | Paired GNSS H RMSE m |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for job in batch["jobs"]:
        metrics = job.get("metrics", {})
        values = [
            f"{metrics[k]:.3f}" if k in metrics else "—"
            for k in ("horizontal_m", "vertical_abs_m", "three_d_m")
        ]
        lines.append(
            f"| {job['interval']} / {job['category']} | {job['template']} | {job['status']} | {' | '.join(values)} | "
            f"{job.get('metric_epoch_counts', {}).get('common', '—')} | "
            f"{job.get('paired_fused_metrics', {}).get('horizontal_m', '—')} | "
            f"{job.get('gnss_seed_metrics', {}).get('horizontal_m', '—') if 'paired_fused_metrics' in job else '—'} |"
        )
    counts = {
        s: sum(j["status"] == s for j in batch["jobs"])
        for s in sorted({j["status"] for j in batch["jobs"]})
    }
    review = {k: v for k, v in batch.items() if k != "jobs"}
    review.update(counts=counts, jobs=batch["jobs"])
    lines += [
        "",
        f"Counts: {json.dumps(counts, sort_keys=True)}.",
        f"Unfilled categories: {', '.join(batch['unfilled_categories']) or 'none'}.",
        "",
        "Failures remain counted. Compare intervals separately; these selected development windows are not a population-average or held-out accuracy estimate.",
        "All fused metrics include every reference-matched output. Compare methods only using the paired columns. Legacy records without paired metrics/counts are shown as unavailable; they are not reconstructed from aggregate errors.",
    ]
    return review, "\n".join(lines) + "\n"


def metric_summary(evaluation):
    all_fused = evaluation["fused_all_matched"]
    paired_fused, paired_gnss = (evaluation[k] for k in ("common_epoch_fused", "common_epoch_gnss"))
    common = paired_fused["epochs"]
    if common != paired_gnss["epochs"] or not 0 <= common <= all_fused["epochs"]:
        raise ValueError("Paired metric epoch support is inconsistent")

    def rmse(metrics):
        return {k: v["rmse"] for k, v in metrics.items() if isinstance(v, dict)}

    return {
        "metrics": rmse(all_fused),
        "paired_fused_metrics": rmse(paired_fused),
        "gnss_seed_metrics": rmse(paired_gnss),
        "metric_epoch_counts": {"fused_all_matched": all_fused["epochs"], "common": common},
    }


def batch_run(plan, plan_path, raw, component, output, repeat):
    if (
        plan.get("stage") != "plan"
        or plan["truth_used_for_selection"] is not False
        or not plan["selected"]
        or not plan["templates"]
    ):
        raise ValueError("A nonempty frozen development plan is required")
    if plan["source_sha256"] != source_hashes():
        raise ValueError("Source changed since survey/selection; create a fresh survey and plan")
    if {k: sha(p) for k, p in input_files(raw).items()} != plan["input_sha256"]:
        raise ValueError("Raw inputs changed since selection")
    for window in plan["selected"]:
        if (
            window.get("pool") != "development"
            or window["end_gps_s"] > plan["split_gps_s"] - plan["policy"]["split_guard_s"]
        ):
            raise ValueError("Refusing reserved/non-development windows")
        name = window["id"]
        if Path(name).name != name or name in (".", ".."):
            raise ValueError("Invalid interval identifier")
    for name in plan["templates"]:
        if Path(name).name != name or name in (".", ".."):
            raise ValueError("Invalid template identifier")
    jobs = [
        {
            "interval": w["id"],
            "category": w["category"],
            "template": name,
            "start_gps_s": w["start_gps_s"],
            "end_gps_s": w["end_gps_s"],
            "source_indices": w["source_indices"],
            "temporal_bin": w["temporal_bin"],
            "indicators": w["indicators"],
            "status": "pending",
        }
        for w in plan["selected"]
        for name in plan["templates"]
    ]
    batch = {
        "schema_version": 1,
        "metric_schema_version": 2,
        "classification": "development_diagnostic_only",
        "accepted_real_baseline": False,
        "plan_sha256": sha(plan_path),
        "source_sha256": plan["source_sha256"],
        "input_sha256": plan["input_sha256"],
        "protected_roots": [str(raw.resolve()), str(component.resolve())],
        "reserved_count": plan["reserved_count"],
        "reserved_evaluated": False,
        "unfilled_categories": plan["unfilled_categories"],
        "coverage_complete": not plan["unfilled_categories"],
        "repeat": repeat,
        "jobs": jobs,
    }

    def checkpoint():
        # Replace JSON checkpoints atomically so interruption preserves the prior report.
        def save(name, value):
            temporary = output / (name + ".tmp")
            dump(temporary, value)
            temporary.replace(output / name)

        save("batch.json", batch)
        review, markdown = compact(batch)
        save("review.json", review)
        (output / "review.md").write_text(markdown)
        write_csv(
            output / "metrics.csv",
            [
                {
                    "interval": j["interval"],
                    "category": j["category"],
                    "template": j["template"],
                    "status": j["status"],
                    "all_fused_epochs": j.get("metric_epoch_counts", {}).get("fused_all_matched"),
                    "paired_epochs": j.get("metric_epoch_counts", {}).get("common"),
                    "paired_fused_horizontal_rmse_m": j.get("paired_fused_metrics", {}).get(
                        "horizontal_m"
                    ),
                    "paired_gnss_horizontal_rmse_m": j.get("gnss_seed_metrics", {}).get(
                        "horizontal_m"
                    )
                    if "paired_fused_metrics" in j
                    else None,
                    **{
                        k: j.get("metrics", {}).get(k)
                        for k in ("horizontal_m", "vertical_abs_m", "three_d_m")
                    },
                    "error": j.get("error", ""),
                }
                for j in batch["jobs"]
            ],
        )

    checkpoint()
    for job in jobs:
        window = next(w for w in plan["selected"] if w["id"] == job["interval"])
        if (
            window["pool"] != "development"
            or window["end_gps_s"] > plan["split_gps_s"] - plan["policy"]["split_guard_s"]
        ):
            raise ValueError("Refusing a reserved/non-development window")
        directory = output / f"{job['interval']}_{job['template']}"
        directory.mkdir()
        config = json.loads(json.dumps(plan["templates"][job["template"]]["config"]))
        week = int(window["start_gps_s"] // 604800)
        config["segment"] = {
            "gps_week": week,
            "start_sow": window["start_gps_s"] - week * 604800,
            "end_sow": window["end_gps_s"] - week * 604800,
            "expected_epochs": len(window["source_indices"]),
            "purpose": f"Frozen development interval {window['id']} / {window['category']}; not held-out",
        }
        config_path = directory / "config.yaml"
        config_path.write_text(yaml.safe_dump(config, sort_keys=False))
        load_config(config_path)
        command = [
            sys.executable,
            "-m",
            "gnss_imu_fgo.baseline",
            "--config",
            str(config_path),
            "--raw",
            str(raw.resolve()),
            "--component",
            str(component.resolve()),
            "--output",
            str(directory / "run"),
            "--case",
            "base",
            "--repeat",
            str(repeat),
        ]
        job.update(status="running", command=command, config_sha256=sha(config_path))
        checkpoint()
        print(f"Running {job['interval']} / {job['template']}", flush=True)
        try:
            with (directory / "console.log").open("w") as log:
                completed = subprocess.run(
                    command, stdout=log, stderr=subprocess.STDOUT, check=False
                )
            job["exit_code"] = completed.returncode
            summary_path = directory / "run/summary.json"
            result = json.loads(summary_path.read_text())
            job.update(
                status="completed"
                if completed.returncode == 0 and result["status"] == "completed"
                else "failed",
                result_status=result["status"],
                result_sha256=sha(summary_path),
                raw_files_unchanged=result.get("raw_files_unchanged"),
            )
            if job["status"] == "completed" and (
                result.get("selected_source_indices") != window["source_indices"]
                or result.get("raw_files_unchanged") is not True
                or result.get("source_sha256") != plan["source_sha256"]
                or result.get("input_sha256") != plan["input_sha256"]
                or result.get("config_sha256") != job["config_sha256"]
            ):
                raise ValueError(
                    "Saved result indices, sources, configuration or integrity differ from frozen plan"
                )
            if job["status"] == "completed":
                case = result["results"]["base"]
                job.update(metric_summary(case["evaluation"]))
                job["truth_quality_counts"] = {
                    k: v["epochs"] for k, v in case["evaluation"]["fused_by_quality"].items()
                }
                job["truth_match_fraction"] = case["evaluation"]["truth_match_fraction"]
                job["repeat_identical"] = case["repeat_identical"]
                graph = json.loads((directory / "run/base/graph-1.json").read_text())
                job["iterations"] = graph["iterations"]
                job["covariance_method"] = graph.get("covariance_diagnostics", {}).get("method")
            else:
                job["error"] = result.get("error", result["status"])
        except (OSError, ValueError, KeyError, TypeError) as error:
            job.update(status="failed", error=str(error))
            job.pop("metrics", None)
            job.pop("gnss_seed_metrics", None)
            job.pop("paired_fused_metrics", None)
            job.pop("metric_epoch_counts", None)
        checkpoint()
    return batch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("survey")
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--component", type=Path, required=True)
    p.add_argument(
        "--limit", type=int, help="Smoke check only; incomplete surveys cannot select intervals"
    )
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("plan")
    p.add_argument("--survey", type=Path, required=True, help="Path to survey.json")
    p.add_argument("--policy", type=Path, default=Path("config/medium_workflow.yaml"))
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("run")
    p.add_argument("--plan", type=Path, required=True, help="Path to plan.json")
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--component", type=Path, required=True)
    p.add_argument("--repeat", type=int, choices=(1, 2), default=2)
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("summarize")
    p.add_argument("--batch", type=Path, required=True, help="Path to batch.json")
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("all", help="Full local workflow; reserved intervals remain untouched")
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--component", type=Path, required=True)
    p.add_argument("--policy", type=Path, default=Path("config/medium_workflow.yaml"))
    p.add_argument("--repeat", type=int, choices=(1, 2), default=2)
    p.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protected = [getattr(args, k) for k in ("raw", "component") if hasattr(args, k)]
    protected += [getattr(args, k).parent for k in ("survey", "plan", "batch") if hasattr(args, k)]
    for name in ("survey", "plan", "batch"):
        if hasattr(args, name):
            metadata = json.loads(getattr(args, name).read_text())
            protected.extend(Path(p) for p in metadata.get("protected_roots", []))
    output = fresh(args.output, protected)
    try:
        if args.command == "survey":
            if args.limit is not None and args.limit < 2:
                raise ValueError("Smoke limit must be at least two")
            result = survey(args.raw, args.component, args.limit)
            dump(output / "survey.json", result)
            write_csv(
                output / "epochs.csv",
                [
                    {
                        k: r[k]
                        for k in (
                            "source_index",
                            "gps_s",
                            "status",
                            "observed_satellites",
                            "usable_satellites",
                            "median_cn0_dbhz",
                            "pdop",
                            "residual_rms_m",
                        )
                    }
                    for r in result["rows"]
                ],
            )
            dump(
                output / "overview.json",
                {
                    "complete": result["complete"],
                    "epochs": len(result["rows"]),
                    "initializer_failures": sum(r["status"] != "converged" for r in result["rows"]),
                    "truth_used": False,
                    "raw_files_unchanged": result["raw_files_unchanged"],
                },
            )
        elif args.command == "plan":
            data = json.loads(args.survey.read_text())
            templates = {}
            for name, path in TEMPLATES.items():
                config, _ = load_config(path)
                templates[name] = {"path": str(path), "sha256": sha(path), "config": config}
            result = make_plan(data, policy_read(args.policy), templates)
            result.update(survey_sha256=sha(args.survey), policy_sha256=sha(args.policy))
            dump(output / "plan.json", result)
            write_csv(
                output / "windows.csv",
                [
                    {
                        "id": c["id"],
                        "start_gps_s": c["start_gps_s"],
                        "end_gps_s": c["end_gps_s"],
                        "pool": c["pool"],
                        "exclusion_reason": c.get("reason", ""),
                        "selected_category": next(
                            (w["category"] for w in result["selected"] if w["id"] == c["id"]), ""
                        ),
                    }
                    for c in result["candidates"]
                ],
            )
            dump(
                output / "overview.json",
                {
                    k: result[k]
                    for k in ("selected", "reserved_count", "unfilled_categories", "split_gps_s")
                },
            )
        elif args.command == "run":
            result = batch_run(
                json.loads(args.plan.read_text()),
                args.plan,
                args.raw,
                args.component,
                output,
                args.repeat,
            )
            if result["unfilled_categories"] or any(
                j["status"] != "completed" for j in result["jobs"]
            ):
                raise RuntimeError(
                    "Batch has failures or missing categories; inspect review.json and per-job logs"
                )
        elif args.command == "all":
            common = [
                "--raw",
                str(args.raw.resolve()),
                "--component",
                str(args.component.resolve()),
            ]
            commands = [
                ["survey", *common, "--output", str(output / "survey")],
                [
                    "plan",
                    "--survey",
                    str(output / "survey/survey.json"),
                    "--policy",
                    str(args.policy.resolve()),
                    "--output",
                    str(output / "plan"),
                ],
                [
                    "run",
                    *common,
                    "--plan",
                    str(output / "plan/plan.json"),
                    "--repeat",
                    str(args.repeat),
                    "--output",
                    str(output / "batch"),
                ],
            ]
            for command in commands:
                subprocess.run(
                    [sys.executable, "-m", "gnss_imu_fgo.workflow", *command], check=True
                )
        else:
            result, markdown = compact(json.loads(args.batch.read_text()))
            dump(output / "review.json", result)
            (output / "review.md").write_text(markdown)
    except Exception as error:
        dump(
            output / "failure.json",
            {"status": "failed", "stage": args.command, "error": str(error)},
        )
        raise
    print(f"{args.command} complete: {output}", flush=True)


if __name__ == "__main__":
    main()
