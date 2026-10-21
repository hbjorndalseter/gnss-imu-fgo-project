"""Frozen optional Doppler correction; fit and post-fit reference are separate commands."""

import argparse
import json
import sys
import time
from dataclasses import asdict
from itertools import pairwise
from pathlib import Path

import gtsam
import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.estimation.doppler import DopplerControls
from gnss_imu_fgo.estimation.fusion import Epoch, Frame, GraphControls, Settings, solve_batch
from gnss_imu_fgo.evaluation.fused import error_metrics, interpolate_reference
from gnss_imu_fgo.evaluation.fusion_seed_reference import compare_positions
from gnss_imu_fgo.evaluation.observation_quality import seed_from_json
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.gnss.range_rate import collect_rates
from gnss_imu_fgo.io.imu import xsens_stream
from gnss_imu_fgo.io.medium import load_ground_truth, load_xsens
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.workflow import source_hashes


def dump(path, data):
    write_new_text(path, json.dumps(data, indent=2, allow_nan=False) + "\n")


def jsonable(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    raise TypeError(type(value).__name__)


def read_bound(path, expected, bound):
    path = Path(path)
    if sha(path) != expected:
        raise ValueError("Artifact binding mismatch: " + str(path))
    bound[str(path.resolve())] = expected
    return json.loads(path.read_text())


def validate_policy(policy):
    if (
        policy["classification"] != "bounded_doppler_fusion_correction"
        or policy["rate_sigma_mps"] != 1.0
        or policy["loss"] != "l2"
        or policy["repeats"] != 2
        or policy["max_iterations"] != 30
        or policy["max_reference_gap_s"] != 1.1
        or len(policy["windows"]) != 6
        or len(set(policy["windows"])) != 6
        or policy["accepted_real_baseline"] is not False
    ):
        raise ValueError("Require the single declared Doppler protocol without tuning")


def fit(args):
    review_path = args.comparison / "review.json"
    control = json.loads(review_path.read_text())
    policy = json.loads(args.config.read_text())
    validate_policy(policy)
    if not control["complete"] or control["truth_loaded"] or control["reserved_inspected"]:
        raise ValueError("Require completed truth-free control comparison")
    protected = [
        args.comparison,
        args.component,
        args.raw,
        *[Path(p).parent for p in control["bound_original_and_bootstrap_artifacts"]],
    ]
    output = check_new_file(args.output, inputs=[review_path, args.config], protected=protected)
    output.mkdir(parents=True, exist_ok=False)
    hashes, artifacts, cases = {}, {}, []
    try:
        hashes[str(review_path.resolve())] = sha(review_path)
        hashes[str(args.config.resolve())] = sha(args.config)
        plan = read_bound(control["input_paths"]["plan"], control["input_sha256"]["plan"], hashes)
        if [w["id"] for w in plan["selected"]] != policy["windows"]:
            raise ValueError("Frozen window list differs from original plan")
        raw = {k: Path(control["input_paths"][k]) for k in ("observations", "navigation", "imu")}
        for k, path in raw.items():
            if not path.resolve().is_relative_to(args.raw.resolve()):
                raise ValueError("Raw inputs must be inside the declared raw root")
            if sha(path) != control["input_sha256"][k]:
                raise ValueError("Raw inputs changed")
            hashes[str(path.resolve())] = sha(path)
        sources = source_hashes()
        for name in (
            "gnss/provider.py",
            "gnss/load.py",
            "gnss/code_measurement.py",
            "estimation/initialize.py",
        ):
            if sources[name] != control["source_sha256"][name]:
                raise ValueError("Original measurement/initializer source changed: " + name)
        dump(
            output / "protocol.json",
            {
                "policy": policy,
                "input_sha256": hashes.copy(),
                "source_sha256": sources,
                "runner_sha256": sha(Path(__file__)),
                "truth_loaded": False,
                "truth_sha256_from_original": control["input_sha256"]["truth"],
                "command": sys.argv,
            },
        )
        provider, decoder = load_gps(
            args.component, raw["observations"], raw["navigation"], max_epochs=550
        )
        stream = xsens_stream(load_xsens(raw["imu"]))
        for w in plan["selected"]:
            identity = w["id"]
            matches = [
                c
                for c in control["cases"]
                if c["window"] == identity
                and c["arm"] == "warm_start_only"
                and c["motion_sigma_m"] == 1.0
            ]
            if len(matches) != 1:
                raise ValueError("Missing baseline case")
            base = matches[0]
            case = {
                "window": identity,
                "source_indices": w["source_indices"],
                "selected_epochs": len(w["source_indices"]),
                "baseline_status": base["status"],
                "baseline_graphs": base["graphs"],
                "repeat_results": [],
            }
            cases.append(case)
            if base["status"] != "optimized":
                case.update(
                    status="original_geometry_failure",
                    reason=base.get("reason", "bootstrap_failed"),
                )
                continue
            graphs = [
                read_bound(args.comparison / g["path"], g["sha256"], hashes) for g in base["graphs"]
            ]
            prep_path = (args.comparison / base["graphs"][0]["path"]).parent / "preparation.json"
            prep = read_bound(prep_path, base["preparation_sha256"], hashes)
            meta = prep["controls"]
            frame = Frame(**{k: np.asarray(v) for k, v in meta["frame"].items()})
            settings = Settings(**meta["settings"])
            if np.any(frame.lever_imu_to_antenna_body_m) or settings.max_iterations != 30:
                raise ValueError("Require unchanged zero-lever original budget")
            seeds = [seed_from_json(r) for r in prep["seeds"]]
            prior = gtsam.Pose3(np.asarray(meta["prior_pose"]))
            bv = np.asarray(meta["prior_bias_accel_gyro"])
            from gnss_imu_fgo.estimation.fusion import Seed

            controls = GraphControls(
                Seed(
                    prior,
                    np.asarray(meta["prior_velocity_enu_mps"]),
                    gtsam.imuBias.ConstantBias(bv[:3], bv[3:]),
                    seeds[0].clock_m,
                ),
                tuple(tuple(s) for s in meta["admitted_satellites"]),
                tuple(
                    gtsam.imuBias.ConstantBias(np.asarray(b[:3]), np.asarray(b[3:]))
                    for b in meta["integration_biases"]
                ),
            )
            epochs = [
                Epoch(
                    provider.absolute(decoder.obslist[i].t),
                    lambda p, obs=decoder.obslist[i]: provider.records(obs, p),
                )
                for i in w["source_indices"]
            ]
            if not np.allclose(
                [e.gps_s for e in epochs],
                [e["gps_s"] for e in graphs[0]["epochs"]],
                rtol=0,
                atol=1e-6,
            ):
                raise ValueError("Original/decoded epoch mismatch")
            slices = [
                stream.slice(a.gps_s, b.gps_s, max_gap_s=settings.max_imu_dt_s)
                for a, b in pairwise(epochs)
            ]
            if [len(s.samples) for s in slices] != [s["pieces"] for s in prep["imu_slices"]]:
                raise ValueError("Original IMU slice coverage changed")
            rates, admissions = [], []
            for i, (index, support) in enumerate(
                zip(w["source_indices"], controls.admitted_satellites, strict=True)
            ):
                frozen, rejected = collect_rates(
                    provider, decoder.obslist[index], frame.antenna(seeds[i].pose), support
                )
                rates.append(frozen)
                admissions.append(
                    {
                        "gps_s": epochs[i].gps_s,
                        "rates": [asdict(r) for r in frozen],
                        "rejections": rejected,
                    }
                )
            directory = output / identity
            directory.mkdir()
            boundprep = {
                "baseline_preparation": str(prep_path),
                "baseline_sha256": base["preparation_sha256"],
                "controls": meta,
                "admissions": admissions,
            }
            write_new_text(
                directory / "preparation.json",
                json.dumps(boundprep, default=jsonable, indent=2) + "\n",
            )
            artifacts[str((directory / "preparation.json").relative_to(output))] = sha(
                directory / "preparation.json"
            )
            case["rates_per_epoch"] = [len(r) for r in rates]
            case["frame"] = meta["frame"]
            for repeat in (1, 2):
                start = time.perf_counter()
                result = {"repeat": repeat}
                try:
                    graph = solve_batch(
                        epochs,
                        [s.samples for s in slices],
                        seeds,
                        frame,
                        settings,
                        seed_provenance="unchanged saved warm-arm starts and original priors; direct Doppler added",
                        controls=controls,
                        doppler=DopplerControls(tuple(rates), policy["rate_sigma_mps"]),
                    )
                    path = directory / f"graph-{repeat}.json"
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
                    dump(directory / f"failure-{repeat}.json", result)
                result["runtime_s"] = time.perf_counter() - start
                case["repeat_results"].append(result)
            case["repeat_identical"] = (
                all("sha256" in r for r in case["repeat_results"])
                and len({r["sha256"] for r in case["repeat_results"]}) == 1
            )
            case["status"] = case["repeat_results"][0]["status"]
        if any(sha(Path(p)) != h for p, h in hashes.items()):
            raise ValueError("Inputs changed during fitting")
        dump(
            output / "review.json",
            {
                "complete": True,
                "accepted_real_baseline": False,
                "truth_loaded": False,
                "reserved_inspected": False,
                "policy": policy,
                "truth_sha256": control["input_sha256"]["truth"],
                "input_sha256": hashes,
                "artifact_sha256": artifacts,
                "cases": cases,
                "source_sha256": sources,
                "runner_sha256": sha(Path(__file__)),
                "baseline_root": str(args.comparison.resolve()),
            },
        )
        print(
            json.dumps(
                [
                    {
                        k: c.get(k)
                        for k in ("window", "status", "repeat_identical", "rates_per_epoch")
                    }
                    for c in cases
                ],
                indent=2,
            )
        )
    except Exception as error:
        dump(
            output / "failure.json", {"reason": str(error), "cases": cases, "input_sha256": hashes}
        )
        raise


def discrepancy_metrics(rows):
    result = error_metrics(rows)
    if rows:
        values = np.asarray(rows)
        result["vertical_bias_m"] = float(values[:, 2].mean())
        for name, array in [
            ("horizontal_m", np.linalg.norm(values[:, :2], axis=1)),
            ("vertical_abs_m", np.abs(values[:, 2])),
            ("three_d_m", np.linalg.norm(values, axis=1)),
        ]:
            result[name]["mean"] = float(array.mean())
    return result


def evaluate(args):
    bound = {}
    review = read_bound(args.fit / "review.json", sha(args.fit / "review.json"), bound)
    output = check_new_file(
        args.output,
        protected=[
            args.fit,
            args.truth.parent.parent,
            *[Path(p).parent for p in review["input_sha256"]],
        ],
    )
    output.mkdir(parents=True, exist_ok=False)
    if not review["complete"] or review["truth_loaded"] or review["reserved_inspected"]:
        raise ValueError("Require completed truth-free fit")
    if sha(args.truth) != review["truth_sha256"]:
        raise ValueError("Original truth hash mismatch")
    for p, h in review["input_sha256"].items():
        if sha(Path(p)) != h:
            raise ValueError("Fit input changed")
    for name, h in review["artifact_sha256"].items():
        p = (args.fit / name).resolve()
        if not p.is_relative_to(args.fit.resolve()) or sha(p) != h:
            raise ValueError("Fit artifact changed")
    # All fit artifacts and settings are frozen before truth is parsed.
    truth = load_ground_truth(args.truth)
    cases = []
    pooled = {key: [] for key in ("new", "baseline", "qualified_new", "qualified_baseline")}
    for case in review["cases"]:
        result = {
            "window": case["window"],
            "selected_epochs": case["selected_epochs"],
            "status": case["status"],
            "repeat_identical": case.get("repeat_identical", False),
            "repeats": [],
        }
        cases.append(result)
        if not case["baseline_graphs"]:
            continue
        baseline_path = Path(review["baseline_root"]) / case["baseline_graphs"][0]["path"]
        baseline = read_bound(baseline_path, case["baseline_graphs"][0]["sha256"], bound)
        times = [e["gps_s"] for e in baseline["epochs"]]
        refs = interpolate_reference(
            truth, times, max_gap_s=review["policy"]["max_reference_gap_s"]
        )
        rotation = np.asarray(case["frame"]["enu_to_ecef"])
        for repeat in case["repeat_results"]:
            if "graph" not in repeat:
                result["repeats"].append(repeat)
                continue
            graph = read_bound(args.fit / repeat["graph"], repeat["sha256"], bound)
            cmp = compare_positions(graph["epochs"], baseline["epochs"], refs, rotation, times)
            qualified = (
                not graph["iteration_limit_reached"] and not baseline["iteration_limit_reached"]
            )
            result["repeats"].append(
                {
                    "repeat": repeat["repeat"],
                    "qualified": qualified,
                    "comparison": cmp,
                    "up_velocity_endpoints_mps": [
                        graph["epochs"][i]["velocity_enu_mps"][2] for i in (0, -1)
                    ],
                }
            )
            if repeat["repeat"] == 1:
                for row in cmp["rows"]:
                    if (
                        row["new_discrepancy_enu_m"] is not None
                        and row["archived_discrepancy_enu_m"] is not None
                    ):
                        pooled["new"].append(row["new_discrepancy_enu_m"])
                        pooled["baseline"].append(row["archived_discrepancy_enu_m"])
                        if qualified:
                            pooled["qualified_new"].append(row["new_discrepancy_enu_m"])
                            pooled["qualified_baseline"].append(row["archived_discrepancy_enu_m"])
    if sha(args.truth) != review["truth_sha256"] or any(
        sha(Path(p)) != h for p, h in bound.items()
    ):
        raise ValueError("Post-fit reference/bound artifact changed during evaluation")
    dump(
        output / "review.json",
        {
            "complete": True,
            "fit_recomputed": False,
            "reserved_scored": False,
            "accepted_real_baseline": False,
            "selected_epochs": sum(c["selected_epochs"] for c in cases),
            "fit_review_sha256": sha(args.fit / "review.json"),
            "truth_sha256": sha(args.truth),
            "cases": cases,
            "pooled": {k: discrepancy_metrics(v) for k, v in pooled.items()},
            "limits": "Raw exported reference point; all Q retained; antenna mapping/noise/timing unverified. "
            "All computed repeat-1 support and matching convergence-qualified support separate.",
        },
    )
    print(json.dumps({k: discrepancy_metrics(v) for k, v in pooled.items()}, indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    f = sub.add_parser("fit")
    for name in ("comparison", "component", "raw", "config", "output"):
        f.add_argument("--" + name, type=Path, required=True)
    e = sub.add_parser("evaluate")
    for name in ("fit", "truth", "output"):
        e.add_argument("--" + name, type=Path, required=True)
    args = p.parse_args()
    (fit if args.command == "fit" else evaluate)(args)


if __name__ == "__main__":
    main()
