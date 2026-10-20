"""Frozen provenance, independent cursors, retained failures and comparison coverage."""

import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from gnss_imu_fgo.evaluation import selection_impact as impact
from gnss_imu_fgo.gnss.provider import PIN, GpsProvider

ROOT = Path(__file__).parents[1]


def fixture():
    entries = [
        SimpleNamespace(sat=sat, toe=toe, offset=offset, tgd=[0], sva=2.4, svh=0)
        for sat, toe, offset in ((1, 7200, 0), (2, 7200, 0), (1, 14400, 100))
    ]
    nav = SimpleNamespace(eph=entries, eph_index=np.zeros(200, dtype=int), ion=np.zeros((2, 4)))

    def select(nav, t, sat):
        best, age, picked = None, float("inf"), 0
        start = int(nav.eph_index[sat])
        for offset, e in enumerate(nav.eph[start:]):
            if e.sat != sat:
                continue
            if abs(t - e.toe) > age:
                break
            best, age, picked = e, abs(t - e.toe), offset
        nav.eph_index[sat] = max(start + picked - 1, 0)
        return best

    gn = SimpleNamespace(
        time2gpst=lambda t: (0, t),
        timeadd=lambda t, dt: t + dt,
        rCST=SimpleNamespace(CLIGHT=299792458),
        ecef2pos=lambda p: p,
        geodist=lambda s, p: (np.linalg.norm(s - p), (s - p) / np.linalg.norm(s - p)),
        satazel=lambda p, e: (0, 0.7),
        ionmodel=lambda *a: 0,
        tropmodel=lambda *a: (0, 0, 0),
    )
    eph = SimpleNamespace(
        seleph=select,
        ephclk=lambda t, e: 0,
        satpos=lambda t, e: (
            np.array([2.6e7 + e.offset, 1e7, 1e7, e.offset / 10, 0, 0]),
            0,
            e.offset * 1e-10,
        ),
    )
    template = GpsProvider(gn, eph, nav, revision=PIN)
    observations = [
        SimpleNamespace(t=t, sat=[1], P=np.array([[2.4e7]]), S=np.array([[35]]))
        for t in (10799, 10800, 10801)
    ]
    windows = [
        {
            "id": "window_0000",
            "pool": "development",
            "source_indices": [0, 1, 2],
            "start_gps_s": 10799,
            "end_gps_s": 10801,
        }
    ]
    return template, observations, windows


def plan_fixture():
    _, _, windows = fixture()
    sources = {
        "gnss/provider.py": impact.LEGACY_PROVIDER_SHA256,
        **{k: "shared" for k in impact.SHARED_SOURCES},
    }
    plan = {
        "stage": "plan",
        "truth_used_for_selection": False,
        "input_sha256": {"observations": "obs", "navigation": "nav"},
        "source_sha256": sources,
        "selected": windows,
        "split_gps_s": 20000,
        "policy": {"split_guard_s": 30, "window_epochs": 3},
    }
    batch = {
        "plan_sha256": "plan",
        "reserved_evaluated": False,
        "input_sha256": deepcopy(plan["input_sha256"]),
        "source_sha256": deepcopy(sources),
    }
    return plan, batch, deepcopy(sources)


def test_exact_historical_provider_detects_transition_and_canonical_invariance():
    template, obs, windows = fixture()
    legacy = impact.legacy_provider_class(ROOT)
    summaries, details = impact.compare(template, legacy, obs, windows, np.array([6378137, 0, 0]))
    assert len(summaries) == len(impact.SCENARIOS)
    assert {s["scenario"] for s in summaries} == set(impact.SCENARIOS)
    assert any(s["legacy_revisit"]["selection_changed"] > 0 for s in summaries)
    assert any(s["legacy_vs_canonical"]["max_position_delta_m"] == 100 for s in summaries)
    assert any(s["legacy_vs_canonical"]["max_velocity_delta_mps"] == 10 for s in summaries)
    for s, group in zip(summaries, details, strict=True):
        assert len(group["calls"]) == 6
        assert s["legacy_vs_canonical"]["satellite_comparisons"] == 6
        assert s["canonical_revisit"]["satellite_comparisons"] == 3
        assert all(s["canonical_revisit"][k] == 0 for k in impact.FLAGS)
    np.testing.assert_array_equal(template.nav.eph_index, np.zeros(200))
    assert impact.compare(template, legacy, obs, windows, np.array([6378137, 0, 0])) == (
        summaries,
        details,
    )


def test_missing_codes_and_ephemerides_remain_in_comparison():
    template, observations, windows = fixture()
    for o in observations:
        o.sat = [1, 2, 3]
        o.P = np.array([[2.4e7], [0], [2.4e7]])
        o.S = np.array([[35], [0], [30]])
    legacy = impact.legacy_provider_class(ROOT)
    summaries, details = impact.compare(template, legacy, observations, windows, [6378137, 0, 0])
    assert all(
        s["epochs"] == 3 and s["legacy_vs_canonical"]["satellite_comparisons"] == 18
        for s in summaries
    )
    for group in details:
        for row in group["calls"]:
            for model in ("legacy", "canonical"):
                assert row[model]["G02"]["reason"] == "missing_code"
                assert row[model]["G03"]["reason"] == "missing_ephemeris"
                assert row[model]["G03"]["state_ecef_m_mps"] is None


def test_cross_window_scenario_preserves_legacy_history_without_contaminating_others():
    template, obs, _ = fixture()
    observations = [obs[0], obs[2]]
    windows = [{"id": "late", "source_indices": [1]}, {"id": "early", "source_indices": [0]}]
    summaries, _ = impact.compare(
        template, impact.legacy_provider_class(ROOT), observations, windows, [6378137, 0, 0]
    )
    assert all(
        s["legacy_vs_canonical"]["selection_changed"] == 0
        for s in summaries
        if s["scenario"] != "plan_order_repeat"
    )
    cross = next(
        s for s in summaries if s["window"] == "early" and s["scenario"] == "plan_order_repeat"
    )
    assert cross["legacy_vs_canonical"]["selection_changed"] == 2
    assert cross["legacy_vs_canonical"]["max_position_delta_m"] == 100
    assert all(s["canonical_revisit"]["selection_changed"] == 0 for s in summaries)


def test_snapshot_coverage_and_component_invalidity_are_not_silent_agreement():
    template, obs, _ = fixture()
    legacy = impact.legacy_provider_class(ROOT)
    with pytest.raises(ValueError, match="coverage"):
        impact.difference({"G01": {}}, {})
    with pytest.raises(ValueError, match="every selected epoch"):
        impact.probe(template, legacy, obs, [6378137, 0, 0], [0, 1], [0, 0])
    template.eph.satpos = lambda t, e: (np.full(6, np.nan), 0, 0)
    p = impact.make_provider(template, GpsProvider)
    with pytest.raises(ValueError, match="Invalid component state"):
        impact.snapshot(p, obs[0], [6378137, 0, 0])


def test_plan_requires_original_bindings_and_only_supported_source_difference():
    plan, batch, sources = plan_fixture()
    assert (
        impact.verify_plan(plan, batch, "plan", plan["input_sha256"], sources) == plan["selected"]
    )
    for field, value in (("plan_sha256", "wrong"), ("reserved_evaluated", True)):
        with pytest.raises(ValueError, match="provenance"):
            impact.verify_plan(plan, {**batch, field: value}, "plan", plan["input_sha256"], sources)
    with pytest.raises(ValueError, match="hashes"):
        impact.verify_plan(plan, batch, "plan", {"observations": "changed"}, sources)
    with pytest.raises(ValueError, match="Shared loader"):
        impact.verify_plan(
            plan, batch, "plan", plan["input_sha256"], {**sources, "gnss/load.py": "changed"}
        )
    plan["source_sha256"]["gnss/provider.py"] = "unknown"
    batch["source_sha256"]["gnss/provider.py"] = "unknown"
    with pytest.raises(ValueError, match="Unknown historical"):
        impact.verify_plan(plan, batch, "plan", plan["input_sha256"], sources)


@pytest.mark.parametrize("change", ["reserved", "duplicate", "overlap", "negative", "gap", "time"])
def test_bad_selection_is_refused(change):
    plan, batch, sources = plan_fixture()
    w = plan["selected"][0]
    if change == "reserved":
        w["pool"] = "reserved"
    elif change == "duplicate":
        plan["selected"].append(deepcopy(w))
    elif change == "overlap":
        plan["selected"].append({**w, "id": "other"})
    elif change == "negative":
        w["source_indices"] = [-1, 0, 1]
    elif change == "gap":
        w["source_indices"] = [0, 2, 3]
    else:
        w["end_gps_s"] += 0.5
    with pytest.raises(ValueError, match="frozen window"):
        impact.verify_plan(plan, batch, "plan", plan["input_sha256"], sources)


def test_historical_source_is_never_executed_without_exact_fingerprint(monkeypatch):
    monkeypatch.setattr(
        impact.subprocess, "check_output", lambda *a, **k: b"raise Exception('executed')"
    )
    with pytest.raises(ValueError, match="fingerprint"):
        impact.legacy_provider_class(ROOT)


def cli_fixture(tmp_path, monkeypatch):
    template, observations, _ = fixture()
    workflow, raw = tmp_path / "workflow", tmp_path / "raw"
    obs_path, nav_path = raw / "observations", raw / "navigation"
    raw.mkdir()
    obs_path.write_text("disposable observation bytes")
    nav_path.write_text("disposable navigation bytes")
    plan, batch, _ = plan_fixture()
    shared = impact.source_hashes()
    plan["source_sha256"].update({k: shared[k] for k in impact.SHARED_SOURCES})
    batch["source_sha256"] = deepcopy(plan["source_sha256"])
    plan["input_sha256"] = {
        "observations": impact.sha(obs_path),
        "navigation": impact.sha(nav_path),
    }
    batch["input_sha256"] = deepcopy(plan["input_sha256"])
    plan_path, batch_path = workflow / "plan/plan.json", workflow / "batch/batch.json"
    plan_path.parent.mkdir(parents=True)
    batch_path.parent.mkdir(parents=True)
    plan_path.write_text(json.dumps(plan))
    batch["plan_sha256"] = impact.sha(plan_path)
    batch_path.write_text(json.dumps(batch))

    def load(*args, max_epochs):
        assert max_epochs in (2, 3)
        return template, SimpleNamespace(pos=[6378137, 0, 0], obslist=observations)

    monkeypatch.setattr(impact, "load_gps", load)
    output = tmp_path / "output"
    argv = [
        "selection_impact",
        "--workflow",
        str(workflow),
        "--observations",
        str(obs_path),
        "--navigation",
        str(nav_path),
        "--component",
        str(tmp_path / "component"),
        "--output",
        str(output),
    ]
    return argv, output, observations


@pytest.mark.parametrize("smoke", [False, True])
def test_cli_coverage_smoke_status_and_bound_detail(tmp_path, monkeypatch, smoke):
    argv, output, _ = cli_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr("sys.argv", argv + (["--smoke"] if smoke else []))
    impact.main()
    result = json.loads((output / "review.json").read_text())
    assert result["complete"] is (not smoke)
    assert result["inspected_epochs"] == (2 if smoke else 3)
    assert result["frozen_epochs"] == 3
    assert result["calls_sha256"] == impact.sha(output / "calls.json")
    assert result["canonical_invariants_pass"]
    assert result["truth_used"] is result["fusion_run"] is result["position_fit"] is False
    before = (output / "review.json").read_bytes()
    with pytest.raises(FileExistsError):
        impact.main()
    assert before == (output / "review.json").read_bytes()


def test_time_mismatch_preserves_failure_without_claiming_complete(tmp_path, monkeypatch):
    argv, output, observations = cli_fixture(tmp_path, monkeypatch)
    observations[0].t += 0.1
    monkeypatch.setattr("sys.argv", argv)
    with pytest.raises(ValueError, match="index/time"):
        impact.main()
    assert (output / "failure.json").exists()
    assert not (output / "review.json").exists()


def test_canonical_invariant_failure_is_reported_and_never_complete(tmp_path, monkeypatch):
    argv, output, _ = cli_fixture(tmp_path, monkeypatch)
    flags = {k: 0 for k in impact.FLAGS}
    flags["selection_changed"] = 1
    monkeypatch.setattr(impact, "compare", lambda *a: ([{"canonical_revisit": flags}], []))
    monkeypatch.setattr("sys.argv", argv)
    with pytest.raises(ValueError, match="Canonical provider changed"):
        impact.main()
    result = json.loads((output / "review.json").read_text())
    assert result["complete"] is result["canonical_invariants_pass"] is False
    assert (output / "failure.json").exists()


def test_output_alias_is_refused_before_reading_the_workflow(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    obs = raw / "obs"
    obs.write_text("immutable")
    monkeypatch.setattr(
        "sys.argv",
        [
            "selection_impact",
            "--workflow",
            str(tmp_path / "missing"),
            "--component",
            str(tmp_path / "component"),
            "--observations",
            str(obs),
            "--navigation",
            str(raw / "nav"),
            "--output",
            str(obs),
        ],
    )
    with pytest.raises(ValueError, match="Output overlaps"):
        impact.main()
    assert obs.read_text() == "immutable"
