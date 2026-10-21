"""Bounded saved-0480 foundations falsification; no trajectory fit or tuning."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.gnss.galileo import evaluate_mixed
from gnss_imu_fgo.gnss.load import load_gps_galileo
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.workflow import source_hashes

ROOT = Path(__file__).resolve().parents[3]
BRIDGE_REVISION = "a626d03abc154b8c4c5be50bc3b7f45c6d24a5d0"


def wgs84_ecef(lat_deg, lon_deg, height):
    """Independent closed-form geodetic conversion; no pyproj or runtime reader."""
    lat, lon = np.deg2rad([lat_deg, lon_deg])
    a, f = 6378137.0, 1 / 298.257223563
    e2 = f * (2 - f)
    n = a / np.sqrt(1 - e2 * np.sin(lat) ** 2)
    return np.array(
        [
            (n + height) * np.cos(lat) * np.cos(lon),
            (n + height) * np.cos(lat) * np.sin(lon),
            (n * (1 - e2) + height) * np.sin(lat),
        ]
    )


def group_center(array, systems):
    out = np.array(array, dtype=float, copy=True)
    for system in sorted(set(systems)):
        mask = np.asarray(systems) == system
        out[mask] -= out[mask].mean(axis=0)
    return out


def projection(design, residual, systems):
    """Linear measurement-space diagnostic, not a fitted trajectory or new state."""
    a = group_center(design, systems)
    r = group_center(residual, systems)
    if np.linalg.matrix_rank(a) != 3:
        raise ValueError("ENU not observable after independent clock projection")
    inverse = np.linalg.pinv(a)
    spatial = inverse @ r
    remainder = r - a @ spatial
    return {
        "rank": 3,
        "singular_values": np.linalg.svd(a, compute_uv=False).tolist(),
        "linear_position_projection_enu_m": spatial.tolist(),
        "up_gain_per_code_m": inverse[2].tolist(),
        "up_contributions_m": (inverse[2] * r).tolist(),
        "profiled_residual_m": r.tolist(),
        "spatially_unexplained_rms_m": float(np.sqrt(np.mean(remainder**2))),
        "formal_code_only_up_sigma_m": float(10 * np.linalg.norm(inverse[2])),
    }


def verify_sources(historical):
    current = source_hashes()
    changed = {k for k in set(current) | set(historical) if current.get(k) != historical.get(k)}
    if changed != {"evaluation/reference_comparison.py"}:
        raise ValueError("Unexpected source difference")
    old = subprocess.check_output(
        ["git", "show", BRIDGE_REVISION + ":src/gnss_imu_fgo/evaluation/reference_comparison.py"],
        cwd=ROOT,
    )
    if hashlib.sha256(old).hexdigest() != historical["evaluation/reference_comparison.py"]:
        raise ValueError("Historical bridge source mismatch")
    new = old.replace(b"experiments/feasibility/", b"experiments/completed/feasibility/").replace(
        b"experiments/reference_comparison/", b"experiments/completed/reference_comparison/"
    )
    if new != (ROOT / "src/gnss_imu_fgo/evaluation/reference_comparison.py").read_bytes():
        raise ValueError("Bridge is not exact path-only edit")
    return {
        "revision": BRIDGE_REVISION,
        "changed_module": "evaluation/reference_comparison.py",
        "historical_sha256": hashlib.sha256(old).hexdigest(),
        "current_sha256": hashlib.sha256(new).hexdigest(),
        "exact_path_only_edit": True,
    }


def raw_trace(path, stamp, expected_ecef, rotation):
    """Scan to and retain two bracketing reference rows; trace one saved epoch."""
    with path.open() as stream:
        headers = [next(stream).strip(), next(stream).strip()]
        previous = None
        for line in stream:
            fields = [float(x) for x in line.split()]
            time = fields[1] * 604800 + fields[2]
            if time >= stamp:
                if previous is None:
                    raise ValueError("Missing left bracket")
                left, right = previous, fields
                break
            previous = fields
        else:
            raise ValueError("Missing right bracket")

    def point(row):
        lat = np.sign(row[3]) * (abs(row[3]) + row[4] / 60 + row[5] / 3600)
        lon = np.sign(row[6]) * (abs(row[6]) + row[7] / 60 + row[8] / 3600)
        return wgs84_ecef(lat, lon, row[9])

    times = [row[1] * 604800 + row[2] for row in (left, right)]
    if not times[0] <= stamp <= times[1] or times[1] - times[0] > 1.1:
        raise ValueError("Reference bracket/gap mismatch")
    alpha = (stamp - times[0]) / (times[1] - times[0])
    reconstructed = (1 - alpha) * point(left) + alpha * point(right)
    difference = reconstructed - expected_ecef
    if np.linalg.norm(difference) > 1e-7:
        raise ValueError("Independent reference reconstruction mismatch")
    utc_offsets = [315964800 + row[1] * 604800 + row[2] - row[0] for row in (left, right)]
    if not np.allclose(utc_offsets, 18, rtol=0, atol=1e-6):
        raise ValueError("GPS/UTC mismatch")
    return {
        "headers": headers,
        "raw_bracketing_fields": [left, right],
        "gps_bracket_s": times,
        "interpolation_fraction": alpha,
        "gps_minus_utc_s": utc_offsets,
        "independent_reference_ecef_m": reconstructed.tolist(),
        "saved_reference_ecef_m": expected_ecef.tolist(),
        "ecef_difference_norm_m": float(np.linalg.norm(difference)),
        "bracket_reference_motion_enu_m": (rotation.T @ (point(right) - point(left))).tolist(),
        "limits": "Confirms arithmetic/time interpretation, not actual hardware latency or IE datum/export point.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("fit", "preflight", "reference", "truth", "component", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    bound = {}

    def read(path, expected=None):
        path = Path(path).resolve()
        digest = sha(path)
        if expected is not None and digest != expected:
            raise ValueError("Artifact mismatch: " + str(path))
        bound[str(path)] = digest
        return json.loads(path.read_text())

    fit = read(args.fit / "review.json")
    plan = read(args.fit / "protocol.json", fit["artifact_sha256"]["protocol.json"])
    reference = read(args.reference / "review.json")
    if (
        not fit["complete"]
        or fit["truth_loaded"]
        or fit["reserved_inspected"]
        or reference["fit_review_sha256"] != sha(args.fit / "review.json")
        or reference["fit_recomputed"]
        or reference["reserved_scored"]
    ):
        raise ValueError("Scope mismatch")
    bridge = verify_sources(fit["source_sha256"])
    case = next(c for c in plan["cases"] if c["window"] == "window_0480")
    prep = read(args.preflight / case["preparation"], plan["artifact_sha256"][case["preparation"]])
    repeats = next(c for c in fit["cases"] if c["window"] == "window_0480")["repeat_results"]
    graphs = [read(args.fit / r["graph"], r["sha256"]) for r in repeats]
    if graphs[0] != graphs[1]:
        raise ValueError("Saved repeats differ")
    graph = graphs[0]
    old = read(
        Path(plan["baseline_root"]) / case["baseline_graphs"][0]["path"],
        case["baseline_graphs"][0]["sha256"],
    )
    errors = next(c for c in reference["cases"] if c["window"] == "window_0480")["repeats"][0][
        "comparison"
    ]["rows"]
    for name in ("observations", "navigation"):
        path = Path(plan["raw"][name])
        expected = fit["input_sha256"][str(path)]
        if sha(path) != expected:
            raise ValueError("Raw GNSS changed")
        bound[str(path)] = expected
    if sha(args.truth) != fit["truth_sha256"]:
        raise ValueError("Reference hash mismatch")
    bound[str(args.truth.resolve())] = fit["truth_sha256"]
    output = check_new_file(
        args.output,
        protected=[
            args.fit,
            args.preflight,
            args.reference,
            args.component,
            args.truth.parent,
            *[Path(p).parent for p in bound],
        ],
    )
    provider, decoder = load_gps_galileo(
        args.component,
        Path(plan["raw"]["observations"]),
        Path(plan["raw"]["navigation"]),
        max_epochs=490,
    )
    meta = prep["controls"]
    rotation = np.array(meta["frame"]["enu_to_ecef"])
    origin = np.array(meta["frame"]["origin_ecef_m"])
    if not np.allclose(rotation.T @ rotation, np.eye(3), atol=1e-12):
        raise ValueError("Frame not orthogonal")
    rows = []
    for i, (index, state, error) in enumerate(
        zip(case["source_indices"], graph["epochs"], errors, strict=True)
    ):
        obs = decoder.obslist[index]
        if provider.absolute(obs.t) != state["gps_s"] or error["gps_s"] != state["gps_s"]:
            raise ValueError("Timestamp mismatch")
        position = np.array(state["antenna_ecef_m"])
        discrepancy = np.array(error["new_discrepancy_enu_m"])
        refpoint = position - rotation @ discrepancy
        if np.linalg.norm(origin + rotation @ state["imu_position_enu_m"] - position) > 1e-8:
            raise ValueError("Saved ENU/ECEF mismatch")
        sats = state["admitted_satellites"]
        systems = [s[0] for s in sats]
        if sats != prep["mixed_admitted_satellites"][i]:
            raise ValueError("Support mismatch")

        def residual(p, obs=obs, sats=sats):
            records = {r.satellite: r for r in provider.records(obs, p)}
            results = [evaluate_mixed(records[s], p, 0, constant_variance_m2=100) for s in sats]
            if not all(r.usable for r in results):
                raise ValueError("Frozen code invalid")
            return np.array([r.terms["residual_m"] for r in results]), records

        fitted, records = residual(position)
        atref, _ = residual(refpoint)
        clocks = np.array(
            [state["clock_m"] + (state["galileo_offset_m"] if s[0] == "E" else 0) for s in sats]
        )
        if not np.allclose(
            fitted - clocks, [state["code_residuals_m"][s] for s in sats], rtol=0, atol=1e-8
        ):
            raise ValueError("Saved code residual mismatch")
        designs = []
        for step in (0.1, 0.05):
            designs.append(
                np.column_stack(
                    [
                        -(
                            residual(position + rotation[:, k] * step)[0]
                            - residual(position - rotation[:, k] * step)[0]
                        )
                        / (2 * step)
                        for k in range(3)
                    ]
                )
            )
        if np.max(np.abs(designs[0] - designs[1])) > 1e-6:
            raise ValueError("Derivative disagreement")
        design = designs[0]
        projected = projection(design, atref, systems)
        delta = group_center(atref - fitted, systems)
        linear = group_center(design, systems) @ discrepancy
        row = {
            "source_index": index,
            "gps_s": state["gps_s"],
            "saved_discrepancy_enu_m": discrepancy.tolist(),
            "satellites": sats,
            "systems": systems,
            "design_enu": design.tolist(),
            "reference_projection": projected,
            "linearization_max_error_m": float(np.max(np.abs(delta - linear))),
            "groups": {
                system: {
                    "observations": systems.count(system),
                    "fitted_profiled_cost": float(
                        group_center(fitted, systems)[np.array(systems) == system]
                        @ group_center(fitted, systems)[np.array(systems) == system]
                        / 200
                    ),
                    "reference_profiled_cost": float(
                        group_center(atref, systems)[np.array(systems) == system]
                        @ group_center(atref, systems)[np.array(systems) == system]
                        / 200
                    ),
                }
                for system in sorted(set(systems))
            },
            "per_satellite": {
                s: {
                    "cn0_dbhz": records[s].cn0_dbhz,
                    "elevation_deg": float(np.rad2deg(records[s].elevation_rad)),
                    "reference_profiled_residual_m": projected["profiled_residual_m"][j],
                    "up_gain_m_per_m": projected["up_gain_per_code_m"][j],
                    "up_contribution_m": projected["up_contributions_m"][j],
                }
                for j, s in enumerate(sats)
            },
        }
        if i == 0:
            row["raw_reference_trace"] = raw_trace(args.truth, state["gps_s"], refpoint, rotation)
            refenu = rotation.T @ (refpoint - origin)
            row["first_position_chain_enu_m"] = {
                "reference": refenu.tolist(),
                "inherited_original_gnss_prior": np.array(meta["prior_pose"])[:3, 3].tolist(),
                "saved_doppler_warm_start": np.array(prep["seeds"][0]["pose"])[:3, 3].tolist(),
                "saved_gps_doppler": old["epochs"][0]["imu_position_enu_m"],
                "saved_mixed": state["imu_position_enu_m"],
            }
        rows.append(row)
    if any(sha(Path(p)) != h for p, h in bound.items()):
        raise ValueError("Input changed")
    report = {
        "complete": True,
        "optimization_run": False,
        "new_trajectory_scoring": False,
        "raw_truth_scope": "Reference rows scanned up to first 0480 bracket; only its two rows retained/analyzed. Ten existing saved discrepancies reused.",
        "reserved_inspected": False,
        "accepted_real_baseline": False,
        "input_sha256": bound,
        "source_bridge": bridge,
        "source_sha256": source_hashes(),
        "script_sha256": sha(Path(__file__)),
        "rows": rows,
        "limits": "Measurement-space linear projections only, not GNSS/trajectory solves or fault identification. Formal sigma assumes uncalibrated 10 m codes. No tuning/deletion or estimator change.",
    }
    output.mkdir(parents=True, exist_ok=False)
    write_new_text(output / "review.json", json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                "epochs": len(rows),
                "first_position_chain": rows[0]["first_position_chain_enu_m"],
                "first_reference_projection": rows[0]["reference_projection"],
                "groups_total": {
                    s: {
                        k: sum(r["groups"][s][k] for r in rows)
                        for k in ("fitted_profiled_cost", "reference_profiled_cost")
                    }
                    for s in ("G", "E")
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
