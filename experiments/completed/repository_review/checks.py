"""Verify review repairs on disposable fixtures, not a scientific acceptance test.

The original defect demonstrations remain in Git at main bfe202c/PR #21.
No real observations, sensor files, saved graphs or truth are loaded or changed.
"""

import argparse
import contextlib
import importlib
import io
import json
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import gtsam
import numpy as np
import pandas as pd
import pytest

from gnss_imu_fgo.estimation.fusion import Epoch, Frame, code_factor
from gnss_imu_fgo.evaluation import batch_audit
from gnss_imu_fgo.evaluation.fused import enu_frame, evaluate_fused
from gnss_imu_fgo.gnss.provider import PIN, GpsProvider
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.workflow import metric_summary, source_hashes

REPO = Path(__file__).resolve().parents[3]


def provider_order(component):
    revision = subprocess.check_output(
        ["git", "-C", str(component), "rev-parse", "HEAD"], text=True
    ).strip()
    if (
        revision != PIN
        or subprocess.check_output(
            ["git", "-C", str(component), "status", "--porcelain", "--untracked-files=no"],
            text=True,
        ).strip()
    ):
        raise ValueError("Require clean pinned external component")
    sys.path.insert(0, str(component / "src"))
    sys.modules["__ppk_config"] = importlib.import_module("config_f9p")
    gn = importlib.import_module("rtkcmn")
    gn.tracelevel(0)
    eph = importlib.import_module("ephemeris")

    def entry(sat, toe, offset):
        return SimpleNamespace(
            sat=sat, toe=gn.gpst2time(2200, toe), tgd=[0], sva=2.4, svh=0, offset=offset
        )

    # Time-sorted broadcast records with another satellite between G01 entries,
    # as in a mixed-satellite navigation file. Two receive times only 2 s apart.
    nav = SimpleNamespace(
        eph=[entry(1, 7200, 0), entry(2, 7200, 0), entry(1, 14400, 100)],
        eph_index=np.zeros(200, dtype=int),
        ion=np.zeros((2, 4)),
    )
    primitive = SimpleNamespace(
        seleph=eph.seleph,
        ephclk=lambda t, e: 0,
        satpos=lambda t, e: (np.array([2.6e7 + e.offset, 1e7, 1e7, 0, 0, 0]), 0, 0),
    )
    provider = GpsProvider(gn, primitive, nav, revision=PIN)

    def obs(sow):
        return SimpleNamespace(
            t=gn.gpst2time(2200, sow), sat=[1], P=np.array([[2.4e7]]), S=np.array([[35.0]])
        )

    position = [6378137, 0, 0]
    first = provider.records(obs(10799), position)[0]
    epoch = Epoch(provider.absolute(obs(10799).t), lambda p: provider.records(obs(10799), p))
    keys = [gtsam.symbol("x", 0), gtsam.symbol("c", 0)]
    factor = code_factor(
        epoch, "G01", *keys, Frame(np.array(position), np.eye(3), np.zeros(3)), 100
    )
    values = gtsam.Values()
    values.insert(keys[0], gtsam.Pose3())
    values.insert(keys[1], 0.0)

    def jacobian():
        linear = factor.linearize(values)
        return linear.getA().copy()

    initial_error, initial_jacobian = factor.error(values), jacobian()
    provider.records(obs(10801), position)
    repeated = provider.records(obs(10799), position)[0]
    delta = float(np.linalg.norm(np.array(first.satellite_ecef_m) - repeated.satellite_ecef_m))
    assert first == repeated and delta == 0
    assert factor.error(values) == initial_error
    np.testing.assert_array_equal(jacobian(), initial_jacobian)
    np.testing.assert_array_equal(nav.eph_index, np.zeros(200))
    return {
        "regression_passed": True,
        "receive_times_sow": [10799, 10801, 10799],
        "first_toe_sow": first.toe_gps_s - 2200 * 604800,
        "repeated_toe_sow": repeated.toe_gps_s - 2200 * 604800,
        "synthetic_state_change_m": delta,
        "factor_cost_change": factor.error(values) - initial_error,
        "factor_jacobian_change_max": float(np.max(abs(jacobian() - initial_jacobian))),
        "qualification": "Real pinned selector, synthetic navigation and satellite states; "
        "does not demonstrate impact on archived Medium results",
    }


def inventory_output_alias(root):
    root.mkdir()
    obs, nav, plan = (root / n for n in ("observations", "navigation", "plan.json"))
    obs.write_text("immutable disposable observation fixture\n")
    nav.write_text("disposable navigation fixture\n")
    plan.write_text(
        json.dumps(
            {
                "selected": [
                    {
                        "pool": "development",
                        "source_indices": [0],
                        "start_gps_s": 10,
                        "end_gps_s": 10,
                    }
                ]
            }
        )
    )
    before = obs.read_bytes()
    module = runpy.run_path(str(REPO / "experiments/completed/doppler_initialization/investigate.py"))
    globals_ = module["main"].__globals__
    globals_["load_gps"] = lambda *a, **k: (
        SimpleNamespace(absolute=lambda t: t),
        SimpleNamespace(pos=[6378137, 0, 0], obslist=[SimpleNamespace(t=10)]),
    )
    globals_["inventory_epoch"] = lambda *args: []
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            sys,
            "argv",
            [
                "investigate.py",
                "--component",
                str(root / "component"),
                "--observations",
                str(obs),
                "--navigation",
                str(nav),
                "--plan",
                str(plan),
                "--output",
                str(obs),
            ],
        )
        with contextlib.redirect_stdout(io.StringIO()), pytest.raises(ValueError, match="Output"):
            module["main"]()
    assert obs.read_bytes() == before
    return {
        "regression_passed": True,
        "output_aliased_input": "disposable observations",
        "input_overwritten": False,
        "qualification": "Decoder and inventory loop mocked; production CLI write path used",
    }


def empty_replay(root):
    root.mkdir()
    fixture = runpy.run_path(str(REPO / "tests/test_batch_audit.py"))["audit_fixture"]
    with pytest.MonkeyPatch.context() as patch:
        fixture(root, patch, completed=True)
        graph_path = root / "batch/window_0000_diagnostic/run/base/graph-1.json"
        graph = json.loads(graph_path.read_text())
        for epoch in graph["epochs"]:
            epoch["code_residuals_m"] = {}
        graph_path.write_text(json.dumps(graph))
        with contextlib.redirect_stdout(io.StringIO()):
            review, _ = batch_audit.audit(root, root / "raw", root / "component")
    assert review["complete"] is False
    assert "residual set" in review["windows"][0]["error"]
    return {
        "regression_passed": True,
        "complete": review["complete"],
        "replayed_measurements": 0,
        "qualification": "Existing synthetic audit fixture; raw/model provenance mocked "
        "to isolate replay-completeness behavior",
    }


def unequal_support():
    truth = pd.DataFrame(
        {
            "gps_week": [0, 0],
            "gps_sow": [10, 11],
            "longitude_deg": [0, 0],
            "latitude_deg": [0, 0],
            "height_m": [0, 0],
            "quality": [1, 1],
        }
    )
    epochs = [
        {"gps_s": t, "antenna_ecef_m": [6378137, east, 0]} for t, east in ((10, 1), (11, 100))
    ]
    seeds = [{"converged": c, "antenna_ecef_m": [6378137, 1, 0]} for c in (True, False)]
    result = evaluate_fused(
        epochs,
        seeds,
        truth,
        enu_frame([6378137, 0, 0]),
        max_gap_s=1.1,
        reference_policy="synthetic same antenna point",
    )
    assert result["fused_all_matched"]["epochs"] == 2
    assert result["common_epoch_gnss"]["epochs"] == 1
    assert result["common_epoch_fused"]["horizontal_m"]["rmse"] == 1
    exported = metric_summary(result)
    assert exported["paired_fused_metrics"] == exported["gnss_seed_metrics"]
    assert exported["metric_epoch_counts"] == {"fused_all_matched": 2, "common": 1}
    return {
        "regression_passed": True,
        "exported_all_fused_epochs": 2,
        "exported_paired_fused_epochs": 1,
        "exported_paired_gnss_epochs": 1,
        "fused_all_rmse_m": result["fused_all_matched"]["horizontal_m"]["rmse"],
        "gnss_common_rmse_m": result["common_epoch_gnss"]["horizontal_m"]["rmse"],
        "fused_common_rmse_m": result["common_epoch_fused"]["horizontal_m"]["rmse"],
        "qualification": "Real evaluator and metric exporter with synthetic outage",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--component", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output = check_new_file(args.output, protected=[args.component])
    with tempfile.TemporaryDirectory(prefix="gnss-review-") as temporary:
        root = Path(temporary)
        findings = {
            "provider_order": provider_order(args.component),
            "inventory_output_alias": inventory_output_alias(root / "alias"),
            "empty_replay": empty_replay(root / "audit"),
            "unequal_support": unequal_support(),
        }
    report = {
        "base_revision": subprocess.check_output(
            ["git", "-C", str(REPO), "rev-parse", "HEAD"], text=True
        ).strip(),
        "component_revision": PIN,
        "real_data_loaded": False,
        "source_sha256": source_hashes(),
        "findings": findings,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_new_text(args.output, json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
