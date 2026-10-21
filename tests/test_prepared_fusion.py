"""Full preparation path with off-grid timestamps and a code outage."""

import runpy
from pathlib import Path


def test_timestamped_preparation_to_fusion_is_repeatable():
    run = runpy.run_path(str(Path(__file__).parents[1] / "experiments/completed/prepared_fusion/run.py"))[
        "run"
    ]
    a, b = run(), run()
    assert a == b
    assert a["max_position_error_m"] < 0.001
    assert all(e["pieces"] > 100 for e in a["imu_slicing"])


def test_initialization_requires_first_fix_and_explicit_sources():
    from dataclasses import replace

    import pytest

    from gnss_imu_fgo.estimation.fusion import Epoch
    from gnss_imu_fgo.estimation.prepare import prepare_batch

    build = runpy.run_path(str(Path(__file__).parents[1] / "experiments/completed/prepared_fusion/run.py"))[
        "build_inputs"
    ]
    epochs, stream, frame, policy, initial, _ = build()
    with pytest.raises(ValueError, match="provenance"):
        replace(initial, attitude_source="")
    with pytest.raises(ValueError, match="First GNSS initialization failed"):
        prepare_batch(
            [Epoch(epochs[0].gps_s, lambda p: [])] + epochs[1:], stream, frame, policy, initial
        )
    original = epochs[0]
    wrong = Epoch(
        original.gps_s,
        lambda p: [replace(r, receive_gps_s=r.receive_gps_s + 1.0) for r in original.records_at(p)],
    )
    with pytest.raises(ValueError, match="preparation time"):
        prepare_batch([wrong] + epochs[1:], stream, frame, policy, initial)


def test_preparation_uses_rotated_lever_and_rejects_changed_epoch_times():
    from dataclasses import replace

    import numpy as np
    import pytest

    from gnss_imu_fgo.estimation.prepare import prepare_batch, solve_prepared

    build = runpy.run_path(str(Path(__file__).parents[1] / "experiments/completed/prepared_fusion/run.py"))[
        "build_inputs"
    ]
    epochs, stream, frame, policy, initial, _ = build()
    prepared = prepare_batch(epochs, stream, frame, policy, initial)
    fix = prepared.initialization[0]["antenna_ecef_m"]
    np.testing.assert_allclose(frame.antenna(prepared.seeds[0].pose), fix, atol=1e-8, rtol=0)
    np.testing.assert_array_equal(prepared.seeds[0].velocity_enu_mps, initial.velocity_enu_mps)
    changed = [replace(epochs[0], gps_s=epochs[0].gps_s + 0.1)] + epochs[1:]
    with pytest.raises(ValueError, match="slice times"):
        solve_prepared(changed, prepared, frame, policy)


def test_later_rank_failure_is_not_silently_treated_as_outage():
    from dataclasses import replace

    import pytest

    from gnss_imu_fgo.estimation.fusion import Epoch
    from gnss_imu_fgo.estimation.prepare import prepare_batch

    build = runpy.run_path(str(Path(__file__).parents[1] / "experiments/completed/prepared_fusion/run.py"))[
        "build_inputs"
    ]
    epochs, stream, frame, policy, initial, _ = build()
    original = epochs[1]

    def degenerate(position):
        records = original.records_at(position)
        return [replace(records[0], satellite=r.satellite) for r in records]

    with pytest.raises(ValueError, match="epoch 1: rank_deficient"):
        prepare_batch(
            [epochs[0], Epoch(original.gps_s, degenerate)] + epochs[2:],
            stream,
            frame,
            policy,
            initial,
        )
