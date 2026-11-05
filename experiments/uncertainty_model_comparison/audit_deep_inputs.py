"""Read-only Deep input audit: metadata, hashes, time/format checks; no positioning scores."""

import argparse
import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from gnss_imu_fgo.full_sequence import epoch_grid
from gnss_imu_fgo.io.medium import load_ground_truth

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("root", type=Path)
a = p.parse_args()
root = a.root
files = sorted(x for x in root.rglob("*") if x.is_file() and x.name != ".DS_Store")
inventory = []
for f in files:
    h = hashlib.sha256()
    with f.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    inventory.append(
        {"path": str(f.relative_to(root)), "bytes": f.stat().st_size, "sha256": h.hexdigest()}
    )
obs = root / "raw/gnss/UrbanNav-HK-Deep-Urban-1.ublox.f9p.obs"
times = []
flags = Counter()
records = Counter()
headers = []
with obs.open() as f:
    header = True
    for line in f:
        if header:
            headers.append(line.rstrip())
            if "END OF HEADER" in line:
                header = False
        elif line.startswith(">"):
            v = line.split()
            sec = float(v[6])
            times.append(datetime(*map(int, v[1:6]), int(sec), tzinfo=UTC).timestamp() + sec % 1)
            flags[v[7]] += 1
        elif line and line[0] in "GRECJSI":
            records[line[0]] += 1
names = (
    ["field.header.stamp", "%time"]
    + ["field.orientation." + x for x in "xyzw"]
    + ["field.angular_velocity." + x for x in "xyz"]
    + ["field.linear_acceleration." + x for x in "xyz"]
)
imu = pd.read_csv(root / "raw/imu/xsense_imu_deep_urban1.csv", usecols=names)
stamp = imu["field.header.stamp"].to_numpy(dtype=np.int64)
dt = np.diff(stamp) / 1e9
q = imu[["field.orientation." + x for x in "xyzw"]].to_numpy()
truth = load_ground_truth(root / "raw/ground_truth/UrbanNav_whampoa_raw.txt")
gps_epoch = datetime(1980, 1, 6, tzinfo=UTC).timestamp()
gnss_abs = np.array(times) - gps_epoch
imu_abs = stamp / 1e9 - gps_epoch + 18
try:
    grid = epoch_grid(gnss_abs, imu_abs[0], imu_abs[-1], 1.0)
    grid_status = {
        "ok": True,
        "epochs": len(grid),
        "with_gnss": sum(i is not None for _, i in grid),
    }
except ValueError as e:
    grid_status = {"ok": False, "error": str(e)}
report = {
    "dataset": "UrbanNav-HK-Deep-Urban-1",
    "inventory": inventory,
    "gnss": {
        "epochs": len(times),
        "flags": dict(flags),
        "records_by_system": dict(records),
        "first_gpst": datetime.fromtimestamp(times[0], UTC).isoformat(),
        "last_gpst": datetime.fromtimestamp(times[-1], UTC).isoformat(),
        "min_dt_s": float(np.min(np.diff(times))),
        "max_dt_s": float(np.max(np.diff(times))),
        "off_1s_grid_max_s": float(
            np.max(abs((gnss_abs - gnss_abs[0]) - np.round(gnss_abs - gnss_abs[0])))
        ),
        "header_observables": [x for x in headers if "OBS TYPES" in x],
    },
    "imu": {
        "rows": len(imu),
        "first_utc": datetime.fromtimestamp(stamp[0] / 1e9, UTC).isoformat(),
        "last_utc": datetime.fromtimestamp(stamp[-1] / 1e9, UTC).isoformat(),
        "min_dt_s": float(dt.min()),
        "median_dt_s": float(np.median(dt)),
        "max_dt_s": float(dt.max()),
        "nonpositive_dt": int(sum(dt <= 0)),
        "gaps_over_20ms": int(sum(dt > 0.02)),
        "nonfinite_values": int((~np.isfinite(imu.to_numpy())).sum()),
        "quaternion_norm_min": float(np.linalg.norm(q, axis=1).min()),
        "quaternion_norm_max": float(np.linalg.norm(q, axis=1).max()),
        "header_vs_record_time_max_s": float(
            np.max(abs(imu["%time"].to_numpy(dtype=np.int64) - stamp)) / 1e9
        ),
    },
    "truth": {
        "rows": len(truth),
        "gps_week": sorted(truth.gps_week.unique().tolist()),
        "first_sow": float(truth.gps_sow.iloc[0]),
        "last_sow": float(truth.gps_sow.iloc[-1]),
        "max_dt_s": float(np.diff(truth.utc_unix_s).max()),
        "nonfinite_values": int((~np.isfinite(truth.to_numpy())).sum()),
        "quality_counts": {str(k): int(v) for k, v in truth.quality.value_counts().items()},
        "time_conversion_max_error_s": float(
            np.max(
                abs(truth.gps_week * 604800 + truth.gps_sow - (truth.utc_unix_s - gps_epoch + 18))
            )
        ),
    },
    "gnss_epochs_inside_imu": int(sum((gnss_abs >= imu_abs[0]) & (gnss_abs <= imu_abs[-1]))),
    "epoch_grid_check": grid_status,
    "navigation_files": [
        str(x.relative_to(root))
        for x in files
        if x.suffix.lower() in (".nav", ".rnx", ".21n", ".21p")
    ],
    "limitations": [
        "No reference trajectory accuracy scoring performed",
        "Hashes identify local bytes, not independently verified against provider checksums",
        "Sensor-frame, reference-point and ephemeris validation remain separate requirements",
    ],
}
print(json.dumps(report, indent=2))
