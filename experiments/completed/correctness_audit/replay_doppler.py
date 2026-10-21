"""Reconstruct current saved Doppler objectives; never optimize or load truth."""

import argparse
import json
import runpy
from itertools import pairwise
from pathlib import Path

import gtsam
import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.estimation.doppler import range_rate_factor
from gnss_imu_fgo.estimation.fusion import Epoch
from gnss_imu_fgo.evaluation.fused import error_metrics
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.gnss.range_rate import RangeRate
from gnss_imu_fgo.io.imu import xsens_stream
from gnss_imu_fgo.io.medium import load_xsens
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.workflow import source_hashes


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("fit", "reference", "component", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    args = p.parse_args()
    inputs = {}

    def read(path, expected=None):
        path = Path(path)
        digest = sha(path)
        if expected is not None and expected != digest:
            raise ValueError("Changed artifact: " + str(path))
        inputs[str(path.resolve())] = digest
        return json.loads(path.read_text())

    fit = read(args.fit / "review.json")
    output = check_new_file(
        args.output,
        protected=[
            args.fit,
            args.reference,
            args.component,
            *[Path(p).parent for p in fit["input_sha256"]],
        ],
    )
    if not fit["complete"] or fit["truth_loaded"] or fit["reserved_inspected"]:
        raise ValueError("Require complete original-support truth-free fit")
    for path, h in fit["input_sha256"].items():
        if sha(Path(path)) != h:
            raise ValueError("Changed bound input")
        inputs[path] = h
    if source_hashes() != fit["source_sha256"]:
        raise ValueError("Fitted core source differs; review compatibility before replay")
    raw = {}
    for path in fit["input_sha256"]:
        path = Path(path)
        if path.name.endswith(".obs"):
            raw["obs"] = path
        elif path.name.endswith(".rnx"):
            raw["nav"] = path
        elif path.name == "xsense_imu_medium_urban1_update.txt":
            raw["imu"] = path
    provider, decoder = load_gps(args.component, raw["obs"], raw["nav"], max_epochs=550)
    stream = xsens_stream(load_xsens(raw["imu"]))
    helper = Path(__file__).resolve().parents[1] / "vertical_replay/run.py"
    tools = runpy.run_path(str(helper))
    results = []
    for case in fit["cases"]:
        row = {
            "window": case["window"],
            "selected_epochs": case["selected_epochs"],
            "status": case["status"],
        }
        results.append(row)
        if not case["repeat_results"]:
            if case["status"] != "original_geometry_failure":
                raise ValueError("Unexplained unexecuted case")
            continue
        directory = args.fit / case["window"]
        prep = read(
            directory / "preparation.json",
            fit["artifact_sha256"][case["window"] + "/preparation.json"],
        )
        meta = prep["controls"]
        epochs = [
            Epoch(
                provider.absolute(decoder.obslist[i].t),
                lambda pos, obs=decoder.obslist[i]: provider.records(obs, pos),
            )
            for i in case["source_indices"]
        ]
        slices = [
            stream.slice(a.gps_s, b.gps_s, max_gap_s=meta["settings"]["max_imu_dt_s"])
            for a, b in pairwise(epochs)
        ]
        factors = tools["build"](meta, epochs, slices)
        frame = tools["Frame"](**{k: np.asarray(v) for k, v in meta["frame"].items()})
        rates = []
        for i, admission in enumerate(prep["admissions"]):
            if abs(admission["gps_s"] - epochs[i].gps_s) > 1e-6:
                raise ValueError("Rate admission timestamp mismatch")
            rates.append(tuple(RangeRate(**r) for r in admission["rates"]))
            if not {r.satellite for r in rates[-1]}.issubset(meta["admitted_satellites"][i]):
                raise ValueError("Rate/code support mismatch")
            for r in rates[-1]:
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
                            fit["policy"]["rate_sigma_mps"],
                        ),
                    )
                )
        repeats = []
        for record in case["repeat_results"]:
            graph = read(args.fit / record["graph"], record["sha256"])
            if [r["gps_s"] for r in graph["epochs"]] != [e.gps_s for e in epochs]:
                raise ValueError("Graph timestamp mismatch")
            values = tools["saved_values"](graph["epochs"])
            for i, rs in enumerate(rates):
                erow = graph["epochs"][i]
                if set(erow["admitted_satellites"]) != set(meta["admitted_satellites"][i]) or set(
                    erow["admitted_doppler_satellites"]
                ) != {r.satellite for r in rs}:
                    raise ValueError("Graph code/rate admissions differ")
                if rs:
                    values.insert(gtsam.symbol("d", i), float(erow["clock_rate_mps"]))
                for r in rs:
                    f = range_rate_factor(
                        r,
                        gtsam.symbol("x", i),
                        gtsam.symbol("v", i),
                        gtsam.symbol("d", i),
                        frame,
                        fit["policy"]["rate_sigma_mps"],
                    )
                    if not np.isclose(
                        -f.unwhitenedError(values)[0],
                        erow["doppler_residuals_mps"][r.satellite],
                        atol=1e-9,
                        rtol=0,
                    ):
                        raise ValueError("Saved Doppler residual mismatch")
            for i, erow in enumerate(graph["epochs"]):
                code_factors = [f for family, j, f in factors if family == "code" and j == i]
                for sat, f in zip(meta["admitted_satellites"][i], code_factors, strict=True):
                    if not np.isclose(
                        -f.unwhitenedError(values)[0],
                        erow["code_residuals_m"][sat],
                        atol=1e-8,
                        rtol=0,
                    ):
                        raise ValueError("Saved code residual mismatch")
            costs, _ = tools["factor_costs"](factors, values)
            total = sum(costs.values())
            if len(factors) != graph["factors"] or not np.isclose(
                total, graph["final_cost"], rtol=1e-10, atol=1e-8
            ):
                raise ValueError("Saved objective/count mismatch")
            repeats.append(
                {
                    "repeat": record["repeat"],
                    "recorded_cost": graph["final_cost"],
                    "cost_difference": total - graph["final_cost"],
                    "family_costs": costs,
                    "factor_count": len(factors),
                }
            )
        row["repeats"] = repeats
    reference = read(args.reference / "review.json")
    if (
        reference["fit_review_sha256"] != sha(args.fit / "review.json")
        or reference["truth_sha256"] != fit["truth_sha256"]
        or reference["reserved_scored"]
        or reference["fit_recomputed"]
    ):
        raise ValueError("Reference/fit binding mismatch")
    paired = {"new": [], "baseline": []}
    for case, ref in zip(fit["cases"], reference["cases"], strict=True):
        if case["window"] != ref["window"] or case["selected_epochs"] != ref["selected_epochs"]:
            raise ValueError("Reference selection mismatch")
        if not case["repeat_results"]:
            if ref["repeats"]:
                raise ValueError("Failed geometry gained reference scores")
            continue
        base = read(
            Path(fit["baseline_root"]) / case["baseline_graphs"][0]["path"],
            case["baseline_graphs"][0]["sha256"],
        )
        nav = np.asarray(case["frame"]["enu_to_ecef"])
        for repeat, refrepeat in zip(case["repeat_results"], ref["repeats"], strict=True):
            graph = read(args.fit / repeat["graph"], repeat["sha256"])
            for new, old, r in zip(
                graph["epochs"], base["epochs"], refrepeat["comparison"]["rows"], strict=True
            ):
                if new["gps_s"] != old["gps_s"] or new["gps_s"] != r["gps_s"]:
                    raise ValueError("Reference time alignment mismatch")
                if r["new_discrepancy_enu_m"] is None or r["archived_discrepancy_enu_m"] is None:
                    continue
                delta = nav.T @ (
                    np.asarray(new["antenna_ecef_m"]) - np.asarray(old["antenna_ecef_m"])
                )
                np.testing.assert_allclose(
                    np.asarray(r["new_discrepancy_enu_m"]) - r["archived_discrepancy_enu_m"],
                    delta,
                    atol=1e-8,
                )
                if repeat["repeat"] == 1:
                    paired["new"].append(r["new_discrepancy_enu_m"])
                    paired["baseline"].append(r["archived_discrepancy_enu_m"])
    for key, rows in paired.items():
        metrics = error_metrics(rows)
        if metrics["epochs"] != reference["pooled"][key]["epochs"]:
            raise ValueError("Pooled support mismatch")
        for axis in ("horizontal_m", "vertical_abs_m", "three_d_m"):
            for stat in ("rmse", "median", "p95", "max"):
                if not np.isclose(
                    metrics[axis][stat], reference["pooled"][key][axis][stat], atol=1e-10, rtol=0
                ):
                    raise ValueError("Pooled metric mismatch")
    if any(sha(Path(p)) != h for p, h in inputs.items()):
        raise ValueError("Input changed during replay")
    report = {
        "complete": True,
        "optimization_run": False,
        "truth_loaded": False,
        "reserved_scored": False,
        "input_sha256": inputs,
        "script_sha256": sha(Path(__file__)),
        "helper_sha256": sha(helper),
        "results": results,
        "reference_paired_epochs": len(paired["new"]),
        "reference_pairing_and_metrics": "pass",
    }
    write_new_text(output, json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                "cases": len(results),
                "replayed_graphs": sum(len(r.get("repeats", [])) for r in results),
                "max_cost_difference": max(
                    abs(x["cost_difference"]) for r in results for x in r.get("repeats", [])
                ),
            }
        )
    )


if __name__ == "__main__":
    main()
