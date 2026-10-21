"""Independent known-design recovery and minimum-norm geometry checks."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location(
    "code_sensitivity",
    Path(__file__).resolve().parents[1] / "experiments/completed/height_diagnosis/code_sensitivity.py",
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def design():
    return np.column_stack(
        ([1, -1, 0, 0, 0, 0], [0, 0, 1, -1, 0, 0], [0, 0, 0, 0, 0.25, -0.25], np.ones(6))
    )


def test_independent_known_code_pattern_recovers_signed_height_and_clock():
    inverse, _ = module.sensitivity(design(), 40)
    # E=2, N=-3, Up=40, clock=7, constructed directly from scalar rows.
    codes = [9, 5, 4, 10, 17, -3]
    np.testing.assert_allclose(inverse @ codes, [2, -3, 40, 7], atol=1e-12)
    np.testing.assert_allclose(inverse[2], [0, 0, 0, 0, 2, -2], atol=1e-12)


def test_common_code_mode_is_clock_only():
    inverse, _ = module.sensitivity(design(), 40)
    np.testing.assert_allclose(inverse @ np.full(6, 13), [0, 0, 0, 13], atol=1e-12)


def test_minimum_pattern_has_known_scale_and_orthogonal_errors_increase_norm():
    inverse, pattern = module.sensitivity(design(), 40)
    np.testing.assert_allclose(pattern, [0, 0, 0, 0, 10, -10], atol=1e-12)
    assert inverse[2] @ pattern == pytest.approx(40)
    extra = np.array([3, -3, 1, -1, 2, 2])
    assert inverse[2] @ extra == pytest.approx(0)
    assert np.linalg.norm(pattern + extra) ** 2 == pytest.approx(
        np.linalg.norm(pattern) ** 2 + np.linalg.norm(extra) ** 2
    )


def test_unobservable_height_is_rejected_instead_of_pseudoinverse_claim():
    a = design()
    a[:, 2] = -0.5
    with pytest.raises(ValueError, match="full-rank"):
        module.sensitivity(a, 40)
