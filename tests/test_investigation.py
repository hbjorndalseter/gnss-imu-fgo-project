from dataclasses import replace

import numpy as np
import pytest
from pyproj import Transformer

from gnss_imu_fgo.evaluation.investigate import clock_center, wgs84_ecef
from gnss_imu_fgo.gnss.code_measurement import CodeResult


def test_forward_height_and_axis_order():
    # Nonzero height at the poles and equator catches omitted height/axis swaps.
    transform = Transformer.from_crs(4979, 4978, always_xy=True)
    for lon, lat, height in [(114.179, 22.301, 3.47), (0, 0, -30), (90, 90, 100)]:
        assert np.allclose(
            wgs84_ecef(lon, lat, height), transform.transform(lon, lat, height), atol=1e-7, rtol=0
        )


def test_clock_removal_preserves_satellite_differences_and_rejects_missing_support():
    codes = [
        CodeResult(f"G{i:02}", True, "usable", {"residual_m": value})
        for i, value in enumerate([100.0, 110.0, 90.0, 120.0], 1)
    ]
    clock, residuals = clock_center(codes)
    assert clock == 105
    assert residuals["G02"] - residuals["G03"] == 20
    shifted = [replace(c, terms={"residual_m": c.terms["residual_m"] + 500}) for c in codes]
    assert clock_center(shifted)[1] == residuals
    with pytest.raises(ValueError, match="four usable"):
        clock_center([*codes[:3], CodeResult("G05", False, "missing", {})])


def test_investigation_failure_and_output_protection(monkeypatch, tmp_path):
    import json

    from gnss_imu_fgo.evaluation.investigate import main

    run = tmp_path / "run"
    run.mkdir()
    (run / "summary.json").write_text('{"status":"failed"}')
    output = tmp_path / "audit"
    argv = [
        "investigate",
        "--run",
        str(run),
        "--raw",
        str(tmp_path / "raw"),
        "--component",
        str(tmp_path / "component"),
        "--output",
        str(output),
    ]
    monkeypatch.setattr("sys.argv", argv)
    with pytest.raises(ValueError, match="completed diagnostic"):
        main()
    assert json.loads((output / "failure.json").read_text())["status"] == "failed"
    before = (output / "failure.json").read_bytes()
    with pytest.raises(SystemExit):
        main()
    assert (output / "failure.json").read_bytes() == before
    monkeypatch.setattr("sys.argv", argv[:-1] + [str(run / "audit")])
    with pytest.raises(SystemExit):
        main()
    assert not (run / "audit").exists()
