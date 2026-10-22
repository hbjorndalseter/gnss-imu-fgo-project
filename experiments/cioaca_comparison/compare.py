"""Score the frozen baseline on the loops of Cioaca et al. 2026 (arXiv 2603.03556).

Their Table II reports 2D/3D RMSE per loop at epochs where their GNSS-only RTKLIB SPP
(and their loosely coupled solution) is valid, after excluding an unspecified
dense-canyon segment. We cannot reproduce that subset exactly, so this script scores
our fused baseline and our RTKLIB runs on each loop under several candidate subsets.

    python experiments/cioaca_comparison/compare.py TRAJECTORY TRUTH --rtklib NAME=POS ...
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from pyproj import Transformer

from gnss_imu_fgo.evaluation.rtklib_reference import load_rtklib_xyz
from gnss_imu_fgo.io.medium import load_ground_truth
from gnss_imu_fgo.time import gps_week_sow_to_unix_like_seconds

GPS_TO_UNIX_LIKE = 315964800.0  # 1980-01-06 to 1970-01-01, GPST kept (no leap seconds)
WEEK_2158_START = 2158 * 604800.0
# Table I of Cioaca et al.: GPST start 02:33:31 (336 s) and 02:39:13 (422 s) on Mon 17 May 2021.
LOOPS = {
    "loop1": (86400 + 2 * 3600 + 33 * 60 + 31, 336),
    "loop2": (86400 + 2 * 3600 + 39 * 60 + 13, 422),
}
CANYONS_S = [(0, 100), (400, 520)]  # D34 street-canyon stretches, seconds from the first epoch


def rmse(values):
    values = np.asarray(values, dtype=float)
    return float(np.sqrt(np.mean(values**2))) if len(values) else None


def rtklib_errors(pos_path, truth):
    times, positions, _ = load_rtklib_xyz(Path(pos_path))
    t = times.astype("datetime64[ns]").astype("int64") / 1e9
    truth_t = gps_week_sow_to_unix_like_seconds(truth.gps_week.to_numpy(), truth.gps_sow.to_numpy())
    index = {round(v): i for i, v in enumerate(truth_t)}
    out = {}
    transformer = Transformer.from_crs("EPSG:4979", "EPSG:4978", always_xy=True)
    for when, xyz in zip(t, positions):
        i = index.get(round(when))
        if i is None:
            continue
        lat, lon = np.deg2rad(truth.latitude_deg.iat[i]), np.deg2rad(truth.longitude_deg.iat[i])
        ref = np.array(
            transformer.transform(
                truth.longitude_deg.iat[i], truth.latitude_deg.iat[i], truth.height_m.iat[i]
            )
        )
        d = xyz - ref
        east = -np.sin(lon) * d[0] + np.cos(lon) * d[1]
        north = (
            -np.sin(lat) * np.cos(lon) * d[0]
            - np.sin(lat) * np.sin(lon) * d[1]
            + np.cos(lat) * d[2]
        )
        up = (
            np.cos(lat) * np.cos(lon) * d[0] + np.cos(lat) * np.sin(lon) * d[1] + np.sin(lat) * d[2]
        )
        out[round(when)] = (float(np.hypot(east, north)), float(np.linalg.norm(d)), float(up))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("trajectory")
    parser.add_argument("truth")
    parser.add_argument("--rtklib", nargs="+", default=[], help="NAME=path.pos")
    args = parser.parse_args(argv)
    truth = load_ground_truth(Path(args.truth))
    with open(args.trajectory) as handle:
        rows = list(csv.DictReader(handle))
    first = round(float(rows[0]["gps_s"]))
    fused = {}
    for r in rows:
        key = round(float(r["gps_s"]) + GPS_TO_UNIX_LIKE)
        h, u = float(r["fused_horizontal_m"]), float(r["fused_up_m"])
        fused[key] = (h, float(np.hypot(h, u)), int(r["gnss_epoch"]) == 1)
    rtk = {
        name: rtklib_errors(path, truth) for name, path in (s.split("=", 1) for s in args.rtklib)
    }
    report = {"first_epoch_gps_s": first, "loops": {}}
    for loop, (sow0, duration) in LOOPS.items():
        lo = WEEK_2158_START + sow0 + GPS_TO_UNIX_LIKE
        keys = [k for k in fused if lo <= k < lo + duration]
        rel = {k: k - (first + GPS_TO_UNIX_LIKE) for k in keys}
        in_canyon = {k: any(a <= rel[k] < b for a, b in CANYONS_S) for k in keys}
        entry = {"seconds_from_first_epoch": [min(rel.values()), max(rel.values())], "subsets": {}}

        def add(label, chosen, sources, entry=entry):
            item = {
                "epochs": len(chosen),
                "fused_2d": rmse([fused[k][0] for k in chosen]),
                "fused_3d": rmse([fused[k][1] for k in chosen]),
            }
            for name in sources:
                item[f"{name}_2d"] = rmse([rtk[name][k][0] for k in chosen])
                item[f"{name}_3d"] = rmse([rtk[name][k][1] for k in chosen])
            entry["subsets"][label] = item

        add("all_fused_epochs", keys, [])
        add("gnss_epochs", [k for k in keys if fused[k][2]], [])
        add(
            "gnss_epochs_outside_canyons", [k for k in keys if fused[k][2] and not in_canyon[k]], []
        )
        for name, solution in rtk.items():
            valid = [k for k in keys if k in solution]
            add(f"where_{name}_valid", valid, [name])
            add(
                f"where_{name}_valid_outside_canyons",
                [k for k in valid if not in_canyon[k]],
                [name],
            )
            entry[f"{name}_availability"] = round(len(valid) / duration, 3)
        report["loops"][loop] = entry
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
