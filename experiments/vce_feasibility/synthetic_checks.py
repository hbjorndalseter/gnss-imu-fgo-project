"""Synthetic feasibility checks for the bounded VCE checkpoint (derivation.md, section 6).

Known unequal satellite variances; identity; start weights; bias; AR(1) correlation;
time-varying variance versus block length; short tracks; sparse cost scaling. Synthetic truth
only, used to generate data and score these checks. Each case writes <out>/<case>.json (cases
are separate so each run stays short); "merge" combines them into <out>/synthetic.json.

    uv run python experiments/vce_feasibility/synthetic_checks.py results/full_sequence/vce_feasibility/synthetic all
    uv run python experiments/vce_feasibility/synthetic_checks.py <out> recovery   # one case
    uv run python experiments/vce_feasibility/synthetic_checks.py <out> merge
"""

import json
import sys
import time
from pathlib import Path

import numpy as np

from gnss_imu_fgo.estimation.vce import VceSpec, estimate
from gnss_imu_fgo.estimation.vce_synthetic import Satellite, problem, standard_constellation

EPOCHS = 300
REPS = 50
VARIANCES = [1.0, 4.0, 9.0, 25.0, 49.0, 100.0, 225.0, 400.0, 900.0, 2500.0]
SPEC = VceSpec(None, 10.0, 1e-3, 1e6, 200, 1e-8)


def by_name(report):
    """Individually estimated satellite components only (pooled/merged names are skipped)."""
    return {
        row["name"].split("@")[0]: row
        for row in report["table"]
        if "@" in row["name"] and "+" not in row["name"]
    }


def monte_carlo(make, spec=SPEC, reps=REPS, seed=0):
    rows = []
    for k in range(reps):
        rng = np.random.default_rng(seed + k)
        _, report = estimate(*problem(make(), EPOCHS, rng=rng), spec)
        rows.append(report)
    return rows


def summarize(reports, truth):
    out = {}
    for name, variance in truth.items():
        rows = [by_name(r)[name] for r in reports if name in by_name(r)]
        theta = np.array([row["theta_m2"] for row in rows])
        sd = np.array([row.get("relative_sd", np.nan) for row in rows])
        err = np.log(theta / variance)
        out[name] = {
            "true_m2": variance,
            "fraction_estimated_individually": len(rows) / len(reports),
            "mean_ratio": float(np.mean(theta / variance)),
            "empirical_sd_log": float(err.std(ddof=1)),
            "predicted_sd_log": float(np.nanmean(sd)),
            "sd_ratio": float(err.std(ddof=1) / np.nanmean(sd)),
            "coverage_2sd": float(np.mean(np.abs(err + sd**2 / 2) <= 2 * sd)),
            "mean_redundancy": float(np.mean([row["redundancy"] for row in rows])),
        }
    return out


def case_recovery():
    reports = monte_carlo(lambda: standard_constellation(EPOCHS, VARIANCES))
    return summarize(reports, {f"G{k + 1:02d}": v for k, v in enumerate(VARIANCES)})


def case_identity():
    reports = monte_carlo(lambda: standard_constellation(EPOCHS, [100.0] * 10), seed=1000)
    return summarize(reports, {f"G{k + 1:02d}": 100.0 for k in range(10)})


def case_start():
    """Uniform 100 m² start versus a heterogeneous goGPS-like start on identical data."""
    sats = standard_constellation(EPOCHS, VARIANCES)
    one_step = VceSpec(None, 10.0, 1e-3, 1e6, 1, 1e-8, precision=False, scoring_switch=None)
    diffs, first = [], []
    for k in range(20):
        mult = np.exp(np.random.default_rng(500 + k).normal(0.0, 1.0, (len(sats), EPOCHS)))
        names = [s.name for s in sats]

        def hetero(s, e, mult=mult, names=names):
            return 30.0 * mult[names.index(s.name), e]

        data_u = problem(sats, EPOCHS, rng=np.random.default_rng(2000 + k))
        data_h = problem(sats, EPOCHS, rng=np.random.default_rng(2000 + k), start_m2=hetero)
        v_u, _ = estimate(*data_u, SPEC)
        v_h, _ = estimate(*data_h, SPEC)
        diffs.append(float(np.max(np.abs(np.log(v_u / v_h)))))
        f_u, _ = estimate(*data_u, one_step)
        f_h, _ = estimate(*data_h, one_step)
        first.append(float(np.max(np.abs(np.log(f_u / f_h)))))
    return {
        "converged_max_abs_log_difference": max(diffs),
        "single_step_max_abs_log_difference_median": float(np.median(first)),
        "note": "linear model: the start affects only the iteration path; in the graph it also "
        "enters through the nonlinear linearization point (measured in the Medium smoke)",
    }


def case_bias():
    def make():
        sats = standard_constellation(EPOCHS, VARIANCES)
        sats[3] = Satellite("G04", 25.0, 0, EPOCHS - 1, 0.0, 10.0)
        return sats

    reports = monte_carlo(make, seed=3000)
    out = summarize(reports, {f"G{k + 1:02d}": v for k, v in enumerate(VARIANCES)})
    out["note"] = "G04 has a constant 10 m bias on 25 m²; bias² = 100 m² is partly absorbed"
    return out


def case_ar1(rho, reps=25):
    reports = monte_carlo(
        lambda: standard_constellation(EPOCHS, VARIANCES, rho=rho), reps=reps, seed=4000
    )
    out = summarize(reports, {f"G{k + 1:02d}": v for k, v in enumerate(VARIANCES)})
    out["note"] = (
        f"AR(1) rho={rho} code errors (correlation time {-1 / np.log(rho):.0f} epochs), {reps} reps"
    )
    return out


def case_blocks(rho, reps=15, blocks=(None, 150, 60, 30)):
    """Half the satellites switch 4 -> 400 m² mid-drive; others constant 25 m²."""
    half = EPOCHS // 2

    def make(rho):
        sats = []
        for k in range(10):
            name = f"G{k + 1:02d}"
            if k % 2 == 0:
                sats += [
                    Satellite(name, 4.0, 0, half - 1, rho),
                    Satellite(name, 400.0, half, EPOCHS - 1, rho),
                ]
            else:
                sats.append(Satellite(name, 25.0, 0, EPOCHS - 1, rho))
        return sats

    def row_truth(sats, tags, code):
        lookup = {}
        for s in sats:
            for e in range(s.first, s.last + 1):
                lookup[s.name, e] = s.variance_m2
        return np.array([lookup[tags[i].satellite, tags[i].epoch] for i in code])

    out = {}
    for block in blocks:
        spec = VceSpec(block, 10.0, 1e-3, 1e6, 200, 1e-8, precision=False)
        errs, components = [], []
        for k in range(reps):
            sats = make(rho)
            data = problem(sats, EPOCHS, rng=np.random.default_rng(5000 + k))
            v, report = estimate(*data, spec)
            errs.append(np.log(v / row_truth(sats, data[2], data[3])))
            components.append(report["components"])
        errs = np.concatenate(errs)
        out[f"block_{block}"] = {
            "rms_log_error": float(np.sqrt(np.mean(errs**2))),
            "median_abs_log_error": float(np.median(np.abs(errs))),
            "mean_components": float(np.mean(components)),
        }
    return out


def case_short():
    out = {}
    for r_min in (5.0, 10.0, 20.0):
        spec = VceSpec(None, r_min, 1e-3, 1e6, 200, 1e-8)
        sats = standard_constellation(
            EPOCHS, VARIANCES, short=[(3, 100.0), (5, 100.0), (8, 100.0), (12, 100.0), (20, 100.0)]
        )
        _, report = estimate(*problem(sats, EPOCHS, rng=np.random.default_rng(6000)), spec)
        out[f"r_min_{r_min}"] = {
            "pooled_initial_groups": report["pooled_initial_groups"],
            "pooled_components": report["pooled_components"],
            "short_components": [
                {k: row.get(k) for k in ("name", "rows", "redundancy", "theta_m2", "relative_sd")}
                for row in report["table"]
                if row["name"].startswith(("E", "pool"))
            ],
        }
    return out


def case_cost(sizes=(100, 200, 400, 800)):
    out = []
    for epochs in sizes:
        sats = standard_constellation(epochs, list(np.geomspace(1, 2500, 15)))
        data = problem(sats, epochs, rng=np.random.default_rng(7000))
        t0 = time.perf_counter()
        _, report = estimate(*data, VceSpec(None, 10.0, 1e-3, 1e6, 200, 1e-8, precision=False))
        t1 = time.perf_counter()
        estimate(*data, VceSpec(None, 10.0, 1e-3, 1e6, 1, 1e-8, scoring_switch=None))
        t2 = time.perf_counter()
        out.append(
            {
                "epochs": epochs,
                "code_rows": int(data[3].size),
                "states": int(data[0].shape[1]),
                "iterations": report["iterations"],
                "estimate_s": t1 - t0,
                "one_iteration_plus_precision_s": t2 - t1,
            }
        )
    return out


CASES = {
    "recovery": case_recovery,
    "identity": case_identity,
    "start": case_start,
    "bias": case_bias,
    "ar1_0.9": lambda: case_ar1(0.9),
    "ar1_0.98": lambda: case_ar1(0.98, reps=12),
    "blocks_white": lambda: case_blocks(0.0, reps=6),
    **{
        f"blocks_ar1_0.95_{b}": (lambda b=b: case_blocks(0.95, reps=3, blocks=(b,)))
        for b in (None, 150, 60, 30)
    },
    "short": case_short,
    **{f"cost_{e}": (lambda e=e: case_cost((e,))) for e in (100, 200, 400, 800)},
}


def main():
    out, case = Path(sys.argv[1]), sys.argv[2]
    out.mkdir(parents=True, exist_ok=True)
    if case == "merge":
        merged = {"schema": 1, "epochs": EPOCHS, "reps": REPS, "spec": SPEC.__dict__}
        for name in CASES:
            path = out / f"{name}.json"
            merged[name] = json.loads(path.read_text()) if path.exists() else None
        (out / "synthetic.json").write_text(json.dumps(merged, indent=2, default=str) + "\n")
        print(f"Merged {sum(v is not None for k, v in merged.items() if k in CASES)} cases")
        return
    for name in CASES if case == "all" else [case]:
        started = time.perf_counter()
        result = CASES[name]()
        result = {"result": result, "runtime_s": time.perf_counter() - started}
        (out / f"{name}.json").write_text(json.dumps(result, indent=2, default=str) + "\n")
        print(f"{name}: {result['runtime_s']:.1f} s", flush=True)


if __name__ == "__main__":
    main()
