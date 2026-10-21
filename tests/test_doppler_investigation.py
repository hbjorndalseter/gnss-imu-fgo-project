"""Independent finite-difference and sign checks for diagnostic Doppler mechanics."""

import runpy
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from gnss_imu_fgo.gnss.code_measurement import OMEGA_E, C

module = runpy.run_path(
    str(Path(__file__).parents[1] / "experiments/completed/doppler_initialization/investigate.py")
)


@pytest.mark.parametrize("velocity", [[0, 0, 0], [12, -7, 2], [-30, 20, -4]])
def test_known_motion_range_rate_against_range_difference(velocity):
    s = np.array([2.1e7, 1.3e7, 1.7e7])
    vs = np.array([-1400, 2300, 900])
    r = np.array([-2.4e6, 5.4e6, 2.4e6])
    vr = np.array(velocity)

    def distance(t):
        st, rt = s + vs * t, r + vr * t
        return np.linalg.norm(st - rt) + OMEGA_E / C * (st[0] * rt[1] - st[1] * rt[0])

    expected = (distance(0.01) - distance(-0.01)) / 0.02
    assert module["range_rate"](s, vs, r, vr) == pytest.approx(expected, abs=1e-6)


def test_doppler_sign_and_receiver_satellite_clocks():
    # Receding satellite at +100 m/s, receiver follows at +12 m/s.
    rate = module["range_rate"]([2e7, 0, 0], [100, 0, 0], [6e6, 0, 0], [12, 0, 0])
    satellite_drift, receiver_drift = 2e-11, -3e-10
    observed_rate = rate + C * (receiver_drift - satellite_drift)
    doppler = -observed_rate * module["L1_HZ"] / C
    assert doppler < 0
    recovered = -C / module["L1_HZ"] * doppler - C * receiver_drift + C * satellite_drift
    assert recovered == pytest.approx(88)


def test_clock_difference_units_and_step_validation():
    clock = lambda t: 1e-4 + 3e-11 * t + 2e-13 * t * t
    assert module["clock_drift"](clock, 0.1) == pytest.approx(3e-11, abs=1e-19)
    for step in (0, -1, float("nan")):
        with pytest.raises(ValueError):
            module["clock_drift"](clock, step)


def test_frozen_development_only():
    with pytest.raises(ValueError, match="development"):
        module["selected_indices"]({"selected": [{"pool": "reserved"}]})
    with pytest.raises(ValueError, match="indices"):
        module["selected_indices"]({"selected": [{"pool": "development", "source_indices": [-1]}]})


def test_inventory_retains_missing_doppler_and_code_rejections():
    provider = SimpleNamespace(
        records=lambda obs, pos: [SimpleNamespace(satellite=f"G{i:02}") for i in range(1, 4)],
        evaluate=lambda obs, pos, clk: [SimpleNamespace(usable=False, reason="missing_code")] * 3,
    )
    obs = SimpleNamespace(D=np.array([[0.0], [float("nan")], [123.0]]))
    rows = module["inventory_epoch"](provider, obs, [1, 2, 3])
    assert [r["d1c_nonzero_finite"] for r in rows] == [False, False, True]
    assert rows[1]["doppler_hz"] is None
    assert all(r["code_status_at_header_position"] == "missing_code" for r in rows)
