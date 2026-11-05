"""Truth-free comparison of the VCE smoke outputs (smoke.sh). No reference trajectory is read.

Reports, per start (uniform, goGPS): VCE convergence, components, pooling, bounds, variance
factors by row kind, component precision and runtime; the difference between the two maps;
and horizontal trajectory differences between cases (differences, not errors).

    uv run python experiments/vce_feasibility/compare_smoke.py results/full_sequence/vce_feasibility/smoke_N120
"""

import json
import sys
from pathlib import Path

import numpy as np

from gnss_imu_fgo.evaluation.fused import enu_frame

CAUCHY_K = 2.3849  # as in the Cauchy configs (Zhang 1997); used only to count down-weighting


def load(directory):
    summary = json.loads((directory / "summary.json").read_text())
    graph = json.loads((directory / "graph.json").read_text())
    return summary, graph


def antenna(graph):
    return np.array([e["antenna_ecef_m"] for e in graph["epochs"]])


def horizontal(a, b, rotation):
    d = (a - b) @ rotation  # ECEF -> ENU (columns of rotation are E, N, U)
    h = np.hypot(d[:, 0], d[:, 1])
    return {"mean": float(h.mean()), "p95": float(np.percentile(h, 95)), "max": float(h.max())}


def code_variances(summary, graph, directory):
    maps = graph.get("code_variances_m2")
    if maps is None:
        base = summary["config"]["settings"]["code_variance_m2"]
        maps = [{s: base for s in e["admitted_satellites"]} for e in graph["epochs"]]
    return maps


def residual_stats(summary, graph, directory):
    maps = code_variances(summary, graph, directory)
    z = np.array(
        [
            r / np.sqrt(maps[i][s])
            for i, e in enumerate(graph["epochs"])
            for s, r in e["code_residuals_m"].items()
        ]
    )
    weight = 1.0 / (1.0 + (z / CAUCHY_K) ** 2)
    return {
        "code_rows": int(z.size),
        "whitened_rms": float(np.sqrt(np.mean(z**2))),
        "fraction_cauchy_weight_below_0.5": float(np.mean(weight < 0.5)),
    }


def vce_summary(summary):
    v = summary["vce"]
    keys = (
        "iterations",
        "converged",
        "components",
        "initial_groups",
        "pooled_components",
        "pooled_code_rows",
        "code_rows",
        "confounded_merges",
        "floor_occupancy",
        "ceiling_occupancy",
        "theta_percentiles_m2_5_50_95",
        "row_sigma_percentiles_m_5_50_95",
        "variance_factors_by_kind",
        "precision",
        "runtime_s",
    )
    out = {k: v.get(k) for k in keys}
    out["pool_passes"] = len(v["pool_passes"])
    out["stage1_solve_and_vce_s"] = summary["solve_runtime_s"]
    out["truth_read"] = summary.get("truth_read")
    return out


def main():
    root = Path(sys.argv[1])
    cases = {p.name: p for p in sorted(root.iterdir()) if (p / "summary.json").exists()}
    loaded = {name: load(path) for name, path in cases.items()}
    if any(s.get("truth_read") is not False for s, _ in loaded.values()):
        raise SystemExit("A case was not run as a truth-free smoke (--max-epochs)")
    origin = antenna(loaded["uniform_stage1"][1])[0]
    rotation = enu_frame(origin)
    report = {"directory": str(root), "cases": sorted(cases)}
    report["vce"] = {
        start: vce_summary(loaded[f"{start}_stage1"][0]) for start in ("uniform", "gogps")
    }
    maps = {
        start: json.loads((cases[f"{start}_stage1"] / "vce_code_variances.json").read_text())
        for start in ("uniform", "gogps")
    }
    ratios = np.array(
        [
            np.log(maps["gogps"][i][s] / maps["uniform"][i][s])
            for i in range(len(maps["uniform"]))
            for s in maps["uniform"][i]
            if s in maps["gogps"][i]
        ]
    )
    support_equal = all(
        set(a) == set(b) for a, b in zip(maps["uniform"], maps["gogps"], strict=True)
    )
    names = {
        start: {row["name"] for row in loaded[f"{start}_stage1"][0]["vce"]["table"]}
        for start in ("uniform", "gogps")
    }
    report["start_effect"] = {
        "same_support": support_equal,
        "same_component_structure": names["uniform"] == names["gogps"],
        "components_only_in_uniform": sorted(names["uniform"] - names["gogps"]),
        "components_only_in_gogps": sorted(names["gogps"] - names["uniform"]),
        "row_log_ratio_gogps_over_uniform": {
            "median": float(np.median(ratios)),
            "median_abs": float(np.median(np.abs(ratios))),
            "p95_abs": float(np.percentile(np.abs(ratios), 95)),
            "fraction_abs_above_log_1.5": float(np.mean(np.abs(ratios) > np.log(1.5))),
        },
        "preliminary_solutions_horizontal_difference_m": horizontal(
            antenna(loaded["uniform_stage1"][1]), antenna(loaded["gogps_stage1"][1]), rotation
        ),
    }
    pairs = [
        ("uniform_l2", "gogps_l2", "A-L2: uniform start vs goGPS start"),
        ("uniform_cauchy", "gogps_cauchy", "A-C: uniform start vs goGPS start"),
        ("uniform_l2", "uniform_cauchy", "uniform start: A-L2 vs A-C"),
        ("gogps_l2", "gogps_cauchy", "goGPS start: A-L2 vs A-C"),
        ("uniform_stage1", "ref_uniform_cauchy", "U-L2 vs U-C"),
        ("gogps_stage1", "ref_gogps_cauchy", "G-L2 vs G-C"),
        ("uniform_l2", "uniform_stage1", "A-L2 (uniform start) vs U-L2"),
        ("gogps_l2", "gogps_stage1", "A-L2 (goGPS start) vs G-L2"),
        ("uniform_cauchy", "ref_gogps_cauchy", "A-C (uniform start) vs G-C"),
        ("ref_uniform_cauchy", "ref_gogps_cauchy", "U-C vs G-C"),
    ]
    report["trajectory_differences_m"] = {
        label: horizontal(antenna(loaded[a][1]), antenna(loaded[b][1]), rotation)
        for a, b, label in pairs
        if a in loaded and b in loaded
    }
    report["final_solves"] = {
        name: {
            "iterations": s["iterations"],
            "runtime_s": s["runtime_s"],
            "solve_runtime_s": s["solve_runtime_s"],
            **residual_stats(s, g, cases[name]),
        }
        for name, (s, g) in loaded.items()
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
