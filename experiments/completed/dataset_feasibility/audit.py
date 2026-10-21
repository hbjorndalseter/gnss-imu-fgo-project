"""Audit the pinned public GSDC fixture without fitting or selecting on truth."""

import argparse
import csv
import hashlib
import json
import math
import platform
import shutil
from collections import Counter
from itertools import pairwise
from pathlib import Path

from gnss_imu_fgo.io.output import check_new_file, write_new_text

GNSS_FIELDS = (
    "utcTimeMillis",
    "Svid",
    "ConstellationType",
    "CarrierFrequencyHz",
    "SignalType",
    "RawPseudorangeMeters",
    "PseudorangeRateMetersPerSecond",
    "Cn0DbHz",
    "HardwareClockDiscontinuityCount",
    "SvPositionXEcefMeters",
    "SvPositionYEcefMeters",
    "SvPositionZEcefMeters",
    "WlsPositionXEcefMeters",
    "WlsPositionYEcefMeters",
    "WlsPositionZEcefMeters",
)
TRUTH_FIELDS = (
    "UnixTimeMillis",
    "LatitudeDegrees",
    "LongitudeDegrees",
    "AltitudeMeters",
    "AccuracyMeters",
    "VerticalAccuracyMeters",
    "elapsedRealtimeNanos",
)


def finite(value):
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def csv_summary(path, time_field, required):
    with Path(path).open(newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        if set(required) - set(fields):
            raise ValueError(
                f"Missing required sample fields: {sorted(set(required) - set(fields))}"
            )
        rows = list(reader)
    if not rows or any(not finite(r[time_field]) for r in rows):
        raise ValueError("Empty table or nonfinite timestamps")
    times = [int(float(r[time_field])) for r in rows]
    unique = sorted(set(times))
    return rows, {
        "rows": len(rows),
        "fields": fields,
        "epochs": len(unique),
        "first_unix_ms": unique[0],
        "last_unix_ms": unique[-1],
        "span_s": (unique[-1] - unique[0]) / 1000,
        "epoch_spacing_ms": sorted({b - a for a, b in pairwise(unique)}),
        "timestamps_nondecreasing": times == sorted(times),
        "finite_counts": {
            field: sum(finite(r[field]) for r in rows)
            for field in required
            if field != "SignalType"
        },
    }


def inspect_sample(sample):
    sample = Path(sample)
    gnss, gs = csv_summary(sample / "device_gnss.csv", "utcTimeMillis", GNSS_FIELDS)
    truth, ts = csv_summary(sample / "ground_truth.csv", "UnixTimeMillis", TRUTH_FIELDS)
    gs["signals"] = dict(Counter(r["SignalType"] for r in gnss))
    gs["constellation_ids"] = dict(Counter(r["ConstellationType"] for r in gnss))
    gs["hardware_clock_counts"] = sorted({r["HardwareClockDiscontinuityCount"] for r in gnss})
    gs["finite_positive_pseudorange_rows"] = sum(
        finite(r["RawPseudorangeMeters"]) and float(r["RawPseudorangeMeters"]) > 0 for r in gnss
    )
    messages = Counter()
    with (sample / "gnss_log.txt").open() as stream:
        for line in stream:
            if line.strip() and not line.startswith("#"):
                messages[line.split(",", 1)[0]] += 1
    imu_files = [p.name for p in sample.iterdir() if p.name == "device_imu.csv"]
    return {
        "gnss": gs,
        "reference": ts,
        "matching_epoch_timestamps": len(
            {int(float(r["utcTimeMillis"])) for r in gnss}
            & {int(float(r["UnixTimeMillis"])) for r in truth}
        ),
        "logger_message_counts": dict(messages),
        "imu_files": imu_files,
        "logger_accel_rows": messages["UncalAccel"] + messages["Accel"],
        "logger_gyro_rows": messages["UncalGyro"] + messages["Gyro"],
        "imu_candidate_present": bool(
            imu_files
            or (
                (messages["UncalAccel"] + messages["Accel"])
                and (messages["UncalGyro"] + messages["Gyro"])
            )
        ),
        "imu_stream_validated": False,
        "sample_supports_fusion_test": False,
        "limits": "Public unit-test fixture only. Finite fields and matching timestamps do not establish signal validity, synchronization, reference accuracy or full-drive coverage. No truth-based selection, fitting or scoring.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = check_new_file(args.output, protected=[args.inputs])
    output.mkdir(parents=True, exist_ok=False)
    manifest_path = args.inputs / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text())
        if not manifest.get("complete"):
            raise ValueError("Incomplete download manifest")
        for item in manifest["files"]:
            path = (args.inputs / item["local_path"]).resolve()
            if not path.is_relative_to(args.inputs.resolve()):
                raise ValueError("Manifest path escapes input tree")
            if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
                raise ValueError("Downloaded source/sample hash mismatch")
        result = inspect_sample(args.inputs / "sample")
        report = {
            "complete": True,
            "scope": "One pinned public schema fixture, not a full training drive",
            "assessment": result,
            "sources": manifest["files"],
            "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            "environment": {
                "python": platform.python_version(),
                "matlab_on_path": shutil.which("matlab"),
            },
            "gnss_conversion_implemented": False,
            "full_drive_available": False,
            "published_estimator_executed": False,
            "runtime_dataset_changed": False,
            "accepted_real_baseline": False,
            "recommendation": "Retain UrbanNav for current baseline. GSDC remains a later smartphone/cross-device candidate; this sample does not demonstrate a lower-cost migration or an easier fused baseline.",
        }
        write_new_text(output / "review.json", json.dumps(report, indent=2, allow_nan=False) + "\n")
        print(
            json.dumps(
                {
                    "complete": True,
                    "gnss_epochs": result["gnss"]["epochs"],
                    "reference_epochs": result["reference"]["epochs"],
                    "sample_supports_fusion_test": result["sample_supports_fusion_test"],
                }
            )
        )
    except Exception as error:
        write_new_text(
            output / "failure.json", json.dumps({"complete": False, "error": str(error)}) + "\n"
        )
        raise


if __name__ == "__main__":
    main()
