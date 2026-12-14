"""Direct rate factors: sign, independent clock, Jacobians and velocity observability."""

from dataclasses import replace

import gtsam
import numpy as np
import pytest
from test_runtime_fusion import SCENARIO

from gnss_imu_fgo.estimation.doppler import (
    DopplerControls,
    antenna_velocity_ecef,
    range_rate_factor,
)
from gnss_imu_fgo.estimation.fusion import solve_batch
from gnss_imu_fgo.gnss.code_measurement import OMEGA_E, C
from gnss_imu_fgo.gnss.range_rate import RangeRate, predict_rate


def rate_scenario(satellites=7):
    """Independent known-motion range rates at one epoch (analytic, no evaluate_* code).

    Same geometry and observable equation as the former bootstrap fixture (seed 333).
    """
    origin = np.array([-2.4e6, 5.4e6, 2.4e6])
    rng = np.random.default_rng(333)
    directions = rng.normal(size=(satellites, 3))
    directions /= np.linalg.norm(directions, axis=1)[:, None]
    s_all = origin + directions * 2.1e7
    vs = rng.normal(size=(satellites, 3)) * 1000
    p, velocity, clock, clock_rate = origin, np.array([10.0, 3.0, 0.2]), 40.0, 3.0
    rates = []
    for j in range(satellites):
        s, drift = s_all[j], 2e-11 * j
        travel = np.linalg.norm(s - p)
        los = (s - p) / travel
        rate = (
            (vs[j] - velocity) @ los
            + OMEGA_E
            / C
            * (vs[j, 0] * p[1] + s[0] * velocity[1] - vs[j, 1] * p[0] - s[1] * velocity[0])
            + clock_rate
            - C * drift
        )
        rates.append(RangeRate(f"G{j + 1:02}", 1305254000.0, s, vs[j], drift, rate))
    return rates, np.r_[p, velocity, clock, clock_rate]


def test_rate_prediction_matches_independent_existing_observable_and_derivatives():
    rates, state = rate_scenario()
    for r in rates:
        value, dp, dv = predict_rate(r, state[:3], state[3:6], state[7])
        assert value == pytest.approx(r.observed_mps, abs=1e-9)
        for axis in range(3):
            d = np.eye(3)[axis] * 0.1
            assert dp[axis] == pytest.approx(
                (
                    predict_rate(r, state[:3] + d, state[3:6], state[7])[0]
                    - predict_rate(r, state[:3] - d, state[3:6], state[7])[0]
                )
                / 0.2,
                abs=1e-8,
            )
            assert dv[axis] == pytest.approx(
                (
                    predict_rate(r, state[:3], state[3:6] + d, state[7])[0]
                    - predict_rate(r, state[:3], state[3:6] - d, state[7])[0]
                )
                / 0.2,
                abs=1e-8,
            )


def fixture(corrupt=False, lever=False):
    epochs, intervals, seeds, frame, settings, truth, v0, accel, _bias = SCENARIO["build_scenario"](
        outage=False
    )
    zero = replace(frame, lever_imu_to_antenna_body_m=np.zeros(3))
    starts = [
        replace(
            s,
            pose=gtsam.Pose3(
                s.pose.rotation(), s.pose.transformFrom(frame.lever_imu_to_antenna_body_m)
            ),
        )
        for s in seeds
    ]
    rates = []
    true_positions = []
    for i, (e, seed) in enumerate(zip(epochs, seeds, strict=True)):
        truep = frame.origin_ecef_m + frame.enu_to_ecef @ (
            truth[i] + seed.pose.rotation().rotate(frame.lever_imu_to_antenna_body_m)
        )
        true_positions.append(truep)
        truev = frame.enu_to_ecef @ (v0 + accel * i)
        rr = []
        for j, record in enumerate(e.records_at(truep)):
            sat = np.asarray(record.satellite_ecef_m)
            vs = np.array([1100 + j * 10, -900 + j * 20, 400 - j * 30])
            drift = 1e-10 * j
            los = (sat - truep) / np.linalg.norm(sat - truep)
            obs = (
                los @ (vs - truev)
                + OMEGA_E
                / C
                * (vs[0] * truep[1] + sat[0] * truev[1] - vs[1] * truep[0] - sat[1] * truev[0])
                + 3
                - C * drift
            )
            rr.append(RangeRate(record.satellite, e.gps_s, sat, vs, drift, obs))
        rates.append(tuple(rr))
    if corrupt:
        changed = []
        for i, e in enumerate(epochs):

            def records_at(p, e=e, i=i, truep=true_positions[i]):
                out = []
                delta = frame.enu_to_ecef @ np.array([0, 0, -5 * i])
                for rec in e.records_at(p):
                    s = np.asarray(rec.satellite_ecef_m)
                    # A coherent code error mimics a descending receiver.
                    shift = np.linalg.norm(s - (truep + delta)) - np.linalg.norm(s - truep)
                    out.append(replace(rec, pseudorange_m=rec.pseudorange_m + shift))
                return out

            changed.append(replace(e, records_at=records_at))
        epochs = changed
        settings = replace(
            settings,
            pose_prior_sigmas=np.array([0.2, 0.2, 0.2, 30, 30, 30]),
            velocity_prior_sigmas=np.ones(3) * 20,
        )
    if (
        lever
    ):  # the scenario's own lever arm and seeds; antenna velocity = IMU velocity (no rotation)
        return epochs, intervals, seeds, frame, settings, tuple(rates), v0, accel
    return epochs, intervals, starts, zero, settings, tuple(rates), v0, accel


def test_default_graph_unchanged_and_rate_graph_recovers_clock_velocity():
    e, imu, s, f, c, rates, v0, a = fixture()
    baseline = solve_batch(e, imu, s, f, c, seed_provenance="synthetic")
    empty = solve_batch(
        e,
        imu,
        s,
        f,
        c,
        seed_provenance="synthetic",
        doppler=DopplerControls(tuple(() for _ in e), 1),
    )
    for arow, brow in zip(baseline["epochs"], empty["epochs"], strict=True):
        np.testing.assert_array_equal(arow["velocity_enu_mps"], brow["velocity_enu_mps"])
        assert brow["clock_rate_mps"] is None
    result = solve_batch(
        e, imu, s, f, c, seed_provenance="synthetic", doppler=DopplerControls(rates, 0.1)
    )
    for i, row in enumerate(result["epochs"]):
        np.testing.assert_allclose(row["velocity_enu_mps"], v0 + a * i, atol=0.001)
        assert row["clock_rate_mps"] == pytest.approx(3, abs=0.001)
        assert max(abs(x) for x in row["doppler_residuals_mps"].values()) < 0.001


def test_rate_factors_reduce_code_driven_vertical_velocity_error():
    e, imu, s, f, c, rates, v0, a = fixture(corrupt=True)
    base = solve_batch(e, imu, s, f, c, seed_provenance="synthetic coherent code drift")
    added = solve_batch(
        e,
        imu,
        s,
        f,
        c,
        seed_provenance="same synthetic starts",
        doppler=DopplerControls(rates, 0.1),
    )
    error = lambda report: np.mean(
        [
            abs(row["velocity_enu_mps"][2] - (v0 + a * i)[2])
            for i, row in enumerate(report["epochs"])
        ]
    )
    assert error(base) > 1
    assert error(added) < error(base) * 0.1


def test_nonzero_lever_duplicate_unbound_and_wrong_time_fail():
    e, imu, s, f, c, rates, _, _ = fixture()
    with pytest.raises(ValueError, match="angular rate"):
        solve_batch(
            e,
            imu,
            s,
            replace(f, lever_imu_to_antenna_body_m=np.ones(3)),
            c,
            seed_provenance="synthetic",
            doppler=DopplerControls(rates, 1),
        )
    with pytest.raises(ValueError, match="Duplicate"):
        DopplerControls(((rates[0][0], rates[0][0]),), 1)
    wrong = list(rates)
    wrong[0] = (replace(rates[0][0], gps_s=e[0].gps_s + 1),)
    with pytest.raises(ValueError, match="timestamp"):
        solve_batch(
            e, imu, s, f, c, seed_provenance="synthetic", doppler=DopplerControls(tuple(wrong), 1)
        )
    wrong[0] = (replace(rates[0][0], satellite="G99"),)
    with pytest.raises(ValueError, match="subset"):
        solve_batch(
            e, imu, s, f, c, seed_provenance="synthetic", doppler=DopplerControls(tuple(wrong), 1)
        )


@pytest.mark.parametrize("lever", [False, True])
def test_factor_local_pose_velocity_clock_jacobians(lever):
    _e, _imu, seeds, frame, _c, rates, _, _ = fixture(lever=lever)
    assert bool(np.any(frame.lever_imu_to_antenna_body_m)) == lever
    seed = seeds[0]
    rate = rates[0][0]
    factor = range_rate_factor(
        rate, 1, 2, 3, frame, 1, np.array([0.05, -0.02, 0.3]) if lever else None
    )

    def vals(pose=seed.pose, v=seed.velocity_enu_mps, d=3):
        x = gtsam.Values()
        x.insert(1, pose)
        x.insert(2, np.asarray(v))
        x.insert(3, float(d))
        return x

    values = vals()
    linear = factor.linearize(values)
    j = np.array(linear.getA(), copy=True)
    numeric = []
    for k in range(10):
        step = 1e-4 if k < 3 else 0.1
        if k < 6:
            delta = np.eye(6)[k] * step
            plus, minus = vals(pose=seed.pose.retract(delta)), vals(pose=seed.pose.retract(-delta))
        elif k < 9:
            delta = np.eye(3)[k - 6] * step
            plus, minus = (
                vals(v=seed.velocity_enu_mps + delta),
                vals(v=seed.velocity_enu_mps - delta),
            )
        else:
            plus, minus = vals(d=3 + step), vals(d=3 - step)
        numeric.append(
            (factor.unwhitenedError(plus)[0] - factor.unwhitenedError(minus)[0]) / (2 * step)
        )
    np.testing.assert_allclose(j[0], numeric, atol=1e-7)


def test_rate_admission_retains_missing_reasons_and_original_code_support():
    from types import SimpleNamespace

    from gnss_imu_fgo.gnss.range_rate import collect_rates

    names = ["G01", "G02", "G03", "G04"]
    provider = SimpleNamespace(
        records=lambda obs, p: [SimpleNamespace(satellite=s) for s in names],
        absolute=lambda t: float(t),
        satellite_state=lambda obs, i: (
            100.0,
            object(),
            np.array([2e7, 1e7, 2e7, 10, 20, 30]),
            None,
        ),
        gn=SimpleNamespace(timeadd=lambda t, dt: t + dt),
        eph=SimpleNamespace(satpos=lambda t, eph: (None, None, t * 1e-10)),
    )
    obs = SimpleNamespace(t=10.0, D=np.array([[-100], [0], [np.nan], [-200]]))
    rates, rejections = collect_rates(provider, obs, np.array([6e6, 0, 0]), names[:3])
    assert [r.satellite for r in rates] == ["G01"]
    assert rates[0].observed_mps > 0  # Negative Doppler means increasing pseudorange.
    assert set(rejections) == {"G02", "G03"}
    with pytest.raises(ValueError, match="missing from rate"):
        collect_rates(provider, obs, np.array([6e6, 0, 0]), ["G99"])


def test_rate_inputs_are_finite_immutable_and_scales_explicit():
    with pytest.raises(ValueError, match="Positive finite"):
        DopplerControls((), 0)
    with pytest.raises(ValueError, match="Finite timestamp"):
        RangeRate("G01", 1, np.ones(3), np.ones(3), 0, np.nan)
    rate = RangeRate("G01", 1, np.ones(3), np.ones(3), 0, 0)
    with pytest.raises(ValueError):
        rate.satellite_ecef_m[0] = 2


def test_lever_velocity_term_follows_rigid_body_rotation():
    from gnss_imu_fgo.estimation.fusion import Frame

    frame = Frame(np.array([6378137.0, 0, 0]), np.eye(3), np.array([0.0, 0.86, -0.31]))
    # Yaw rate +1 rad/s about up with a forward lever: the antenna moves to the left (-x).
    v = antenna_velocity_ecef(frame, np.eye(3), np.zeros(3), np.array([0.0, 0.0, 1.0]))
    np.testing.assert_allclose(v, [-0.86, 0.0, 0.0])
    zero = Frame(frame.origin_ecef_m, np.eye(3), np.zeros(3))
    np.testing.assert_array_equal(antenna_velocity_ecef(zero, np.eye(3), np.ones(3), None), 1)
    with pytest.raises(ValueError, match="angular rate"):
        antenna_velocity_ecef(frame, np.eye(3), np.zeros(3), None)


def test_rate_graph_with_lever_recovers_clock_and_velocity():
    e, imu, s, f, c, rates, v0, a = fixture(lever=True)
    spin = tuple(np.zeros(3) for _ in e)  # synthetic scenario has constant attitude
    result = solve_batch(
        e,
        imu,
        s,
        f,
        c,
        seed_provenance="synthetic",
        doppler=DopplerControls(rates, 0.1, spin),
    )
    for i, row in enumerate(result["epochs"]):
        np.testing.assert_allclose(row["velocity_enu_mps"], v0 + a * i, atol=0.001)
        assert row["clock_rate_mps"] == pytest.approx(3, abs=0.001)
    with pytest.raises(ValueError, match="coverage"):
        DopplerControls(rates, 0.1, spin[:-1])


def test_multi_system_rates_use_system_wavelengths_and_shared_support():
    from types import SimpleNamespace

    from gnss_imu_fgo.gnss import range_rate as rr

    state = np.array([2e7, 1e7, 2e7, 10, 20, 30])
    gal = SimpleNamespace(GPS=0, GAL=1)
    gps_galileo = SimpleNamespace(
        gn=SimpleNamespace(
            uGNSS=gal,
            sat2prn=lambda sat: (gal.GPS, sat) if sat < 33 else (gal.GAL, sat - 32),
            timeadd=lambda t, dt: t + dt,
        ),
        records=lambda obs, p: [SimpleNamespace(satellite=n) for n in ("G01", "E02")],
        absolute=lambda t: float(t),
        satellite_state=lambda obs, i: (100.0, object(), state, None),
        galileo_state=lambda obs, sat, code: (100.0, object(), state, None),
        eph=SimpleNamespace(satpos=lambda t, eph: (state, None, t * 1e-10)),
    )
    eph = SimpleNamespace()
    beidou = SimpleNamespace(
        epochs={10.0: {7: (2.1e7, -1000.0, 40.0), 8: (2.2e7, 0.0, 40.0)}},
        satellite_state=lambda t, prn, code: (9.93, eph, state[:3], 0.0),
    )
    provider = SimpleNamespace(gps_galileo=gps_galileo, beidou=beidou)
    obs = SimpleNamespace(
        t=10.0,
        sat=np.array([1, 34]),
        P=np.array([[2e7], [2e7]]),
        D=np.array([[-1000.0], [-1000.0]]),
    )
    original = rr.satellite_position_clock
    rr.satellite_position_clock = lambda e, t: (state[:3] + state[3:] * t, 2e-9 * t)
    try:
        rates, rejected = rr.collect_multi_rates(
            provider, obs, np.zeros(3), ["G01", "E02", "C07", "C08"]
        )
    finally:
        rr.satellite_position_clock = original
    by = {r.satellite: r for r in rates}
    assert set(by) == {"G01", "E02", "C07"} and rejected == {"C08": "missing_or_nonfinite_doppler"}
    assert by["E02"].observed_mps == pytest.approx(C / rr.L1_HZ * 1000)
    assert by["C07"].observed_mps == pytest.approx(C / rr.B1I_HZ * 1000)
    np.testing.assert_allclose(by["C07"].satellite_velocity_ecef_mps, state[3:])
    assert by["C07"].satellite_clock_drift_sps == pytest.approx(2e-9)
    assert by["E02"].satellite_clock_drift_sps == pytest.approx(1e-10)
    with pytest.raises(ValueError, match="missing from rate"):
        rr.collect_multi_rates(provider, obs, np.zeros(3), ["C09"])


def test_sandwich_output_leaves_estimate_unchanged_and_identity_matches_marginals():
    """D40 probe A, check 2 on the real factor types (code, Doppler, IMU, priors)."""
    from gnss_imu_fgo.estimation.sandwich import Spec

    e, imu, s, f, c, rates, _v0, _a = fixture(corrupt=True)
    kwargs = {
        "seed_provenance": "synthetic",
        "doppler": DopplerControls(rates, 0.1),
        "code_loss": ("cauchy", 2.3849),
    }
    plain = solve_batch(e, imu, s, f, c, **kwargs)
    specs = [
        Spec("track", "track", "track", 2),
        Spec("epoch", "epoch", "epoch", 2),
        Spec("code_only", "track", "model", 2),
    ]
    with_sandwich = solve_batch(e, imu, s, f, c, sandwich_specs=specs, **kwargs)
    assert plain["final_cost"] == with_sandwich["final_cost"]
    for a, b in zip(plain["epochs"], with_sandwich["epochs"], strict=True):
        assert a["imu_position_enu_m"] == b["imu_position_enu_m"]
        assert a["imu_position_covariance_enu_m2"] == b["imu_position_covariance_enu_m2"]
    sandwich = with_sandwich["sandwich"]
    assert sandwich["identity_max_relative_difference"] < 1e-6
    assert sandwich["rows"]["code"] == sum(len(r["admitted_satellites"]) for r in plain["epochs"])
    assert sandwich["rows"]["doppler"] == sum(len(r) for r in rates)
    for name in ("model", "track", "epoch", "code_only"):
        blocks = sandwich["covariances_enu_m2"][name]
        assert len(blocks) == len(e)
        assert all(np.linalg.eigvalsh(np.asarray(b)).min() > -1e-9 for b in blocks)
    np.testing.assert_allclose(
        sandwich["covariances_enu_m2"]["model"][0],
        plain["epochs"][0]["imu_position_covariance_enu_m2"],
        rtol=1e-6,
        atol=1e-12,
    )
    assert "sandwich" not in plain
