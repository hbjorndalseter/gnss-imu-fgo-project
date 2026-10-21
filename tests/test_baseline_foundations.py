"""Independent algebra/coordinate oracles for the no-fit foundations review."""

import runpy
from pathlib import Path

import numpy as np
import pytest

M = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "experiments/active/baseline_foundations/run.py")
)


def test_closed_form_wgs84_axes_and_pole():
    a = 6378137.0
    f = 1 / 298.257223563
    np.testing.assert_allclose(M["wgs84_ecef"](0, 0, 12), [a + 12, 0, 0], atol=1e-8)
    np.testing.assert_allclose(M["wgs84_ecef"](0, 90, 0), [0, a, 0], atol=1e-8)
    np.testing.assert_allclose(M["wgs84_ecef"](90, 0, 5), [0, 0, a * (1 - f) + 5], atol=1e-8)


def test_independent_group_clocks_do_not_leak_into_height():
    rng = np.random.default_rng(190)
    design = rng.normal(size=(12, 3))
    systems = ["G"] * 7 + ["E"] * 5
    displacement = np.array([7.0, -8.0, 104.0])
    residual = design @ displacement + np.array([123.0] * 7 + [-56.0] * 5)
    result = M["projection"](design, residual, systems)
    np.testing.assert_allclose(result["linear_position_projection_enu_m"], displacement, atol=1e-10)
    assert sum(result["up_contributions_m"]) == pytest.approx(104)
    assert result["spatially_unexplained_rms_m"] < 1e-10
    gains = np.array(result["up_gain_per_code_m"])
    assert gains[:7].sum() == pytest.approx(0, abs=1e-12)
    assert gains[7:].sum() == pytest.approx(0, abs=1e-12)
    np.testing.assert_array_equal(design, design.copy())


def test_two_group_centering_preserves_differentials_and_rejects_degeneracy():
    np.testing.assert_allclose(
        M["group_center"]([1, 3, 10, 14], ["G", "G", "E", "E"]), [-1, 1, -2, 2]
    )
    with pytest.raises(ValueError, match="not observable"):
        M["projection"](np.ones((4, 3)), np.arange(4), ["G", "G", "E", "E"])


def test_summary_does_not_claim_three_dimensional_galileo_recovery():
    summary = runpy.run_path(
        str(
            Path(__file__).resolve().parents[1]
            / "experiments/active/baseline_foundations/summarize.py"
        )
    )
    design = np.array(
        [
            [1, 0, 1],
            [-1, 0, 0],
            [0, 1, -1],
            [0, -1, 0],
            [0, 0, 1],
            [1, 1, -1],
            [0, 1, 1],
            [1, 0, -1],
        ],
        dtype=float,
    )
    systems = ["G"] * 5 + ["E"] * 3
    residual = M["group_center"](design @ np.array([1.0, 2.0, 3.0]), systems)
    satellites = ["G07", "G01", "G02", "G03", "G04", "E01", "E02", "E03"]
    row = {
        "design_enu": design.tolist(),
        "systems": systems,
        "reference_projection": {
            "profiled_residual_m": residual.tolist(),
            "linear_position_projection_enu_m": [1, 2, 3],
        },
        "per_satellite": {
            s: {"reference_profiled_residual_m": float(r)}
            for s, r in zip(satellites, residual, strict=True)
        },
        "source_index": 480,
        "saved_discrepancy_enu_m": [1, 2, 3],
    }
    result = summary["summarize"]([row])[0]
    assert result["groups"]["G"]["clock_projected_spatial_rank"] == 3
    np.testing.assert_allclose(result["groups"]["G"]["linear_enu_projection_m"], [1, 2, 3])
    assert result["groups"]["E"]["clock_projected_spatial_rank"] == 2
    assert result["groups"]["E"]["linear_enu_projection_m"] is None
    assert result["gps_reference_residual_minus_G07_m"]["G07"] == 0
