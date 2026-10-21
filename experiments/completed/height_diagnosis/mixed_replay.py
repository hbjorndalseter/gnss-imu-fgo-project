"""Replay saved 0480 mixed objective and fixed height probes; never fit a trajectory."""

import argparse
import json
import runpy
from collections import defaultdict
from pathlib import Path

import gtsam
import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.estimation.doppler import range_rate_factor
from gnss_imu_fgo.estimation.fusion import code_factor
from gnss_imu_fgo.gnss.load import load_gps_galileo
from gnss_imu_fgo.io.imu import xsens_stream
from gnss_imu_fgo.io.medium import load_xsens
from gnss_imu_fgo.io.output import check_new_file
from gnss_imu_fgo.workflow import source_hashes

ROOT = Path(__file__).resolve().parents[3]
H = runpy.run_path(str(ROOT / "experiments/completed/vertical_replay/run.py"))
P = runpy.run_path(str(ROOT / "experiments/completed/galileo_fusion/run.py"))


def profile(factors, values):
    """Eliminate independent GPS c and Galileo c+g means, including c/g coupling."""
    groups = defaultdict(list)
    for family, i, factor in factors:
        if family in ("gps_code", "galileo_code"):
            groups[i, family].append(float(factor.unwhitenedError(values)[0]))
    out = gtsam.Values(values)
    for i in sorted({i for i, _ in groups}):
        gps = float(np.mean(groups[i, "gps_code"]))
        out.update(gtsam.symbol("c", i), values.atDouble(gtsam.symbol("c", i)) - gps)
        if (i, "galileo_code") in groups:
            gal = float(np.mean(groups[i, "galileo_code"]))
            out.update(gtsam.symbol("g", i), values.atDouble(gtsam.symbol("g", i)) + gps - gal)
    return out


def diagnose(factors, values, times, shift):
    costs = H["factor_costs"]
    base, residuals = costs(factors, values)
    modes = {}
    for profiled in (False, True):

        def probe(amount, profiled=profiled):
            v = H["vertical_mode"](values, times, amount, drift=False)
            return costs(factors, profile(factors, v) if profiled else v)[0]

        zero = probe(0)
        differences = []
        for h in (0.1, 0.05):
            plus, minus = probe(h), probe(-h)
            differences.append(
                {
                    "step_m": h,
                    "families": {
                        k: {
                            "gradient_per_m": (plus[k] - minus[k]) / (2 * h),
                            "curvature_per_m2": (plus[k] + minus[k] - 2 * zero[k]) / h**2,
                        }
                        for k in zero
                    },
                }
            )
        modes["profiled" if profiled else "fixed_clocks"] = {
            "zero_costs": zero,
            "finite_differences": differences,
            "probes": [
                {
                    "shift_m": s,
                    "family_costs": probe(s),
                    "cost_delta": {k: v - zero[k] for k, v in probe(s).items()},
                }
                for s in (-1.0, 1.0, shift)
            ],
        }
    return {"family_costs": base, "factor_residuals": residuals, "modes": modes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("fit", "preflight", "reference", "component", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    a = parser.parse_args()
    bound = {}

    def read(path, expected=None):
        path = Path(path).resolve()
        digest = sha(path)
        if expected is not None and digest != expected:
            raise ValueError("Artifact binding mismatch: " + str(path))
        bound[str(path)] = digest
        return json.loads(path.read_text())

    fit = read(a.fit / "review.json")
    plan = read(a.fit / "protocol.json", fit["artifact_sha256"]["protocol.json"])
    ref = read(a.reference / "review.json")
    if (
        not fit["complete"]
        or fit["truth_loaded"]
        or fit["reserved_inspected"]
        or ref["fit_recomputed"]
        or ref["reserved_scored"]
        or ref["fit_review_sha256"] != sha(a.fit / "review.json")
        or source_hashes() != fit["source_sha256"]
    ):
        raise ValueError("Scope/source/reference binding mismatch")
    for p, digest in fit["input_sha256"].items():
        if sha(Path(p)) != digest:
            raise ValueError("Input changed: " + p)
        bound[p] = digest
    output = check_new_file(
        a.output,
        protected=[a.fit, a.preflight, a.reference, a.component, *[Path(p).parent for p in bound]],
    )
    case = next(c for c in plan["cases"] if c["window"] == "window_0480")
    prep = read(a.preflight / case["preparation"], plan["artifact_sha256"][case["preparation"]])
    graphs = [
        read(a.fit / r["graph"], r["sha256"])
        for r in next(c for c in fit["cases"] if c["window"] == "window_0480")["repeat_results"]
    ]
    if graphs[0] != graphs[1]:
        raise ValueError("Repeats differ")
    graph = graphs[0]
    provider, decoder = load_gps_galileo(
        a.component,
        Path(plan["raw"]["observations"]),
        Path(plan["raw"]["navigation"]),
        max_epochs=490,
    )
    epochs, slices, _, frame, settings = P["context"](
        prep,
        case["source_indices"],
        provider,
        decoder,
        xsens_stream(load_xsens(Path(plan["raw"]["imu"]))),
    )
    times = [e.gps_s for e in epochs]
    if times != [r["gps_s"] for r in graph["epochs"]]:
        raise ValueError("Timestamp mismatch")
    factors = H["build"](prep["controls"], epochs, slices)
    factors = [("gps_code" if f == "code" else f, i, factor) for f, i, factor in factors]
    rates = P["frozen_rates"](
        {"admissions": prep["gps_rate_admissions"]}, times, prep["controls"]["admitted_satellites"]
    )
    values = H["saved_values"](graph["epochs"])
    for i, row in enumerate(graph["epochs"]):
        values.insert(gtsam.symbol("d", i), float(row["clock_rate_mps"]))
        values.insert(gtsam.symbol("g", i), float(row["galileo_offset_m"]))
        for sat in prep["mixed_admitted_satellites"][i]:
            if sat.startswith("E"):
                factors.append(
                    (
                        "galileo_code",
                        i,
                        code_factor(
                            epochs[i],
                            sat,
                            gtsam.symbol("x", i),
                            gtsam.symbol("c", i),
                            frame,
                            settings.code_variance_m2,
                            galileo_offset_key=gtsam.symbol("g", i),
                        ),
                    )
                )
        for rate in rates.epochs[i]:
            factors.append(
                (
                    "gps_doppler",
                    i,
                    range_rate_factor(
                        rate,
                        gtsam.symbol("x", i),
                        gtsam.symbol("v", i),
                        gtsam.symbol("d", i),
                        frame,
                        1.0,
                    ),
                )
            )
    # Check every saved measurement residual as well as the aggregate cost.
    satellites = {
        (i, "gps_code"): iter(s) for i, s in enumerate(prep["controls"]["admitted_satellites"])
    }
    satellites.update(
        {
            (i, "galileo_code"): iter(s for s in group if s.startswith("E"))
            for i, group in enumerate(prep["mixed_admitted_satellites"])
        }
    )
    satellites.update(
        {
            (i, "gps_doppler"): iter(r.satellite for r in group)
            for i, group in enumerate(rates.epochs)
        }
    )
    for family, i, factor in factors:
        if (i, family) in satellites:
            sat = next(satellites[i, family])
            field = "doppler_residuals_mps" if family == "gps_doppler" else "code_residuals_m"
            if not np.isclose(
                -factor.unwhitenedError(values)[0],
                graph["epochs"][i][field][sat],
                rtol=0,
                atol=1e-8,
            ):
                raise ValueError("Residual mismatch")
    rc = next(c for c in ref["cases"] if c["window"] == "window_0480")
    rows = rc["repeats"][0]["comparison"]["rows"]
    if [r["gps_s"] for r in rows] != times:
        raise ValueError("Reference timestamps mismatch")
    shift = -float(np.mean([r["new_discrepancy_enu_m"][2] for r in rows]))
    result = diagnose(factors, values, times, shift)
    total = sum(result["family_costs"].values())
    if len(factors) != graph["factors"] or not np.isclose(
        total, graph["final_cost"], rtol=0, atol=1e-8
    ):
        raise ValueError("Saved objective mismatch")
    P["unchanged"](bound)
    report = {
        "complete": True,
        "optimization_run": False,
        "raw_truth_loaded": False,
        "saved_reference_used_for_diagnostic_shift_only": True,
        "reserved_scored": False,
        "accepted_real_baseline": False,
        "window": "window_0480",
        "recorded_cost": graph["final_cost"],
        "replayed_cost": total,
        "cost_difference": total - graph["final_cost"],
        "factor_count": len(factors),
        "reference_mean_up_m": -shift,
        "input_sha256": bound,
        "source_sha256": source_hashes(),
        "script_sha256": sha(Path(__file__)),
        **result,
        "limits": "Conditional coherent ENU Up translation only; horizontal/rotation/velocity/bias "
        "fixed. Raw GNSS/IMU read only to reconstruct saved factors. No optimizer, "
        "parameter selection, new trajectory score or unique fault attribution.",
    }
    output.mkdir(parents=True, exist_ok=False)
    P["dump"](output / "review.json", report)
    print(
        json.dumps(
            {k: report[k] for k in ("cost_difference", "reference_mean_up_m", "family_costs")},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
