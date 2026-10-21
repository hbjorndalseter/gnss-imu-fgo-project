"""Read-only full Medium IMU/GNSS boundary diagnostic; no real fusion."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.io.imu import xsens_stream
from gnss_imu_fgo.io.medium import load_xsens
from gnss_imu_fgo.io.output import check_new_file, write_new_text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("imu", "observations", "navigation", "component", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--max-gap-s", type=float, required=True)
    args = parser.parse_args()
    args.output = check_new_file(
        args.output,
        inputs=[args.imu, args.observations, args.navigation],
        protected=[
            args.component,
            args.imu.parent,
            args.observations.parent,
            args.navigation.parent,
        ],
    )
    stream = xsens_stream(load_xsens(args.imu))
    provider, decoder = load_gps(
        args.component, args.observations, args.navigation, max_epochs=100000
    )
    times = [provider.absolute(obs.t) for obs in decoder.obslist]
    valid, failures, maximum_error, maximum_gap, split_pieces = 0, [], 0.0, 0.0, 0
    for i in range(len(times) - 1):
        try:
            interval = stream.slice(times[i], times[i + 1], max_gap_s=args.max_gap_s)
        except ValueError as error:
            failures.append(
                {
                    "edge": i,
                    "start_gps_s": times[i],
                    "end_gps_s": times[i + 1],
                    "reason": str(error),
                }
            )
            continue
        valid += 1
        split_pieces += len(interval.samples)
        maximum_error = max(
            maximum_error, abs(sum(s.dt_s for s in interval.samples) - (times[i + 1] - times[i]))
        )
        maximum_gap = max(maximum_gap, interval.max_source_gap_s)
    report = {
        "imu_rows": len(stream.times),
        "gnss_epochs": len(times),
        "valid_intervals": valid,
        "failed_intervals": failures,
        "max_gap_policy_s": args.max_gap_s,
        "max_source_gap_in_valid_s": maximum_gap,
        "max_full_stream_gap_s": float(np.max(np.diff(stream.times))),
        "max_duration_error_s": maximum_error,
        "split_pieces": split_pieces,
        "imu_support_gps_s": [float(stream.times[0]), float(stream.times[-1])],
        "input_sha256": {
            name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name, path in (
                ("imu", args.imu),
                ("observations", args.observations),
                ("navigation", args.navigation),
            )
        },
        "interpretation": "Boundary coverage only; no latency, calibration or real fusion claim",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_new_text(args.output, json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2))
    assert maximum_error < 1e-6 and valid > 0


if __name__ == "__main__":
    main()
