"""Medium runner for the uncertainty-model comparison (status step 2): protocol mechanics."""

import io
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import yaml

from gnss_imu_fgo import uncertainty_comparison as uc
from gnss_imu_fgo.full_sequence import parse_vce_args

REPO = Path(__file__).resolve().parents[1]
PROTOCOL = uc.DEFAULT_PROTOCOL


def maps_from(values, sats=("G01", "E02", "C03")):
    return [{s: float(v) for s, v in zip(sats, row, strict=True)} for row in values]


# --- runner options ---------------------------------------------------------------------


def test_vce_arguments_bare_or_named():
    assert parse_vce_args(None) == ([], False)
    assert parse_vce_args(["a.json"]) == ([(None, Path("a.json"))], False)
    items, named = parse_vce_args(["primary=a.json", "r10=b.json"])
    assert named and items == [("primary", Path("a.json")), ("r10", Path("b.json"))]
    for bad, match in (
        (["a.json", "b.json"], "need names"),
        (["primary=a.json", "b.json"], "either one bare"),
        (["primary=a.json", "primary=b.json"], "unique"),
        (["Primary=a.json"], "must match"),
    ):
        with pytest.raises(ValueError, match=match):
            parse_vce_args(bad)


# --- protocol and matched settings -------------------------------------------------------


def test_declared_protocol_pins_the_frozen_specs_and_matches_settings():
    protocol = uc.load_protocol(REPO, PROTOCOL)
    assert protocol["vce_specs"]["primary"]["sha256"].startswith("04bc8969")  # D52 amendment
    assert protocol["vce_specs"]["r10"]["sha256"].startswith("5a16536d")
    for name in ("primary", "r10"):  # D52 changed max_iterations only
        spec = json.loads((REPO / protocol["vce_specs"][name]["path"]).read_text())
        assert spec["max_iterations"] == 1000 and spec["tolerance"] == 1e-6
    cells = protocol["cells"]
    assert {c for c, i in cells.items() if i["role"] == "primary"} == {
        "U-L2",
        "U-C",
        "G-L2",
        "G-C",
        "A-L2",
        "A-C",
    }
    assert cells["A-L2-norm"]["map"] == "primary_normalized"  # normalized: primary only (D50)
    assert {cells[c]["map"] for c in ("A-L2-r10", "A-C-r10")} == {"r10"}
    configs = {c: yaml.safe_load((REPO / i["config"]).read_text()) for c, i in cells.items()}
    report = uc.check_matched_settings(configs, protocol["matched_settings"]["may_differ"])
    assert set(report["code_loss"]) == {"U-C", "G-C", "A-C", "A-C-norm", "A-C-r10", "A-C-ustart"}
    assert {tuple(v) for v in report["code_loss"].values()} == {("cauchy", 2.3849)}  # D49 E
    assert protocol["start_validation"]["median_abs_log_ratio_below"] == 0.1  # D49 F
    assert protocol["start_validation"]["p95_abs_log_ratio_below"] == 0.32


def test_matched_settings_reject_any_other_difference():
    protocol = uc.load_protocol(REPO, PROTOCOL)
    may = protocol["matched_settings"]["may_differ"]
    base = yaml.safe_load((REPO / protocol["cells"]["U-L2"]["config"]).read_text())
    changed = json.loads(json.dumps(base))
    changed["doppler_sigma_mps"] = 2.0
    with pytest.raises(ValueError, match="doppler_sigma_mps"):
        uc.check_matched_settings({"U-L2": base, "X": changed}, may)
    loss_a = {**base, "code_loss": {"type": "cauchy", "k": 2.3849, "source": "s"}}
    loss_b = {**base, "code_loss": {"type": "cauchy", "k": 3.0, "source": "s"}}
    with pytest.raises(ValueError, match="losses differ"):
        uc.check_matched_settings({"a": loss_a, "b": loss_b}, may)
    text = json.loads(json.dumps(base))
    text["assumptions"]["code"] = "another description"
    assert uc.check_matched_settings({"U-L2": base, "X": text}, may)["matched"]


def test_changed_frozen_spec_is_refused(tmp_path):
    protocol = json.loads((REPO / PROTOCOL).read_text())
    spec = tmp_path / "spec.json"
    spec.write_text("{}")
    protocol["vce_specs"]["primary"]["path"] = str(spec)
    (tmp_path / "p.json").write_text(json.dumps(protocol))
    with pytest.raises(ValueError, match="changed"):
        uc.load_protocol(tmp_path, Path("p.json"))


# --- maps ---------------------------------------------------------------------------------


def test_normalization_keeps_shape_and_sets_the_geometric_mean():
    rng = np.random.default_rng(3)
    native = maps_from(np.exp(rng.normal(5.5, 1.2, (50, 3))))
    scaled, report = uc.normalize_map(native, 100.0, 0.04)
    assert report["geometric_mean_after_m2"] == pytest.approx(100.0, rel=1e-12)
    assert uc.geometric_mean(scaled) == pytest.approx(100.0, rel=1e-12)
    ratio = uc.flat(scaled) / uc.flat(native)
    np.testing.assert_allclose(ratio, report["constant"], rtol=1e-13)  # one constant
    assert report["constant"] == pytest.approx(100.0 / report["geometric_mean_before_m2"])
    assert [set(r) for r in scaled] == [set(r) for r in native]
    small, rep = uc.normalize_map(maps_from([[1e-4, 1.0, 1e4]]), 1.0, 0.04)
    assert rep["rows_below_floor"] == 1 and min(uc.flat(small)) < 0.04  # counted, not clipped
    for bad in ([], [{"G01": -1.0}], [{"G01": float("nan")}]):
        with pytest.raises(ValueError):
            uc.normalize_map(bad, 100.0, 0.04)


def test_map_comparison_statistics_and_support():
    a = maps_from([[1.0, 2.0, 4.0], [8.0, 16.0, 32.0]])
    b = [{s: v * np.exp(0.05) for s, v in row.items()} for row in a]
    stats = uc.compare_maps(a, b)
    assert stats["code_rows"] == 6
    assert stats["median_abs_log_ratio"] == pytest.approx(0.05)
    assert stats["p95_abs_log_ratio"] == pytest.approx(0.05)
    assert stats["fraction_beyond_1_5x"] == 0.0
    with pytest.raises(ValueError, match="support differs"):
        uc.compare_maps(a, [a[0], {"G01": 1.0}])
    with pytest.raises(ValueError, match="epochs"):
        uc.compare_maps(a, a[:1])


def test_start_validation_reading_uses_strict_declared_bounds():
    declared = {"median_abs_log_ratio_below": 0.1, "p95_abs_log_ratio_below": 0.32}

    def verdict(m, p):
        return uc.start_verdict({"median_abs_log_ratio": m, "p95_abs_log_ratio": p}, declared)

    assert verdict(0.0999, 0.3199) == "start_independent"
    assert verdict(0.1, 0.1) == "dependence_disclosed"
    assert verdict(0.01, 0.32) == "dependence_disclosed"


# --- reuse compatibility ------------------------------------------------------------------


IDENTITY = {
    "max_position_difference_m": 1e-6,
    "max_relative_final_cost_difference": 1e-9,
    "iterations_equal": True,
}


def graph(shift=0.0, iterations=12, cost=1234.5):
    epochs = [{"antenna_ecef_m": [-2.4e6 + i + shift, 5.38e6, 2.4e6]} for i in range(5)]
    return {"epochs": epochs, "iterations": iterations, "final_cost": cost}


def test_graph_identity_tolerances():
    assert uc.graph_identity(graph(), graph(), IDENTITY)["passed"]
    assert uc.graph_identity(graph(5e-7), graph(), IDENTITY)["passed"]
    for new, why in (
        (graph(2e-6), "positions"),
        (graph(iterations=13), "iteration"),
        (graph(cost=1234.5 * (1 + 1e-8)), "final cost"),
    ):
        report = uc.graph_identity(new, graph(), IDENTITY)
        assert not report["passed"] and why in " ".join(report["failures"])
    short = {**graph(), "epochs": graph()["epochs"][:4]}
    assert not uc.graph_identity(short, graph(), IDENTITY)["passed"]


def good_summary():
    return {
        "status": "optimized",
        "classification": "diagnostic_only",
        "working_tree_clean": True,
        "code_revision": "abc",
        "config_sha256": "c",
        "input_sha256": {"imu": "i"},
        "component_revision": "pin",
        "environment": {"gtsam": "4.3.0", "numpy": "2.5.3"},
        "epochs": 786,
        "rtklib_file": "x.pos",
    }


EXPECTED = {
    "config_sha256": "c",
    "input_sha256": {"imu": "i"},
    "component_revision": "pin",
    "versions": {"gtsam": "4.3.0", "numpy": "2.5.3"},
    "epochs": 786,
}


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"status": "failed"}, "status"),
        ({"classification": "smoke_truth_free"}, "classification"),
        ({"working_tree_clean": False}, "clean"),
        ({"code_revision": "unavailable"}, "revision"),
        ({"config_sha256": "other"}, "config_sha256"),
        ({"input_sha256": {"imu": "other"}}, "input_sha256"),
        ({"component_revision": "other"}, "component_revision"),
        ({"environment": {"gtsam": "4.2.0", "numpy": "2.5.3"}}, "gtsam"),
        ({"epochs": 120}, "epochs"),
        ({"code_variances_file": {}}, "options"),
        ({"vce_files": {}}, "options"),
    ],
)
def test_reuse_metadata_detects_each_incompatibility(change, why):
    assert uc.metadata_failures(good_summary(), EXPECTED) == []
    failures = uc.metadata_failures({**good_summary(), **change}, EXPECTED)
    assert failures and why in " ".join(failures)


def commit(repo, name, text):
    (repo / name).parent.mkdir(parents=True, exist_ok=True)
    (repo / name).write_text(text)
    subprocess.run(["git", "-C", repo, "add", "."], check=True)
    subprocess.run(
        ["git", "-C", repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", name],
        check=True,
    )
    return uc.git(repo, "rev-parse", "HEAD")


def test_code_review_lists_unreviewed_solve_path_commits(tmp_path):
    subprocess.run(["git", "init", "-q", tmp_path], check=True)
    old = commit(tmp_path, "src/a.py", "1")
    docs = commit(tmp_path, "docs/x.md", "doc")  # not on the solve path
    reviewed = commit(tmp_path, "src/a.py", "2")
    unreviewed = commit(tmp_path, "src/b.py", "3")
    base = unreviewed
    later = commit(tmp_path, "src/c.py", "4")
    reuse = {
        "review_base_commit": base,
        "solve_path": ["src"],
        "reviewed_commits": {reviewed[:7]: "formatting only"},
    }
    report = uc.code_review(tmp_path, old, reuse, later)
    assert report["commits_to_base"] == [unreviewed, reviewed]
    assert report["unreviewed"] == [unreviewed] and not report["passed"]
    assert report["after_base_identity_only"] == [later]
    assert docs not in report["commits_to_base"]
    reuse["reviewed_commits"][unreviewed[:7]] = "option-gated"
    assert uc.code_review(tmp_path, old, reuse, later)["passed"]
    with pytest.raises(ValueError, match="ancestor"):
        uc.code_review(tmp_path, later, reuse, later)


# --- roots: non-overwriting, commands, truth-free steps ------------------------------------


def plan_args(tmp_path, **kw):
    values = {
        "repo": str(REPO),
        "protocol": PROTOCOL,
        "raw": str(tmp_path / "raw"),
        "component": str(tmp_path / "rtklib"),
        "rtklib": None,
        "max_epochs": 60,
        "output_root": tmp_path / "out",
        "tag": None,
        "allow_dirty": True,
    }
    values.update(kw)
    return SimpleNamespace(**values)


def test_plan_writes_a_manifest_once_and_builds_declared_commands(tmp_path):
    root = uc.plan(plan_args(tmp_path))
    manifest = json.loads((root / "manifest.json").read_text())
    assert manifest["commit"] == uc.git(REPO, "rev-parse", "HEAD")
    assert manifest["classification"] == "smoke_truth_free"
    assert manifest["matched_settings"]["matched"]
    assert root.name.endswith("-smoke60")
    with pytest.raises(FileExistsError):
        uc.plan(plan_args(tmp_path))
    assert uc.plan(plan_args(tmp_path, tag="second")).name.endswith("-smoke60-second")
    with pytest.raises(FileExistsError):
        uc.write_new(root / "manifest.json", {})

    r = uc.Root(root)
    s = r.protocol["stage1"]
    cmd = r.command(REPO / s["config"], root / "G-L2", vce=s["vce"])
    assert cmd[cmd.index("--max-epochs") + 1] == "60"
    vce = [cmd[i + 1] for i, a in enumerate(cmd) if a == "--vce"]
    assert [v.split("=")[0] for v in vce] == ["primary", "r10"]
    assert vce[0].endswith("configs/vce_primary.json")
    (root / "G-L2").mkdir()
    with pytest.raises(SystemExit, match="not overwritten"):
        r.run("stage1", cmd, root / "G-L2")


def fake_stage1(root, maps, converged=True):
    """Maps as the reestimate step writes them (stage1_vce/, D52)."""
    out = root / uc.STAGE1_VCE
    out.mkdir()
    hashes = {}
    for name, m in maps.items():
        path = out / f"vce_code_variances_{name}.json"
        path.write_text(json.dumps(m))
        hashes[name] = uc.sha(path)
    vce = {name: {"converged": converged} for name in maps}
    (out / "summary.json").write_text(
        json.dumps({"vce_map_sha256": hashes, "vce": vce, "linearization_sha256": "x"})
    )


def guard_truth(monkeypatch):
    """Fail if anything opens a ground-truth file (the steps below must be truth-free)."""
    real = io.open

    def guarded(file, *a, **k):
        if "ground_truth" in str(file) or "GT_raw" in str(file):
            raise AssertionError(f"truth opened: {file}")
        return real(file, *a, **k)

    monkeypatch.setattr(io, "open", guarded)
    monkeypatch.setattr("builtins.open", guarded)


def test_normalize_and_start_validation_steps_are_truth_free_and_non_overwriting(
    tmp_path, monkeypatch
):
    root = uc.plan(plan_args(tmp_path))
    rng = np.random.default_rng(0)
    native = maps_from(np.exp(rng.normal(5.5, 1.0, (30, 3))))
    fake_stage1(root, {"primary": native, "r10": native})
    guard_truth(monkeypatch)
    assert uc.normalize(SimpleNamespace(root=root)) == 0
    report = json.loads((root / "maps" / "primary_normalized.report.json").read_text())
    assert report["geometric_mean_after_m2"] == pytest.approx(100.0)
    r = uc.Root(root)
    assert r.verified_map("primary_normalized").name == "primary_normalized.json"
    with pytest.raises(FileExistsError):
        uc.normalize(SimpleNamespace(root=root))

    relin = root / "start_validation" / "uniform_relin"
    relin.mkdir(parents=True)
    near = [{s: v * np.exp(0.01) for s, v in row.items()} for row in native]
    (relin / "vce_code_variances_primary.json").write_text(json.dumps(near))
    (relin / "summary.json").write_text(
        json.dumps(
            {
                "vce_map_sha256": {"primary": uc.sha(relin / "vce_code_variances_primary.json")},
                "vce": {"primary": {"converged": True}},
            }
        )
    )
    assert uc.validate_start(SimpleNamespace(root=root, part="compare")) == 0
    result = json.loads((root / "start_validation" / "result.json").read_text())
    assert result["verdict"] == "start_independent" and "Smoke" in result["note"]
    assert result["statistics"]["median_abs_log_ratio"] == pytest.approx(0.01)
    with pytest.raises(FileExistsError):
        uc.validate_start(SimpleNamespace(root=root, part="compare"))
    # A tampered map is refused rather than silently used.
    (root / uc.STAGE1_VCE / "vce_code_variances_r10.json").write_text("[]")
    with pytest.raises(SystemExit, match="changed"):
        r.verified_map("r10")
    log = [json.loads(line)["step"] for line in (root / "runs.jsonl").read_text().splitlines()]
    assert log[:2] == ["plan", "normalize"] and log[-1] == "validate-start compare"


def test_final_refuses_undeclared_cells_and_the_stage1_cell(tmp_path):
    root = uc.plan(plan_args(tmp_path))
    with pytest.raises(SystemExit, match="Unknown cell"):
        uc.final(SimpleNamespace(root=root, cells=["A-X"]))
    with pytest.raises(SystemExit, match="stage1"):
        uc.final(SimpleNamespace(root=root, cells=["G-L2"]))
    with pytest.raises(SystemExit, match="Solver check not evaluated"):
        uc.final(SimpleNamespace(root=root, cells=["A-L2"]))  # gated before any map is used


def test_check_reuse_requires_identity_metadata_and_review(tmp_path, monkeypatch):
    from importlib.metadata import version

    from gnss_imu_fgo.gnss.provider import PIN

    real_load = uc.load_protocol
    head = uc.git(REPO, "rev-parse", "HEAD")

    def protocol_with(reference, shift):
        def load(repo, path):
            protocol = real_load(repo, path)
            protocol["reuse"]["review_base_commit"] = head  # nothing to review in this test
            protocol["cells"]["G-L2"]["identity_reference"] = str(reference)
            for cell in ("U-L2", "U-C", "G-C"):
                old = tmp_path / f"old_{cell}"
                old.mkdir(exist_ok=True)
                config = yaml.safe_load((REPO / protocol["cells"][cell]["config"]).read_text())
                summary = {
                    **good_summary(),
                    "code_revision": head,
                    "config_sha256": uc.sha(REPO / protocol["cells"][cell]["config"]),
                    "input_sha256": config["expected_input_sha256"],
                    "component_revision": PIN,
                    "environment": {"gtsam": version("gtsam"), "numpy": version("numpy")},
                    "epochs": 5,
                }
                if cell == "G-C" and shift == "dirty":
                    summary["working_tree_clean"] = False
                (old / "summary.json").write_text(json.dumps(summary))
                protocol["cells"][cell]["reuse"] = str(old)
            return protocol

        return load

    reference = tmp_path / "old_gogps"
    reference.mkdir()
    (reference / "graph.json").write_text(json.dumps(graph()))
    for tag, new_graph, shift, expected in (
        ("same", graph(), None, {"U-L2": "reuse", "U-C": "reuse", "G-C": "reuse"}),
        ("dirty", graph(), "dirty", {"U-L2": "reuse", "U-C": "reuse", "G-C": "rerun"}),
        ("moved", graph(1e-3), None, {"U-L2": "rerun", "U-C": "rerun", "G-C": "rerun"}),
    ):
        monkeypatch.setattr(uc, "load_protocol", protocol_with(reference, shift))
        root = uc.plan(plan_args(tmp_path, max_epochs=None, tag=tag))
        (root / "G-L2").mkdir()
        (root / "G-L2" / "graph.json").write_text(json.dumps(new_graph))
        (root / "G-L2" / "summary.json").write_text(json.dumps({"epochs": 5}))
        assert uc.check_reuse(SimpleNamespace(root=root)) == 0
        report = json.loads(next(root.glob("reuse_check_*.json")).read_text())
        assert {c: v["decision"] for c, v in report["cells"].items()} == expected
        assert report["identities"]["G-L2"]["passed"] == (tag != "moved")
        for item in report["cells"].values():
            assert ("rerun" in item) == (item["decision"] == "rerun")


def fake_stage1_from_linearization(root, converged_override=None):
    """Stage-1 outputs from a synthetic linear system, then the reestimate step (D52)."""
    from gnss_imu_fgo.estimation.vce import save_linearization
    from gnss_imu_fgo.estimation.vce_synthetic import problem, standard_constellation

    sats = standard_constellation(60, [4.0, 9.0, 25.0, 100.0, 400.0, 900.0])
    a, b, tags, code, s0 = problem(sats, 60, rng=np.random.default_rng(1))
    stage1 = root / "G-L2"
    stage1.mkdir()
    fingerprint = save_linearization(stage1 / "vce_linearization.npz", a, b, tags, code, s0, 60)
    summary = {
        "status": "optimized",
        "vce_linearization_sha256": fingerprint,
        "vce_linearization_file_sha256": uc.sha(stage1 / "vce_linearization.npz"),
    }
    (stage1 / "summary.json").write_text(json.dumps(summary))
    if converged_override is None:
        for spec in ("primary", "r10"):  # one per call, as the owner runs them in parallel
            assert uc.reestimate(SimpleNamespace(root=root, spec=spec)) == 0
    else:
        assert uc.reestimate(SimpleNamespace(root=root, spec=None)) == 0
        out = root / uc.STAGE1_VCE
        done = json.loads((out / "summary.json").read_text())
        for report in done["vce"].values():
            report["converged"] = converged_override
        (out / "summary.json").chmod(0o644)
        (out / "summary.json").write_text(json.dumps(done))  # test-only tampering
    return json.loads((root / uc.STAGE1_VCE / "summary.json").read_text())


def run_solver_check(root):
    for spec in ("primary", "r10"):
        for variant in ("frozen", "forstner"):
            args = SimpleNamespace(root=root, part="run", spec=spec, variant=variant)
            assert uc.solver_check(args) == 0
    assert uc.solver_check(SimpleNamespace(root=root, part="evaluate")) == 0
    return json.loads((root / "solver_check" / "result.json").read_text())


def test_solver_check_runs_on_the_saved_linearization_and_gates_the_a_cells(tmp_path):
    root = uc.plan(plan_args(tmp_path))
    with pytest.raises(SystemExit, match="Solver check not evaluated"):
        uc.Root(root).require_solver_check("primary")
    results = fake_stage1_from_linearization(root)
    result = run_solver_check(root)
    for spec in ("primary", "r10"):
        item = result["specs"][spec]
        assert item["passed"], item
        assert item["criteria"]["frozen_does_not_converge"] is None  # smoke: not applicable
        assert item["agreement"]["max_abs_log_ratio"] < 1e-4  # same fixed point, other route
        assert item["forstner"]["converged"]
        report = json.loads((root / "solver_check" / f"{spec}_frozen.report.json").read_text())
        assert report["solver"] == "frozen D49 solver"
        assert report["linearization_sha256"] == results["linearization_sha256"]
    assert "Smoke" in result["note"]
    r = uc.Root(root)
    r.require_solver_check("primary")
    r.require_solver_check(r.spec_of_map("primary_normalized"))
    with pytest.raises(SystemExit, match="not overwritten"):
        uc.solver_check(SimpleNamespace(root=root, part="run", spec="r10", variant="frozen"))
    with pytest.raises(FileExistsError):
        uc.solver_check(SimpleNamespace(root=root, part="evaluate"))


def test_non_converged_maps_are_refused_and_fail_the_solver_check(tmp_path):
    root = uc.plan(plan_args(tmp_path))
    fake_stage1_from_linearization(root, converged_override=False)
    r = uc.Root(root)
    with pytest.raises(SystemExit, match="not a converged"):
        r.verified_map("primary")
    with pytest.raises(SystemExit, match="not a converged"):
        uc.normalize(SimpleNamespace(root=root))
    result = run_solver_check(root)
    assert not result["specs"]["primary"]["passed"]
    assert result["specs"]["primary"]["criteria"]["repaired_converged"] is False
    with pytest.raises(SystemExit, match="failed the solver check"):
        r.require_solver_check("primary")
    with pytest.raises(SystemExit, match="failed the solver check"):
        uc.final(SimpleNamespace(root=root, cells=["A-L2-r10"]))


def test_solver_check_refuses_a_changed_linearization(tmp_path):
    root = uc.plan(plan_args(tmp_path))
    fake_stage1_from_linearization(root)
    path = root / "G-L2" / "vce_linearization.npz"
    path.write_bytes(path.read_bytes() + b"x")
    with pytest.raises(SystemExit, match="missing or changed"):
        uc.solver_check(SimpleNamespace(root=root, part="run", spec="primary", variant="frozen"))


def test_reestimate_writes_converged_maps_once_and_records_the_spec(tmp_path):
    root = uc.plan(plan_args(tmp_path))
    summary = fake_stage1_from_linearization(root)
    assert summary["vce_converged"] == {"primary": True, "r10": True}
    protocol = uc.load_protocol(REPO, PROTOCOL)
    for name in ("primary", "r10"):
        report = summary["vce"][name]
        assert report["spec_sha256"] == protocol["vce_specs"][name]["sha256"]
        assert report["spec"]["max_iterations"] == 1000  # D52
        assert report["linearization_sha256"] == summary["linearization_sha256"]
    assert uc.Root(root).verified_map("primary").parent.name == uc.STAGE1_VCE
    with pytest.raises(SystemExit, match="not overwritten"):
        uc.reestimate(SimpleNamespace(root=root, spec="primary"))


def test_frozen_variant_keeps_the_d49_cap():
    from gnss_imu_fgo.full_sequence import load_vce_spec

    protocol = uc.load_protocol(REPO, PROTOCOL)
    spec, _ = load_vce_spec(REPO / protocol["vce_specs"]["primary"]["path"])
    frozen = uc.solver_variant(spec, "frozen", protocol["solver_check"]["frozen_max_iterations"])
    assert (frozen.max_iterations, frozen.safeguard) == (100, False)
    forstner = uc.solver_variant(spec, "forstner")
    assert (forstner.max_iterations, forstner.scoring_switch) == (1000, None)


DATA_DIRS = {
    # As in a real root: data directories without a solve summary (6 Nov carry failure).
    "stage1_vce": ("summary.json", {"vce_converged": {"primary": True, "r10": True}}),
    "maps": ("primary_normalized.report.json", {"map_sha256": "x"}),
    "solver_check": ("result.json", {"specs": {}}),
}


def make_source_root(tmp_path, tag, *, revision=None, vce_converged=True, stage1_ok=True):
    source = uc.plan(plan_args(tmp_path, tag=tag))
    head = uc.git(REPO, "rev-parse", "HEAD")
    for item in uc.load_protocol(REPO, PROTOCOL)["carry"]["items"]:
        path = source / item
        if item.endswith(".json"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"item": item}))
            continue
        path.mkdir(parents=True)
        if item in DATA_DIRS:
            name, content = DATA_DIRS[item]
            if item == uc.STAGE1_VCE and not stage1_ok:
                content = {"vce_converged": {"primary": True, "r10": False}}
            (path / name).write_text(json.dumps(content))
            continue
        summary = {
            "status": "optimized",
            "working_tree_clean": True,
            "code_revision": revision or head,
        }
        if item.startswith("start_validation"):
            summary["vce"] = {"primary": {"converged": vce_converged}}
        (path / "summary.json").write_text(json.dumps(summary))
        (path / "graph.json").write_text(json.dumps({"item": item}))
    return source


def test_carry_copies_declared_items_with_hashes_and_refuses_otherwise(tmp_path):
    source = make_source_root(tmp_path, "src")
    target = uc.plan(plan_args(tmp_path, tag="dst"))
    assert uc.carry(SimpleNamespace(root=target, source=source)) == 0
    report = json.loads((target / "carry.json").read_text())
    assert report["failures"] == [] and report["changed_solve_path_files"] == []
    for files in report["items"].values():
        for rel, digest in files.items():
            assert uc.sha(target / rel) == digest == uc.sha(source / rel)
    with pytest.raises(SystemExit, match="not overwritten"):
        uc.carry(SimpleNamespace(root=target, source=source))
    for tag, kwargs, why in (
        ("rev", {"revision": "0" * 40}, "not the root commit"),
        ("conv", {"vce_converged": False}, "not converged"),
        ("stage1", {"stage1_ok": False}, "maps not all converged"),
    ):
        bad = make_source_root(tmp_path, f"src-{tag}", **kwargs)
        dst = uc.plan(plan_args(tmp_path, tag=f"dst-{tag}"))
        with pytest.raises(SystemExit, match=why):
            uc.carry(SimpleNamespace(root=dst, source=bad))
        assert not (dst / "G-L2").exists()  # nothing copied on refusal
    other = uc.plan(plan_args(tmp_path, tag="dst-epochs", max_epochs=30))
    with pytest.raises(SystemExit, match="max_epochs"):
        uc.carry(SimpleNamespace(root=other, source=source))


# --- D53: start-sensitivity cells, chained carry, frozen scoring declaration ---------------


def test_d53_declares_the_ustart_cells_scoring_and_primary_contrasts():
    protocol = uc.load_protocol(REPO, PROTOCOL)
    cells, start = protocol["cells"], protocol["start_sensitivity"]
    assert {cells[c]["map"] for c in ("A-L2-ustart", "A-C-ustart")} == {start["name"]}
    assert start["map"] == "start_validation/uniform_relin/vce_code_variances_primary.json"
    assert start["spec"] == "primary"
    scoring = protocol["scoring"]
    assert scoring["primary"] == {
        "P1": ["A-L2", "G-L2"],
        "P2": ["A-C", "G-C"],
        "P3": ["U-C", "U-L2"],
        "P4": ["G-C", "G-L2"],
        "P5": ["A-C", "A-L2"],
    }
    assert scoring["start_reading"] == {"P1": "S1", "P2": "S2"}
    assert scoring["exploratory"]["S1"] == ["A-L2-ustart", "G-L2"]
    assert (scoring["blocks_s"], scoring["draws"], scoring["seed"]) == ([30, 60], 4000, 0)
    assert scoring["cross_check_tolerance_m"] == 0.1
    declared = {
        c for pair in [*scoring["primary"].values(), *scoring["exploratory"].values()] for c in pair
    }
    assert declared <= set(cells)  # every contrast uses declared cells only


def fake_uniform_relin(root, maps, converged=True, with_result=True):
    relin = root / "start_validation" / "uniform_relin"
    relin.mkdir(parents=True)
    (relin / "vce_code_variances_primary.json").write_text(json.dumps(maps))
    (relin / "summary.json").write_text(
        json.dumps(
            {
                "vce_map_sha256": {"primary": uc.sha(relin / "vce_code_variances_primary.json")},
                "vce": {"primary": {"converged": converged}},
            }
        )
    )
    if with_result:
        (root / "start_validation" / "result.json").write_text(json.dumps({"verdict": "x"}))


def test_ustart_map_is_verified_and_gated_like_the_a_cells(tmp_path):
    native = maps_from(np.full((5, 3), 30.0))
    for tag, kwargs, why in (
        ("noresult", {"with_result": False}, "D49 F reading first"),
        ("noconv", {"converged": False}, "not a converged"),
    ):
        root = uc.plan(plan_args(tmp_path, tag=tag))
        fake_uniform_relin(root, native, **kwargs)
        with pytest.raises(SystemExit, match=why):
            uc.Root(root).verified_map("uniform_relin")
    root = uc.plan(plan_args(tmp_path, tag="ok"))
    fake_uniform_relin(root, native)
    r = uc.Root(root)
    assert r.verified_map("uniform_relin").parent.name == "uniform_relin"
    assert r.spec_of_map("uniform_relin") == "primary"
    with pytest.raises(SystemExit, match="Solver check not evaluated"):
        uc.final(SimpleNamespace(root=root, cells=["A-L2-ustart"]))
    (root / "start_validation" / "uniform_relin" / "vce_code_variances_primary.json").write_text(
        "[]"
    )
    with pytest.raises(SystemExit, match="changed"):
        r.verified_map("uniform_relin")


def test_carry_accepts_a_recorded_earlier_run_commit_and_refuses_an_unknown_one(tmp_path):
    try:
        earlier = uc.git(REPO, "rev-parse", "HEAD~1")
    except subprocess.CalledProcessError:
        pytest.skip("shallow clone without a parent commit")
    changed = uc.git(REPO, "diff", "--name-only", earlier, "HEAD", "--", "src", "config").split()
    rule = uc.load_protocol(REPO, PROTOCOL)["carry"]
    if any(c not in rule["may_change"] for c in changed):
        pytest.skip("parent commit differs in solve-path files")
    for tag, revision, recorded, why in (
        ("chain", earlier, True, None),
        ("unrecorded", earlier, False, "not the root commit or a recorded carry"),
        ("unknown", "1" * 40, True, "not an ancestor"),
    ):
        source = make_source_root(tmp_path, f"src-{tag}")
        summary = json.loads((source / "U-L2" / "summary.json").read_text())
        (source / "U-L2" / "summary.json").write_text(
            json.dumps({**summary, "code_revision": revision})
        )
        if recorded:
            (source / "carry.json").write_text(
                json.dumps({"source_commit": revision, "items": {"U-L2": {}}})
            )
        target = uc.plan(plan_args(tmp_path, tag=f"dst-{tag}"))
        if why is None:
            assert uc.carry(SimpleNamespace(root=target, source=source)) == 0
            report = json.loads((target / "carry.json").read_text())
            assert report["earlier_run_commits"] == {"U-L2": earlier}
        else:
            with pytest.raises(SystemExit, match=why):
                uc.carry(SimpleNamespace(root=target, source=source))


def test_score_refuses_smoke_roots_and_undeclared_truth_files(tmp_path):
    smoke = uc.plan(plan_args(tmp_path, tag="smoke"))
    args = SimpleNamespace(root=smoke, truth=tmp_path / "t.txt", truth_sd=tmp_path / "s.txt")
    with pytest.raises(SystemExit, match="smoke"):
        uc.score(args)
    full = uc.plan(plan_args(tmp_path, tag="full", max_epochs=None))
    (tmp_path / "t.txt").write_text("not the truth")
    (tmp_path / "s.txt").write_text("not the export")
    args = SimpleNamespace(root=full, truth=tmp_path / "t.txt", truth_sd=tmp_path / "s.txt")
    with pytest.raises(SystemExit, match="Truth file is not the declared one"):
        uc.score(args)
    assert not (full / "scores").exists()


def test_score_cell_validity_accepts_this_root_and_its_carry_only(tmp_path):
    root = uc.plan(plan_args(tmp_path, tag="cells", max_epochs=None))
    r = uc.Root(root)
    head = r.manifest["commit"]
    (root / "carry.json").write_text(
        json.dumps(
            {
                "source_commit": "a" * 40,
                "items": {"U-L2": {}, "A-L2": {}},
                "earlier_run_commits": {"U-L2": "b" * 40},
            }
        )
    )
    ok = {"status": "optimized", "working_tree_clean": True, "raw_files_unchanged": True}
    item = r.protocol["cells"]["U-L2"]
    assert uc.cell_problems(r, "U-L2", item, {**ok, "code_revision": head}) == []
    assert uc.cell_problems(r, "U-L2", item, {**ok, "code_revision": "b" * 40}) == []
    assert uc.cell_problems(r, "U-C", item, {**ok, "code_revision": "b" * 40})  # not carried
    bad = uc.cell_problems(
        r, "U-L2", item, {**ok, "status": "iteration_limit", "code_revision": head}
    )
    assert bad == ["status 'iteration_limit'"]
    native = maps_from(np.full((5, 3), 30.0))
    fake_stage1(root, {"primary": native, "r10": native})
    a_item = r.protocol["cells"]["A-L2"]
    good_map = {"sha256": uc.sha(r.verified_map("primary"))}
    a_ok = {**ok, "code_revision": head, "code_variances_file": good_map}
    assert uc.cell_problems(r, "A-L2", a_item, a_ok) == []
    wrong = {**a_ok, "code_variances_file": {"sha256": "0" * 64}}
    assert uc.cell_problems(r, "A-L2", a_item, wrong) == [
        "variance map differs from the verified map"
    ]


# --- D54: dominant-track ablation ------------------------------------------------------------

ABL_SATS = ("C27", "G21", "E02", "G01")


def test_ablate_map_replaces_only_the_named_satellites():
    vce = maps_from([[0.3, 1.8, 500.0, 70.0]] * 4, ABL_SATS)
    gogps = maps_from([[27.0, 38.0, 90.0, 110.0]] * 4, ABL_SATS)
    out, report = uc.ablate_map(vce, gogps, ["C27", "G21"])
    assert [row["C27"] for row in out] == [27.0] * 4 and out[0]["G21"] == 38.0
    assert out[0]["E02"] == 500.0 and out[0]["G01"] == 70.0  # untouched
    assert report["rows_replaced"] == {"C27": 4, "G21": 4}
    assert report["weight_share_before"] > 0.9 > report["weight_share_after"]
    with pytest.raises(ValueError, match="support differs"):
        uc.ablate_map(vce, maps_from([[1, 1, 1]] * 4, ("C27", "G21", "E02")), ["C27"])
    with pytest.raises(ValueError, match="without rows"):
        uc.ablate_map(vce, gogps, ["C99"])


def test_ablate_step_is_truth_free_verified_and_gated(tmp_path, monkeypatch):
    root = uc.plan(plan_args(tmp_path, tag="ablate"))
    native = maps_from([[0.3, 1.8, 500.0, 70.0]] * 5, ABL_SATS)
    fake_stage1(root, {"primary": native, "r10": native})
    stage1 = root / "G-L2"
    stage1.mkdir()
    gogps = maps_from([[27.0, 38.0, 90.0, 110.0]] * 5, ABL_SATS)
    (stage1 / "graph.json").write_text(json.dumps({"code_variances_m2": gogps}))
    (stage1 / "summary.json").write_text(
        json.dumps({"graph_sha256": uc.sha(stage1 / "graph.json")})
    )
    guard_truth(monkeypatch)
    assert uc.ablate(SimpleNamespace(root=root)) == 0
    r = uc.Root(root)
    path = r.verified_map("primary_ablate")
    assert json.loads(path.read_text())[0]["C27"] == 27.0
    assert r.spec_of_map("primary_ablate") == "primary"
    with pytest.raises(FileExistsError):
        uc.ablate(SimpleNamespace(root=root))  # never overwritten
    with pytest.raises(SystemExit, match="Solver check not evaluated"):
        uc.final(SimpleNamespace(root=root, cells=["A-L2-ablate"]))
    (stage1 / "graph.json").write_text(json.dumps({"code_variances_m2": native}))
    other = uc.plan(plan_args(tmp_path, tag="ablate-changed"))
    fake_stage1(other, {"primary": native, "r10": native})
    (other / "G-L2").mkdir()
    (other / "G-L2" / "graph.json").write_text(json.dumps({"code_variances_m2": gogps}))
    (other / "G-L2" / "summary.json").write_text(json.dumps({"graph_sha256": "0" * 64}))
    with pytest.raises(SystemExit, match="Stage-1 graph changed"):
        uc.ablate(SimpleNamespace(root=other))


def test_carry_follows_a_two_level_chain_of_recorded_commits(tmp_path):
    try:
        earlier = uc.git(REPO, "rev-parse", "HEAD~1")
    except subprocess.CalledProcessError:
        pytest.skip("shallow clone without a parent commit")
    rule = uc.load_protocol(REPO, PROTOCOL)["carry"]
    changed = uc.git(REPO, "diff", "--name-only", earlier, "HEAD", "--", "src", "config").split()
    if any(c not in rule["may_change"] for c in changed):
        pytest.skip("parent commit differs in solve-path files")
    source = make_source_root(tmp_path, "src-chain2")
    summary = json.loads((source / "U-L2" / "summary.json").read_text())
    (source / "U-L2" / "summary.json").write_text(json.dumps({**summary, "code_revision": earlier}))
    # The source carried U-L2 from an intermediate root, which had carried it from `earlier`.
    (source / "carry.json").write_text(
        json.dumps(
            {
                "source_commit": "c" * 40,
                "items": {"U-L2": {}},
                "earlier_run_commits": {"U-L2": earlier},
            }
        )
    )
    target = uc.plan(plan_args(tmp_path, tag="dst-chain2"))
    assert uc.carry(SimpleNamespace(root=target, source=source)) == 0
    assert json.loads((target / "carry.json").read_text())["earlier_run_commits"] == {
        "U-L2": earlier
    }
