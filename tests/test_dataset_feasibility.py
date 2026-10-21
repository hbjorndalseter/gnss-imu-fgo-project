"""Guard limited schema evidence against false fused-dataset readiness claims."""

import csv
import runpy
from pathlib import Path

import pytest

AUDIT = runpy.run_path(str(Path(__file__).parents[1] / "experiments/completed/dataset_feasibility/audit.py"))


def write_table(path, fields, rows):
    with path.open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def test_present_but_empty_imu_does_not_establish_fusion_readiness(tmp_path):
    gnss = {field: "1" for field in AUDIT["GNSS_FIELDS"]}
    gnss.update(utcTimeMillis="1000", SignalType="GPS_L1_CA")
    truth = {field: "" for field in AUDIT["TRUTH_FIELDS"]}
    truth.update(
        UnixTimeMillis="1000.0",
        LatitudeDegrees="37",
        LongitudeDegrees="-122",
        AltitudeMeters="10",
        AccuracyMeters="0.1",
    )
    write_table(tmp_path / "device_gnss.csv", AUDIT["GNSS_FIELDS"], [gnss])
    write_table(tmp_path / "ground_truth.csv", AUDIT["TRUTH_FIELDS"], [truth])
    (tmp_path / "gnss_log.txt").write_text("# UncalAccel,header\nRaw,1\n")
    (tmp_path / "device_imu.csv").touch()
    result = AUDIT["inspect_sample"](tmp_path)
    assert result["imu_candidate_present"]
    assert not result["imu_stream_validated"]
    assert not result["sample_supports_fusion_test"]
    assert result["matching_epoch_timestamps"] == 1
    assert result["reference"]["finite_counts"]["VerticalAccuracyMeters"] == 0
    assert result["reference"]["finite_counts"]["AccuracyMeters"] == 1
    assert result["logger_accel_rows"] == 0


@pytest.mark.parametrize("rows", [[], [{"time": "nan"}]])
def test_empty_or_nonfinite_times_cannot_be_reported_as_coverage(tmp_path, rows):
    path = tmp_path / "bad.csv"
    write_table(path, ["time"], rows)
    with pytest.raises(ValueError, match="Empty table or nonfinite"):
        AUDIT["csv_summary"](path, "time", ["time"])


def test_numeric_population_is_not_signal_label_validity(tmp_path):
    path = tmp_path / "table.csv"
    write_table(path, ["time", "SignalType"], [{"time": "1000", "SignalType": "GPS_L1_CA"}])
    _, result = AUDIT["csv_summary"](path, "time", ["time", "SignalType"])
    assert result["finite_counts"] == {"time": 1}
