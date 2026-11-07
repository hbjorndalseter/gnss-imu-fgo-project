"""Check the ROS IMU CSV reader against Medium's own export (D56, truth-free).

HK-Medium-Urban-1 ships the Xsens stream twice: the ROS CSV and the `_update.txt` export the
Medium runs read. Converting the CSV with `io.ros_imu.load_ros_imu_csv` must reproduce the
export row for row: same count, UTC and GPS time within its 1 us print rounding, and every
value within its 1e-10 print rounding. This validates the reader that HK-Deep needs (Deep
ships only the CSV) on development data. Files are only read; JSON goes to stdout.

    python experiments/uncertainty_model_comparison/check_ros_imu_reader.py \\
        HK-Medium-Urban-1/raw/imu/xsense_imu_medium_urban1.csv \\
        HK-Medium-Urban-1/raw/imu/xsense_imu_medium_urban1_update.txt
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from gnss_imu_fgo.io.medium import IMU_COLUMNS, load_xsens
from gnss_imu_fgo.io.ros_imu import load_ros_imu_csv

TIME_BOUND_S = 5.0e-7 + 1e-9  # export prints seconds with 6 decimals
VALUE_BOUND = 5.0e-11 + 1e-13  # export prints values with 10 decimals
GPS_MINUS_UTC_S = 18  # May 2021, as the Medium export itself shows


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def compare(csv_path, export_path) -> dict:
    converted = load_ros_imu_csv(csv_path, gps_minus_utc_s=GPS_MINUS_UTC_S)
    export = load_xsens(export_path)
    report = {
        "csv": {"path": str(csv_path), "sha256": sha(csv_path), "rows": len(converted)},
        "export": {"path": str(export_path), "sha256": sha(export_path), "rows": len(export)},
        "bounds": {"time_s": TIME_BOUND_S, "value": VALUE_BOUND},
    }
    if len(converted) != len(export):
        report.update(passed=False, failure="row counts differ")
        return report
    diffs = {
        c: float(np.max(np.abs(converted[c].to_numpy() - export[c].to_numpy())))
        for c in IMU_COLUMNS
    }
    bound = {c: TIME_BOUND_S if c in ("utc_unix_s", "gps_sow") else VALUE_BOUND for c in diffs}
    bound["gps_week"] = 0.0
    failures = [c for c in diffs if not diffs[c] <= bound[c]]
    report.update(max_abs_difference=diffs, failures=failures, passed=not failures)
    return report


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("export", type=Path)
    args = parser.parse_args(argv)
    report = compare(args.csv, args.export)
    print(json.dumps(report, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
