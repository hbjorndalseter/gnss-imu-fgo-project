"""Inventory frozen development RINEX support; no position solving or truth."""

import argparse
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.io.output import check_new_file, write_new_text


def observation_fields(line, types):
    """RINEX 3 long satellite records; blanks remain absent, LLI/SSI are not values."""
    if not line or line[0] not in "GRECJSI" or len(line[:3].split()) > 2:
        raise ValueError("Expected a RINEX 3 satellite record, not a continuation")
    satellite = line[0] + f"{int(line[1:3]):02}"
    values = {}
    for j, name in enumerate(types):
        field = line[3 + 16 * j : 17 + 16 * j].strip()
        if field:
            value = float(field.replace("D", "E"))
            if not np.isfinite(value):
                raise ValueError("Nonfinite RINEX observation")
            values[name] = value
    return satellite, values


def observation_inventory(path, selected):
    types, rows = {}, {}
    with Path(path).open() as stream:
        for line in stream:
            if "SYS / # / OBS TYPES" in line[60:]:
                system = line[0]
                count = int(line[3:6])
                signals = line[7:60].split()
                while len(signals) < count:
                    signals.extend(next(stream)[7:60].split())
                types[system] = signals[:count]
            if "END OF HEADER" in line[60:]:
                break
        for index, line in enumerate(stream):
            if not line.startswith(">"):
                raise ValueError("Expected epoch header; wrapped records are unsupported")
            parts = line[1:].split()
            flag, count = int(parts[6]), int(parts[7])
            if flag not in (0, 1):
                raise ValueError("Event epoch needs explicit index reconciliation")
            data = [next(stream) for _ in range(count)]
            if index in selected:
                records = dict(observation_fields(s, types[s[0]]) for s in data)
                if len(records) != count:
                    raise ValueError("Duplicate satellite record")
                rows[index] = {"epoch": parts[:6], "satellites": records}
            if index >= max(selected):
                break
    if set(rows) != set(selected):
        raise ValueError("Frozen epoch support unavailable")
    return types, rows


def navigation_inventory(path):
    counts, galileo = Counter(), {}
    with Path(path).open() as stream:
        for line in stream:
            if "END OF HEADER" in line[60:]:
                break
        for line in stream:
            system = line[0]
            if system not in "GRECJSI":
                raise ValueError("Unsupported navigation record")
            body = [next(stream) for _ in range(3 if system in "RS" else 7)]
            counts[system] += 1
            if system == "E":

                def value(row, column, body=body):
                    return float(body[row][4 + 19 * column : 23 + 19 * column].replace("D", "E"))

                record = {
                    "toe_gps_s": value(4, 2) * 604800 + value(2, 0),
                    "data_source_bits": int(value(4, 1)),
                    "health_bits": int(value(5, 1)),
                    "bgd_e5a_e1_s": value(5, 2),
                    "bgd_e5b_e1_s": value(5, 3),
                }
                galileo.setdefault(line[:3], []).append(record)
    return dict(counts), galileo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fit", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    review = args.fit / "review.json"
    if sha(review) != args.expected_sha256:
        raise ValueError("Frozen fit review hash mismatch")
    fit = json.loads(review.read_text())
    obs = next(Path(p) for p in fit["input_sha256"] if p.endswith(".obs"))
    nav = next(Path(p) for p in fit["input_sha256"] if p.endswith(".rnx"))
    output = check_new_file(args.output, protected=[args.fit, obs.parent, nav.parent])
    bound = {str(p): sha(p) for p in (review, obs, nav)}
    if any(bound[str(p)] != fit["input_sha256"][str(p)] for p in (obs, nav)):
        raise ValueError("Frozen raw hash mismatch")
    selected = [i for c in fit["cases"] for i in c["source_indices"]]
    if set(selected) != {
        i for start in (80, 100, 210, 300, 480, 540) for i in range(start, start + 10)
    }:
        raise ValueError("Require original six development windows")
    types, epochs = observation_inventory(obs, selected)
    nav_counts, galileo = navigation_inventory(nav)
    rows = []
    for case in fit["cases"]:
        for index in case["source_indices"]:
            epoch = epochs[index]
            y, m, d, hour, minute = map(int, epoch["epoch"][:5])
            second = float(epoch["epoch"][5])
            gps_s = (
                datetime(y, m, d, hour, minute, tzinfo=UTC) - datetime(1980, 1, 6, tzinfo=UTC)
            ).total_seconds() + second
            counts = Counter()
            candidates = []
            for satellite, values in epoch["satellites"].items():
                for signal, value in values.items():
                    if signal.startswith("C") and value > 0:
                        counts[satellite[0] + ":" + signal] += 1
                if satellite.startswith("E") and values.get("C1C", 0) > 0:
                    messages = [
                        r
                        for r in galileo.get(satellite, [])
                        if abs(r["toe_gps_s"] - gps_s) <= 7200
                        and r["health_bits"] == 0
                        and r["data_source_bits"] & 0x5
                        and r["data_source_bits"] & 0x200
                    ]
                    candidates.append(
                        {
                            "satellite": satellite,
                            "cn0_dbhz": values.get("S1C"),
                            "doppler_present": "D1C" in values,
                            "healthy_inav_within_2h": bool(messages),
                        }
                    )
            rows.append(
                {
                    "window": case["window"],
                    "source_index": index,
                    "gps_s": gps_s,
                    "positive_code_counts": dict(counts),
                    "galileo_e1_candidates": candidates,
                }
            )
    result = {
        "complete": True,
        "input_sha256": bound,
        "script_sha256": sha(Path(__file__)),
        "observation_types": types,
        "navigation_record_counts": nav_counts,
        "galileo_message_metadata": galileo,
        "rows": rows,
        "optimization_run": False,
        "truth_loaded": False,
        "reserved_inspected": False,
        "limits": "Positive finite raw codes and conservative Galileo zero-health I/NAV E1/E5b clock-message presence within 2h TOE only. Not elevation admission, valid corrected observables, geometry improvement or accuracy. No non-Galileo message health/time interpretation. RINEX 3 long satellite records only; event/wrapped epochs fail explicitly.",
    }
    if any(sha(Path(p)) != h for p, h in bound.items()):
        raise ValueError("Inputs changed during inventory")
    write_new_text(output, json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"epochs": len(rows), "navigation_record_counts": nav_counts}, indent=2))


if __name__ == "__main__":
    main()
