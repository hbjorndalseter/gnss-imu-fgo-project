"""Frozen Galileo extension: preflight/replay, fit and post-fit reference commands."""

import argparse
import hashlib
import json
import runpy
import sys
import time
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import gtsam
import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.estimation.doppler import DopplerControls, range_rate_factor
from gnss_imu_fgo.estimation.fusion import Epoch, Frame, GraphControls, Seed, Settings, solve_batch
from gnss_imu_fgo.evaluation.observation_quality import seed_from_json
from gnss_imu_fgo.gnss.galileo import evaluate_galileo
from gnss_imu_fgo.gnss.load import load_gps_galileo
from gnss_imu_fgo.gnss.range_rate import RangeRate
from gnss_imu_fgo.io.imu import xsens_stream
from gnss_imu_fgo.io.medium import load_xsens
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.workflow import source_hashes

POLICY_VALUE_SHA = "f6301e356dbc84eb961fbd49a7eac078381f1a625960a3fc2966c084ec084346"
HELPERS = {
    "replay": Path(__file__).resolve().parents[1] / "vertical_replay/run.py",
    "evaluation": Path(__file__).resolve().parents[1] / "doppler_fusion/run.py",
}


def dump(path, value):
    write_new_text(path, json.dumps(value, indent=2, allow_nan=False) + "\n")


def validate_policy(policy):
    digest = hashlib.sha256(
        json.dumps(policy, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    if digest != POLICY_VALUE_SHA:
        raise ValueError("Require exact frozen Galileo protocol without tuning or new coverage")


def bind(path, expected, bound):
    path = Path(path).resolve()
    if sha(path) != expected:
        raise ValueError("Bound artifact changed: " + str(path))
    bound[str(path)] = expected
    return json.loads(path.read_text())


def unchanged(bound):
    if any(sha(Path(p)) != h for p, h in bound.items()):
        raise ValueError("Bound inputs changed")


def compatible_sources(historical, current, approved):
    changed = {
        k: current.get(k)
        for k in set(historical) | set(current)
        if historical.get(k) != current.get(k)
    }
    if changed != approved:
        raise ValueError("Undeclared historical/current source difference")
    return {
        k: {"historical": historical.get(k), "current": current.get(k)} for k in sorted(changed)
    }


def child(root, relative):
    path = (Path(root) / relative).resolve()
    if not path.is_relative_to(Path(root).resolve()):
        raise ValueError("Artifact path escapes its report tree")
    return path


def controls(meta, seeds):
    b = np.asarray(meta["prior_bias_accel_gyro"])
    return GraphControls(
        Seed(
            gtsam.Pose3(np.asarray(meta["prior_pose"])),
            np.asarray(meta["prior_velocity_enu_mps"]),
            gtsam.imuBias.ConstantBias(b[:3], b[3:]),
            seeds[0].clock_m,
        ),
        tuple(tuple(s) for s in meta["admitted_satellites"]),
        tuple(
            gtsam.imuBias.ConstantBias(np.asarray(b[:3]), np.asarray(b[3:]))
            for b in meta["integration_biases"]
        ),
    )


def context(prep, indices, provider, decoder, stream):
    meta = prep["controls"]
    frame = Frame(**{k: np.asarray(v) for k, v in meta["frame"].items()})
    settings = Settings(**meta["settings"])
    seeds = [seed_from_json(r) for r in prep["seeds"]]
    if (
        len(seeds) != 10
        or settings.code_variance_m2 != 100
        or settings.max_iterations != 30
        or np.any(frame.lever_imu_to_antenna_body_m)
    ):
        raise ValueError("Require original ten-epoch zero-lever controls/variance/budget")
    epochs = [
        Epoch(
            provider.absolute(decoder.obslist[i].t),
            lambda p, obs=decoder.obslist[i]: provider.records(obs, p),
        )
        for i in indices
    ]
    slices = [
        stream.slice(a.gps_s, b.gps_s, max_gap_s=settings.max_imu_dt_s) for a, b in pairwise(epochs)
    ]
    return epochs, slices, seeds, frame, settings


def frozen_rates(prep, times, gps_support):
    if len(prep["admissions"]) != len(times):
        raise ValueError("Frozen rate coverage mismatch")
    rates = []
    for admission, stamp, support in zip(prep["admissions"], times, gps_support, strict=True):
        group = tuple(RangeRate(**r) for r in admission["rates"])
        if (
            admission["gps_s"] != stamp
            or any(r.gps_s != stamp or not r.satellite.startswith("G") for r in group)
            or not {r.satellite for r in group}.issubset(support)
        ):
            raise ValueError("Frozen GPS rate support/time mismatch")
        rates.append(group)
    return DopplerControls(tuple(rates), 1.0)


def replay_baseline(case, prep, epochs, slices, seeds, frame, doppler, baseline, bound, helper):
    factors = helper["build"](prep["controls"], epochs, slices)
    for i, group in enumerate(doppler.epochs):
        for r in group:
            factors.append(
                (
                    "doppler",
                    i,
                    range_rate_factor(
                        r,
                        gtsam.symbol("x", i),
                        gtsam.symbol("v", i),
                        gtsam.symbol("d", i),
                        frame,
                        1.0,
                    ),
                )
            )
    initial = gtsam.Values()
    for i, seed in enumerate(seeds):
        initial.insert(gtsam.symbol("x", i), seed.pose)
        initial.insert(gtsam.symbol("v", i), np.asarray(seed.velocity_enu_mps))
        initial.insert(gtsam.symbol("b", i), seed.bias)
        if prep["controls"]["admitted_satellites"][i]:
            initial.insert(gtsam.symbol("c", i), seed.clock_m)
        if doppler.epochs[i]:
            initial.insert(gtsam.symbol("d", i), 0.0)
    initial_cost = sum(f.error(initial) for _, _, f in factors)
    result = []
    for repeat in case["repeat_results"]:
        graph = bind(child(baseline, repeat["graph"]), repeat["sha256"], bound)
        if [r["gps_s"] for r in graph["epochs"]] != [e.gps_s for e in epochs]:
            raise ValueError("Saved/decoded timestamps differ")
        values = helper["saved_values"](graph["epochs"])
        for i, group in enumerate(doppler.epochs):
            row = graph["epochs"][i]
            if row["admitted_satellites"] != prep["controls"]["admitted_satellites"][i] or row[
                "admitted_doppler_satellites"
            ] != [r.satellite for r in group]:
                raise ValueError("Saved GPS code/rate admission changed")
            if group:
                values.insert(gtsam.symbol("d", i), float(row["clock_rate_mps"]))
        code_indices = {i: iter(prep["controls"]["admitted_satellites"][i]) for i in range(10)}
        rate_indices = {i: iter(doppler.epochs[i]) for i in range(10)}
        total = 0.0
        for family, i, factor in factors:
            total += factor.error(values)
            if family in ("code", "doppler"):
                sat = next(code_indices[i]) if family == "code" else next(rate_indices[i]).satellite
                field = "code_residuals_m" if family == "code" else "doppler_residuals_mps"
                if not np.isclose(
                    -factor.unwhitenedError(values)[0],
                    graph["epochs"][i][field][sat],
                    rtol=0,
                    atol=1e-8 if family == "code" else 1e-9,
                ):
                    raise ValueError("Saved residual mismatch")
        if (
            len(factors) != graph["factors"]
            or not np.isclose(total, graph["final_cost"], rtol=1e-10, atol=1e-8)
            or not np.isclose(initial_cost, graph["initial_cost"], rtol=1e-10, atol=1e-8)
        ):
            raise ValueError("Saved objective/count/initial-start mismatch")
        result.append(
            {
                "repeat": repeat["repeat"],
                "graph": repeat["graph"],
                "sha256": repeat["sha256"],
                "final_cost_difference": total - graph["final_cost"],
                "initial_cost_difference": initial_cost - graph["initial_cost"],
                "factor_count": len(factors),
            }
        )
    return result


def preflight(args):
    policy = json.loads(args.config.read_text())
    validate_policy(policy)
    bound = {str(args.config.resolve()): sha(args.config)}
    baseline = bind(args.baseline / "review.json", policy["baseline_review_sha256"], bound)
    boundary = bind(args.boundary, policy["boundary_verification_sha256"], bound)
    current = source_hashes()
    compatibility = compatible_sources(
        baseline["source_sha256"], current, policy["approved_source_changes"]
    )
    if (
        not boundary["complete"]
        or boundary["gps_record_parity"] != 358
        or boundary["gps_rate_parity"] != 322
    ):
        raise ValueError("Require completed GPS/Galileo boundary qualification")
    for path, h in boundary["input_sha256"].items():
        path = Path(path)
        if sha(path) != h:
            raise ValueError("Boundary input changed")
        bound[str(path.resolve())] = h
        if path.suffix == ".json" and json.loads(path.read_text())["source_sha256"] != current:
            raise ValueError("Qualified/current boundary sources differ")
    for path, h in baseline["input_sha256"].items():
        if sha(Path(path)) != h:
            raise ValueError("Historical bound input changed")
        bound[str(Path(path).resolve())] = h
    raw = {
        name: next(Path(p) for p in baseline["input_sha256"] if p.endswith(suffix))
        for name, suffix in [
            ("observations", ".obs"),
            ("navigation", ".rnx"),
            ("imu", "xsense_imu_medium_urban1_update.txt"),
        ]
    }
    output = check_new_file(
        args.output,
        inputs=[args.config, args.boundary],
        protected=[args.baseline, args.component, *[p.parent for p in raw.values()]],
    )
    output.mkdir(parents=True, exist_ok=False)
    artifacts, cases = {}, []
    try:
        if (
            not baseline["complete"]
            or baseline["truth_loaded"]
            or baseline["reserved_inspected"]
            or [c["window"] for c in baseline["cases"]] != policy["windows"]
        ):
            raise ValueError("Baseline scope mismatch")
        for path in HELPERS.values():
            bound[str(path)] = sha(path)
        helper = runpy.run_path(str(HELPERS["replay"]))
        provider, decoder = load_gps_galileo(
            args.component, raw["observations"], raw["navigation"], max_epochs=550
        )
        stream = xsens_stream(load_xsens(raw["imu"]))
        for base in baseline["cases"]:
            case = {
                "window": base["window"],
                "source_indices": base["source_indices"],
                "selected_epochs": base["selected_epochs"],
                "baseline_status": base["status"],
                "baseline_graphs": [
                    {"path": r["graph"], "sha256": r["sha256"]} for r in base["repeat_results"]
                ],
            }
            cases.append(case)
            if base["window"] == policy["deferred_window"]:
                if base["status"] != "original_geometry_failure" or base["repeat_results"]:
                    raise ValueError("Deferred baseline status changed")
                case.update(
                    status="deferred_original_geometry_failure", reason=policy["deferred_reason"]
                )
                continue
            if (
                base["status"] != "optimized"
                or len(base["repeat_results"]) != 2
                or not base["repeat_identical"]
            ):
                raise ValueError("Require converged identical original repeats")
            relative = base["window"] + "/preparation.json"
            original = bind(
                child(args.baseline, relative), baseline["artifact_sha256"][relative], bound
            )
            seedprep = bind(original["baseline_preparation"], original["baseline_sha256"], bound)
            if original["controls"] != seedprep["controls"]:
                raise ValueError("Original prior/admission controls differ")
            epochs, slices, seeds, frame, settings = context(
                seedprep, base["source_indices"], provider, decoder, stream
            )
            if [len(s.samples) for s in slices] != [s["pieces"] for s in seedprep["imu_slices"]]:
                raise ValueError("IMU slicing changed")
            doppler = frozen_rates(
                original, [e.gps_s for e in epochs], original["controls"]["admitted_satellites"]
            )
            case["baseline_replay"] = replay_baseline(
                base, seedprep, epochs, slices, seeds, frame, doppler, args.baseline, bound, helper
            )
            new_support, admissions = [], []
            for epoch, seed, gps in zip(
                epochs, seeds, original["controls"]["admitted_satellites"], strict=True
            ):
                gal, rejected = [], {}
                for r in epoch.records_at(frame.antenna(seed.pose)):
                    if not r.satellite.startswith("E"):
                        continue
                    result = evaluate_galileo(
                        r,
                        frame.antenna(seed.pose),
                        seed.clock_m,
                        constant_variance_m2=settings.code_variance_m2,
                    )
                    if result.usable:
                        gal.append(r.satellite)
                    else:
                        rejected[r.satellite] = result.reason
                if gal and not gps:
                    raise ValueError("Galileo epoch lacks original GPS anchor")
                new_support.append(list(gps) + gal)
                admissions.append({"gps_s": epoch.gps_s, "galileo": gal, "rejections": rejected})
            prep = {
                "controls": original["controls"],
                "seeds": seedprep["seeds"],
                "imu_slices": seedprep["imu_slices"],
                "gps_rate_admissions": original["admissions"],
                "mixed_admitted_satellites": new_support,
                "galileo_admissions": admissions,
                "galileo_offset_seeds_m": [0.0] * 10,
            }
            validate_preparation(prep, original, seedprep)
            path = output / base["window"] / "preparation.json"
            dump(path, prep)
            artifacts[str(path.relative_to(output))] = sha(path)
            case.update(
                status="prepared",
                preparation=str(path.relative_to(output)),
                galileo_per_epoch=[len(r["galileo"]) for r in admissions],
                gps_rates_per_epoch=[len(r) for r in doppler.epochs],
                frame=base["frame"],
            )
        unchanged(bound)
        dump(
            output / "plan.json",
            {
                "complete": True,
                "policy": policy,
                "input_sha256": bound,
                "artifact_sha256": artifacts,
                "source_sha256": current,
                "source_compatibility": compatibility,
                "baseline_root": str(args.baseline.resolve()),
                "raw": {k: str(v) for k, v in raw.items()},
                "truth_sha256": baseline["truth_sha256"],
                "runner_sha256": sha(Path(__file__)),
                "cases": cases,
                "optimization_run": False,
                "truth_loaded": False,
                "reserved_inspected": False,
                "command": sys.argv,
            },
        )
        print(
            json.dumps(
                [{k: c.get(k) for k in ("window", "status", "galileo_per_epoch")} for c in cases],
                indent=2,
            )
        )
    except Exception as error:
        dump(output / "failure.json", {"reason": str(error), "cases": cases})
        raise


def validate_preparation(prep, original, seedprep):
    if (
        prep["controls"] != original["controls"]
        or prep["controls"] != seedprep["controls"]
        or prep["seeds"] != seedprep["seeds"]
        or prep["imu_slices"] != seedprep["imu_slices"]
        or prep["gps_rate_admissions"] != original["admissions"]
        or prep["galileo_offset_seeds_m"] != [0.0] * 10
    ):
        raise ValueError("Original controls/starts/rates or offset seeds changed")
    if len(prep["mixed_admitted_satellites"]) != 10 or len(prep["galileo_admissions"]) != 10:
        raise ValueError("Prepared epoch coverage changed")
    for gps, mixed, admission in zip(
        prep["controls"]["admitted_satellites"],
        prep["mixed_admitted_satellites"],
        prep["galileo_admissions"],
        strict=True,
    ):
        gal = admission["galileo"]
        if (
            mixed != list(gps) + gal
            or len(set(mixed)) != len(mixed)
            or any(not sat.startswith("E") for sat in gal)
            or set(gal) & set(admission["rejections"])
        ):
            raise ValueError("Only declared Galileo additions are allowed")


def verified_plan(path, expected_sha256):
    if sha(Path(path)) != expected_sha256:
        raise ValueError("Frozen preflight plan hash mismatch")
    plan = json.loads(Path(path).read_text())
    validate_policy(plan["policy"])
    if (
        not plan["complete"]
        or plan["optimization_run"]
        or plan["truth_loaded"]
        or plan["reserved_inspected"]
        or plan["runner_sha256"] != sha(Path(__file__))
        or plan["source_sha256"] != source_hashes()
    ):
        raise ValueError("Preflight qualification/source changed; prepare a fresh plan")
    unchanged(plan["input_sha256"])
    for relative, h in plan["artifact_sha256"].items():
        if sha(child(Path(path).parent, relative)) != h:
            raise ValueError("Preflight artifact changed")
    return plan


def fit(args):
    plan = verified_plan(args.plan, args.expected_plan_sha256)
    protected = [
        args.plan.parent,
        args.component,
        Path(plan["baseline_root"]),
        *[Path(p).parent for p in plan["raw"].values()],
    ]
    output = check_new_file(args.output, protected=protected)
    output.mkdir(parents=True, exist_ok=False)
    inputs = dict(plan["input_sha256"])
    inputs[str(args.plan.resolve())] = sha(args.plan)
    artifacts, cases = {}, []
    try:
        provider, decoder = load_gps_galileo(
            args.component,
            Path(plan["raw"]["observations"]),
            Path(plan["raw"]["navigation"]),
            max_epochs=550,
        )
        stream = xsens_stream(load_xsens(Path(plan["raw"]["imu"])))
        dump(output / "protocol.json", plan)
        artifacts["protocol.json"] = sha(output / "protocol.json")
        for prepared in plan["cases"]:
            case = {
                k: prepared[k]
                for k in ("window", "source_indices", "selected_epochs", "baseline_graphs")
            }
            case["repeat_results"] = []
            cases.append(case)
            if prepared["status"] != "prepared":
                case.update(status=prepared["status"], reason=prepared["reason"])
                continue
            path = child(args.plan.parent, prepared["preparation"])
            prep = bind(path, plan["artifact_sha256"][prepared["preparation"]], inputs)
            oldpath = child(plan["baseline_root"], case["window"] + "/preparation.json")
            original = bind(oldpath, inputs[str(oldpath)], inputs)
            seedprep = bind(original["baseline_preparation"], original["baseline_sha256"], inputs)
            validate_preparation(prep, original, seedprep)
            epochs, slices, seeds, frame, settings = context(
                prep, case["source_indices"], provider, decoder, stream
            )
            if [len(s.samples) for s in slices] != [s["pieces"] for s in prep["imu_slices"]]:
                raise ValueError("Fit/preflight IMU slicing differs")
            ctrl = replace(
                controls(prep["controls"], seeds),
                admitted_satellites=tuple(tuple(s) for s in prep["mixed_admitted_satellites"]),
            )
            rates = frozen_rates(
                {"admissions": prep["gps_rate_admissions"]},
                [e.gps_s for e in epochs],
                prep["controls"]["admitted_satellites"],
            )
            case["frame"] = prepared["frame"]
            for repeat in (1, 2):
                result = {"repeat": repeat}
                start = time.perf_counter()
                try:
                    graph = solve_batch(
                        epochs,
                        [s.samples for s in slices],
                        seeds,
                        frame,
                        settings,
                        seed_provenance="Frozen original warm starts/priors and GPS code/IMU/Doppler; only Galileo code/offsets added",
                        controls=ctrl,
                        doppler=rates,
                        galileo_offsets_m=prep["galileo_offset_seeds_m"],
                    )
                    path = output / case["window"] / f"graph-{repeat}.json"
                    dump(path, graph)
                    artifacts[str(path.relative_to(output))] = sha(path)
                    result.update(
                        status="iteration_limit"
                        if graph["iteration_limit_reached"]
                        else "optimized",
                        graph=str(path.relative_to(output)),
                        sha256=sha(path),
                        iterations=graph["iterations"],
                        initial_cost=graph["initial_cost"],
                        final_cost=graph["final_cost"],
                    )
                except (ValueError, RuntimeError, FloatingPointError) as error:
                    result.update(status="failed", reason=str(error))
                    path = output / case["window"] / f"failure-{repeat}.json"
                    dump(path, result)
                    artifacts[str(path.relative_to(output))] = sha(path)
                result["runtime_s"] = time.perf_counter() - start
                case["repeat_results"].append(result)
            case["repeat_identical"] = (
                all("sha256" in r for r in case["repeat_results"])
                and len({r["sha256"] for r in case["repeat_results"]}) == 1
            )
            case["status"] = case["repeat_results"][0]["status"]
        unchanged(inputs)
        if source_hashes() != plan["source_sha256"]:
            raise ValueError("Core sources changed during fitting")
        dump(
            output / "review.json",
            {
                "complete": True,
                "accepted_real_baseline": False,
                "truth_loaded": False,
                "reserved_inspected": False,
                "policy": plan["policy"],
                "input_sha256": inputs,
                "artifact_sha256": artifacts,
                "source_sha256": plan["source_sha256"],
                "runner_sha256": sha(Path(__file__)),
                "baseline_root": plan["baseline_root"],
                "truth_sha256": plan["truth_sha256"],
                "cases": cases,
            },
        )
    except Exception as error:
        dump(output / "failure.json", {"reason": str(error), "cases": cases})
        raise


def evaluate(args):
    review = json.loads((args.fit / "review.json").read_text())
    validate_policy(review["policy"])
    if review["source_sha256"] != source_hashes() or review["runner_sha256"] != sha(Path(__file__)):
        raise ValueError("Evaluation qualification/source changed before truth parsing")
    unchanged(review["input_sha256"])
    runpy.run_path(str(HELPERS["evaluation"]))["evaluate"](args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command, names in [
        ("preflight", ("baseline", "boundary", "component", "config", "output")),
        ("fit", ("plan", "component", "output")),
        ("evaluate", ("fit", "truth", "output")),
    ]:
        p = sub.add_parser(command)
        for name in names:
            p.add_argument("--" + name, type=Path, required=True)
    sub.choices["fit"].add_argument("--expected-plan-sha256", required=True)
    args = parser.parse_args()
    {"preflight": preflight, "fit": fit, "evaluate": evaluate}[args.command](args)


if __name__ == "__main__":
    main()
