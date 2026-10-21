"""Bounded saved-window height/clock geometry diagnosis; no trajectory fitting."""

import argparse
import json
from pathlib import Path

import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.gnss.code_measurement import evaluate_code
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.workflow import source_hashes


def split_error(times, errors):
    t = np.asarray(times, dtype=float)
    e = np.asarray(errors, dtype=float)
    if (
        t.ndim != 1
        or e.shape != t.shape
        or len(t) < 2
        or not np.isfinite(np.r_[t, e]).all()
        or np.any(np.diff(t) <= 0)
    ):
        raise ValueError("Finite increasing times and matching errors required")
    centered = t - t.mean()
    bias = float(e.mean())
    slope = float(centered @ e / (centered @ centered))
    return {
        "epochs": len(t),
        "rmse_m": float(np.sqrt(np.mean(e**2))),
        "mean_m": bias,
        "centered_rms_m": float(np.sqrt(np.mean((e - bias) ** 2))),
        "bias_squared_fraction": float(bias * bias / np.mean(e**2)) if np.any(e) else None,
        "slope_mps": slope,
        "endpoint_rate_mps": float((e[-1] - e[0]) / (t[-1] - t[0])),
        "detrended_rms_m": float(np.sqrt(np.mean((e - bias - slope * centered) ** 2))),
    }


def geometry(design, sigma):
    a = np.asarray(design, dtype=float)
    if (
        a.ndim != 2
        or a.shape[1] != 4
        or not np.isfinite(a).all()
        or not np.isfinite(sigma)
        or sigma <= 0
    ):
        raise ValueError("Finite ENU/clock design and positive sigma required")
    nuisance = a[:, [0, 1, 3]]
    up = a[:, 2]
    projection = up - nuisance @ np.linalg.lstsq(nuisance, up, rcond=None)[0]
    norm = float(np.linalg.norm(projection))
    singular = np.linalg.svd(a, compute_uv=False)
    return {
        "observations": len(a),
        "rank": int(np.linalg.matrix_rank(a)),
        "code_dof": max(0, len(a) - 4),
        "singular_values": singular.tolist(),
        "condition_number": float(singular[0] / singular[-1])
        if len(singular) == 4 and singular[-1] > 1e-12
        else None,
        "clock_projected_up_norm": float(np.linalg.norm(up - up.mean())),
        "horizontal_clock_projected_up_norm": norm,
        "code_only_formal_up_sigma_m": sigma / norm if norm > 1e-12 else None,
        "limits": "Local uncalibrated equal-variance geometry, not fused/calibrated uncertainty.",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("fit", "reference", "component", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    args = p.parse_args()
    bound = {}

    def read(path, expected=None):
        path = Path(path)
        h = sha(path)
        if expected is not None and h != expected:
            raise ValueError("Artifact binding mismatch: " + str(path))
        bound[str(path.resolve())] = h
        return json.loads(path.read_text())

    fit = read(args.fit / "review.json")
    ref = read(args.reference / "review.json")
    output = check_new_file(
        args.output,
        protected=[
            args.fit,
            args.reference,
            args.component,
            *[Path(p).parent for p in fit["input_sha256"]],
        ],
    )
    if (
        ref["fit_review_sha256"] != sha(args.fit / "review.json")
        or ref["fit_recomputed"]
        or ref["reserved_scored"]
    ):
        raise ValueError("Reference/fit scope mismatch")
    if not fit["complete"] or fit["truth_loaded"] or fit["reserved_inspected"]:
        raise ValueError("Require completed original-support truth-free fit")
    for path, h in fit["input_sha256"].items():
        if sha(Path(path)) != h:
            raise ValueError("Original input changed")
        bound[path] = h
    if source_hashes() != fit["source_sha256"]:
        raise ValueError("Fitted source differs; review model compatibility before diagnosis")
    case = next(c for c in fit["cases"] if c["window"] == "window_0300")
    reference = next(c for c in ref["cases"] if c["window"] == "window_0300")["repeats"][0][
        "comparison"
    ]
    g = case["repeat_results"][0]
    graph = read(args.fit / g["graph"], g["sha256"])
    prepname = "window_0300/preparation.json"
    prep = read(args.fit / prepname, fit["artifact_sha256"][prepname])
    meta = prep["controls"]
    nav = np.asarray(meta["frame"]["enu_to_ecef"])
    sigma = float(np.sqrt(meta["settings"]["code_variance_m2"]))
    observations = next(Path(p) for p in fit["input_sha256"] if p.endswith(".obs"))
    navigation = next(Path(p) for p in fit["input_sha256"] if p.endswith(".rnx"))
    provider, decoder = load_gps(args.component, observations, navigation, max_epochs=310)
    rows = []
    for index, state, error in zip(
        case["source_indices"], graph["epochs"], reference["rows"], strict=True
    ):
        if (
            state["gps_s"] != error["gps_s"]
            or abs(provider.absolute(decoder.obslist[index].t) - state["gps_s"]) > 1e-6
        ):
            raise ValueError("Epoch binding mismatch")
        obs = decoder.obslist[index]
        support = state["admitted_satellites"]
        position = np.asarray(state["antenna_ecef_m"])
        refpoint = position - nav @ np.asarray(error["new_discrepancy_enu_m"])

        def residuals(p, obs=obs, support=support):
            records = {r.satellite: r for r in provider.records(obs, p)}
            out = []
            for sat in support:
                result = evaluate_code(records[sat], p, 0, constant_variance_m2=sigma**2)
                if not result.usable:
                    raise ValueError(
                        "Frozen observation unusable at diagnostic position: " + result.reason
                    )
                out.append(result.terms["residual_m"])
            return np.asarray(out), records

        residual, records = residuals(position)
        for sat, value in zip(support, residual - state["clock_m"], strict=True):
            if not np.isclose(value, state["code_residuals_m"][sat], atol=1e-8, rtol=0):
                raise ValueError("Saved residual replay mismatch")
        design = []
        for axis in range(3):
            delta = nav[:, axis] * 0.1
            design.append(-(residuals(position + delta)[0] - residuals(position - delta)[0]) / 0.2)
        design = np.column_stack([*design, np.ones(len(support))])
        rref, _ = residuals(refpoint)
        rprofile = residual - residual.mean()
        rrefprofile = rref - rref.mean()
        rows.append(
            {
                "source_index": index,
                "gps_s": state["gps_s"],
                "quality": error["quality"],
                "new_error_enu_m": error["new_discrepancy_enu_m"],
                "baseline_error_enu_m": error["archived_discrepancy_enu_m"],
                "geometry": geometry(design, sigma),
                "design_enu_clock": design.tolist(),
                "clock_profiled_fitted_code_cost": float(rprofile @ rprofile / (2 * sigma**2)),
                "clock_profiled_reference_point_code_cost": float(
                    rrefprofile @ rrefprofile / (2 * sigma**2)
                ),
                "satellites": {
                    sat: {
                        "elevation_deg": float(np.rad2deg(records[sat].elevation_rad)),
                        "cn0_dbhz": records[sat].cn0_dbhz,
                        "saved_residual_m": state["code_residuals_m"][sat],
                        "profiled_fitted_residual_m": float(rprofile[j]),
                        "profiled_reference_point_residual_m": float(rrefprofile[j]),
                    }
                    for j, sat in enumerate(support)
                },
            }
        )
    times = [r["gps_s"] for r in rows]
    result = {
        "complete": True,
        "window": "window_0300",
        "input_sha256": bound,
        "script_sha256": sha(Path(__file__)),
        "new_vertical": split_error(times, [r["new_error_enu_m"][2] for r in rows]),
        "baseline_vertical": split_error(times, [r["baseline_error_enu_m"][2] for r in rows]),
        "first_pose_prior_enu_position_m": np.asarray(meta["prior_pose"])[:3, 3].tolist(),
        "first_fitted_enu_position_m": graph["epochs"][0]["imu_position_enu_m"],
        "rows": rows,
        "optimization_run": False,
        "raw_truth_loaded": False,
        "reserved_scored": False,
        "limits": "Reference point reconstructed from saved errors; clock profiling and error decomposition are post-fit diagnostics, not a corrected trajectory or truth-based fitting. Geometry sigma is formal/unverified.",
    }
    if any(sha(Path(p)) != h for p, h in bound.items()):
        raise ValueError("Inputs changed during diagnosis")
    write_new_text(output, json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {k: result[k] for k in ("window", "new_vertical", "baseline_vertical")}, indent=2
        )
    )


if __name__ == "__main__":
    main()
