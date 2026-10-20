"""Bounded, reversible diagnostics; does not patch or adopt upstream pntpos."""

import argparse
import csv
import importlib
import json
import runpy
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.stats import chi2

from gnss_imu_fgo.io.output import check_new_file, write_new_text

PIN = "5d8968d85902b94e29e5b221e5f7ba35b22ca8a4"


def reference_gps_ura_variance(value_m):
    # RINEX stores metres; pinned C decoder quantizes to the first upper bound.
    bounds = np.array(
        [
            2.4,
            3.4,
            4.85,
            6.85,
            9.65,
            13.65,
            24.0,
            48.0,
            96.0,
            192.0,
            384.0,
            768.0,
            1536.0,
            3072.0,
            6144.0,
        ]
    )
    if not np.isfinite(value_m) or value_m < 0 or value_m > bounds[-1]:
        raise ValueError("Unsupported GPS RINEX accuracy value")
    return float(bounds[np.searchsorted(bounds, value_m)] ** 2)


def gps_model(obs, nav, rs, clocks, health, eph_var, x, gn, eph, c_weights, ura_fix=False):
    """Explicit GPS L1 reference contract; corrected ranges and clock in metres."""
    position = gn.ecef2pos(x[:3])
    rows = []
    for i in np.argsort(obs.sat):
        if obs.P[i, 0] <= 0 or health[i] != 0 or np.linalg.norm(rs[i, :3]) < gn.rCST.RE_WGS84:
            continue
        selected = eph.seleph(nav, obs.t, int(obs.sat[i]))
        if selected is None or abs(gn.timediff(obs.t, selected.toe)) > 7200:
            continue
        distance, direction = gn.geodist(rs[i, :3], x[:3])
        az, el = gn.satazel(position, direction)
        if el < np.deg2rad(10.0):
            continue
        iono = gn.ionmodel(obs.t, position, az, el, nav.ion)
        trop = sum(gn.tropmodel(obs.t, position, el, 0.7)[:2])
        code = obs.P[i, 0] - selected.tgd[0] * gn.rCST.CLIGHT
        residual = code - (distance + x[3] - gn.rCST.CLIGHT * clocks[i] + iono + trop)
        variance = (
            (0.003**2 + (0.003 / np.sin(el)) ** 2)
            if not c_weights
            else 0.09 * (1 + 1 / np.sin(el))
            + (reference_gps_ura_variance(selected.sva) if ura_fix else eph_var[i])
            + 0.3**2
            + (0.5 * iono) ** 2
            + (0.3 / (np.sin(el) + 0.1)) ** 2
        )
        rows.append(
            {
                "sat": int(obs.sat[i]),
                "raw_code": float(obs.P[i, 0]),
                "corrected_code": float(code),
                "range": float(distance),
                "clock": float(clocks[i]),
                "iono": float(iono),
                "trop": float(trop),
                "residual": float(residual),
                "variance": float(variance),
                "elevation": float(el),
                "H": np.r_[-direction, 1.0],
            }
        )
    return rows


def solve(obs, nav, states, initial, gn, eph, c_weights, ura_fix=False):
    x = np.r_[initial, 0.0]
    for iteration in range(10):
        rows = gps_model(obs, nav, *states, x, gn, eph, c_weights, ura_fix)
        if len(rows) < 4:
            return {"converged": False, "reason": "fewer than four usable satellites"}
        h = np.array([r["H"] for r in rows])
        v = np.array([r["residual"] for r in rows])
        std = np.sqrt([r["variance"] for r in rows])
        a = h / std[:, None]
        if np.linalg.matrix_rank(a) < 4:
            return {"converged": False, "reason": "rank deficient"}
        dx = np.linalg.lstsq(a, v / std, rcond=None)[0]
        x += dx
        if np.linalg.norm(dx) < 1e-4:
            q = np.linalg.inv(h.T @ h)
            statistic = float(np.sum((v / std) ** 2))
            dof = len(rows) - 4
            gdop = float(np.sqrt(np.trace(q)))
            accepted = (dof <= 0 or statistic <= chi2.ppf(0.999, dof)) and 0 < gdop <= 30.0
            return {
                "converged": True,
                "x": x[:3].tolist(),
                "clock_m": float(x[3]),
                "iterations": iteration + 1,
                "satellites": [r["sat"] for r in rows],
                "weighted_residual_sum": statistic,
                "accepted": bool(accepted),
                "gdop": gdop,
                "validity": "explicit 0.999 chi-square / GDOP<=30 reference policy; not integrity guarantee",
            }
    return {"converged": False, "reason": "iteration limit"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in [
        "component",
        "observations",
        "navigation",
        "c_measurements",
        "c_solutions",
        "output",
    ]:
        p.add_argument("--" + name.replace("_", "-"), type=Path, required=True)
    args = p.parse_args()
    args.output = check_new_file(
        args.output,
        inputs=[args.observations, args.navigation, args.c_measurements, args.c_solutions],
        protected=[args.component, args.observations.parent, args.navigation.parent],
    )
    if (
        subprocess.check_output(
            ["git", "-C", str(args.component), "rev-parse", "HEAD"], text=True
        ).strip()
        != PIN
    ):
        raise ValueError("Unexpected component revision")
    sys.path.insert(0, str(args.component / "src"))
    cfg = importlib.import_module("config_f9p")
    sys.modules["__ppk_config"] = cfg
    gn = importlib.import_module("rtkcmn")
    gn.tracelevel(0)
    rn = importlib.import_module("rinex")
    eph = importlib.import_module("ephemeris")
    spp = importlib.import_module("pntpos")
    cfg.gnss_t = [gn.uGNSS.GPS]
    nav = importlib.import_module("rtkpos").rtkinit(cfg)
    decoder = rn.rnx_decode(cfg)
    decoder.decode_obsfile(nav, str(args.observations), 330)
    decoder.decode_nav(str(args.navigation), nav)
    load = runpy.run_path(str(Path(__file__).parents[1] / "feasibility/gnss_probe.py"))[
        "gps_ionosphere"
    ]
    nav.ion = load(args.navigation)
    nav.elmin = np.deg2rad(10.0)
    nav.cnr_min = [0, 0]
    with args.c_measurements.open() as f:
        c_measure = {(int(r["epoch"]), int(r["sat"])): r for r in csv.DictReader(f)}
    with args.c_solutions.open() as f:
        c_solutions = {int(r["epoch"]): r for r in csv.DictReader(f)}
    stages = [
        "native",
        "single_trop_mapping",
        "explicit_model_native_weights",
        "explicit_model_C_weights",
        "explicit_model_C_weights_correct_URA",
    ]
    runs = []
    deltas = {
        k: []
        for k in [
            "raw_code",
            "corrected_code",
            "range",
            "clock",
            "iono",
            "trop",
            "residual",
            "variance",
        ]
    }
    native_deltas = {k: [] for k in ["residual", "variance"]}
    original_map = spp.tropmapf
    for index in list(range(30)) + list(range(300, 330)):
        obs = decoder.obslist[index]
        rs, var, clocks, health = eph.satposs(obs, nav)
        states = (rs, clocks, health, var)
        model = gps_model(obs, nav, *states, np.r_[decoder.pos, 0.0], gn, eph, True, True)
        for r in model:
            c = c_measure[(index, r["sat"])]
            for key, values in deltas.items():
                values.append(abs(r[key] - float(c[key])))
        nav.x[:3] = decoder.pos
        for stage in stages:
            if stage in stages[:2]:
                spp.tropmapf = original_map if stage == "native" else lambda *unused: (1.0, 1.0)
                try:
                    sol = spp.pntpos(obs, nav)
                    outcome = {
                        "converged": bool(sol.stat == gn.SOLQ_SINGLE),
                        "x": sol.rr[:3].tolist(),
                    }
                finally:
                    spp.tropmapf = original_map
            else:
                outcome = solve(
                    obs,
                    nav,
                    states,
                    decoder.pos,
                    gn,
                    eph,
                    stage in stages[-2:],
                    stage == stages[-1],
                )
            c = c_solutions[index]
            outcome.update(
                {
                    "epoch": index,
                    "segment": "discovery" if index < 30 else "verification",
                    "stage": stage,
                    "c_accepted": bool(int(c["accepted"])),
                    "c_reason": c["reason"],
                }
            )
            if outcome["converged"]:
                outcome["difference_from_c_m"] = float(
                    np.linalg.norm(np.array(outcome["x"]) - [float(c[k]) for k in ["x", "y", "z"]])
                )
            runs.append(outcome)
        # Native residual at identical receiver/clock state, before any solver.
        x = np.r_[decoder.pos, 0.0, 0.0, 0.0]
        v, _, _, _, variances = spp.rescode(1, obs, nav, rs[:, :3], clocks, health, x)
        for j, r in enumerate(model):
            c = c_measure[(index, r["sat"])]
            native_deltas["residual"].append(abs(v[j] - float(c["residual"])))
            native_deltas["variance"].append(abs(variances[j] - float(c["variance"])))
    # Reproduce upstream's status-overwrite bug without changing its source.
    prior_limit = spp.MAXITR
    nav.x[:3] = decoder.pos
    try:
        spp.MAXITR = 1
        forced = spp.pntpos(decoder.obslist[0], nav)
        forced_one_iteration_status = int(forced.stat)
    finally:
        spp.MAXITR = prior_limit
    summary = []
    for segment in ["discovery", "verification"]:
        for stage in stages:
            group = [r for r in runs if r["segment"] == segment and r["stage"] == stage]
            shared = [r["difference_from_c_m"] for r in group if r["converged"] and r["c_accepted"]]
            summary.append(
                {
                    "segment": segment,
                    "stage": stage,
                    "reported_solutions": sum(r["converged"] for r in group),
                    "c_accepted": sum(r["c_accepted"] for r in group),
                    "shared": len(shared),
                    "median_difference_m": float(np.median(shared)) if shared else None,
                    "max_difference_m": max(shared, default=None),
                    "acceptance_mismatches": sum(
                        r.get("accepted", False) != r["c_accepted"] for r in group
                    )
                    if stage == stages[-1]
                    else None,
                }
            )
    result = {
        "selection": "epochs 0..29 and 300..329, selected before evaluating fixes",
        "forced_one_iteration_native_status": forced_one_iteration_status,
        "c_rejection_reasons": {
            segment: {
                reason: sum(
                    r["segment"] == segment and r["stage"] == stages[-1] and r["c_reason"] == reason
                    for r in runs
                )
                for reason in sorted(
                    {r["c_reason"] for r in runs if not r["c_accepted"] and r["segment"] == segment}
                )
            }
            for segment in ["discovery", "verification"]
        },
        "measurement_records": len(deltas["residual"]),
        "fixed_state_max_difference": {k: max(v) for k, v in deltas.items()},
        "native_fixed_state_max_difference": {k: max(v) for k, v in native_deltas.items()},
        "summary": summary,
        "runs": runs,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_new_text(args.output, json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "runs"}, indent=2))
    assert len(deltas["residual"]) == len(c_measure)
    assert result["fixed_state_max_difference"]["residual"] < 0.1
    assert result["fixed_state_max_difference"]["variance"] < 0.01
    assert all(
        r["max_difference_m"] is not None and r["max_difference_m"] < 0.1
        for r in summary
        if r["stage"] == stages[-1]
    )
    assert all(r["acceptance_mismatches"] == 0 for r in summary if r["stage"] == stages[-1])


if __name__ == "__main__":
    main()
