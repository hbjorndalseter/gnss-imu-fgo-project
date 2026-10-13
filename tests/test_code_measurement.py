"""Correction ownership and fail-closed observation boundary behavior."""

from dataclasses import replace

import numpy as np
import pytest

from gnss_imu_fgo.gnss.code_measurement import C, GpsCode, evaluate_code


def record():
    return GpsCode(
        "G01",
        1305254000.0,
        1305253999.92,
        1305252000.0,
        24000000.0,
        35.0,
        (16000000.0, 15000000.0, 17000000.0),
        1e-5,
        2e-9,
        2.4,
        0,
        3.0,
        4.0,
        0.7,
        "fixture",
    )


def test_corrections_clock_sign_and_variance_are_separate():
    r = record()
    position = np.array([6378137.0, 0.0, 0.0])
    a = evaluate_code(r, position, 40.0)
    b = evaluate_code(r, position, 41.0, constant_variance_m2=25.0)
    assert a.usable and b.usable
    assert b.terms["residual_m"] == pytest.approx(a.terms["residual_m"] - 1.0)
    assert a.terms["corrected_code_m"] == pytest.approx(r.pseudorange_m - C * r.group_delay_s)
    assert a.terms["predicted_code_m"] == pytest.approx(
        a.terms["geometric_range_m"]
        + a.terms["earth_rotation_m"]
        + 40.0
        - C * r.satellite_clock_s
        + 3.0
        + 4.0
    )
    assert b.terms["variance_m2"] == 25.0
    assert a.terms["reference_variance_m2"] == b.terms["reference_variance_m2"]


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"satellite_ecef_m": None}, "missing_ephemeris"),
        ({"health": 1}, "unhealthy_ephemeris"),
        ({"toe_gps_s": 1305240000.0}, "stale_ephemeris"),
        ({"pseudorange_m": 0.0}, "missing_code"),
        ({"satellite_clock_s": float("nan")}, "nonfinite_input"),
        ({"elevation_rad": 0.1}, "below_elevation_mask"),
        ({"transmit_gps_s": 1305254001.0}, "invalid_transmit_time"),
        ({"satellite": "E01"}, "unsupported_satellite"),
        ({"provenance": ""}, "missing_provenance"),
        ({"rinex_accuracy_m": 7000.0}, "unsupported_accuracy"),
        ({"cn0_dbhz": float("nan")}, "nonfinite_cn0"),
    ],
)
def test_rejections_are_explicit(change, reason):
    result = evaluate_code(replace(record(), **change), [6378137.0, 0.0, 0.0], 0.0)
    assert not result.usable and result.reason == reason and result.terms == {}


def test_invalid_variance_policy_fails():
    with pytest.raises(ValueError):
        evaluate_code(record(), [6378137.0, 0.0, 0.0], 0.0, constant_variance_m2=-1.0)
