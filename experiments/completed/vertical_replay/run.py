"""Replay four frozen objectives; no optimization, truth loading or tuning."""

import argparse
import json
from collections import defaultdict
from itertools import pairwise
from pathlib import Path

import gtsam
import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.estimation.fusion import (
    Epoch,
    Frame,
    Settings,
    bias_walk_sigmas,
    code_factor,
    preintegrate,
)
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.io.imu import xsens_stream
from gnss_imu_fgo.io.medium import load_xsens
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.workflow import source_hashes

WINDOWS = ("window_0300", "window_0480")


def bias(v):
    return gtsam.imuBias.ConstantBias(np.asarray(v[:3]), np.asarray(v[3:]))


def saved_values(rows):
    values = gtsam.Values()
    for i, row in enumerate(rows):
        values.insert(
            gtsam.symbol("x", i),
            gtsam.Pose3(
                gtsam.Rot3(np.asarray(row["rotation_enu_body"])),
                np.asarray(row["imu_position_enu_m"]),
            ),
        )
        values.insert(gtsam.symbol("v", i), np.asarray(row["velocity_enu_mps"]))
        values.insert(gtsam.symbol("b", i), bias(row["bias_accel_gyro"]))
        if row["code_residuals_m"]:
            values.insert(gtsam.symbol("c", i), float(row["clock_m"]))
    return values


def vertical_mode(values, times, amount, *, drift):
    """ENU translation or constant vertical velocity, with coherent positions."""
    changed = gtsam.Values(values)
    for i, stamp in enumerate(times):
        x, v = gtsam.symbol("x", i), gtsam.symbol("v", i)
        pose = values.atPose3(x)
        shift = amount * (stamp - times[0] if drift else 1.0)
        changed.update(x, gtsam.Pose3(pose.rotation(), pose.translation() + [0, 0, shift]))
        if drift:
            changed.update(v, values.atVector(v) + [0, 0, amount])
    return changed


def factor_costs(factors, values):
    totals = defaultdict(float)
    rows = []
    for family, index, factor in factors:
        error = np.asarray(factor.whitenedError(values)).reshape(-1)
        cost = float(factor.error(values))
        if not np.isfinite(error).all() or not np.isfinite(cost):
            raise ValueError("Nonfinite factor replay")
        if not np.isclose(cost, 0.5 * error @ error, rtol=1e-9, atol=1e-8):
            raise ValueError("Factor cost/whitening mismatch")
        totals[family] += cost
        rows.append(
            {"family": family, "index": index, "cost": cost, "whitened_residual": error.tolist()}
        )
    return dict(totals), rows


def profile_clocks(factors, values):
    """Analytically eliminate each independent clock with uniform code variance.

    This is a conditional residual probe at fixed pose/velocity/bias, not a
    trajectory solve. Code residual derivative with respect to clock is +1.
    """
    changed = gtsam.Values(values)
    errors = defaultdict(list)
    for family, index, factor in factors:
        if family == "code":
            errors[index].append(float(np.asarray(factor.unwhitenedError(values)).item()))
    for index, residuals in errors.items():
        key = gtsam.symbol("c", index)
        changed.update(key, values.atDouble(key) - float(np.mean(residuals)))
    return changed


def build(metadata, epochs, slices):
    settings = Settings(**metadata["settings"])
    frame = Frame(**{k: np.asarray(v) for k, v in metadata["frame"].items()})
    prior_pose = gtsam.Pose3(np.asarray(metadata["prior_pose"]))
    factors = [
        (
            "pose_prior",
            0,
            gtsam.PriorFactorPose3(
                gtsam.symbol("x", 0),
                prior_pose,
                gtsam.noiseModel.Diagonal.Sigmas(np.asarray(settings.pose_prior_sigmas)),
            ),
        ),
        (
            "velocity_prior",
            0,
            gtsam.PriorFactorVector(
                gtsam.symbol("v", 0),
                np.asarray(metadata["prior_velocity_enu_mps"]),
                gtsam.noiseModel.Diagonal.Sigmas(np.asarray(settings.velocity_prior_sigmas)),
            ),
        ),
        (
            "bias_prior",
            0,
            gtsam.PriorFactorConstantBias(
                gtsam.symbol("b", 0),
                bias(metadata["prior_bias_accel_gyro"]),
                gtsam.noiseModel.Diagonal.Sigmas(np.asarray(settings.bias_prior_sigmas)),
            ),
        ),
    ]
    for i, (epoch, support) in enumerate(zip(epochs, metadata["admitted_satellites"], strict=True)):
        for satellite in support:
            factors.append(
                (
                    "code",
                    i,
                    code_factor(
                        epoch,
                        satellite,
                        gtsam.symbol("x", i),
                        gtsam.symbol("c", i),
                        frame,
                        settings.code_variance_m2,
                    ),
                )
            )
    for i, interval in enumerate(slices):
        dt = epochs[i + 1].gps_s - epochs[i].gps_s
        pim = preintegrate(interval.samples, dt, bias(metadata["integration_biases"][i]), settings)
        factors.append(
            (
                "imu",
                i,
                gtsam.ImuFactor(
                    gtsam.symbol("x", i),
                    gtsam.symbol("v", i),
                    gtsam.symbol("x", i + 1),
                    gtsam.symbol("v", i + 1),
                    gtsam.symbol("b", i),
                    pim,
                ),
            )
        )
        factors.append(
            (
                "bias_walk",
                i,
                gtsam.BetweenFactorConstantBias(
                    gtsam.symbol("b", i),
                    gtsam.symbol("b", i + 1),
                    bias([0] * 6),
                    gtsam.noiseModel.Diagonal.Sigmas(
                        bias_walk_sigmas(settings.bias_walk_density, dt)
                    ),
                ),
            )
        )
    return factors


def replay(metadata, graph, epochs, slices):
    times = [e.gps_s for e in epochs]
    if not np.allclose([r["gps_s"] for r in graph["epochs"]], times, rtol=0, atol=1e-6):
        raise ValueError("Saved graph timestamps mismatch")
    for support, row in zip(metadata["admitted_satellites"], graph["epochs"], strict=True):
        if set(support) != set(row["code_residuals_m"]):
            raise ValueError("Saved satellite admission mismatch")
    values = saved_values(graph["epochs"])
    factors = build(metadata, epochs, slices)
    totals, rows = factor_costs(factors, values)
    total = sum(totals.values())
    if len(factors) != graph["factors"] or not np.isclose(
        total, graph["final_cost"], rtol=1e-7, atol=1e-5
    ):
        raise ValueError(f"Stop: saved cost mismatch: {total} versus {graph['final_cost']}")
    modes = {}
    for name, drift, clocks in [
        ("vertical_translation_m", False, False),
        ("vertical_velocity_mps", True, False),
        ("vertical_translation_clock_profiled", False, True),
        ("vertical_velocity_clock_profiled", True, True),
    ]:

        def probe(amount, drift=drift, clocks=clocks):
            changed = vertical_mode(values, times, amount, drift=drift)
            return profile_clocks(factors, changed) if clocks else changed

        baseline, _ = factor_costs(factors, probe(0.0))
        derivatives = []
        for step in (0.1, 0.05):
            plus, _ = factor_costs(factors, probe(step))
            minus, _ = factor_costs(factors, probe(-step))
            derivatives.append(
                {
                    "step": step,
                    "families": {
                        k: {
                            "gradient": (plus[k] - minus[k]) / (2 * step),
                            "curvature": (plus[k] + minus[k] - 2 * baseline[k]) / step**2,
                        }
                        for k in totals
                    },
                }
            )
        # Diagnostic finite perturbations, never optimized/selected as new states.
        probes = []
        for amount in (-1.0, 1.0):
            changed, _ = factor_costs(factors, probe(amount))
            probes.append(
                {"amount": amount, "cost_delta": {k: changed[k] - baseline[k] for k in totals}}
            )
        modes[name] = {"finite_differences": derivatives, "probes": probes}
    return {
        "recorded_cost": graph["final_cost"],
        "replayed_cost": total,
        "cost_difference": total - graph["final_cost"],
        "family_costs": totals,
        "factors": rows,
        "vertical_modes": modes,
        "up_velocity_endpoints_mps": [graph["epochs"][i]["velocity_enu_mps"][2] for i in (0, -1)],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("comparison", "component", "raw", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    args = p.parse_args()
    output = check_new_file(args.output, protected=[args.comparison, args.component, args.raw])
    hashes = {}

    def read(path, expected=None):
        path = Path(path)
        h = sha(path)
        if expected is not None and h != expected:
            raise ValueError("Bound artifact mismatch: " + str(path))
        hashes[str(path.resolve())] = h
        return json.loads(path.read_text())

    review = read(args.comparison / "review.json")
    # Original workflows/bootstrap inputs live outside the comparison tree.
    # Protect every bound input parent before creating any new output.
    check_new_file(
        output, protected=[Path(p).parent for p in review["bound_original_and_bootstrap_artifacts"]]
    )
    output.mkdir(parents=True, exist_ok=False)
    try:
        if not review["complete"] or review["truth_loaded"] or review["reserved_inspected"]:
            raise ValueError("Require frozen truth-free comparison")
        raw = {
            "observations": args.raw / "gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs",
            "navigation": args.raw / "gnss/BRDM00DLR_S_20211370000_01D_MN.rnx",
            "imu": args.raw / "imu/xsense_imu_medium_urban1_update.txt",
        }
        for k, path in raw.items():
            if sha(path) != review["input_sha256"][k]:
                raise ValueError("Raw input changed: " + k)
            hashes[str(path.resolve())] = sha(path)
        plan = read(review["input_paths"]["plan"], review["input_sha256"]["plan"])
        windows = {w["id"]: w for w in plan["selected"] if w["id"] in WINDOWS}
        if set(windows) != set(WINDOWS):
            raise ValueError("Declared development windows unavailable")
        provider, decoder = load_gps(
            args.component, raw["observations"], raw["navigation"], max_epochs=490
        )
        stream = xsens_stream(load_xsens(raw["imu"]))
        results = []
        for identity in WINDOWS:
            control_path = args.comparison / (identity + "-control.json")
            original = read(control_path, review["artifact_sha256"][control_path.name])
            w = windows[identity]
            epochs = [
                Epoch(
                    provider.absolute(decoder.obslist[i].t),
                    lambda pos, obs=decoder.obslist[i]: provider.records(obs, pos),
                )
                for i in w["source_indices"]
            ]
            slices = [
                stream.slice(a.gps_s, b.gps_s, max_gap_s=original["settings"]["max_imu_dt_s"])
                for a, b in pairwise(epochs)
            ]
            old_path = Path(original["original_artifacts"]["graph"])
            old = read(old_path, review["bound_original_and_bootstrap_artifacts"][str(old_path)])
            cases = [("original", original, old)]
            matches = [
                c
                for c in review["cases"]
                if c["window"] == identity
                and c["arm"] == "recenter_first_prior"
                and c["motion_sigma_m"] == 1.0
            ]
            if len(matches) != 1:
                raise ValueError("Missing declared recentered case")
            case = matches[0]
            graph_path = args.comparison / case["graphs"][0]["path"]
            prep_path = graph_path.parent / "preparation.json"
            prep = read(prep_path, case["preparation_sha256"])
            graph = read(graph_path, case["graphs"][0]["sha256"])
            cases.append(("recentered_motion_1", prep["controls"], graph))
            for arm, metadata, graph in cases:
                result = {"window": identity, "arm": arm, **replay(metadata, graph, epochs, slices)}
                results.append(result)
        if any(sha(Path(path)) != h for path, h in hashes.items()):
            raise ValueError("Input changed during replay")
        report = {
            "complete": True,
            "optimization_run": False,
            "truth_loaded": False,
            "reserved_scored": False,
            "accepted_real_baseline": False,
            "input_sha256": hashes,
            "source_sha256": source_hashes(),
            "script_sha256": sha(Path(__file__)),
            "results": results,
            "limits": "Saved-state objective replay and fixed perturbations only; "
            "no new trajectory or physical calibration acceptance.",
        }
        write_new_text(output / "review.json", json.dumps(report, indent=2, allow_nan=False) + "\n")
        print(
            json.dumps(
                [
                    {k: r[k] for k in ("window", "arm", "cost_difference", "family_costs")}
                    for r in results
                ],
                indent=2,
            )
        )
    except Exception as e:
        write_new_text(
            output / "failure.json", json.dumps({"error": str(e), "input_sha256": hashes}) + "\n"
        )
        raise


if __name__ == "__main__":
    main()
