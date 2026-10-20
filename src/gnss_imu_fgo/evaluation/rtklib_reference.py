"""Evaluate an independent RTKLIB single-point solution against UrbanNav truth."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from pyproj import Transformer

from gnss_imu_fgo.io.medium import load_ground_truth
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.time import gps_week_sow_to_unix_like_seconds


def load_rtklib_xyz(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Read GPST and ECEF coordinates from RTKLIB's XYZ solution format."""
    times = []
    positions = []
    satellites = []
    for line in path.read_text().splitlines():
        if not line.strip() or line.startswith("%"):
            continue
        fields = line.split()
        if len(fields) < 8 or fields[5] != "5":
            raise ValueError("Expected RTKLIB GPST, XYZ, single-point solution rows")
        time = np.datetime64(f"{fields[0].replace('/', '-')}T{fields[1]}", "ns")
        times.append(time)
        positions.append([float(value) for value in fields[2:5]])
        satellites.append(int(fields[6]))
    if not times:
        raise ValueError("RTKLIB solution has no single-point positions")
    return np.asarray(times), np.asarray(positions), np.asarray(satellites)


def evaluate(solution: Path, truth_file: Path) -> dict:
    times, positions, satellites = load_rtklib_xyz(solution)
    truth = load_ground_truth(truth_file)
    truth_times = gps_week_sow_to_unix_like_seconds(
        truth.gps_week.to_numpy(), truth.gps_sow.to_numpy()
    )
    solution_times = times.astype("datetime64[ns]").astype("int64") / 1e9
    matched = np.searchsorted(truth_times, solution_times)
    matched = np.clip(matched, 0, len(truth_times) - 1)
    previous = np.maximum(matched - 1, 0)
    matched = np.where(
        abs(truth_times[previous] - solution_times) < abs(truth_times[matched] - solution_times),
        previous,
        matched,
    )
    use = abs(truth_times[matched] - solution_times) <= 0.5
    if not np.any(use):
        raise ValueError("No RTKLIB positions align with ground truth within 0.5 s GPST")
    matched = matched[use]
    positions = positions[use]
    satellites = satellites[use]
    latitude = truth.latitude_deg.to_numpy()[matched]
    longitude = truth.longitude_deg.to_numpy()[matched]
    height = truth.height_m.to_numpy()[matched]
    x, y, z = Transformer.from_crs("EPSG:4979", "EPSG:4978", always_xy=True).transform(
        longitude, latitude, height
    )
    delta = positions - np.column_stack((x, y, z))
    lat = np.deg2rad(latitude)
    lon = np.deg2rad(longitude)
    east = -np.sin(lon) * delta[:, 0] + np.cos(lon) * delta[:, 1]
    north = (
        -np.sin(lat) * np.cos(lon) * delta[:, 0]
        - np.sin(lat) * np.sin(lon) * delta[:, 1]
        + np.cos(lat) * delta[:, 2]
    )
    horizontal = np.hypot(east, north)
    three_d = np.linalg.norm(delta, axis=1)
    return {
        "solution_file": str(solution),
        "matched_epochs": len(matched),
        "truth_epochs": len(truth),
        "coverage_fraction": round(len(np.unique(matched)) / len(truth), 4),
        "median_satellites_used": float(np.median(satellites)),
        "horizontal_error_m": {
            "median": float(np.median(horizontal)),
            "p95": float(np.percentile(horizontal, 95)),
            "maximum": float(np.max(horizontal)),
        },
        "three_d_error_m": {
            "median": float(np.median(three_d)),
            "p95": float(np.percentile(three_d, 95)),
            "maximum": float(np.max(three_d)),
        },
        "first_gpst": str(times[0]),
        "last_gpst": str(times[-1]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("solution", type=Path, help="RTKLIB GPST XYZ .pos file")
    parser.add_argument(
        "--truth",
        type=Path,
        default=Path("data/UrbanNav/HK-Medium-Urban-1/raw/ground_truth/UrbanNav_TST_GT_raw.txt"),
    )
    parser.add_argument("--output", type=Path, help="Optional JSON output path")
    arguments = parser.parse_args()
    if arguments.output:
        arguments.output = check_new_file(
            arguments.output,
            inputs=[arguments.solution, arguments.truth],
            protected=[arguments.truth.parent],
        )
    result = evaluate(arguments.solution, arguments.truth)
    payload = json.dumps(result, indent=2) + "\n"
    if arguments.output:
        arguments.output.parent.mkdir(parents=True, exist_ok=True)
        write_new_text(arguments.output, payload)
    print(payload, end="")


if __name__ == "__main__":
    main()
