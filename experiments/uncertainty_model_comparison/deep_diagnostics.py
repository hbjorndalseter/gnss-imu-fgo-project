"""D58: explanatory diagnostics of the frozen Deep result, as declared in
docs/decision-briefs/2026-11-08-deep-results.md (section M), before computing.

- M1 (truth-free): weight concentration per cell from the code-variance map its final solve
  used (effective satellites, top-satellite share), and the two satellites with the largest
  mean share in the A primary map.
- M1b (truth-free): per-system code-residual means, accelerometer bias against G-L2.
- M2 (labelled truth diagnostic): per epoch d = |e_A| - |e_G| (horizontal, antenna point,
  the frozen scorer's epochs); Spearman rho(d, A top share) with moving-block bootstrap
  intervals (30 s and 60 s blocks, 4,000 draws, seed 0, gap-aware); mean d by tertile of the
  share; the fraction of the 5% largest |e_A| epochs in the top tertile.
- M3: rho(d, admitted satellites), the weak-geometry alternative.

Explanatory only: nothing here changes a claim class or feeds back into a method. Reads the
root's graph.json files and, for M2 only, the reference file (after the freeze).

    python experiments/uncertainty_model_comparison/deep_diagnostics.py ROOT \\
        --truth REFERENCE.txt [--verdict] [--output ROOT/diagnostics/d58.json]

`--verdict` applies the declared reading rule (Deep); without it the statistics are
reported as context (Medium).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

from gnss_imu_fgo.evaluation import credibility as cred
from gnss_imu_fgo.evaluation.block_bootstrap import bootstrap_statistics
from gnss_imu_fgo.io.medium import load_ground_truth

CELLS = (
    "U-L2", "U-C", "G-L2", "G-C", "A-L2", "A-C", "A-L2-norm", "A-C-norm", "A-L2-r10", "A-C-r10"
)  # fmt: skip
PAIRS = (("A-L2", "G-L2"), ("A-C", "G-C"))
UNIFORM_M2 = 100.0
BLOCKS_S = (30, 60)
DRAWS, SEED = 4000, 0


def code_maps(graph: dict) -> list[dict]:
    """Per-epoch code variances of the final solve (uniform 100 m^2 when none is stored)."""
    if graph.get("code_variances_m2"):
        return graph["code_variances_m2"]
    return [{s: UNIFORM_M2 for s in (e.get("admitted_satellites") or [])} for e in graph["epochs"]]


def epoch_weights(row: dict):
    """(effective satellites, top-satellite share, satellite count, normalized shares)."""
    if not row:
        return np.nan, np.nan, 0, {}
    sats = list(row)
    w = np.array([1.0 / row[s] for s in sats])
    share = w / w.sum()
    return float(1 / np.sum(share**2)), float(share.max()), len(sats), dict(zip(sats, share))


def concentration(maps) -> dict:
    stats = [epoch_weights(row) for row in maps]
    n_eff = np.array([s[0] for s in stats])
    top = np.array([s[1] for s in stats])
    ok = np.isfinite(n_eff)
    return {
        "epochs": int(ok.sum()),
        "effective_satellites_median": float(np.median(n_eff[ok])),
        "effective_satellites_p10": float(np.percentile(n_eff[ok], 10)),
        "top_share_median": float(np.median(top[ok])),
        "top_share_p90": float(np.percentile(top[ok], 90)),
        "epochs_top_share_above_half": float(np.mean(top[ok] > 0.5)),
    }


def dominant_tracks(maps, k=2) -> list[dict]:
    """The k satellites with the largest mean weight share over epochs (absent = 0)."""
    totals, n = {}, 0
    for row in maps:
        _, _, count, shares = epoch_weights(row)
        if not count:
            continue
        n += 1
        for sat, value in shares.items():
            totals[sat] = totals.get(sat, 0.0) + value
    ranked = sorted(totals.items(), key=lambda kv: -kv[1])[:k]
    return [{"satellite": s, "mean_share": v / n} for s, v in ranked]


def residual_means(graph, maps) -> dict:
    by = {}
    for e, row in zip(graph["epochs"], maps, strict=True):
        for sat, r in (e.get("code_residuals_m") or {}).items():
            by.setdefault(sat[0], []).append((r, 1.0 / row[sat]))
    out = {}
    for system, items in sorted(by.items()):
        r, w = map(np.asarray, zip(*items, strict=True))
        out[system] = {
            "rows": int(r.size),
            "mean_m": float(r.mean()),
            "weighted_mean_m": float(np.sum(w * r) / w.sum()),
            "mean_over_standard_error": float(r.mean() / (r.std(ddof=1) / np.sqrt(r.size))),
        }
    return out


def spearman(x, y) -> float:
    rx, ry = rankdata(x), rankdata(y)
    return float(np.corrcoef(rx, ry)[0, 1])


def pair_statistics(times, d, share, satellites, abs_a) -> dict:
    columns = {"d": d, "s": share, "n": satellites}
    stats = {
        "rho_d_share": lambda c: spearman(c["d"], c["s"]),
        "rho_d_satellites": lambda c: spearman(c["d"], c["n"]),
    }
    intervals = {
        str(b): bootstrap_statistics(columns, stats, b, times=times, draws=DRAWS, seed=SEED)
        for b in BLOCKS_S
    }
    edges = np.percentile(share, [100 / 3, 200 / 3])
    tertile = np.digitize(share, edges)  # 0 bottom, 1 middle, 2 top
    worst = abs_a >= np.percentile(abs_a, 95)
    return {
        "epochs": len(d),
        "rho_d_share": spearman(d, share),
        "rho_d_satellites": spearman(d, satellites),
        "intervals": {
            b: {k: v[k] for k in ("rho_d_share", "rho_d_satellites")} for b, v in intervals.items()
        },
        "share_tertile_edges": edges.tolist(),
        "mean_d_by_share_tertile_m": [float(d[tertile == t].mean()) for t in range(3)],
        "worst5_in_top_tertile": float(np.mean(tertile[worst] == 2)),
        "worst5_epochs": int(worst.sum()),
    }


def verdict(pairs: dict) -> dict:
    """The declared D58 reading rule (brief section M)."""

    def excl(p):
        return all(p["intervals"][str(b)]["rho_d_share"]["ci95"][0] > 0 for b in BLOCKS_S)

    def incl_or_negative(p):
        return p["rho_d_share"] < 0 or all(
            lo <= 0 <= hi
            for lo, hi in (p["intervals"][str(b)]["rho_d_share"]["ci95"] for b in BLOCKS_S)
        )

    supported = all(
        p["rho_d_share"] > 0
        and excl(p)
        and p["mean_d_by_share_tertile_m"][2] > p["mean_d_by_share_tertile_m"][0]
        for p in pairs.values()
    )
    not_supported = all(incl_or_negative(p) for p in pairs.values())
    reading = "supported" if supported else "not_supported" if not_supported else "mixed"
    geometry = {
        name: abs(p["rho_d_satellites"]) >= abs(p["rho_d_share"]) for name, p in pairs.items()
    }
    return {"reading": reading, "geometry_at_least_as_strong": geometry}


def diagnose(root: Path, truth_path: Path, *, with_verdict: bool) -> dict:
    report = {"decision": "D58", "root": str(root), "cells": {}, "pairs": {}}
    graphs, maps = {}, {}
    for cell in CELLS:
        path = root / cell / "graph.json"
        if path.exists():
            graphs[cell] = json.loads(path.read_text())
            maps[cell] = code_maps(graphs[cell])
    reference = np.array([e["bias_accel_gyro"] for e in graphs["G-L2"]["epochs"]])
    for cell, graph in graphs.items():
        has = np.array([e["clock_m"] is not None for e in graph["epochs"]])
        bias = np.array([e["bias_accel_gyro"] for e in graph["epochs"]])
        report["cells"][cell] = {
            "concentration": concentration(maps[cell]),
            "code_residuals_by_system": residual_means(graph, maps[cell]),
            "accel_bias_vs_G-L2_mean_abs_mps2": np.abs(bias[has, :3] - reference[has, :3])
            .mean(0)
            .tolist(),
        }
    report["dominant_tracks_A_primary"] = dominant_tracks(maps["A-L2"])

    truth = load_ground_truth(truth_path)  # M2 only, after the freeze
    report["truth_read_for"] = "M2 labelled diagnostic only"
    runs = {
        c: cred.load_run(root / c, truth, None, canyons=())
        for c in {c for pair in PAIRS for c in pair}
    }
    for a, g in PAIRS:
        ra, rg = runs[a], runs[g]
        if not np.array_equal(ra["times"], rg["times"]):
            raise ValueError(f"{a} and {g} are not scored on the same epochs")
        times = ra["times"]
        by_time = {e["gps_s"]: i for i, e in enumerate(graphs[a]["epochs"])}
        rows = [maps[a][by_time[t]] for t in times]
        share = np.array([epoch_weights(r)[1] for r in rows])
        satellites = np.array([epoch_weights(r)[2] for r in rows], dtype=float)
        abs_a = np.linalg.norm(ra["err"]["antenna_point"], axis=1)
        abs_g = np.linalg.norm(rg["err"]["antenna_point"], axis=1)
        report["pairs"][f"{a} vs {g}"] = pair_statistics(
            times, abs_a - abs_g, share, satellites, abs_a
        )
    if with_verdict:
        report["verdict"] = verdict(report["pairs"])
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", type=Path)
    parser.add_argument("--truth", type=Path, required=True)
    parser.add_argument("--verdict", action="store_true", help="apply the declared rule (Deep)")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    out = args.output or args.root / "diagnostics" / "d58.json"
    if out.exists():
        raise SystemExit(f"Exists, not overwritten: {out}")
    report = diagnose(args.root, args.truth, with_verdict=args.verdict)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x") as handle:
        handle.write(json.dumps(report, indent=1) + "\n")
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
