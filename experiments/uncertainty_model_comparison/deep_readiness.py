"""Truth-blind HK-Deep readiness report for the adapter (D56, sprint 03 Gate 1).

Reads only the observation, navigation and IMU files a Deep config names, through the same
dataset layout, loaders, IMU reader and epoch grid the runner uses. It never opens the
reference trajectory: it reports input hashes against the config, epoch times and phase
changes, IMU stream integrity and support, GNSS epochs inside that support, and per-system
records and ephemeris availability per epoch. No position is estimated or compared.
JSON goes to stdout.

    python experiments/uncertainty_model_comparison/deep_readiness.py \\
        --config experiments/uncertainty_model_comparison/configs/deep/gogps_l2.yaml \\
        --raw HK-Deep-Urban-1/raw --component RTKLIB-py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from gnss_imu_fgo.full_sequence import (
    DATASETS,
    DEFAULT_DATASET,
    epoch_grid,
    epoch_time_report,
    load_config,
    sha,
)
from gnss_imu_fgo.gnss.load import load_gps_galileo, load_gps_galileo_beidou
from gnss_imu_fgo.io.imu import xsens_stream
from gnss_imu_fgo.io.medium import load_xsens
from gnss_imu_fgo.io.ros_imu import load_ros_imu_csv

SYSTEMS = (("GPS", "G"), ("Galileo", "E"), ("BeiDou", "C"))


def percentiles(values) -> list[float]:
    return np.percentile(np.asarray(values, float), [0, 5, 50, 95, 100]).tolist()


def report(config_path: Path, raw: Path, component: Path) -> dict:
    config, _ = load_config(config_path)
    name = config.get("dataset", DEFAULT_DATASET)
    dataset = DATASETS[name]
    files = {
        "observations": raw / dataset["receivers"][config["receiver"]],
        "navigation": raw / dataset["navigation"],
        "imu": raw / dataset["imu"],
    }
    hashes = {k: sha(p) for k, p in files.items()}
    out = {
        "dataset": name,
        "config": str(config_path),
        "truth_read": False,
        "input_sha256": hashes,
        "input_sha256_match_config": all(
            hashes[k] == config["expected_input_sha256"][k] for k in hashes
        ),
    }

    if dataset["imu_format"] == "ros_csv":
        imu = load_ros_imu_csv(files["imu"], gps_minus_utc_s=dataset["gps_minus_utc_s"])
    else:
        imu = load_xsens(files["imu"])
    stream = xsens_stream(imu)
    dt = np.diff(stream.times)
    quats = imu[["quat_x", "quat_y", "quat_z", "quat_w"]].to_numpy()
    out["imu"] = {
        "samples": len(stream.times),
        "gps_s_first_last": [float(stream.times[0]), float(stream.times[-1])],
        "dt_s_percentiles_0_5_50_95_100": percentiles(dt),
        "intervals_above_max_imu_dt_s": int((dt > config["settings"]["max_imu_dt_s"]).sum()),
        "max_abs_quaternion_norm_error": float(np.max(np.abs(np.linalg.norm(quats, axis=1) - 1))),
    }

    beidou = "BeiDou" in config["constellations"]
    loader = load_gps_galileo_beidou if beidou else load_gps_galileo
    provider, decoder = loader(
        component, files["observations"], files["navigation"], max_epochs=100000
    )
    times = np.array([provider.absolute(obs.t) for obs in decoder.obslist])
    grid = epoch_grid(times, stream.times[0], stream.times[-1], config["grid_step_s"])
    out["gnss"] = {
        "epochs_in_file": len(times),
        "gps_s_first_last": [float(times[0]), float(times[-1])],
        "epochs_inside_imu_support": int(
            ((times >= stream.times[0]) & (times <= stream.times[-1])).sum()
        ),
        "grid_epochs": len(grid),
        "grid_epochs_without_data": sum(j is None for _, j in grid),
        "epoch_times": epoch_time_report(grid, config["grid_step_s"]),
    }

    # Records at the config's coarse seed: satellite state and ephemeris do not depend on
    # the receiver position (provider docstrings); elevation does, so it is not reported.
    approx = np.asarray(config["approximate_position_ecef_m"], dtype=float)
    per_system = {s: {"records": [], "without_ephemeris": []} for s, _ in SYSTEMS}
    for _, j in grid:
        if j is None:
            continue
        records = provider.records(decoder.obslist[j], approx)
        for system, prefix in SYSTEMS:
            mine = [r for r in records if r.satellite.startswith(prefix)]
            per_system[system]["records"].append(len(mine))
            per_system[system]["without_ephemeris"].append(
                sum(r.satellite_ecef_m is None for r in mine)
            )
    out["records_per_epoch"] = {
        system: {
            "total": int(sum(v["records"])),
            "without_ephemeris": int(sum(v["without_ephemeris"])),
            "per_epoch_percentiles_0_5_50_95_100": percentiles(v["records"]),
            "epochs_with_none": int(sum(n == 0 for n in v["records"])),
        }
        for system, v in per_system.items()
    }
    out["raw_files_unchanged"] = hashes == {k: sha(p) for k, p in files.items()}
    return out


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--component", type=Path, required=True)
    args = parser.parse_args(argv)
    print(json.dumps(report(args.config, args.raw, args.component), indent=2))


if __name__ == "__main__":
    main()
