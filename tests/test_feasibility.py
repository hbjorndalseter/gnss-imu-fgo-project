"""Protect the observed mixed-header defect and synthetic fusion contract."""

import runpy
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1] / "experiments/completed/feasibility"


def test_mixed_header_preserves_gps_coefficients(tmp_path):
    load = runpy.run_path(str(ROOT / "gnss_probe.py"))["gps_ionosphere"]
    path = tmp_path / "mixed.nav"
    lines = []
    for name, value in [("GPSA", 1e-8), ("GPSB", 80000.0), ("QZSA", 9e-8), ("QZSB", 90000.0)]:
        lines.append(name + " " + "".join(f"{value:12.4E}" for _ in range(4)))
    path.write_text("\n".join(lines + ["END OF HEADER"]))
    np.testing.assert_allclose(load(path), [[1e-8] * 4, [80000.0] * 4])


def test_missing_gps_coefficients_fail(tmp_path):
    load = runpy.run_path(str(ROOT / "gnss_probe.py"))["gps_ionosphere"]
    path = tmp_path / "missing.nav"
    path.write_text("END OF HEADER\n")
    with pytest.raises(ValueError, match="GPS ionosphere"):
        load(path)


def test_raw_code_imu_lever_arm_and_covariance():
    run = runpy.run_path(str(ROOT / "synthetic_graph.py"))["run"]
    precise, loose = run(1.0), run(10.0)
    assert precise["factors"] == loose["factors"] == 21
    assert loose["position_covariance_trace_m2"] > precise["position_covariance_trace_m2"]
