"""Independent E1 scalar equation, clock recovery and opt-in GPS parity."""

import runpy
from dataclasses import asdict, replace
from pathlib import Path
from types import SimpleNamespace

import gtsam
import numpy as np
import pytest

from gnss_imu_fgo.estimation.doppler import DopplerControls
from gnss_imu_fgo.estimation.fusion import Epoch, Frame, ImuSample, Seed, code_factor, solve_batch
from gnss_imu_fgo.gnss.code_measurement import OMEGA_E, C, GpsCode, evaluate_code
from gnss_imu_fgo.gnss.galileo import (
    GalileoCode,
    GpsGalileoProvider,
    evaluate_galileo,
    sisa_variance,
)
from gnss_imu_fgo.gnss.range_rate import RangeRate

SCENARIO = runpy.run_path(str(Path(__file__).parents[1] / "experiments/completed/synthetic_fusion/run.py"))


def record(stamp=1305254000.0, satellite="E01", xyz=(2.2e7, 1.1e7, 1.8e7)):
    return GalileoCode(
        satellite,
        stamp,
        stamp - 0.08,
        stamp - 100,
        2.4e7,
        35,
        xyz,
        1e-5,
        7e-9,
        1.2,
        0,
        3,
        4,
        0.7,
        "independent synthetic",
        517,
    )


def scalar_code(r, receiver, clock):
    sat = np.asarray(r.satellite_ecef_m)
    return (
        np.linalg.norm(sat - receiver)
        + OMEGA_E / C * (sat[0] * receiver[1] - sat[1] * receiver[0])
        + clock
        - C * r.satellite_clock_s
        + r.ionosphere_m
        + r.troposphere_m
        + C * r.group_delay_s
    )


def test_galileo_scalar_clock_bgd_sign_and_sisa_are_independent_of_gps_ura():
    receiver = np.array([6378137.0, 100, 200])
    r = record()
    r = replace(r, pseudorange_m=scalar_code(r, receiver, 51) + 2.5)
    result = evaluate_galileo(r, receiver, 51)
    assert result.usable and result.terms["residual_m"] == pytest.approx(2.5, abs=1e-8)
    assert result.terms["group_delay_correction_m"] == pytest.approx(-C * 7e-9)
    assert sisa_variance(1.2) == pytest.approx(1.44)
    assert not evaluate_code(r, receiver, 51).usable
    assert (
        evaluate_galileo(replace(r, rinex_accuracy_m=-1), receiver, 51).reason
        == "unsupported_accuracy"
    )
    assert evaluate_galileo(replace(r, health=130), receiver, 51).reason == "unhealthy_ephemeris"


@pytest.mark.parametrize("bits", [0, 258, 773, 512])
def test_galileo_wrong_or_ambiguous_clock_source_rejected(bits):
    result = evaluate_galileo(replace(record(), data_source_bits=bits), [6378137, 0, 0], 0)
    assert result.reason == "unsupported_galileo_clock_source"


def test_selector_filters_family_before_nearest_and_does_not_hide_unhealthy_message():
    messages = [
        SimpleNamespace(sat=61, code=258, toe=99, svh=0),
        SimpleNamespace(sat=61, code=517, toe=90, svh=0),
        SimpleNamespace(sat=61, code=517, toe=100, svh=130),
    ]
    provider = GpsGalileoProvider.__new__(GpsGalileoProvider)
    provider.nav = SimpleNamespace(eph=messages)
    provider.gn = SimpleNamespace(timediff=lambda a, b: a - b)
    assert provider.select_galileo(99, 61) is messages[2]
    assert provider.select_galileo(99, 62) is None


@pytest.mark.parametrize("with_doppler", [False, True])
def test_separate_clocks_recover_independently_generated_static_trajectory(with_doppler):
    frame = Frame(np.array([6378137.0, 0, 0]), np.eye(3), np.zeros(3))
    bias = gtsam.imuBias.ConstantBias()
    epochs, seeds = [], []
    directions = np.array(
        [[1, 1, 1], [1, -1, 1], [1, 1, -1], [1, -1, -1], [2, 0, 1], [3, 1, 0]], float
    )
    offsets = [-31.0, 44.0, 12.0]
    for i in range(3):
        rows = []
        for j, direction in enumerate(directions):
            xyz = frame.origin_ecef_m + direction / np.linalg.norm(direction) * 2.2e7
            gal = record(1305254000.0 + i, f"E{j + 1:02}", tuple(xyz))
            gal = replace(
                gal, pseudorange_m=scalar_code(gal, frame.origin_ecef_m, 17 + 4 * i + offsets[i])
            )
            gps_fields = asdict(gal)
            gps_fields.pop("data_source_bits")
            gps = GpsCode(**{**gps_fields, "satellite": f"G{j + 1:02}", "rinex_accuracy_m": 2.4})
            gps = replace(gps, pseudorange_m=scalar_code(gps, frame.origin_ecef_m, 17 + 4 * i))
            rows.extend([gps, gal])
        epochs.append(Epoch(1305254000.0 + i, lambda p, rows=rows: rows))
        seeds.append(Seed(gtsam.Pose3(), np.zeros(3), bias, 0))
    sample = ImuSample(0.01, np.array([0, 0, 9.81]), np.zeros(3))
    doppler = None
    if with_doppler:
        rates = tuple(
            tuple(
                RangeRate(
                    r.satellite, e.gps_s, np.asarray(r.satellite_ecef_m), np.zeros(3), 0.0, 0.0
                )
                for r in e.records_at(frame.origin_ecef_m)
                if r.satellite.startswith("G")
            )
            for e in epochs
        )
        doppler = DopplerControls(rates, 1.0)
    result = solve_batch(
        epochs,
        [[sample] * 100] * 2,
        seeds,
        frame,
        SCENARIO["settings"](),
        seed_provenance="Independent scalar clocks/static IMU",
        galileo_offsets_m=np.zeros(3),
        doppler=doppler,
    )
    for i, row in enumerate(result["epochs"]):
        assert row["clock_m"] == pytest.approx(17 + 4 * i, abs=1e-6)
        assert row["galileo_offset_m"] == pytest.approx(offsets[i], abs=1e-6)
        np.testing.assert_allclose(row["imu_position_enu_m"], np.zeros(3), atol=1e-6)


def test_empty_opt_in_preserves_entire_gps_report():
    epochs, intervals, seeds, frame, policy, *_ = SCENARIO["build_scenario"]()
    kwargs = {"seed_provenance": "GPS parity"}
    original = solve_batch(epochs, intervals, seeds, frame, policy, **kwargs)
    opted = solve_batch(
        epochs, intervals, seeds, frame, policy, galileo_offsets_m=np.zeros(4), **kwargs
    )
    assert original == opted


def test_galileo_only_epoch_rejected_without_a_clock_anchor():
    epochs, intervals, seeds, frame, policy, *_ = SCENARIO["build_scenario"](outage=False)
    rows = [record(epochs[0].gps_s)]
    epochs[0] = Epoch(epochs[0].gps_s, lambda p: rows)
    with pytest.raises(ValueError, match="GPS anchor"):
        solve_batch(
            epochs,
            intervals,
            seeds,
            frame,
            policy,
            seed_provenance="rejection",
            galileo_offsets_m=np.zeros(4),
        )


def test_galileo_factor_has_two_unit_clock_derivatives():
    frame = Frame(np.array([6378137.0, 0, 0]), np.eye(3), np.zeros(3))
    keys = [gtsam.symbol(s, 0) for s in ("x", "c", "g")]
    factor = code_factor(
        Epoch(record().receive_gps_s, lambda p: [record()]),
        "E01",
        *keys[:2],
        frame,
        100,
        galileo_offset_key=keys[2],
    )
    values = gtsam.Values()
    values.insert(keys[0], gtsam.Pose3())
    values.insert(keys[1], 5.0)
    values.insert(keys[2], -8.0)
    jacobian = factor.linearize(values).jacobian()[0]
    np.testing.assert_allclose(jacobian[0, -2:], [0.1, 0.1], atol=1e-12)


def test_galileo_pose_jacobian_matches_independent_rotated_lever_scalar_gradient():
    lever = np.array([0.3, 0.8, -0.2])
    frame = Frame(np.array([6378137.0, 0, 0]), np.eye(3), lever)
    pose = gtsam.Pose3(gtsam.Rot3.Ypr(0.4, -0.2, 0.1), np.array([1.0, 2.0, 3.0]))
    r = record()
    epoch = Epoch(r.receive_gps_s, lambda p: [replace(r, troposphere_m=4 + p[1] * 1e-4)])
    keys = [gtsam.symbol(s, 0) for s in ("x", "c", "g")]
    factor = code_factor(epoch, "E01", *keys[:2], frame, 25, galileo_offset_key=keys[2])
    values = gtsam.Values()
    values.insert(keys[0], pose)
    values.insert(keys[1], 5.0)
    values.insert(keys[2], -8.0)
    receiver, satellite = frame.antenna(pose), np.asarray(r.satellite_ecef_m)
    gradient = (receiver - satellite) / np.linalg.norm(receiver - satellite)
    gradient += OMEGA_E / C * np.array([-satellite[1], satellite[0], 0])
    gradient += np.array([0, 1e-4, 0])
    x, y, z = lever
    skew = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    rotation = pose.rotation().matrix()
    expected = gradient @ np.column_stack([-rotation @ skew, rotation]) / 5
    np.testing.assert_allclose(factor.linearize(values).jacobian()[0][0, :6], expected, atol=1e-5)
