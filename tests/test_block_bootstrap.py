"""Moving-block bootstrap: point values, interval sanity and input checks."""

import numpy as np
import pytest

from gnss_imu_fgo.evaluation.block_bootstrap import block_starts, paired_block_bootstrap, rmse


def test_point_values_and_interval_contain_them():
    a = np.full(120, 3.0)
    b = np.full(120, 4.0)
    out = paired_block_bootstrap(a, b, 30, draws=200)
    assert out["a_rmse"]["value"] == pytest.approx(3.0)
    assert out["difference"]["ci95"] == pytest.approx([-1.0, -1.0])
    assert out["p_a_better"] == 1.0


def test_correlated_series_is_reproducible_and_brackets_rmse():
    rng = np.random.default_rng(1)
    a = np.repeat(rng.normal(10, 3, 12), 30)
    out1 = paired_block_bootstrap(a, a + 1, 30, draws=500, seed=3)
    out2 = paired_block_bootstrap(a, a + 1, 30, draws=500, seed=3)
    assert out1 == out2
    low, high = out1["a_rmse"]["ci95"]
    assert low <= rmse(a) <= high


def test_rejects_bad_inputs():
    with pytest.raises(ValueError):
        paired_block_bootstrap([1, 2], [1], 1)
    with pytest.raises(ValueError):
        paired_block_bootstrap([1, np.nan], [1, 2], 1)


def test_blocks_do_not_cross_a_time_jump():
    times = np.concatenate([np.arange(10.0), 200.0 + np.arange(10.0)])
    starts = block_starts(20, 4, times)
    assert list(starts) == [0, 1, 2, 3, 4, 5, 6, 10, 11, 12, 13, 14, 15, 16]
    assert list(block_starts(20, 4)) == list(range(17))
    # Two segments with different constant errors: a crossing block would mix them.
    a = np.concatenate([np.full(10, 1.0), np.full(10, 5.0)])
    out = paired_block_bootstrap(a, a, 10, draws=300, times=times)
    assert out["gap_aware"] and out["allowed_starts"] == 2
    with pytest.raises(ValueError):
        block_starts(20, 11, times)
    with pytest.raises(ValueError):
        block_starts(3, 2, [0.0, 0.0, 1.0])
