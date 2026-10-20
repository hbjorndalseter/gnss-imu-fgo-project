"""Keep warm-start changes distinct from changed priors or observation support."""

from dataclasses import replace

import gtsam
import numpy as np
import pytest
from test_runtime_fusion import SCENARIO

from gnss_imu_fgo.estimation.fusion import GraphControls, solve_batch


def fixture():
    epochs, intervals, seeds, frame, settings, *_ = SCENARIO["build_scenario"]()
    controls = GraphControls(
        seeds[0],
        tuple(
            tuple(r.satellite for r in e.records_at(frame.antenna(s.pose)))
            for e, s in zip(epochs, seeds, strict=True)
        ),
        tuple(s.bias for s in seeds[:-1]),
    )
    return frame, epochs, intervals, seeds, settings, controls


def run(frame, epochs, intervals, seeds, settings, controls):
    return solve_batch(
        epochs,
        intervals,
        seeds,
        frame,
        settings,
        seed_provenance="controlled synthetic experiment",
        controls=controls,
    )


def test_controlled_default_matches_existing_objective_and_solution():
    frame, epochs, intervals, seeds, settings, controls = fixture()
    original = run(frame, epochs, intervals, seeds, settings, None)
    fixed = run(frame, epochs, intervals, seeds, settings, controls)
    assert {k: v for k, v in fixed.items() if k != "graph_controls"} == original


def test_perturbed_warm_start_keeps_priors_and_converges_to_same_solution():
    frame, epochs, intervals, seeds, settings, controls = fixture()
    original = run(frame, epochs, intervals, seeds, settings, controls)
    shifted = [
        replace(
            s,
            pose=gtsam.Pose3(s.pose.rotation(), s.pose.translation() + np.array([1.0, -1.0, 0.5])),
            velocity_enu_mps=s.velocity_enu_mps + np.array([0.2, -0.2, 0.1]),
            clock_m=s.clock_m + 1.0,
        )
        for s in seeds
    ]
    result = run(frame, epochs, intervals, shifted, settings, controls)
    assert result["graph_controls"] == original["graph_controls"]
    assert result["factors"] == original["factors"]
    assert result["initial_cost"] != original["initial_cost"]
    assert result["final_cost"] == pytest.approx(original["final_cost"], abs=1e-5)
    for a, b in zip(result["epochs"], original["epochs"], strict=True):
        np.testing.assert_allclose(a["imu_position_enu_m"], b["imu_position_enu_m"], atol=1e-4)


def test_fixed_support_cannot_silently_drop_or_duplicate_measurements():
    frame, epochs, intervals, seeds, settings, controls = fixture()
    missing = list(controls.admitted_satellites)
    missing[0] = ("G32",)
    with pytest.raises(ValueError, match="admission missing"):
        run(
            frame,
            epochs,
            intervals,
            seeds,
            settings,
            replace(controls, admitted_satellites=tuple(missing)),
        )
    duplicate = list(controls.admitted_satellites)
    duplicate[0] = ("G01", "G01")
    with pytest.raises(ValueError, match="Duplicate satellite"):
        run(
            frame,
            epochs,
            intervals,
            seeds,
            settings,
            replace(controls, admitted_satellites=tuple(duplicate)),
        )


def test_empty_controlled_epoch_keeps_no_clock_and_no_code_factors():
    frame, epochs, intervals, seeds, settings, controls = fixture()
    result = run(frame, epochs, intervals, seeds, settings, controls)
    assert result["epochs"][2]["clock_m"] is None
    assert result["epochs"][2]["admitted_satellites"] == []


def test_controls_require_complete_epoch_and_integration_bias_coverage():
    frame, epochs, intervals, seeds, settings, controls = fixture()
    with pytest.raises(ValueError, match="coverage"):
        run(frame, epochs, intervals, seeds, settings, replace(controls, integration_biases=()))


def test_postfit_failed_attempt_keeps_archived_all_epoch_and_zero_paired_support():
    from gnss_imu_fgo.evaluation.fusion_seed_reference import compare_positions

    old = [
        {"gps_s": 1.0, "antenna_ecef_m": [6.4e6, 0.0, 0.0]},
        {"gps_s": 2.0, "antenna_ecef_m": [6.4e6 + 1.0, 0.0, 0.0]},
    ]
    refs = [
        {"ecef_m": np.array([6.4e6 - 1.0, 0.0, 0.0]), "reason": "matched", "quality": 2},
        {"ecef_m": None, "reason": "truth_gap", "quality": None},
    ]
    result = compare_positions(None, old, refs, np.eye(3), [1.0, 2.0])
    assert result["archived_all_reference"]["epochs"] == 1
    assert result["paired_new"]["epochs"] == result["paired_archived"]["epochs"] == 0
    assert result["new_fusion_epochs"] == 0 and result["selected_epochs"] == 2


def test_postfit_two_trajectories_have_equal_common_epoch_support():
    from gnss_imu_fgo.evaluation.fusion_seed_reference import compare_positions

    old = [{"gps_s": 1.0, "antenna_ecef_m": [6.4e6, 0.0, 0.0]}]
    new = [{"gps_s": 1.0, "antenna_ecef_m": [6.4e6 + 2.0, 0.0, 0.0]}]
    refs = [{"ecef_m": np.array([6.4e6 - 1.0, 0.0, 0.0]), "reason": "matched", "quality": 3}]
    result = compare_positions(new, old, refs, np.eye(3), [1.0])
    assert result["paired_new"]["epochs"] == result["paired_archived"]["epochs"] == 1
    assert result["paired_new"]["horizontal_m"]["rmse"] == pytest.approx(3.0)
    assert result["paired_archived"]["horizontal_m"]["rmse"] == pytest.approx(1.0)
    assert result["max_trajectory_difference_m"] == pytest.approx(2.0)
    with pytest.raises(ValueError, match="coverage/time"):
        compare_positions([{**new[0], "gps_s": 2.0}], old, refs, np.eye(3), [1.0])


def test_original_artifact_hash_binding_does_not_accept_same_name_different_bytes(tmp_path):
    from gnss_imu_fgo.baseline import sha
    from gnss_imu_fgo.evaluation.fusion_seed_comparison import pinned_artifact

    path = tmp_path / "graph-1.json"
    path.write_text("original graph")
    suffix = "/window/run/base/graph-1.json"
    audit = {"artifact_sha256": {"results" + suffix: sha(path)}}
    assert pinned_artifact(audit, path, suffix) == sha(path)
    path.write_text("changed graph")
    with pytest.raises(ValueError, match="binding mismatch"):
        pinned_artifact(audit, path, suffix)
