"""Admitted 0480 GPS code/Doppler temporal closure; no truth, fits or tuning."""

import argparse
import json
import runpy
from itertools import pairwise
from pathlib import Path

import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.gnss.code_measurement import C, evaluate_code
from gnss_imu_fgo.gnss.load import load_gps_galileo
from gnss_imu_fgo.gnss.range_rate import L1_HZ, RangeRate, predict_rate
from gnss_imu_fgo.io.output import check_new_file, write_new_text


def closure(left, right, dt):
    """Endpoint trapezoid diagnostic, not exact carrier-phase integration."""
    if not np.isfinite(dt) or dt <= 0:
        raise ValueError("Positive finite interval required")
    observed_integral = dt * (left["observed_rate_mps"] + right["observed_rate_mps"]) / 2
    predicted_integral = dt * (left["predicted_rate_mps"] + right["predicted_rate_mps"]) / 2
    delta = {k: right["terms"][k] - left["terms"][k] for k in left["terms"]}
    raw = delta["raw_code_m"] - observed_integral
    # Code predicted at receiver clock zero, expressed on raw-code convention.
    # r = P + group_delay_correction - range - rotation - sat_clock_correction - I - T.
    parts = {
        "geometric_rate_closure_m": delta["geometric_range_m"]
        + delta["earth_rotation_m"]
        - dt * (left["geometric_rate_mps"] + right["geometric_rate_mps"]) / 2,
        "satellite_clock_rate_closure_m": delta["satellite_clock_correction_m"]
        - dt * (left["satellite_clock_rate_mps"] + right["satellite_clock_rate_mps"]) / 2,
        "ionosphere_change_m": delta["ionosphere_m"],
        "troposphere_change_m": delta["troposphere_m"],
        "negative_group_delay_change_m": -delta["group_delay_correction_m"],
    }
    model = sum(parts.values())
    residual_change = delta["residual_m"]
    rate_residual_integral = observed_integral - predicted_integral
    identity = (raw - model) - (residual_change - rate_residual_integral)
    if abs(identity) > 1e-7:
        raise ValueError("Code/rate decomposition mismatch")
    return {
        "raw_code_change_m": delta["raw_code_m"],
        "observed_doppler_integral_m": observed_integral,
        "raw_code_minus_doppler_m": raw,
        "model_closure_m": model,
        "code_residual_change_m": residual_change,
        "doppler_residual_integral_m": rate_residual_integral,
        "model_adjusted_closure_m": raw - model,
        "model_components": parts,
        "identity_error_m": identity,
    }


def pair_difference(value, anchor):
    return {
        k: value[k] - anchor[k]
        for k in ("raw_code_minus_doppler_m", "model_closure_m", "model_adjusted_closure_m")
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("fit", "preflight", "component", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    bound = {}

    def read(path, expected=None):
        path = Path(path).resolve()
        digest = sha(path)
        if expected is not None and digest != expected:
            raise ValueError("Artifact mismatch: " + str(path))
        bound[str(path)] = digest
        return json.loads(path.read_text())

    fit = read(a.fit / "review.json")
    plan = read(a.fit / "protocol.json", fit["artifact_sha256"]["protocol.json"])
    if not fit["complete"] or fit["truth_loaded"] or fit["reserved_inspected"]:
        raise ValueError("Scope mismatch")
    helper = runpy.run_path(str(Path(__file__).with_name("run.py")))
    bridge = helper["verify_sources"](fit["source_sha256"])
    bound[str(Path(__file__).with_name("run.py").resolve())] = sha(
        Path(__file__).with_name("run.py")
    )
    case = next(c for c in plan["cases"] if c["window"] == "window_0480")
    prep = read(a.preflight / case["preparation"], plan["artifact_sha256"][case["preparation"]])
    repeats = next(c for c in fit["cases"] if c["window"] == "window_0480")["repeat_results"]
    graphs = [read(a.fit / r["graph"], r["sha256"]) for r in repeats]
    if graphs[0] != graphs[1]:
        raise ValueError("Saved repeats differ")
    for name in ("observations", "navigation"):
        path = Path(plan["raw"][name])
        digest = fit["input_sha256"][str(path)]
        if sha(path) != digest:
            raise ValueError("Raw GNSS changed")
        bound[str(path)] = digest
    output = check_new_file(
        a.output, protected=[a.fit, a.preflight, a.component, *[Path(p).parent for p in bound]]
    )
    provider, decoder = load_gps_galileo(
        a.component,
        Path(plan["raw"]["observations"]),
        Path(plan["raw"]["navigation"]),
        max_epochs=490,
    )
    rotation = np.array(prep["controls"]["frame"]["enu_to_ecef"])
    epochs = []
    for index, state, admission in zip(
        case["source_indices"], graphs[0]["epochs"], prep["gps_rate_admissions"], strict=True
    ):
        obs = decoder.obslist[index]
        stamp = provider.absolute(obs.t)
        if stamp != state["gps_s"] or stamp != admission["gps_s"]:
            raise ValueError("Time mismatch")
        pos = np.array(state["antenna_ecef_m"])
        vel = rotation @ state["velocity_enu_mps"]
        records = {
            r.satellite: r for r in provider.records(obs, pos) if r.satellite.startswith("G")
        }
        raw_d = {
            f"G{int(s):02}": float(obs.D[j, 0]) for j, s in enumerate(obs.sat) if 1 <= int(s) <= 32
        }
        rates = {r["satellite"]: RangeRate(**r) for r in admission["rates"]}
        sats = prep["controls"]["admitted_satellites"][len(epochs)]
        if [s for s in state["admitted_satellites"] if s.startswith("G")] != sats:
            raise ValueError("Frozen code support mismatch")
        if set(rates) != set(state["admitted_doppler_satellites"]):
            raise ValueError("Frozen rate support mismatch")
        rows = {}
        for sat in sats:
            result = evaluate_code(records[sat], pos, 0, constant_variance_m2=100)
            if not result.usable:
                raise ValueError("Admitted code no longer usable")
            terms = result.terms
            if abs(terms["residual_m"] - state["clock_m"] - state["code_residuals_m"][sat]) > 1e-8:
                raise ValueError("Saved code residual mismatch")
            row = {
                "terms": terms,
                "cn0_dbhz": records[sat].cn0_dbhz,
                "rate_available": sat in rates,
                "toe_gps_s": records[sat].toe_gps_s,
                "transmit_gps_s": records[sat].transmit_gps_s,
            }
            if sat in rates:
                rate = rates[sat]
                if abs(rate.observed_mps + C / L1_HZ * raw_d[sat]) > 1e-10:
                    raise ValueError("Frozen Doppler differs from raw observation")
                predicted = predict_rate(rate, pos, vel, 0)[0]
                if (
                    abs(
                        rate.observed_mps
                        - predicted
                        - state["clock_rate_mps"]
                        - state["doppler_residuals_mps"][sat]
                    )
                    > 1e-8
                ):
                    raise ValueError("Saved Doppler residual mismatch")
                satclock = -C * rate.satellite_clock_drift_sps
                row.update(
                    observed_rate_mps=rate.observed_mps,
                    predicted_rate_mps=predicted,
                    satellite_clock_rate_mps=satclock,
                    geometric_rate_mps=predicted - satclock,
                )
            rows[sat] = row
        epochs.append({"source_index": index, "gps_s": stamp, "satellites": rows})
    intervals = []
    for left, right in pairwise(epochs):
        dt = right["gps_s"] - left["gps_s"]
        both = set(left["satellites"]) & set(right["satellites"])
        eligible = sorted(
            s
            for s in both
            if left["satellites"][s]["rate_available"] and right["satellites"][s]["rate_available"]
        )
        values = {s: closure(left["satellites"][s], right["satellites"][s], dt) for s in eligible}
        pairs = (
            {s: pair_difference(v, values["G07"]) for s, v in values.items()}
            if "G07" in values
            else {}
        )
        intervals.append(
            {
                "left_index": left["source_index"],
                "right_index": right["source_index"],
                "dt_s": dt,
                "closures": values,
                "relative_to_G07": pairs,
                "code_not_shared": sorted(set(left["satellites"]) ^ set(right["satellites"])),
                "shared_code_without_two_rates": sorted(both - set(eligible)),
            }
        )
    if any(sha(Path(p)) != digest for p, digest in bound.items()):
        raise ValueError("Bound input changed")
    report = {
        "complete": True,
        "optimization_run": False,
        "truth_loaded": False,
        "new_trajectory_scoring": False,
        "reserved_inspected": False,
        "accepted_real_baseline": False,
        "source_bridge": bridge,
        "input_sha256": bound,
        "script_sha256": sha(Path(__file__)),
        "epochs": epochs,
        "intervals": intervals,
        "limits": "Adjacent admitted endpoints only; trapezoidal Doppler is not exact carrier integration. "
        "Pair differences remove common GPS code/rate clock increments, not satellite-specific biases. "
        "GPS-only diagnostic leaves Galileo code/offsets untouched. Saved poses/velocities used only "
        "for model decomposition; raw code-Doppler closure itself is trajectory/reference independent. "
        "Atmosphere rates, receiver filtering and latency remain possible causes; no fault classification.",
    }
    output.mkdir(parents=True, exist_ok=False)
    write_new_text(output / "review.json", json.dumps(report, indent=2, allow_nan=False) + "\n")
    pairs = [
        (i["left_index"], s, v)
        for i in intervals
        for s, v in i["relative_to_G07"].items()
        if s != "G07"
    ]
    print(
        json.dumps(
            {
                "intervals": len(intervals),
                "shared_code_rate_links": sum(len(i["closures"]) for i in intervals),
                "largest_pair_raw_closure": sorted(
                    pairs, key=lambda row: abs(row[2]["raw_code_minus_doppler_m"]), reverse=True
                )[:8],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
