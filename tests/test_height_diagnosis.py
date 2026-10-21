"""Height error decomposition and nuisance-projected GNSS geometry."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location(
    "height_diagnosis", Path(__file__).resolve().parents[1] / "experiments/completed/height_diagnosis/run.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_offset_drift_scatter_are_distinct_and_mse_identity_holds():
    times = 1305254000 + np.arange(10, dtype=float)
    errors = 40 - 1.2 * np.arange(10)
    r = module.split_error(times, errors)
    assert r["mean_m"] == pytest.approx(34.6)
    assert r["slope_mps"] == pytest.approx(-1.2)
    assert r["detrended_rms_m"] < 1e-12
    assert r["rmse_m"] ** 2 == pytest.approx(r["mean_m"] ** 2 + r["centered_rms_m"] ** 2)
    with pytest.raises(ValueError, match="increasing"):
        module.split_error([1, 1], [2, 3])


def test_vertical_clock_degeneracy_does_not_gain_false_height_information():
    design = np.array([[1, 0, -0.5, 1], [-1, 0, -0.5, 1], [0, 1, -0.5, 1], [0, -1, -0.5, 1]])
    r = module.geometry(design, 10)
    assert r["rank"] == 3
    assert r["code_only_formal_up_sigma_m"] is None
    assert r["clock_projected_up_norm"] == 0


def test_full_geometry_projection_has_known_formal_height_scale():
    design = np.column_stack(
        ([1, -1, 0, 0, 0, 0], [0, 0, 1, -1, 0, 0], [0, 0, 0, 0, 1, -1], np.ones(6))
    )
    r = module.geometry(design, 10)
    assert r["rank"] == 4 and r["code_dof"] == 2
    assert r["code_only_formal_up_sigma_m"] == pytest.approx(10 / np.sqrt(2))
