"""Truth-free D1C inventory and broadcast-state mechanics; no seed replacement."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from gnss_imu_fgo.gnss.code_measurement import OMEGA_E, C
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.gnss.provider import PIN
from gnss_imu_fgo.io.output import check_new_file

L1_HZ = 1575.42e6


def range_rate(satellite, satellite_velocity, receiver, receiver_velocity):
    """Derivative of first-order Sagnac range, all vectors in ECEF SI units.

    This is a diagnostic approximation, not a derivative of the runtime code
    boundary's full transmit-time/atmospheric model.
    """
    s, vs, r, vr = map(np.asarray, (satellite, satellite_velocity, receiver, receiver_velocity))
    e = (s - r) / np.linalg.norm(s - r)
    return float(
        e @ (vs - vr) + OMEGA_E / C * (vs[0] * r[1] + s[0] * vr[1] - vs[1] * r[0] - s[1] * vr[0])
    )


def clock_drift(clock_at_offset, step_s):
    """Central difference of relativistic satellite clock bias (seconds/second)."""
    if not np.isfinite(step_s) or step_s <= 0:
        raise ValueError("Clock differencing step must be finite and positive")
    return float((clock_at_offset(step_s) - clock_at_offset(-step_s)) / (2 * step_s))


def inventory_epoch(provider, obs, position):
    rows = []
    records = provider.records(obs, position)
    results = provider.evaluate(obs, position, 0.0)
    for i, (record, result) in enumerate(zip(records, results, strict=True)):
        doppler = float(obs.D[i, 0])
        # The pinned decoder represents missing/invalid values with zero. A real
        # exact zero cannot be distinguished; never infer motion from this flag.
        present = bool(np.isfinite(doppler) and doppler != 0)
        row = {
            "satellite": record.satellite,
            "d1c_nonzero_finite": present,
            "doppler_hz": doppler if np.isfinite(doppler) else None,
            "negative_lambda_d_mps": -C / L1_HZ * doppler if present else None,
            "code_status_at_header_position": result.reason,
            "code_usable_at_header_position": result.usable,
        }
        if result.usable and present:
            t, selected, state, _ = provider.satellite_state(obs, i)
            if selected is None:
                raise ValueError("Ephemeris disappeared after code usability check")
            clock = lambda dt, t=t, selected=selected: provider.eph.satpos(
                provider.gn.timeadd(t, dt), selected
            )[2]
            drift = clock_drift(clock, 0.01)
            row.update(
                {
                    "satellite_velocity_ecef_mps": state[3:6].tolist(),
                    "satellite_clock_drift_sps": drift,
                    "clock_drift_step_difference_mps": C * abs(drift - clock_drift(clock, 0.1)),
                }
            )
        rows.append(row)
    return rows


def selected_indices(plan):
    windows = plan["selected"]
    if not windows or any(w["pool"] != "development" for w in windows):
        raise ValueError("Only frozen development windows may be inspected")
    indices = [i for w in windows for i in w["source_indices"]]
    if not indices or any(type(i) is not int or i < 0 for i in indices):
        raise ValueError("Invalid frozen source indices")
    return windows, sorted(set(indices))


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("component", "observations", "navigation", "plan", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--smoke", action="store_true", help="Inspect only first selected epoch")
    args = parser.parse_args()
    inputs = {k: getattr(args, k) for k in ("observations", "navigation", "plan")}
    output = check_new_file(
        args.output,
        inputs=inputs.values(),
        protected=(
            args.component,
            args.observations.parent,
            args.navigation.parent,
            args.plan.parent,
        ),
    )
    hashes = {k: sha256(p) for k, p in inputs.items()}
    windows, indices = selected_indices(json.loads(args.plan.read_text()))
    if args.smoke:
        indices = indices[:1]
    provider, decoder = load_gps(
        args.component, args.observations, args.navigation, max_epochs=max(indices) + 1
    )
    epochs = []
    for index in indices:
        obs = decoder.obslist[index]
        gps_s = provider.absolute(obs.t)
        for window in windows:
            if index in window["source_indices"] and not (
                window["start_gps_s"] - 1e-5 <= gps_s <= window["end_gps_s"] + 1e-5
            ):
                raise ValueError("Frozen source index/time mismatch")
        rows = inventory_epoch(provider, obs, decoder.pos)
        epochs.append(
            {
                "source_index": index,
                "gps_s": gps_s,
                "satellites": rows,
                "paired_usable_count": sum(
                    r["d1c_nonzero_finite"] and r["code_usable_at_header_position"] for r in rows
                ),
            }
        )
    if hashes != {k: sha256(p) for k, p in inputs.items()}:
        raise ValueError("Input changed during investigation")
    report = {
        "component_revision": PIN,
        "script_sha256": sha256(Path(__file__)),
        "input_sha256": hashes,
        "truth_used": False,
        "complete": not args.smoke,
        "seed_changed": False,
        "position_source": "RINEX approximate antenna ECEF; diagnostic mask only",
        "zero_doppler_policy": "Ambiguous decoder zero treated as unavailable",
        "clock_differencing_steps_s": [0.01, 0.1],
        "epochs": epochs,
        "qualification": "Availability/state mechanics only; no velocity solution, fusion or accuracy claim",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as stream:
        stream.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                "complete": report["complete"],
                "epochs": len(epochs),
                "paired_usable_counts": [e["paired_usable_count"] for e in epochs],
            }
        )
    )


if __name__ == "__main__":
    main()
