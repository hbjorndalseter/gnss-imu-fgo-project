"""Independent RINEX fixed-field check of selected GPS C1C/D1C/S1C inputs."""

import argparse
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.gnss.code_measurement import C
from gnss_imu_fgo.gnss.range_rate import L1_HZ
from gnss_imu_fgo.io.output import check_new_file, write_new_text


def parse_selected(path, indices):
    selected = {}
    index = -1
    types = []
    with path.open() as stream:
        for line in stream:
            if "SYS / # / OBS TYPES" in line and line[0] == "G":
                count = int(line[3:6])
                types = line[6:60].split()
                if len(types) != count:
                    raise ValueError("Unsupported GPS header continuation")
            if "END OF HEADER" in line:
                break
        if not {"C1C", "D1C", "S1C"}.issubset(types):
            raise ValueError("Missing GPS signal fields")
        for line in stream:
            if not line.startswith(">"):
                raise ValueError("Expected RINEX epoch")
            fields = line.split()
            index += 1
            if int(fields[7]) != 0:
                raise ValueError("Unsupported epoch event flag")
            stamp = datetime(*map(int, fields[1:6]), tzinfo=UTC) + timedelta(
                seconds=float(fields[6])
            )
            absolute = (stamp - datetime(1980, 1, 6, tzinfo=UTC)).total_seconds()
            sats = {}
            for _ in range(int(fields[8])):
                raw = next(stream).rstrip("\n")
                if index in indices and raw.startswith("G"):
                    sat = f"G{int(raw[1:3]):02}"
                    values = {
                        name: raw[3 + 16 * j : 3 + 16 * j + 14].strip()
                        for j, name in enumerate(types)
                    }
                    sats[sat] = {
                        k: float(values[k]) if values[k] else None for k in ("C1C", "D1C", "S1C")
                    }
            if index in indices:
                selected[index] = {"gps_s": absolute, "satellites": sats}
            if index >= max(indices):
                break
    if set(selected) != set(indices):
        raise ValueError("Selected epochs missing")
    return selected


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("review", "observations", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--expected-review-sha256", required=True)
    a = p.parse_args()
    if sha(a.review) != a.expected_review_sha256:
        raise ValueError("Review changed")
    d = json.loads(a.review.read_text())
    if sha(a.observations) != d["input_sha256"][str(a.observations.resolve())]:
        raise ValueError("Raw hash mismatch")
    output = check_new_file(a.output, protected=[a.review.parent, a.observations.parent])
    bound = {
        str(a.review.resolve()): sha(a.review),
        str(a.observations.resolve()): sha(a.observations),
    }
    raw = parse_selected(a.observations, {e["source_index"] for e in d["epochs"]})
    checks = []
    for epoch in d["epochs"]:
        original = raw[epoch["source_index"]]
        if abs(original["gps_s"] - epoch["gps_s"]) > 1e-6:
            raise ValueError("Raw epoch differs")
        for sat, row in epoch["satellites"].items():
            r = original["satellites"][sat]
            if not np.isclose(r["C1C"], row["terms"]["raw_code_m"], rtol=0, atol=1e-8):
                raise ValueError("Raw code differs")
            if r["S1C"] != row["cn0_dbhz"]:
                raise ValueError("Raw CN0 differs")
            if row["rate_available"] and not np.isclose(
                -C / L1_HZ * r["D1C"], row["observed_rate_mps"], rtol=0, atol=1e-10
            ):
                raise ValueError("Raw Doppler differs")
            checks.append({"index": epoch["source_index"], "satellite": sat, **r})
    if any(sha(Path(p)) != h for p, h in bound.items()):
        raise ValueError("Input changed")
    report = {
        "complete": True,
        "input_sha256": bound,
        "script_sha256": sha(Path(__file__)),
        "checked_admitted_codes": len(checks),
        "rows": checks,
        "optimization_run": False,
        "truth_loaded": False,
        "limits": "Independent fixed-field RINEX parse confirms stored values and signal/time mapping, not receiver correctness.",
    }
    write_new_text(output, json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"checked_admitted_codes": len(checks), "all_match": True}))


if __name__ == "__main__":
    main()
