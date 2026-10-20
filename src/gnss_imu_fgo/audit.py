"""Audit UrbanNav Medium inputs before building the factor-graph baseline."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import yaml
from pyproj import Geod

from gnss_imu_fgo.io.medium import load_ground_truth, load_xsens
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.io.rinex import load_gps_code_observations, scan_navigation_epochs
from gnss_imu_fgo.time import gps_minus_utc_seconds, rinex_gps_sow


def _float(value: object) -> float:
    return float(value)


def _cadence(times: np.ndarray, expected_seconds: float) -> dict[str, float | int]:
    gaps = np.diff(np.asarray(times, dtype=float))
    if len(gaps) == 0 or not np.all(gaps > 0):
        raise ValueError("A timestamp stream has duplicate or non-increasing values")
    return {
        "median_interval_s": _float(np.median(gaps)),
        "max_gap_s": _float(np.max(gaps)),
        "gaps_over_2x_nominal": int(np.count_nonzero(gaps > expected_seconds * 2)),
    }


def audit(config_path: Path, repo_root: Path) -> dict:
    config = yaml.safe_load(config_path.read_text())
    inputs = {key: repo_root / value for key, value in config["inputs"].items()}
    for name, path in inputs.items():
        if not path.is_file():
            raise FileNotFoundError(f"{name}: {path}")

    imu = load_xsens(inputs["imu"])
    truth = load_ground_truth(inputs["ground_truth"])
    obs = load_gps_code_observations(inputs["observations"])
    nav = scan_navigation_epochs(inputs["navigation"])

    weeks = {int(x) for x in imu.gps_week.unique()} | {int(x) for x in truth.gps_week.unique()}
    if len(weeks) != 1:
        raise ValueError(f"Expected one common GPS week, found {sorted(weeks)}")
    week = weeks.pop()
    obs_sow = rinex_gps_sow(obs.time.values, week)
    code = np.asarray(obs.C1C.values)
    code_counts = np.count_nonzero(np.isfinite(code), axis=1)
    observed_gps = {str(sv) for sv in obs.sv.values if np.isfinite(obs.C1C.sel(sv=sv)).any()}
    first_obs = datetime.fromisoformat(np.datetime_as_string(obs.time.values[0], unit="s"))
    last_obs = datetime.fromisoformat(np.datetime_as_string(obs.time.values[-1], unit="s"))
    nav_near = {
        sv
        for sv, epochs in nav.items()
        if any(first_obs - timedelta(hours=4) <= t <= last_obs + timedelta(hours=4) for t in epochs)
    }
    missing_nav = sorted(observed_gps - nav_near)

    imu_offset = gps_minus_utc_seconds(imu.gps_week, imu.gps_sow, imu.utc_unix_s)
    truth_offset = gps_minus_utc_seconds(truth.gps_week, truth.gps_sow, truth.utc_unix_s)
    imu_times = imu.gps_sow.to_numpy()
    truth_times = truth.gps_sow.to_numpy()
    overlap_start = max(obs_sow[0], imu_times[0], truth_times[0])
    overlap_end = min(obs_sow[-1], imu_times[-1], truth_times[-1])
    if overlap_end <= overlap_start:
        raise ValueError("GNSS, IMU, and ground truth have no common time interval")
    if missing_nav:
        raise ValueError(f"Missing nearby navigation records for {missing_nav}")

    _, _, truth_step_m = Geod(ellps="WGS84").inv(
        truth.longitude_deg.to_numpy()[:-1],
        truth.latitude_deg.to_numpy()[:-1],
        truth.longitude_deg.to_numpy()[1:],
        truth.latitude_deg.to_numpy()[1:],
    )
    obs_gap = np.diff(obs_sow)
    largest_gap_index = int(np.argmax(obs_gap))
    return {
        "dataset": config["dataset"],
        "receiver": config["receiver"],
        "gps_week": week,
        "common_overlap_gps_sow": [_float(overlap_start), _float(overlap_end)],
        "gnss": {
            "epochs": len(obs_sow),
            "first_gps_sow": _float(obs_sow[0]),
            "last_gps_sow": _float(obs_sow[-1]),
            "cadence": _cadence(obs_sow, 1.0),
            "missing_nominal_1s_epochs": int(np.maximum(np.rint(obs_gap).astype(int) - 1, 0).sum()),
            "largest_gap_gps_sow": [
                _float(obs_sow[largest_gap_index]),
                _float(obs_sow[largest_gap_index + 1]),
            ],
            "gps_satellites_with_c1c": sorted(observed_gps),
            "c1c_measurements": int(np.isfinite(code).sum()),
            "median_c1c_satellites_per_epoch": _float(np.median(code_counts)),
            "epochs_with_at_least_4_c1c": int(np.count_nonzero(code_counts >= 4)),
        },
        "imu": {
            "samples": len(imu),
            "first_gps_sow": _float(imu_times[0]),
            "last_gps_sow": _float(imu_times[-1]),
            "cadence": _cadence(imu_times, 1 / 400),
            "median_gps_minus_utc_s": _float(np.median(imu_offset)),
            "gps_minus_utc_range_s": [_float(np.min(imu_offset)), _float(np.max(imu_offset))],
        },
        "ground_truth": {
            "samples": len(truth),
            "first_gps_sow": _float(truth_times[0]),
            "last_gps_sow": _float(truth_times[-1]),
            "cadence": _cadence(truth_times, 1.0),
            "median_gps_minus_utc_s": _float(np.median(truth_offset)),
            "gps_minus_utc_range_s": [_float(np.min(truth_offset)), _float(np.max(truth_offset))],
            "latitude_range_deg": [
                _float(truth.latitude_deg.min()),
                _float(truth.latitude_deg.max()),
            ],
            "longitude_range_deg": [
                _float(truth.longitude_deg.min()),
                _float(truth.longitude_deg.max()),
            ],
            "height_range_m": [_float(truth.height_m.min()), _float(truth.height_m.max())],
            "horizontal_path_length_m": _float(np.sum(truth_step_m)),
            "quality_counts": {
                str(k): int(v) for k, v in Counter(truth.quality.astype(int)).items()
            },
        },
        "navigation": {
            "satellites_in_file": len(nav),
            "gps_satellites_in_file": int(sum(s.startswith("G") for s in nav)),
            "observed_gps_with_nearby_records": len(observed_gps & nav_near),
            "missing_observed_gps": missing_nav,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/medium_baseline.yaml"))
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    repo_root = Path(__file__).resolve().parents[2]
    config_path = args.config if args.config.is_absolute() else repo_root / args.config
    output = (
        args.output
        or repo_root
        / yaml.safe_load(config_path.read_text())["outputs"]["results"]
        / "input_audit.json"
    )
    if not output.is_absolute():
        output = repo_root / output
    inputs = [repo_root / v for v in yaml.safe_load(config_path.read_text())["inputs"].values()]
    output = check_new_file(
        output, inputs=[config_path, *inputs], protected=[p.parent for p in inputs]
    )
    report = audit(config_path, repo_root)
    write_new_text(output, json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Input audit written to {output}")
    print(
        f"{report['gnss']['epochs']} GNSS epochs, "
        f"{report['imu']['samples']} IMU samples, "
        f"{report['ground_truth']['samples']} truth samples"
    )


if __name__ == "__main__":
    main()
