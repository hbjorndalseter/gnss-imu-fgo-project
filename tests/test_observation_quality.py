"""Classical variance semantics, standardized robust loss and fixed support."""

from dataclasses import replace
from types import SimpleNamespace

import gtsam
import numpy as np
import pytest
from test_graph_controls import fixture, run

from gnss_imu_fgo.estimation.fusion import code_factor
from gnss_imu_fgo.gnss.quality import code_variance, huber_influence_weight


def variance(elevation=np.pi / 2, cn0=45.0, mode="cn0"):
    return code_variance(
        SimpleNamespace(elevation_rad=elevation, cn0_dbhz=cn0),
        mode,
        base_variance_m2=100.0,
        cn0_reference_dbhz=45.0,
        cn0_multiplier_bounds=[0.1, 100.0],
    )


def test_elevation_and_cn0_sigma_scaling_are_not_confused_with_variance():
    assert variance(mode="uniform")["variance_m2"] == 100.0
    assert variance(elevation=np.pi / 6, mode="elevation")["variance_m2"] == pytest.approx(400.0)
    assert variance(cn0=35.0)["variance_m2"] == pytest.approx(1000.0)
    assert variance(cn0=55.0)["variance_m2"] == pytest.approx(10.0)
    assert variance(cn0=None)["fallback"] == "missing_cn0_uniform"
    assert variance(cn0=-1e6)["variance_m2"] == 10000.0
    assert variance(cn0=1e6)["variance_m2"] == 10.0
    assert variance(cn0=-1e6)["clipped"]


def test_invalid_quality_inputs_fail_instead_of_getting_high_confidence():
    with pytest.raises(ValueError, match="Nonfinite"):
        variance(cn0=np.nan)
    with pytest.raises(ValueError, match="positive elevation"):
        variance(elevation=0.0, mode="elevation")
    with pytest.raises(ValueError, match="Unknown"):
        variance(mode="learned")


def test_huber_cost_is_applied_after_whitening_and_leaves_small_errors_quadratic():
    frame, epochs, _, seeds, _settings, _ = fixture()
    epoch = epochs[0]
    seed = seeds[0]
    sat = epoch.records_at(frame.antenna(seed.pose))[0].satellite
    values = gtsam.Values()
    values.insert(1, seed.pose)
    values.insert(2, seed.clock_m)
    gaussian = code_factor(epoch, sat, 1, 2, frame, 100.0)
    robust = code_factor(epoch, sat, 1, 2, frame, 100.0, huber_k=1.345)
    assert gaussian.error(values) == pytest.approx(robust.error(values))
    values.update(2, seed.clock_m + 100.0)
    normalized = np.sqrt(2 * gaussian.error(values))
    k = 1.345
    assert robust.error(values) == pytest.approx(k * (normalized - 0.5 * k))
    assert robust.error(values) < gaussian.error(values)
    assert huber_influence_weight(normalized, k) == pytest.approx(k / normalized)


def test_uniform_variance_map_preserves_existing_fused_solution():
    frame, epochs, intervals, seeds, settings, controls = fixture()
    original = run(frame, epochs, intervals, seeds, settings, controls)
    maps = tuple(
        {sat: settings.code_variance_m2 for sat in ids} for ids in controls.admitted_satellites
    )
    result = run(
        frame, epochs, intervals, seeds, settings, replace(controls, code_variances_m2=maps)
    )
    assert result["epochs"] == original["epochs"]
    assert result["final_cost"] == original["final_cost"]
    assert result["factors"] == original["factors"]


def test_variance_map_cannot_add_drop_or_reweight_with_nonpositive_numbers():
    frame, epochs, intervals, seeds, settings, controls = fixture()
    maps = [{sat: 100.0 for sat in ids} for ids in controls.admitted_satellites]
    maps[0].pop(next(iter(maps[0])))
    with pytest.raises(ValueError, match="match frozen support"):
        run(
            frame,
            epochs,
            intervals,
            seeds,
            settings,
            replace(controls, code_variances_m2=tuple(maps)),
        )
    with pytest.raises(ValueError, match="Huber"):
        run(frame, epochs, intervals, seeds, settings, replace(controls, huber_k=0.0))


def test_robust_loss_keeps_code_free_epochs_and_all_other_factor_support():
    frame, epochs, intervals, seeds, settings, controls = fixture()
    original = run(frame, epochs, intervals, seeds, settings, controls)
    robust = run(frame, epochs, intervals, seeds, settings, replace(controls, huber_k=1.345))
    assert robust["factors"] == original["factors"]
    assert [r["admitted_satellites"] for r in robust["epochs"]] == [
        r["admitted_satellites"] for r in original["epochs"]
    ]
    assert robust["epochs"][2]["clock_m"] is None


def test_huber_limits_known_single_satellite_outlier_without_deleting_it():
    frame, epochs, intervals, seeds, settings, controls = fixture()
    original = epochs[1].records_at
    satellite = controls.admitted_satellites[1][0]
    epochs[1] = replace(
        epochs[1],
        records_at=lambda p: [
            replace(r, pseudorange_m=r.pseudorange_m + 100.0) if r.satellite == satellite else r
            for r in original(p)
        ],
    )
    ordinary = run(frame, epochs, intervals, seeds, settings, controls)
    robust = run(frame, epochs, intervals, seeds, settings, replace(controls, huber_k=1.345))
    expected = np.array([2.25, 0.6, 0.0])
    a = np.linalg.norm(np.asarray(ordinary["epochs"][1]["imu_position_enu_m"]) - expected)
    b = np.linalg.norm(np.asarray(robust["epochs"][1]["imu_position_enu_m"]) - expected)
    assert b < a * 0.5
    assert satellite in robust["epochs"][1]["admitted_satellites"]
    assert len(robust["epochs"]) == len(ordinary["epochs"])


def test_policy_requires_full_weighting_loss_factorial_before_fitting():
    import json
    from pathlib import Path

    from gnss_imu_fgo.evaluation.observation_quality import validate_policy

    policy = json.loads((Path(__file__).parents[1] / "config/observation_quality.json").read_text())
    validate_policy(policy)
    policy["cases"].pop()
    with pytest.raises(ValueError, match="complete fixed"):
        validate_policy(policy)


def test_quality_artifact_reader_rejects_changed_or_escaping_output(tmp_path):
    from gnss_imu_fgo.baseline import sha
    from gnss_imu_fgo.evaluation.observation_quality_reference import bound_file

    root = tmp_path / "outputs"
    root.mkdir()
    file = root / "weights.json"
    file.write_text("fixed weights")
    digest = sha(file)
    assert bound_file(root, "weights.json", digest) == file
    file.write_text("changed weights")
    with pytest.raises(ValueError, match="hash/path"):
        bound_file(root, "weights.json", digest)
    outside = tmp_path / "outside.json"
    outside.write_text("other data")
    with pytest.raises(ValueError, match="hash/path"):
        bound_file(root, "../outside.json", sha(outside))


def test_iteration_limited_trajectories_remain_in_all_results_not_converged_support():
    from gnss_imu_fgo.evaluation.observation_quality_reference import summarize_groups

    policy = {"name": "elevation_l2", "weighting": "elevation", "loss": "l2"}

    def case(status, error, old):
        return {
            "case": "elevation_l2",
            "status": status,
            "selected_epochs": 1,
            "comparison": {
                "new_fusion_epochs": 1,
                "rows": [
                    {
                        "new_discrepancy_enu_m": [error, 0.0, 0.0],
                        "archived_discrepancy_enu_m": [old, 0.0, 0.0],
                    }
                ],
            },
        }

    group = summarize_groups(
        [case("optimized", 1.0, 2.0), case("iteration_limit", 99.0, 100.0)], [policy]
    )[0]
    assert group["fusion_epochs"] == 2 and group["converged_fusion_epochs"] == 1
    assert group["paired_policy"]["epochs"] == group["paired_uniform_l2"]["epochs"] == 2
    assert (
        group["converged_paired_policy"]["epochs"]
        == group["converged_paired_uniform_l2"]["epochs"]
        == 1
    )
    assert group["converged_paired_policy"]["horizontal_m"]["rmse"] == pytest.approx(1.0)
    assert group["converged_paired_uniform_l2"]["horizontal_m"]["rmse"] == pytest.approx(2.0)
    assert group["paired_policy"]["horizontal_m"]["rmse"] > 50.0


def test_partial_failed_attempt_verifies_saved_graph_without_requiring_unwritten_diagnostics(
    tmp_path,
):
    import json

    from gnss_imu_fgo.baseline import sha
    from gnss_imu_fgo.evaluation.observation_quality_reference import load_case_artifacts

    directory = tmp_path / "window_0000-uniform_huber"
    directory.mkdir()
    graph = directory / "graph-1.json"
    graph.write_text(json.dumps({"epochs": []}))
    weights = directory / "weights.json"
    weights.write_text(json.dumps({"frozen": True}))
    case = {
        "window": "window_0000",
        "case": "uniform_huber",
        "status": "failed",
        "graphs": [{"path": str(graph.relative_to(tmp_path)), "sha256": sha(graph)}],
        "weights_sha256": sha(weights),
    }
    loaded, metadata = load_case_artifacts(tmp_path, case)
    assert len(loaded) == 1 and metadata == {"frozen": True}
    assert not (directory / "residual-quality.json").exists()
    graph.write_text("changed")
    with pytest.raises(ValueError, match="hash/path"):
        load_case_artifacts(tmp_path, case)
