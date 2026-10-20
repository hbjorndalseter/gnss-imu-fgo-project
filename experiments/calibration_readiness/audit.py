"""Read-only calibration/readiness evidence; never silently calibrates sensors."""

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.transform import Rotation, Slerp

# Run as a standalone experiment without installing another package.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from gnss_imu_fgo.io.medium import load_ground_truth, load_xsens
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.time import gps_minus_utc_seconds

UPSTREAM = "b9d4b9c0e0c2d4ccdb6411e0a36f9955d25483f4"
COMPONENT = "5d8968d85902b94e29e5b221e5f7ba35b22ca8a4"


def truth_rfu_to_enu(roll_deg, pitch_deg, heading_deg):
    """Dataset converter convention: Rz(-heading) Rx(pitch) Ry(roll)."""
    r, p, h = np.broadcast_arrays(roll_deg, pitch_deg, heading_deg)
    return Rotation.from_euler(
        "ZXY", np.column_stack((-h.ravel(), p.ravel(), r.ravel())), degrees=True
    )


def stats(values):
    a = np.asarray(values, dtype=float)
    if not len(a) or not np.all(np.isfinite(a)):
        raise ValueError("Empty/nonfinite diagnostic stream")
    return {"min": float(a.min()), "median": float(np.median(a)), "max": float(a.max())}


def cadence(t):
    d = np.diff(t)
    if np.any(d <= 0):
        raise ValueError("Non-increasing sensor timestamps")
    return {**stats(d), "gaps_over_2x_median": int(np.sum(d > 2 * np.median(d)))}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ["raw", "upstream", "component", "output"]:
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    a.output = check_new_file(a.output, inputs=[], protected=[a.raw, a.upstream, a.component])
    for path, pin in [(a.upstream, UPSTREAM), (a.component, COMPONENT)]:
        if (
            subprocess.check_output(
                ["git", "-C", str(path), "rev-parse", "HEAD"], text=True
            ).strip()
            != pin
        ):
            raise ValueError("Unexpected source revision")
    files = {
        "imu_text": a.raw / "imu/xsense_imu_medium_urban1_update.txt",
        "imu_csv": a.raw / "imu/xsense_imu_medium_urban1.csv",
        "truth": a.raw / "ground_truth/UrbanNav_TST_GT_raw.txt",
        "observations": a.raw / "gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs",
        "navigation": a.raw / "gnss/BRDM00DLR_S_20211370000_01D_MN.rnx",
    }
    before = {k: sha(f) for k, f in files.items()}
    imu = load_xsens(files["imu_text"])
    truth = load_ground_truth(files["truth"])
    raw = pd.read_csv(files["imu_csv"])
    if len(raw) != len(imu):
        raise ValueError("Raw/text IMU row mismatch")
    it = imu.gps_sow.to_numpy()
    tt = truth.gps_sow.to_numpy()
    stamp = raw["field.header.stamp"].to_numpy(dtype=np.int64) / 1e9
    received = raw["%time"].to_numpy(dtype=np.int64) / 1e9
    quat = imu[["quat_x", "quat_y", "quat_z", "quat_w"]].to_numpy()
    rotation = Rotation.from_quat(quat)
    acc = imu[["accel_x", "accel_y", "accel_z"]].to_numpy()
    gyro = imu[["gyro_x", "gyro_y", "gyro_z"]].to_numpy()
    rawmax = {}
    for name, prefix, columns in [
        ("gyro", "field.angular_velocity.", ["gyro_x", "gyro_y", "gyro_z"]),
        ("accel", "field.linear_acceleration.", ["accel_x", "accel_y", "accel_z"]),
        ("quat", "field.orientation.", ["quat_x", "quat_y", "quat_z", "quat_w"]),
    ]:
        suffix = ["x", "y", "z", "w"][: len(columns)]
        rawmax[name] = float(
            np.max(abs(imu[columns].to_numpy() - raw[[prefix + s for s in suffix]].to_numpy()))
        )
    truthrot = truth_rfu_to_enu(truth.roll_deg, truth.pitch_deg, truth.heading_deg)
    # Angular-velocity comparison with one-second attitude increments in body frame.
    dt = np.diff(tt)
    midpoint = (tt[:-1] + tt[1:]) / 2
    trategyro = (truthrot[:-1].inv() * truthrot[1:]).as_rotvec() / dt[:, None]
    valid = (midpoint >= it[0] + 1) & (midpoint <= it[-1] - 1)
    mid = midpoint[valid]
    rate = trategyro[valid, 2]
    lagresults = []
    for lag in np.arange(-1.0, 1.0001, 0.05):
        integral = np.r_[0.0, np.cumsum((gyro[1:, 2] + gyro[:-1, 2]) * 0.5 * np.diff(it))]
        wz = np.interp(mid + lag + 0.5, it, integral) - np.interp(mid + lag - 0.5, it, integral)
        corr = float(np.corrcoef(rate, wz)[0, 1])
        lagresults.append({"lag_s": float(lag), "correlation": corr})
    best = max(lagresults, key=lambda r: r["correlation"])
    zero = lagresults[20]
    # First five seconds: explicitly labelled candidate quiet interval, not calibration truth.
    quiet = (it >= it[0]) & (it < it[0] + 5)
    qacc = acc[quiet]
    qgyro = gyro[quiet]
    inside = (tt >= it[0]) & (tt <= it[-1])
    matchedquat = Slerp(it, rotation)(tt[inside])
    attitude_difference = (truthrot[inside].inv() * matchedquat).magnitude() * 180 / np.pi
    import importlib

    sys.path.insert(0, str(a.component / "src"))
    cfg = importlib.import_module("config_f9p")
    sys.modules["__ppk_config"] = cfg
    gn = importlib.import_module("rtkcmn")
    gn.tracelevel(0)
    cfg.gnss_t = [gn.uGNSS.GPS]
    nav = importlib.import_module("rtkpos").rtkinit(cfg)
    decoder = importlib.import_module("rinex").rnx_decode(cfg)
    decoder.decode_obsfile(nav, str(files["observations"]), None)
    decoder.decode_nav(str(files["navigation"]), nav)
    import ephemeris

    reasons = Counter()
    epochs = []
    maxage = 0
    total = 0
    for obs in decoder.obslist:
        healthy = 0
        sow = gn.time2gpst(obs.t)[1]
        for j, sat in enumerate(obs.sat):
            if obs.P[j, 0] <= 0:
                continue
            total += 1
            transmit = gn.timeadd(obs.t, -obs.P[j, 0] / gn.rCST.CLIGHT)
            ep = ephemeris.seleph(nav, transmit, int(sat))
            if ep is None:
                reasons["missing_ephemeris"] += 1
                continue
            transmit = gn.timeadd(transmit, -ephemeris.ephclk(transmit, ep))
            age = abs(gn.timediff(transmit, ep.toe))
            maxage = max(maxage, age)
            if age > 7200:
                reasons["older_than_7200s"] += 1
                continue
            if ep.svh != 0:
                reasons["unhealthy"] += 1
                continue
            healthy += 1
            reasons["healthy_nearby"] += 1
        epochs.append((sow, healthy))
    ot = np.array([r[0] for r in epochs])
    common = [float(max(it[0], tt[0], ot[0])), float(min(it[-1], tt[-1], ot[-1]))]
    nearest = np.searchsorted(it, ot)
    nearest = np.clip(nearest, 1, len(it) - 1)
    nearest_delta = np.minimum(abs(it[nearest] - ot), abs(it[nearest - 1] - ot))
    sources = {}
    snapshot = check_new_file(
        a.output.with_suffix("") / "upstream", protected=[a.raw, a.upstream, a.component]
    )
    snapshot.mkdir(parents=True, exist_ok=False)
    for name in ["extrinsic.yaml", "xsens_imu_param.yaml"]:
        f = a.upstream / "UrbanNav-HK-Medium-Urban-1" / name
        target = snapshot / name
        target.write_bytes(f.read_bytes())
        sources[name] = {
            "revision": UPSTREAM,
            "sha256": sha(f),
            "url": f"https://github.com/IPNL-POLYU/UrbanNavDataset/blob/{UPSTREAM}/UrbanNav-HK-Medium-Urban-1/{name}",
            "local_snapshot": str(target),
        }
    report = {
        "input_sha256": before,
        "upstream_sources": sources,
        "counts": {
            "imu": len(imu),
            "truth": len(truth),
            "gnss_epochs": len(ot),
            "gps_code_observations": total,
        },
        "cadence_s": {"imu": cadence(it), "truth": cadence(tt), "gnss": cadence(ot)},
        "common_overlap_gps_sow": common,
        "gps_week": sorted(imu.gps_week.unique().tolist()),
        "gps_minus_utc_s": {
            "imu": stats(gps_minus_utc_seconds(imu.gps_week, imu.gps_sow, imu.utc_unix_s)),
            "truth": stats(gps_minus_utc_seconds(truth.gps_week, truth.gps_sow, truth.utc_unix_s)),
        },
        "csv_minus_text_timestamp_s": stats(stamp - imu.utc_unix_s),
        "receive_minus_header_s": stats(received - stamp),
        "raw_text_max_value_difference": rawmax,
        "frame_id_values": raw["field.header.frame_id"].unique().tolist(),
        "quaternion_norm": stats(np.linalg.norm(quat, axis=1)),
        "candidate_quiet_first_5s": {
            "gyro_mean_rad_s": qgyro.mean(axis=0).tolist(),
            "gyro_std_rad_s": qgyro.std(axis=0).tolist(),
            "accel_mean_m_s2": qacc.mean(axis=0).tolist(),
            "accel_std_m_s2": qacc.std(axis=0).tolist(),
            "world_acceleration_median_m_s2": np.median(
                rotation[quiet].apply(qacc), axis=0
            ).tolist(),
        },
        "truth_quality_counts": {
            str(int(k)): int(v) for k, v in truth.quality.value_counts().items()
        },
        "attitude_difference_deg_quaternion_vs_upstream_truth_formula": stats(attitude_difference),
        "yaw_rate_lag_diagnostic": {
            "zero_lag": zero,
            "best_grid": best,
            "grid": lagresults,
            "interpretation": "1 Hz truth derivative limits resolution; not a fitted time correction",
        },
        "gnss_nearest_imu_distance_s": stats(nearest_delta),
        "gnss_inside_common_overlap": int(np.sum((ot >= common[0]) & (ot <= common[1]))),
        "gnss_nearest_imu_inside_overlap_s": stats(
            nearest_delta[(ot >= common[0]) & (ot <= common[1])]
        ),
        "initial_truth_speed_first_5s_m_s": stats(
            np.linalg.norm(
                truth.loc[
                    truth.gps_sow < it[0] + 5, ["vel_body_x", "vel_body_y", "vel_body_z"]
                ].to_numpy(),
                axis=1,
            )
        ),
        "navigation_observation_checks": {
            "reasons": dict(reasons),
            "max_transmit_time_toe_age_s": maxage,
            "epochs_at_least_four_healthy_codes": sum(r[1] >= 4 for r in epochs),
            "interpretation": "selected-transmit-time health/age coverage only; not elevation mask, positioning success or independent orbit validation",
        },
        "raw_files_unchanged": before == {k: sha(f) for k, f in files.items()},
    }
    a.output.parent.mkdir(parents=True, exist_ok=True)
    write_new_text(a.output, json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: v
                for k, v in report.items()
                if k not in ["upstream_sources", "input_sha256", "yaw_rate_lag_diagnostic"]
            },
            indent=2,
        )
    )
    print("Lag diagnostic", zero, best)
    assert report["raw_files_unchanged"]


if __name__ == "__main__":
    main()
