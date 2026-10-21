"""The correction has one frozen policy and explicit saved-error summaries."""

import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "doppler_fusion_run", Path(__file__).resolve().parents[1] / "experiments/completed/doppler_fusion/run.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_policy_refuses_an_undeclared_noise_search():
    policy = json.loads(
        (Path(__file__).resolve().parents[1] / "config/doppler_fusion.json").read_text()
    )
    module.validate_policy(policy)
    with pytest.raises(ValueError, match="without tuning"):
        module.validate_policy(dict(policy, rate_sigma_mps=2))


def test_summary_keeps_mean_rmse_and_signed_vertical_bias_separate():
    result = module.discrepancy_metrics([[3, 4, -2], [0, 0, 4]])
    assert result["horizontal_m"]["mean"] == 2.5
    assert result["horizontal_m"]["rmse"] == pytest.approx(5 / (2**0.5))
    assert result["vertical_abs_m"]["mean"] == 3
    assert result["vertical_bias_m"] == 1
    assert module.discrepancy_metrics([])["horizontal_m"] is None


def test_evaluator_refuses_changed_fit_before_parsing_truth(tmp_path, monkeypatch):
    from types import SimpleNamespace

    fit = tmp_path / "fit"
    fit.mkdir()
    truth = tmp_path / "raw" / "truth" / "gt.txt"
    truth.parent.mkdir(parents=True)
    truth.write_text("not parsed")
    (fit / "graph.json").write_text("changed")
    (fit / "review.json").write_text(
        json.dumps(
            {
                "complete": True,
                "truth_loaded": False,
                "reserved_inspected": False,
                "truth_sha256": module.sha(truth),
                "input_sha256": {},
                "artifact_sha256": {"graph.json": "0" * 64},
            }
        )
    )

    def forbidden(path):
        raise AssertionError("Truth must not be parsed after failed binding")

    monkeypatch.setattr(module, "load_ground_truth", forbidden)
    with pytest.raises(ValueError, match="Fit artifact changed"):
        module.evaluate(SimpleNamespace(fit=fit, truth=truth, output=tmp_path / "out"))


def test_reference_output_cannot_write_inside_original_input_tree(tmp_path):
    from types import SimpleNamespace

    fit = tmp_path / "fit"
    fit.mkdir()
    original = tmp_path / "original"
    original.mkdir()
    (fit / "review.json").write_text(
        json.dumps({"input_sha256": {str(original / "graph.json"): "digest"}})
    )
    target = original / "new-output"
    with pytest.raises(ValueError, match="overlaps immutable"):
        module.evaluate(
            SimpleNamespace(fit=fit, truth=tmp_path / "raw" / "truth" / "gt.txt", output=target)
        )
    assert not target.exists()
