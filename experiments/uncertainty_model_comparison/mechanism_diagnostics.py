"""D54 (b): truth-free mechanism diagnostics of a scored comparison root.

For each cell: how concentrated the code weight is (effective number of satellites, top
satellite share, share of named dominant tracks), the per-constellation code-residual means
(the D32 bug check: a systematic per-system offset would point at a model error), and the
IMU bias states compared with G-L2. Reads only graph.json files and the VCE maps; never truth.

    python experiments/uncertainty_model_comparison/mechanism_diagnostics.py ROOT \
        [--output ROOT/diagnostics/mechanism.json]

Canyon/open uses the D34 stretches (0-100 s, 400-520 s) relative to the first GNSS epoch, as
an approximation of the scorer's split (which is relative to the first truth-matched epoch).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

CELLS = ("U-L2", "G-L2", "A-L2", "U-C", "G-C", "A-C", "A-L2-ustart")
DOMINANT = ("C27", "G21")
CANYONS_S = ((0.0, 100.0), (400.0, 520.0))
UNIFORM_M2 = 100.0


def variances(root: Path, cell: str, graph: dict):
    """Per-epoch code variance maps used by the cell's final solve."""
    if graph.get("code_variances_m2"):
        return graph["code_variances_m2"]
    return [{s: UNIFORM_M2 for s in (e.get("admitted_satellites") or [])} for e in graph["epochs"]]


def concentration(maps, rel, canyon):
    n_eff, top, dom = [], [], []
    for row in maps:
        if not row:
            n_eff.append(np.nan), top.append(np.nan), dom.append(np.nan)
            continue
        w = np.array([1 / v for v in row.values()])
        share = w / w.sum()
        n_eff.append(1 / np.sum(share**2))
        top.append(share.max())
        dom.append(sum(1 / row[s] for s in DOMINANT if s in row) / w.sum())
    n_eff, top, dom = map(np.asarray, (n_eff, top, dom))
    ok = np.isfinite(n_eff)

    def part(mask):
        m = ok & mask
        return {
            "epochs": int(m.sum()),
            "effective_satellites_median": float(np.median(n_eff[m])),
            "effective_satellites_p10": float(np.percentile(n_eff[m], 10)),
            "top_share_median": float(np.median(top[m])),
            "dominant_share_median": float(np.median(dom[m])),
            "epochs_dominant_share_above_half": float(np.mean(dom[m] > 0.5)),
        }

    return {"all": part(np.ones_like(ok)), "canyon": part(canyon), "open": part(~canyon)}


def residual_means(graph, maps):
    by = {}
    for e, row in zip(graph["epochs"], maps, strict=True):
        for sat, r in (e.get("code_residuals_m") or {}).items():
            by.setdefault(sat[0], []).append((r, 1 / row[sat]))
    out = {}
    for system, items in sorted(by.items()):
        r, w = map(np.asarray, zip(*items, strict=True))
        out[system] = {
            "rows": int(r.size),
            "mean_m": float(r.mean()),
            "weighted_mean_m": float(np.sum(w * r) / w.sum()),
            "rms_m": float(np.sqrt(np.mean(r**2))),
            "mean_over_standard_error": float(r.mean() / (r.std(ddof=1) / np.sqrt(r.size))),
        }
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    root = args.root
    out_path = args.output or root / "diagnostics" / "mechanism.json"
    if out_path.exists():
        raise SystemExit(f"Exists, not overwritten: {out_path}")
    report = {"decision": "D54 (b)", "root": str(root), "truth_read": False, "cells": {}}
    biases = {}
    for cell in CELLS:
        path = root / cell / "graph.json"
        if not path.exists():
            continue
        graph = json.loads(path.read_text())
        maps = variances(root, cell, graph)
        times = np.array([e["gps_s"] for e in graph["epochs"]])
        has = np.array([bool(row) for row in maps])
        rel = times - times[has][0]
        canyon = np.zeros(len(times), bool)
        for a, b in CANYONS_S:
            canyon |= (rel >= a) & (rel < b)
        biases[cell] = np.array([e["bias_accel_gyro"] for e in graph["epochs"]])
        report["cells"][cell] = {
            "concentration": concentration(maps, rel, canyon),
            "code_residuals_by_system": residual_means(graph, maps),
            "has_gnss": has.tolist() if cell == "G-L2" else None,
        }
    reference = biases.get("G-L2")
    has = np.array(report["cells"]["G-L2"].pop("has_gnss"))
    for cell, b in biases.items():
        report["cells"][cell].pop("has_gnss", None)
        d = b - reference
        report["cells"][cell]["bias_vs_G-L2_on_gnss_epochs"] = {
            "accel_mean_abs_mps2": np.abs(d[has, :3]).mean(0).tolist(),
            "accel_max_abs_mps2": np.abs(d[has, :3]).max(0).tolist(),
            "gyro_mean_abs_deg_h": np.degrees(np.abs(d[has, 3:]).mean(0) * 3600).tolist(),
        }
        report["cells"][cell]["accel_bias_mean_mps2"] = b[has, :3].mean(0).tolist()
    out_path.parent.mkdir(exist_ok=True)
    with out_path.open("x") as handle:
        handle.write(json.dumps(report, indent=1) + "\n")
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
