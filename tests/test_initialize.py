"""Numerical initialization, correction refresh and explicit failure checks."""

from dataclasses import replace

import numpy as np
import pytest

from gnss_imu_fgo.estimation.initialize import initialize_position
from gnss_imu_fgo.gnss.code_measurement import GpsCode, evaluate_code

POSITION = np.array([6378137.0, 0.0, 0.0])
DIRECTIONS = np.array(
    [[1, 1, 1], [1, -1, 1], [1, 1, -1], [1, -1, -1], [2, 0, 1], [3, 1, 0]], dtype=float
)


def fixture(position):
    result = []
    for i, direction in enumerate(DIRECTIONS):
        sat = POSITION + direction / np.linalg.norm(direction) * 2.2e7
        record = GpsCode(
            f"G{i + 1:02}",
            1305254000.0,
            1305253999.92,
            1305252000.0,
            2.2e7,
            35.0,
            tuple(sat),
            1e-5,
            2e-9,
            2.4,
            0,
            3.0,
            4.0,
            0.7,
            "synthetic",
        )
        prediction = evaluate_code(record, POSITION, 125.0)
        code = record.pseudorange_m - prediction.terms["residual_m"]
        # Deliberately position-dependent atmosphere verifies re-evaluation.
        result.append(
            replace(
                record, pseudorange_m=code, troposphere_m=4.0 + (position[0] - POSITION[0]) * 1e-4
            )
        )
    return result


def test_recovers_position_clock_with_refreshed_corrections():
    calls = []

    def records_at(position):
        calls.append(position.copy())
        return fixture(position)

    solution = initialize_position(
        records_at, POSITION + [300.0, -200.0, 100.0], constant_variance_m2=25.0
    )
    assert solution.converged
    assert np.linalg.norm(np.array(solution.antenna_ecef_m) - POSITION) < 1e-3
    assert solution.clock_m == pytest.approx(125.0, abs=1e-3)
    assert solution.residual_rms_m < 1e-4
    assert len(calls) > 2
    np.testing.assert_array_equal(calls[-1], solution.antenna_ecef_m)


@pytest.mark.parametrize(
    "mode,reason",
    [
        ("few", "insufficient_satellites"),
        ("rank", "rank_deficient"),
        ("rejected", "insufficient_satellites"),
    ],
)
def test_failure_states(mode, reason):
    def records_at(position):
        records = fixture(position)
        if mode == "few":
            return records[:3]
        if mode == "rank":
            return [replace(records[0], satellite=r.satellite) for r in records]
        return [replace(r, health=1) for r in records]

    solution = initialize_position(records_at, POSITION, constant_variance_m2=25.0)
    assert not solution.converged and solution.reason == reason
    if mode == "rejected":
        assert solution.rejections == {"unhealthy_ephemeris": 6}


def test_iteration_limit_and_invalid_policy():
    result = initialize_position(
        fixture, POSITION + [300.0, 200.0, 100.0], constant_variance_m2=25.0, max_iterations=1
    )
    assert result.reason == "iteration_limit" and not result.converged
    with pytest.raises(ValueError):
        initialize_position(fixture, [0.0, 0.0, 0.0], constant_variance_m2=25.0)
    with pytest.raises(ValueError):
        initialize_position(lambda p: fixture(p) * 2, POSITION, constant_variance_m2=25.0)
