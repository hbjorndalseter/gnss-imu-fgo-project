"""Runner for the uncertainty-model comparison (sprint 03 Gates 2-3).

Runs the declared cells of a protocol (Medium: experiments/uncertainty_model_comparison/
protocol_medium.json; Deep: protocol_deep.json, D56) with
the FROZEN VCE specs (D44, D46-D50) through the existing full-sequence runner:

- stage 1: goGPS + quadratic WLS solve with --vce for the primary (r = 20) and the r = 10
  sensitivity spec, both on ONE linearization of the same graph (D48); its trajectory is G-L2;
- the normalized diagnostic: the primary map times one constant to a geometric mean of the
  configured code_variance_m2 (100 m2) over all code rows (D50);
- final L2 and Cauchy solves with each fixed map (A cells, D42);
- a compatibility check before reusing the Stage C uniform/goGPS outputs;
- the one-off uniform-start validation with its pre-declared reading (D49 F), run by the owner.

Every run gets a fresh output directory under one protocol root; nothing is overwritten and
every step is appended to runs.jsonl. Apart from the `score` step, this module never reads
ground truth: maps, the normalization and the start validation use only VCE outputs. The final
solves score truth after optimization exactly as every earlier full-sequence run (unless
--max-epochs is set). `score` (D53) is the frozen evaluation of all cells and refuses smoke
roots; the D53 start-sensitivity cells (A-L2-ustart, A-C-ustart) use the converged map of the
D49 F uniform-relinearized run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import numpy as np
import yaml

DEFAULT_PROTOCOL = Path("experiments/uncertainty_model_comparison/protocol_medium.json")
RESULTS = Path("results/full_sequence/uncertainty_model_comparison/medium")  # protocol default
STAGE1_CELL = "G-L2"
STAGE1_VCE = "stage1_vce"  # A-cell maps, re-estimated on the saved stage-1 system (D52)
OPTION_KEYS = ("code_variances_file", "vce_file", "vce_files", "sandwich_file", "max_epochs")


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(repo, *args) -> str:
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_new(path: Path, data) -> None:
    """Write JSON to a path that must not exist yet (never overwrite evidence)."""
    with Path(path).open("x") as handle:
        handle.write(json.dumps(data, indent=2, allow_nan=False) + "\n")


def append_record(root: Path, record: dict) -> None:
    with (root / "runs.jsonl").open("a") as handle:
        handle.write(json.dumps({"time": utc_now(), **record}, allow_nan=False) + "\n")


def reject_constant(name):
    raise ValueError(f"Non-finite value {name} in JSON")


def load_json(path):
    return json.loads(Path(path).read_text(), parse_constant=reject_constant)


# --- protocol and matched settings -------------------------------------------------------


def load_protocol(repo: Path, path: Path) -> dict:
    """Protocol declaration; the pinned VCE spec hashes must match the files (frozen, D50)."""
    protocol = load_json(repo / path)
    for name, spec in protocol["vce_specs"].items():
        actual = sha(repo / spec["path"])
        if actual != spec["sha256"]:
            raise ValueError(f"Frozen VCE spec {name} changed: {actual} != {spec['sha256']}")
    cells = protocol["cells"]
    maps = {None, *protocol["vce_specs"], protocol["normalized"]["name"]}
    if "start_sensitivity" in protocol:  # D53 G2-5
        maps.add(protocol["start_sensitivity"]["name"])
    if "ablation" in protocol:  # D54
        maps.add(protocol["ablation"]["name"])
    for cell, item in cells.items():
        if item["map"] not in maps:
            raise ValueError(f"Cell {cell} uses an undeclared map {item['map']!r}")
    if not cells[protocol["stage1"]["cell"]].get("stage1"):
        raise ValueError("The stage-1 cell must be marked stage1")
    from gnss_imu_fgo.full_sequence import DATASETS

    if protocol["dataset"] not in DATASETS:
        raise ValueError(f"Protocol dataset {protocol['dataset']!r} is not a declared layout")
    return protocol


def held_out(protocol: dict) -> bool:
    from gnss_imu_fgo.full_sequence import DATASETS

    return bool(DATASETS[protocol["dataset"]]["held_out"])


def frozen(protocol: dict) -> bool:
    """The owner's freeze record (D56 G1); Medium protocols carry none and are not held out."""
    freeze = protocol.get("freeze") or {}
    return freeze.get("status") == "frozen" and bool(freeze.get("decision"))


def require(protocol: dict, key: str, step: str):
    if key not in protocol:
        raise SystemExit(f"{step} is not declared in protocol {protocol['protocol']}")
    return protocol[key]


def strip_differences(config: dict, may_differ) -> dict:
    out = json.loads(json.dumps(config))
    for key in may_differ:
        parts = key.split(".")
        node = out
        for part in parts[:-1]:
            node = node.get(part, {})
        node.pop(parts[-1], None)
    return out


def check_matched_settings(configs: dict[str, dict], may_differ) -> dict:
    """All cells must match except the declared keys; every Cauchy cell has the same k."""
    names = list(configs)
    reference = strip_differences(configs[names[0]], may_differ)
    for name in names[1:]:
        other = strip_differences(configs[name], may_differ)
        if other != reference:
            keys = sorted(
                k for k in set(reference) | set(other) if reference.get(k) != other.get(k)
            )
            raise ValueError(f"Cell {name} differs from {names[0]} in {keys}")
    losses = {
        name: (c["code_loss"]["type"], float(c["code_loss"]["k"]))
        for name, c in configs.items()
        if c.get("code_loss")
    }
    if len(set(losses.values())) > 1:
        raise ValueError(f"Robust losses differ between cells: {losses}")
    return {
        "cells": names,
        "may_differ": list(may_differ),
        "code_loss": {name: list(v) for name, v in losses.items()},
        "l2_cells": [n for n in names if n not in losses],
        "matched": True,
    }


# --- maps: normalization and comparison ---------------------------------------------------


def flat(maps) -> np.ndarray:
    return np.array([v for row in maps for v in row.values()], dtype=float)


def check_maps(maps) -> None:
    if not isinstance(maps, list) or not all(isinstance(r, dict) for r in maps):
        raise ValueError("A map is a list of satellite -> variance objects per epoch")
    values = flat(maps)
    if values.size == 0 or not np.all(np.isfinite(values) & (values > 0)):
        raise ValueError("Map variances must be positive and finite, and at least one is needed")


def geometric_mean(maps) -> float:
    return float(np.exp(np.mean(np.log(flat(maps)))))


def normalize_map(maps, target_m2: float, floor_m2: float):
    """Same shape, level rescaled: every variance times c = target / geometric mean (D50).

    No clipping: values below the native floor are only counted (one constant, as declared).
    """
    check_maps(maps)
    if not (np.isfinite(target_m2) and target_m2 > 0):
        raise ValueError("Positive target variance required")
    before = geometric_mean(maps)
    constant = target_m2 / before
    scaled = [{sat: v * constant for sat, v in row.items()} for row in maps]
    values = flat(scaled)
    report = {
        "constant": constant,
        "target_geometric_mean_m2": target_m2,
        "geometric_mean_before_m2": before,
        "geometric_mean_after_m2": geometric_mean(scaled),
        "code_rows": int(values.size),
        "floor_m2": floor_m2,
        "rows_below_floor": int(np.sum(values < floor_m2)),
        "sigma_m_percentiles_5_50_95": np.percentile(np.sqrt(values), [5, 50, 95]).tolist(),
        "label": "relative-weight diagnostic, not calibrated variance (D50)",
    }
    return scaled, report


def compare_maps(maps_a, maps_b) -> dict:
    """|log(a/b)| over all code rows; the two maps must have exactly the same support."""
    check_maps(maps_a)
    check_maps(maps_b)
    if len(maps_a) != len(maps_b):
        raise ValueError(f"Maps cover {len(maps_a)} and {len(maps_b)} epochs")
    ratios = []
    for t, (a, b) in enumerate(zip(maps_a, maps_b, strict=True)):
        if set(a) != set(b):
            raise ValueError(f"Map support differs at epoch {t}: {sorted(set(a) ^ set(b))}")
        ratios.extend(abs(np.log(a[s] / b[s])) for s in sorted(a))
    ratios = np.asarray(ratios)
    return {
        "code_rows": int(ratios.size),
        "median_abs_log_ratio": float(np.median(ratios)),
        "p95_abs_log_ratio": float(np.percentile(ratios, 95)),
        "max_abs_log_ratio": float(np.max(ratios)),
        "fraction_beyond_1_5x": float(np.mean(ratios > np.log(1.5))),
    }


def ablate_map(maps, replacement, satellites):
    """D54: every row of `satellites` takes the replacement map's variance; nothing else moves."""
    check_maps(maps)
    check_maps(replacement)
    if len(maps) != len(replacement):
        raise ValueError(f"Maps cover {len(maps)} and {len(replacement)} epochs")
    out, rows = [], dict.fromkeys(satellites, 0)

    def share(rows_, sats):
        total = 0.0
        for row in rows_:
            if row:
                weight = sum(1 / v for v in row.values())
                total += sum(1 / row[s] for s in sats if s in row) / weight
        return total / max(1, sum(1 for row in rows_ if row))

    for t, (row, other) in enumerate(zip(maps, replacement, strict=True)):
        if set(row) != set(other):
            raise ValueError(f"Map support differs at epoch {t}: {sorted(set(row) ^ set(other))}")
        new = dict(row)
        for sat in satellites:
            if sat in new:
                new[sat] = other[sat]
                rows[sat] += 1
        out.append(new)
    if not all(rows.values()):
        raise ValueError(f"Satellite without rows: {[s for s, n in rows.items() if not n]}")
    report = {
        "satellites": list(satellites),
        "rows_replaced": rows,
        "weight_share_before": share(maps, satellites),
        "weight_share_after": share(out, satellites),
        "geometric_mean_before_m2": geometric_mean(maps),
        "geometric_mean_after_m2": geometric_mean(out),
        "label": "diagnostic map (D54), not a method variant",
    }
    return out, report


def start_verdict(stats: dict, declared: dict) -> str:
    """Pre-declared reading of the uniform-start validation (D49 F), strict inequalities."""
    independent = (
        stats["median_abs_log_ratio"] < declared["median_abs_log_ratio_below"]
        and stats["p95_abs_log_ratio"] < declared["p95_abs_log_ratio_below"]
    )
    return "start_independent" if independent else "dependence_disclosed"


# --- reuse compatibility ---------------------------------------------------------------------


def graph_identity(new_graph: dict, old_graph: dict, declared: dict) -> dict:
    """Reproduction check of a full-drive batch solve (positions, iterations, final cost)."""
    new_pos = np.array([e["antenna_ecef_m"] for e in new_graph["epochs"]], dtype=float)
    old_pos = np.array([e["antenna_ecef_m"] for e in old_graph["epochs"]], dtype=float)
    report = {
        "epochs": [len(new_pos), len(old_pos)],
        "iterations": [new_graph["iterations"], old_graph["iterations"]],
        "final_cost": [new_graph["final_cost"], old_graph["final_cost"]],
    }
    failures = []
    if new_pos.shape != old_pos.shape:
        failures.append("different epoch count")
    else:
        diff = float(np.max(np.linalg.norm(new_pos - old_pos, axis=1)))
        report["max_position_difference_m"] = diff
        if not diff <= declared["max_position_difference_m"]:
            failures.append(f"positions differ by {diff:.3g} m")
    if declared.get("iterations_equal") and new_graph["iterations"] != old_graph["iterations"]:
        failures.append("iteration counts differ")
    relative = abs(new_graph["final_cost"] - old_graph["final_cost"]) / max(
        abs(old_graph["final_cost"]), 1e-300
    )
    report["relative_final_cost_difference"] = relative
    if not relative <= declared["max_relative_final_cost_difference"]:
        failures.append(f"final cost differs by {relative:.3g} (relative)")
    report.update(passed=not failures, failures=failures)
    return report


def metadata_failures(summary: dict, expected: dict) -> list[str]:
    """Why an old summary is not the same run definition as the current cell (empty = ok)."""
    failures = []
    if summary.get("status") != "optimized":
        failures.append(f"status {summary.get('status')!r}")
    if summary.get("classification") != "diagnostic_only":
        failures.append(f"classification {summary.get('classification')!r} (smoke or other)")
    if summary.get("working_tree_clean") is not True:
        failures.append("not recorded from a clean working tree")
    if summary.get("code_revision") in (None, "unavailable"):
        failures.append("code revision unavailable")
    for key in ("config_sha256", "input_sha256", "component_revision"):
        if summary.get(key) != expected[key]:
            failures.append(f"{key} differs")
    for package in expected["versions"]:
        if summary.get("environment", {}).get(package) != expected["versions"][package]:
            failures.append(f"{package} version differs")
    if expected.get("epochs") is not None and summary.get("epochs") != expected["epochs"]:
        failures.append(f"epochs {summary.get('epochs')} != {expected['epochs']}")
    used = [k for k in OPTION_KEYS if k in summary]
    if used:
        failures.append(f"run used options {used}")
    return failures


def solve_path_commits(repo, since: str, until: str, paths) -> list[str]:
    if subprocess.run(
        ["git", "-C", str(repo), "merge-base", "--is-ancestor", since, until],
        capture_output=True,
        check=False,
    ).returncode:
        raise ValueError(f"{since} is not an ancestor of {until}")
    out = git(repo, "log", "--format=%H", f"{since}..{until}", "--", *paths)
    return out.split() if out else []


def code_review(repo, revision: str, reuse: dict, head: str) -> dict:
    base = reuse["review_base_commit"]
    commits = solve_path_commits(repo, revision, base, reuse["solve_path"])
    reviewed = reuse["reviewed_commits"]
    unreviewed = [c for c in commits if not any(c.startswith(r) for r in reviewed)]
    after = solve_path_commits(repo, base, head, reuse["solve_path"]) if base != head else []
    return {
        "since": revision,
        "review_base_commit": base,
        "commits_to_base": commits,
        "unreviewed": unreviewed,
        "after_base_identity_only": after,
        "passed": not unreviewed,
    }


# --- runner -------------------------------------------------------------------------------


class Root:
    """One protocol root: manifest.json (written once), runs.jsonl (append-only), run dirs."""

    def __init__(self, path: Path):
        self.path = Path(path).resolve()
        self.manifest = load_json(self.path / "manifest.json")
        self.repo = Path(self.manifest["repository"])
        self.protocol = load_protocol(self.repo, Path(self.manifest["protocol_file"]))
        self.smoke = self.manifest["max_epochs"] is not None

    def check_revision(self) -> None:
        """Every step runs at the planned commit with the planned protocol file."""
        head = git(self.repo, "rev-parse", "HEAD")
        if head != self.manifest["commit"]:
            raise SystemExit(f"HEAD {head} is not the planned commit {self.manifest['commit']}")
        if sha(self.repo / self.manifest["protocol_file"]) != self.manifest["protocol_sha256"]:
            raise SystemExit("Protocol file changed since planning")
        dirty = git(self.repo, "status", "--porcelain", "--untracked-files=no")
        if dirty and not self.manifest["allow_dirty"]:
            raise SystemExit("Working tree has uncommitted changes; commit them first")

    def start_map(self, name: str):
        """The D53 start-sensitivity map declaration, if `name` is that map."""
        declared = self.protocol.get("start_sensitivity")
        return declared if declared and name == declared["name"] else None

    def derived(self, name: str) -> bool:
        """Maps derived from the primary map and written to maps/ (D50 normalized, D54 ablation)."""
        names = {self.protocol["normalized"]["name"]}
        if "ablation" in self.protocol:
            names.add(self.protocol["ablation"]["name"])
        return name in names

    def map_path(self, name: str) -> Path:
        if self.derived(name):
            return self.path / "maps" / f"{name}.json"
        if self.start_map(name):
            return self.path / self.start_map(name)["map"]
        return self.path / STAGE1_VCE / f"vce_code_variances_{name}.json"

    def verified_map(self, name: str) -> Path:
        """Map file whose hash matches the one recorded when it was written."""
        path = self.map_path(name)
        start = self.start_map(name)
        if self.derived(name):
            record = self.path / "maps" / f"{name}.report.json"
        elif start:
            if not (self.path / start["requires"]).exists():
                raise SystemExit(f"Map {name} needs the D49 F reading first: {start['requires']}")
            record = self.path / start["record"]
        else:
            record = self.path / STAGE1_VCE / "summary.json"
        key = start["spec"] if start else name
        if not record.exists():
            raise SystemExit(f"Map {name} missing or changed: {record} not written yet")
        recorded = load_json(record)
        recorded = (
            recorded["map_sha256"]
            if "map_sha256" in recorded
            else recorded.get("vce_map_sha256", {}).get(key)
        )
        if not path.exists() or sha(path) != recorded:
            raise SystemExit(f"Map {name} missing or changed: {path}")
        converged = (
            load_json(record).get("source_converged")
            if self.derived(name)
            else load_json(record).get("vce", {}).get(key, {}).get("converged")
        )
        if converged is not True:
            raise SystemExit(f"Map {name} is not a converged VCE estimate; refused (D49 C, D51)")
        return path

    def spec_of_map(self, name: str) -> str:
        normalized = self.protocol["normalized"]
        if self.start_map(name):
            return self.start_map(name)["spec"]
        if "ablation" in self.protocol and name == self.protocol["ablation"]["name"]:
            return self.protocol["ablation"]["from"]
        return normalized["from"] if name == normalized["name"] else name

    def require_solver_check(self, spec: str) -> None:
        """A cells run only if their spec passed the D51 solver check."""
        result = self.path / "solver_check" / "result.json"
        if not result.exists():
            raise SystemExit("Solver check not evaluated yet (solver-check run/evaluate, D51)")
        verdict = load_json(result)["specs"].get(spec, {})
        if verdict.get("passed") is not True:
            raise SystemExit(f"Spec {spec} failed the solver check; its A cells are failed (D51)")

    def command(
        self, config, output, *, code_variances=None, case=None, vce=(), save_linearization=False
    ):
        m = self.manifest
        cmd = [sys.executable, "-m", "gnss_imu_fgo.full_sequence", "--config", str(config)]
        cmd += ["--raw", m["raw"], "--component", m["component"], "--output", str(output)]
        if m["rtklib"]:
            cmd += ["--rtklib", m["rtklib"]]
        if code_variances is not None:
            cmd += ["--code-variances", str(code_variances), "--case", case]
        for name in vce:
            cmd += ["--vce", f"{name}={self.repo / self.protocol['vce_specs'][name]['path']}"]
        if save_linearization:
            cmd += ["--save-linearization"]
        if m["max_epochs"] is not None:
            cmd += ["--max-epochs", str(m["max_epochs"])]
        elif held_out(self.protocol):
            # A held-out dataset reads truth only under the committed freeze record (D56 G1).
            cmd += ["--protocol", str(self.repo / m["protocol_file"])]
        return cmd

    def run(self, step: str, cmd, output: Path) -> int:
        if output.exists():
            raise SystemExit(f"Output exists, not overwritten: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)
        log = output.parent / f"{output.name}.log"
        print(f"[{step}] {' '.join(cmd)}", flush=True)
        started = time.perf_counter()
        with log.open("x") as handle:
            code = subprocess.run(
                cmd, cwd=self.repo, stdout=handle, stderr=subprocess.STDOUT, check=False
            )
        record = {
            "step": step,
            "output": str(output.relative_to(self.path)),
            "command": cmd,
            "returncode": code.returncode,
            "runtime_s": time.perf_counter() - started,
            "commit": self.manifest["commit"],
        }
        append_record(self.path, record)
        print(f"[{step}] {'done' if code.returncode == 0 else 'FAILED'}; log {log}", flush=True)
        return code.returncode


def plan(args) -> Path:
    repo = Path(args.repo).resolve()
    protocol = load_protocol(repo, args.protocol)
    if held_out(protocol) and args.max_epochs is None and not frozen(protocol):
        raise SystemExit(
            f"{protocol['dataset']} is held out and {args.protocol} is not frozen: only "
            "truth-free --max-epochs roots until the owner's freeze decision (D56 G1)"
        )
    commit = git(repo, "rev-parse", "HEAD")
    dirty = bool(git(repo, "status", "--porcelain", "--untracked-files=no"))
    if dirty and not args.allow_dirty:
        raise SystemExit("Working tree has uncommitted changes; commit them first")
    configs, config_hashes = {}, {}
    for cell, item in protocol["cells"].items():
        configs[cell] = yaml.safe_load((repo / item["config"]).read_text())
        config_hashes[cell] = sha(repo / item["config"])
    matched = check_matched_settings(configs, protocol["matched_settings"]["may_differ"])
    name = f"{protocol['protocol']}-{commit[:7]}"
    if args.max_epochs is not None:
        name += f"-smoke{args.max_epochs}"
    if args.tag:
        name += f"-{args.tag}"
    results = args.output_root or Path(protocol.get("results_dir", RESULTS))
    root = (repo / results / name).resolve()
    root.mkdir(parents=True, exist_ok=False)
    rtklib = str(Path(args.rtklib).resolve()) if args.rtklib else None
    manifest = {
        "protocol": protocol["protocol"],
        "protocol_file": str(args.protocol),
        "protocol_sha256": sha(repo / args.protocol),
        "repository": str(repo),
        "commit": commit,
        "working_tree_clean": not dirty,
        "allow_dirty": bool(args.allow_dirty),
        "created": utc_now(),
        "raw": str(Path(args.raw).resolve()),
        "component": str(Path(args.component).resolve()),
        "rtklib": rtklib,
        "rtklib_sha256": sha(rtklib) if rtklib else None,
        "max_epochs": args.max_epochs,
        "classification": "smoke_truth_free"
        if args.max_epochs is not None
        else ("held_out_frozen_evaluation" if held_out(protocol) else "medium_development"),
        "dataset": protocol["dataset"],
        "freeze": protocol.get("freeze"),
        "vce_specs": protocol["vce_specs"],
        "cells": {
            cell: {**item, "config_sha256": config_hashes[cell]}
            for cell, item in protocol["cells"].items()
        },
        "matched_settings": matched,
        "environment": {
            "python": sys.version.split()[0],
            "gtsam": version("gtsam"),
            "numpy": version("numpy"),
        },
    }
    write_new(root / "manifest.json", manifest)
    append_record(root, {"step": "plan", "commit": commit})
    print(root)
    return root


def stage1(args) -> int:
    root = Root(args.root)
    root.check_revision()
    s = root.protocol["stage1"]
    cmd = root.command(
        root.repo / s["config"], root.path / STAGE1_CELL, vce=s["vce"], save_linearization=True
    )
    return root.run("stage1", cmd, root.path / STAGE1_CELL)


def normalize(args) -> int:
    root = Root(args.root)
    root.check_revision()
    spec = root.protocol["normalized"]
    source = root.verified_map(spec["from"])
    config = yaml.safe_load((root.repo / root.protocol["cells"]["U-L2"]["config"]).read_text())
    floor = load_json(root.repo / root.protocol["vce_specs"][spec["from"]]["path"])["floor_m2"]
    scaled, report = normalize_map(
        load_json(source), float(config["settings"]["code_variance_m2"]), float(floor)
    )
    out = root.path / "maps"
    out.mkdir(exist_ok=True)
    target = out / f"{spec['name']}.json"
    with target.open("x") as handle:
        handle.write(json.dumps(scaled, allow_nan=False) + "\n")
    report.update(
        source_converged=True,  # verified_map refuses a non-converged source
        source_map=str(source.relative_to(root.path)),
        source_map_sha256=sha(source),
        map_sha256=sha(target),
        commit=root.manifest["commit"],
        source=spec["source"],
    )
    write_new(out / f"{spec['name']}.report.json", report)
    append_record(root.path, {"step": "normalize", "output": f"maps/{spec['name']}.json"})
    print(
        json.dumps(
            {k: report[k] for k in ("constant", "geometric_mean_after_m2", "rows_below_floor")}
        )
    )
    return 0


def ablate(args) -> int:
    """D54: the dominant-track ablation map (truth-free)."""
    root = Root(args.root)
    root.check_revision()
    spec = require(root.protocol, "ablation", "ablate")
    source = root.verified_map(spec["from"])
    stage1 = root.path / root.protocol["stage1"]["cell"]
    summary = load_json(stage1 / "summary.json")
    if sha(stage1 / "graph.json") != summary.get("graph_sha256"):
        raise SystemExit(f"Stage-1 graph changed: {stage1 / 'graph.json'}")
    gogps = load_json(stage1 / "graph.json").get("code_variances_m2")
    if not gogps:
        raise SystemExit("Stage-1 graph holds no goGPS variance map")
    ablated, report = ablate_map(load_json(source), gogps, spec["satellites"])
    out = root.path / "maps"
    out.mkdir(exist_ok=True)
    target = out / f"{spec['name']}.json"
    with target.open("x") as handle:
        handle.write(json.dumps(ablated, allow_nan=False) + "\n")
    report.update(
        source_converged=True,  # verified_map refuses a non-converged source
        source_map=str(source.relative_to(root.path)),
        source_map_sha256=sha(source),
        replacement=f"{stage1.name}/graph.json code_variances_m2",
        replacement_graph_sha256=summary["graph_sha256"],
        map_sha256=sha(target),
        commit=root.manifest["commit"],
        source=spec["source"],
    )
    write_new(out / f"{spec['name']}.report.json", report)
    append_record(root.path, {"step": "ablate", "output": f"maps/{spec['name']}.json"})
    keys = ("rows_replaced", "weight_share_before", "weight_share_after")
    print(json.dumps({k: report[k] for k in keys}))
    return 0


def final(args) -> int:
    root = Root(args.root)
    root.check_revision()
    cells = root.protocol["cells"]
    names = args.cells or [c for c, item in cells.items() if item["map"] is not None]
    status = 0
    for cell in names:
        item = cells.get(cell)
        if item is None:
            raise SystemExit(f"Unknown cell {cell}; declared: {sorted(cells)}")
        if item.get("stage1"):
            raise SystemExit(f"{cell} is the stage-1 run; use the stage1 step")
        if item["map"]:
            root.require_solver_check(root.spec_of_map(item["map"]))
        variances = root.verified_map(item["map"]) if item["map"] else None
        cmd = root.command(
            root.repo / item["config"],
            root.path / cell,
            code_variances=variances,
            case=cell if variances else None,
        )
        status |= root.run(f"final {cell}", cmd, root.path / cell)
    return status


def check_reuse(args) -> int:
    root = Root(args.root)
    root.check_revision()
    reuse = root.protocol["reuse"]
    if "identity_reference" not in root.protocol["cells"][STAGE1_CELL]:
        raise SystemExit(f"check-reuse is not declared in protocol {root.protocol['protocol']}")
    head = root.manifest["commit"]
    stage1_dir = root.path / STAGE1_CELL
    new_summary = load_json(stage1_dir / "summary.json")
    from gnss_imu_fgo.gnss.provider import PIN

    versions = {p: version(p) for p in reuse["require_same_versions"]}
    report = {"commit": head, "time": utc_now(), "cells": {}, "identities": {}}
    if root.smoke:
        report["identities"]["G-L2"] = {"passed": None, "note": "not applicable to a smoke run"}
    else:
        ref = root.repo / root.protocol["cells"][STAGE1_CELL]["identity_reference"]
        report["identities"]["G-L2"] = {
            "reference": str(ref),
            **graph_identity(
                load_json(stage1_dir / "graph.json"),
                load_json(ref / "graph.json"),
                reuse["identity"],
            ),
        }
        uniform = root.path / "start_validation" / "uniform_stage1"
        if (uniform / "graph.json").exists():
            ref = root.repo / root.protocol["cells"]["U-L2"]["reuse"]
            report["identities"]["U-L2"] = {
                "reference": str(ref),
                **graph_identity(
                    load_json(uniform / "graph.json"),
                    load_json(ref / "graph.json"),
                    reuse["identity"],
                ),
            }
    identities_ok = all(i["passed"] for i in report["identities"].values())
    for cell, item in root.protocol["cells"].items():
        if "reuse" not in item:
            continue
        old_dir = root.repo / item["reuse"]
        summary = load_json(old_dir / "summary.json")
        config = yaml.safe_load((root.repo / item["config"]).read_text())
        expected = {
            "config_sha256": sha(root.repo / item["config"]),
            "input_sha256": config["expected_input_sha256"],
            "component_revision": PIN,
            "versions": versions,
            "epochs": None if root.smoke else new_summary.get("epochs"),
        }
        failures = metadata_failures(summary, expected)
        try:
            review = code_review(root.repo, summary["code_revision"], reuse, head)
        except (subprocess.CalledProcessError, ValueError, KeyError) as error:
            review = {"passed": False, "error": str(error)}
        reusable = (not failures) and review["passed"] and identities_ok and not root.smoke
        report["cells"][cell] = {
            "reuse_candidate": str(old_dir),
            "metadata_failures": failures,
            "code_review": review,
            "decision": "reuse" if reusable else ("smoke_only" if root.smoke else "rerun"),
        }
        if not reusable and not root.smoke:
            report["cells"][cell]["rerun"] = (
                f"{sys.executable} -m gnss_imu_fgo.uncertainty_comparison final "
                f"--root {root.path} {cell}"
            )
    out = root.path / f"reuse_check_{utc_now().replace(':', '')}.json"
    write_new(out, report)
    append_record(root.path, {"step": "check-reuse", "output": out.name})
    for cell, item in report["cells"].items():
        print(f"{cell}: {item['decision']}")
    print(f"Report: {out}")
    return 0


def validate_start(args) -> int:
    """D49 F: uniform start -> map -> one relinearization -> compare with the goGPS map."""
    root = Root(args.root)
    root.check_revision()
    sv = require(root.protocol, "start_validation", "validate-start")
    base = root.path / "start_validation"
    first, second = base / "uniform_stage1", base / "uniform_relin"
    if args.part == "stage1":
        cmd = root.command(root.repo / sv["uniform_config"], first, vce=[sv["spec"]])
        return root.run("validate-start stage1", cmd, first)
    if args.part == "relin":
        source = first / f"vce_code_variances_{sv['spec']}.json"
        summary = load_json(first / "summary.json")
        if sha(source) != summary["vce_map_sha256"][sv["spec"]]:
            raise SystemExit(f"Uniform-start map changed: {source}")
        if summary["vce"][sv["spec"]]["converged"] is not True:
            raise SystemExit("Uniform-start VCE did not converge; D49 F cannot proceed")
        cmd = root.command(
            root.repo / sv["relinearization_config"],
            second,
            code_variances=source,
            case="uniform_start_relinearized",
            vce=[sv["spec"]],
        )
        return root.run("validate-start relin", cmd, second)
    uniform_map = second / f"vce_code_variances_{sv['spec']}.json"
    summary = load_json(second / "summary.json")
    if sha(uniform_map) != summary["vce_map_sha256"][sv["spec"]]:
        raise SystemExit(f"Relinearized map changed: {uniform_map}")
    if summary["vce"][sv["spec"]]["converged"] is not True:
        raise SystemExit("Relinearized uniform-start VCE did not converge; D49 F reading void")
    gogps_map = root.verified_map(sv["compare_to"])
    stats = compare_maps(load_json(uniform_map), load_json(gogps_map))
    result = {
        "decision": sv["decision"],
        "compared": [
            str(uniform_map.relative_to(root.path)),
            str(gogps_map.relative_to(root.path)),
        ],
        "statistics": stats,
        "declared": {k: sv[k] for k in ("median_abs_log_ratio_below", "p95_abs_log_ratio_below")},
        "verdict": start_verdict(stats, sv),
        "reading": sv["reading"],
        "commit": root.manifest["commit"],
    }
    if root.smoke:
        result["note"] = "Smoke segment: D49 F is defined on full Medium; this is not its reading"
    write_new(base / "result.json", result)
    append_record(root.path, {"step": "validate-start compare", "verdict": result["verdict"]})
    print(json.dumps({"verdict": result["verdict"], **stats}, indent=2))
    return 0


def load_stage1_system(root):
    """The saved stage-1 linear system, checked against the stage-1 summary."""
    from gnss_imu_fgo.estimation.vce import load_linearization

    stage1 = load_json(root.path / STAGE1_CELL / "summary.json")
    path = root.path / root.protocol["solver_check"]["linearization_file"]
    if not path.exists() or sha(path) != stage1.get("vce_linearization_file_sha256"):
        raise SystemExit(f"Saved linearization missing or changed: {path}")
    system = load_linearization(path)
    if system[-1] != stage1["vce_linearization_sha256"]:
        raise SystemExit("Saved linearization is not the stage-1 system")
    return stage1, system


def reestimate(args) -> int:
    """D52: every stage-1 spec on the saved stage-1 system -> stage1_vce/ (the A-cell maps).

    With --spec, one spec per call (to run them in parallel); the summary is written when the
    last one is done. No graph is re-solved and no truth is read.
    """
    from gnss_imu_fgo.estimation.vce import estimate_specs
    from gnss_imu_fgo.full_sequence import load_vce_spec

    root = Root(args.root)
    root.check_revision()
    specs = root.protocol["stage1"]["vce"]
    names = [args.spec] if args.spec else specs
    if any(n not in specs for n in names):
        raise SystemExit(f"--spec must be one of {specs}")
    out = root.path / STAGE1_VCE
    out.mkdir(exist_ok=True)
    _stage1, (a, b, tags, code_rows, sigma0, n_epochs, fingerprint) = load_stage1_system(root)
    for name in names:
        maps_path = out / f"vce_code_variances_{name}.json"
        if maps_path.exists():
            raise SystemExit(f"Exists, not overwritten: {maps_path}")
        spec_path = root.repo / root.protocol["vce_specs"][name]["path"]
        spec, digest = load_vce_spec(spec_path)
        print(f"[reestimate] {name} on {fingerprint[:12]}", flush=True)
        ((maps, report),) = estimate_specs(
            a, b, tags, code_rows, sigma0, n_epochs, {name: spec}, fingerprint
        ).values()
        with maps_path.open("x") as handle:
            handle.write(json.dumps(maps, allow_nan=False) + "\n")
        report.update(spec_sha256=digest, map_sha256=sha(maps_path))
        write_new(out / f"{name}.report.json", report)
        append_record(
            root.path,
            {
                "step": f"reestimate {name}",
                "converged": report["converged"],
                "runtime_s": report["runtime_s"],
            },
        )
        print(
            f"[reestimate] {name}: converged={report['converged']} "
            f"iterations={report['iterations']} {report['runtime_s'] / 60:.1f} min"
        )
    if all((out / f"{n}.report.json").exists() for n in specs):
        reports = {n: load_json(out / f"{n}.report.json") for n in specs}
        summary = {
            "decision": "D52",
            "commit": root.manifest["commit"],
            "linearization_sha256": fingerprint,
            "vce": reports,
            "vce_map_sha256": {n: r["map_sha256"] for n, r in reports.items()},
            "vce_converged": {n: r["converged"] for n, r in reports.items()},
        }
        write_new(out / "summary.json", summary)
        print(json.dumps({"converged": summary["vce_converged"]}))
    return 0


def carry(args) -> int:
    """D52: copy unchanged solves from an earlier root, with hashes and the checks declared."""
    import shutil

    root = Root(args.root)
    root.check_revision()
    rule = require(root.protocol, "carry", "carry")
    source = Path(args.source).resolve()
    src = load_json(source / "manifest.json")
    head = root.manifest["commit"]
    failures = []
    for key in ("raw", "component", "rtklib", "rtklib_sha256", "max_epochs"):
        if src.get(key) != root.manifest.get(key):
            failures.append(f"manifest {key} differs")
    try:
        if subprocess.run(
            ["git", "-C", str(root.repo), "merge-base", "--is-ancestor", src["commit"], head],
            capture_output=True,
            check=False,
        ).returncode:
            failures.append("source commit is not an ancestor of HEAD")
        changed = git(
            root.repo, "diff", "--name-only", src["commit"], head, "--", *rule["solve_paths"]
        ).split()
    except subprocess.CalledProcessError as error:
        changed, failures = [], [*failures, f"git: {error}"]
    unexpected = [c for c in changed if c not in rule["may_change"]]
    if unexpected:
        failures.append(f"solve-path files changed: {unexpected}")
    # D53: a run made at an earlier commit may be carried again if the source root carried it
    # with that commit recorded; the solve paths are then checked from that commit to HEAD.
    earlier = {}
    if (source / "carry.json").exists():
        previous = load_json(source / "carry.json")
        for item in previous.get("items", {}):
            earlier[item] = previous.get("earlier_run_commits", {}).get(
                item, previous["source_commit"]
            )
    revisions = {}
    items = {}
    for item in rule["items"]:
        path = source / item
        if not path.exists():
            failures.append(f"missing {item}")
            continue
        # A solve directory holds graph.json + summary.json; data directories (stage1_vce,
        # maps, solver_check) are carried by hash, and stage1_vce must hold converged maps.
        is_run = path.is_dir() and (path / "graph.json").exists()
        if is_run and not (path / "summary.json").exists():
            failures.append(f"{item}: solve without summary.json")
            is_run = False
        if item == STAGE1_VCE and path.is_dir():
            vce = load_json(path / "summary.json") if (path / "summary.json").exists() else {}
            if not vce.get("vce_converged") or not all(vce["vce_converged"].values()):
                failures.append(f"{item}: carried VCE maps not all converged")
        if is_run:
            s = load_json(path / "summary.json")
            if s.get("status") != "optimized" or s.get("working_tree_clean") is not True:
                failures.append(f"{item}: not an optimized clean run")
            revision = s.get("code_revision")
            if revision not in (src["commit"], earlier.get(item)):
                failures.append(
                    f"{item}: run at {revision}, not the root commit or a recorded carry"
                )
            elif revision != src["commit"]:
                revisions[item] = revision
            if item.startswith("start_validation") and not all(
                v.get("converged") for v in s.get("vce", {}).values()
            ):
                failures.append(f"{item}: carried VCE result not converged")
        files = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file())
        items[item] = {str(f.relative_to(source)): sha(f) for f in files}
    for revision in sorted(set(revisions.values())):
        try:
            if subprocess.run(
                ["git", "-C", str(root.repo), "merge-base", "--is-ancestor", revision, head],
                capture_output=True,
                check=False,
            ).returncode:
                failures.append(f"run commit {revision} is not an ancestor of HEAD")
                continue
            moved = git(
                root.repo, "diff", "--name-only", revision, head, "--", *rule["solve_paths"]
            ).split()
        except subprocess.CalledProcessError as error:
            failures.append(f"git: {error}")
            continue
        bad = [c for c in moved if c not in rule["may_change"]]
        if bad:
            failures.append(f"solve-path files changed since {revision[:7]}: {bad}")
    report = {
        "decision": rule.get("decision", "D52"),
        "source": str(source),
        "source_commit": src["commit"],
        "commit": head,
        "changed_solve_path_files": changed,
        "earlier_run_commits": revisions,
        "failures": failures,
        "items": items,
    }
    if failures:
        write_new(root.path / "carry_refused.json", report)
        raise SystemExit(f"Carry refused: {failures}")
    for item in rule["items"]:
        target = root.path / item
        if target.exists():
            raise SystemExit(f"Exists, not overwritten: {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        if (source / item).is_dir():
            shutil.copytree(source / item, target)
        else:
            shutil.copy2(source / item, target)
    for item, files in items.items():
        for rel, digest in files.items():
            if sha(root.path / rel) != digest:
                raise SystemExit(f"Copy differs from source: {rel}")
    write_new(root.path / "carry.json", report)
    append_record(root.path, {"step": "carry", "source": str(source), "items": rule["items"]})
    print(f"Carried {len(items)} items from {source.name}; report carry.json")
    return 0


def solver_variant(spec, variant, frozen_max_iterations=None):
    """The D51 check variants of a frozen spec (no spec file changes)."""
    from dataclasses import replace

    if variant == "frozen":  # the D49 solver as frozen: no safeguard, the D49 cap
        cap = frozen_max_iterations or spec.max_iterations
        return replace(spec, safeguard=False, max_iterations=cap)
    if variant == "forstner":
        return replace(spec, scoring_switch=None)
    raise ValueError(f"Unknown solver variant {variant!r}")


def solver_check(args) -> int:
    """D51: frozen and Förstner-only VCE on the saved stage-1 linearization, then the verdict."""
    from gnss_imu_fgo.estimation.vce import estimate_specs, load_linearization
    from gnss_imu_fgo.full_sequence import load_vce_spec

    root = Root(args.root)
    root.check_revision()
    sc = root.protocol["solver_check"]
    out = root.path / "solver_check"
    stage1 = load_json(root.path / STAGE1_CELL / "summary.json")
    specs = root.protocol["stage1"]["vce"]
    if args.part == "run":
        if args.spec not in specs:
            raise SystemExit(f"--spec must be one of {specs}")
        path = root.path / sc["linearization_file"]
        if sha(path) != stage1.get("vce_linearization_file_sha256"):
            raise SystemExit(f"Saved linearization missing or changed: {path}")
        a, b, tags, code_rows, sigma0, n_epochs, fingerprint = load_linearization(path)
        if fingerprint != stage1["vce_linearization_sha256"]:
            raise SystemExit("Saved linearization is not the stage-1 system")
        spec, _ = load_vce_spec(root.repo / root.protocol["vce_specs"][args.spec]["path"])
        variant = solver_variant(spec, args.variant, sc.get("frozen_max_iterations"))
        out.mkdir(exist_ok=True)
        name = f"{args.spec}_{args.variant}"
        if (out / f"{name}.json").exists():
            raise SystemExit(f"Exists, not overwritten: {out / name}.json")
        print(f"[solver-check] {name} on {fingerprint[:12]}", flush=True)
        ((maps, report),) = estimate_specs(
            a, b, tags, code_rows, sigma0, n_epochs, {name: variant}, fingerprint
        ).values()
        with (out / f"{name}.json").open("x") as handle:
            handle.write(json.dumps(maps, allow_nan=False) + "\n")
        report.update(variant=args.variant, map_sha256=sha(out / f"{name}.json"))
        write_new(out / f"{name}.report.json", report)
        append_record(
            root.path,
            {
                "step": f"solver-check run {name}",
                "converged": report["converged"],
                "runtime_s": report["runtime_s"],
            },
        )
        print(
            f"[solver-check] {name}: converged={report['converged']} "
            f"iterations={report['iterations']} {report['runtime_s'] / 60:.1f} min"
        )
        return 0
    missing = [
        f"{s}_{v}"
        for s in specs
        for v in sc["variants"]
        if not (out / f"{s}_{v}.report.json").exists()
    ]
    if missing:
        raise SystemExit(f"Run these first (solver-check run): {missing}")
    recorded = sc.get("recorded_failure")  # Medium only; Deep reports, not requires (D56 E3)
    must_fail = sc.get("frozen_must_not_converge", True)
    bounds = sc["agreement_with_forstner"]
    result = {
        "decision": sc["decision"],
        "commit": root.manifest["commit"],
        "specs": {},
        "reading": sc["reading"],
    }
    stage1_vce = root.path / STAGE1_VCE / "summary.json"
    if not stage1_vce.exists():
        raise SystemExit("Run reestimate first (stage1_vce/summary.json missing, D52)")
    reestimated = load_json(stage1_vce)
    if reestimated["linearization_sha256"] != stage1["vce_linearization_sha256"]:
        raise SystemExit("stage1_vce was not estimated on the stage-1 linearization")
    for s in specs:
        repaired = reestimated["vce"][s]
        frozen = load_json(out / f"{s}_frozen.report.json")
        forstner = load_json(out / f"{s}_forstner.report.json")
        for item in (frozen, forstner):
            if item["linearization_sha256"] != stage1["vce_linearization_sha256"]:
                raise SystemExit("Solver-check run on a different linearization")
        stats = compare_maps(
            load_json(root.verified_map(s))
            if repaired["converged"]
            else load_json(root.map_path(s)),
            load_json(out / f"{s}_forstner.json"),
        )
        agree = (
            stats["median_abs_log_ratio"] < bounds["median_abs_log_ratio_below"]
            and stats["max_abs_log_ratio"] < bounds["max_abs_log_ratio_below"]
        )
        reproduce = None if (root.smoke or not must_fail) else frozen["converged"] is False
        precision = repaired.get("precision", {})
        criteria = {
            "repaired_converged": repaired["converged"] is True,
            "repaired_estimable": "error" not in precision
            and precision.get("min_eigenvalue", 0) > 0,
            "frozen_does_not_converge": reproduce,
            "agrees_with_forstner": agree,
        }
        result["specs"][s] = {
            "criteria": criteria,
            "passed": all(v is not False for v in criteria.values()),
            "repaired": {
                "iterations": repaired["iterations"],
                "precision": precision,
                "step_types": sorted(set(repaired["step_types"])),
            },
            "frozen": {
                "converged": frozen["converged"],
                "iterations": frozen["iterations"],
                "map_equals_recorded": frozen["map_sha256"] == recorded["map_sha256"][s]
                if recorded
                else None,
            },
            "forstner": {
                "converged": forstner["converged"],
                "iterations": forstner["iterations"],
                "agreement_at": "converged map"
                if forstner["converged"]
                else "last iterate (Förstner-only did not converge)",
            },
            "agreement": stats,
        }
    result["linearization_equals_recorded"] = (
        stage1["vce_linearization_sha256"] == recorded["linearization_sha256"] if recorded else None
    )
    if root.smoke:
        result["note"] = (
            "Smoke segment: the recorded full-Medium failure does not apply, so "
            "frozen non-convergence is not required; not the D51 check"
        )
    write_new(out / "result.json", result)
    append_record(
        root.path,
        {
            "step": "solver-check evaluate",
            "passed": {s: v["passed"] for s, v in result["specs"].items()},
        },
    )
    print(
        json.dumps(
            {s: {"passed": v["passed"], **v["criteria"]} for s, v in result["specs"].items()},
            indent=2,
        )
    )
    return 0


def cell_problems(root, cell, item, summary) -> list[str]:
    """Why a cell's solve is not a valid input to the frozen scoring (empty = valid)."""
    problems = []
    if summary.get("status") != "optimized":
        problems.append(f"status {summary.get('status')!r}")
    if summary.get("working_tree_clean") is not True:
        problems.append("not run from a clean tree")
    if summary.get("raw_files_unchanged") is not True:
        problems.append("raw files not recorded unchanged")
    allowed = {root.manifest["commit"]}
    carried = root.path / "carry.json"
    if carried.exists():
        report = load_json(carried)
        if cell in report.get("items", {}):
            allowed.add(report["source_commit"])
            earlier = report.get("earlier_run_commits", {}).get(cell)
            if earlier:
                allowed.add(earlier)
    if summary.get("code_revision") not in allowed:
        problems.append(f"run at {summary.get('code_revision')}, not this root or its carry")
    if item["map"]:
        expected = sha(root.verified_map(item["map"]))
        if summary.get("code_variances_file", {}).get("sha256") != expected:
            problems.append("variance map differs from the verified map")
    return problems


def score(args) -> int:
    """D53: the frozen scoring of every declared cell; the only step that reads truth here."""
    from gnss_imu_fgo.evaluation import credibility as cred
    from gnss_imu_fgo.evaluation.comparison_score import score_cells, tables
    from gnss_imu_fgo.io.medium import load_ground_truth

    root = Root(args.root)
    root.check_revision()
    if root.smoke:
        raise SystemExit("Truth-free smoke root: scoring reads truth and is not run here")
    if held_out(root.protocol) and not frozen(root.protocol):
        raise SystemExit("Held-out protocol is not frozen: scoring refused (D56 G1)")
    scoring = root.protocol["scoring"]
    declared = (tuple(scoring["blocks_s"]), scoring["draws"], scoring["seed"])
    if declared != (tuple(cred.BLOCKS_S), 4000, 0):
        raise SystemExit(f"Scorer settings differ from the declaration: {declared}")
    config = yaml.safe_load((root.repo / root.protocol["cells"]["U-L2"]["config"]).read_text())
    truth_path = Path(args.truth)
    if sha(truth_path) != config["expected_input_sha256"]["truth"]:
        raise SystemExit(f"Truth file is not the declared one: {truth_path}")
    declared_sd = scoring["truth_sd_sha256"]
    if declared_sd is None and args.truth_sd is not None:
        raise SystemExit("This protocol declares no reference SDs (D56 R2); omit --truth-sd")
    if declared_sd is not None:
        if args.truth_sd is None:
            raise SystemExit("--truth-sd is required by this protocol")
        if sha(args.truth_sd) != declared_sd:
            raise SystemExit(f"Truth SD export is not the declared one: {args.truth_sd}")
    out = root.path / "scores"
    if out.exists():
        raise SystemExit(f"Exists, not overwritten: {out}")
    truth = load_ground_truth(truth_path)
    truth_sd = None
    if declared_sd is not None:
        truth_sd = cred.load_truth_sd(args.truth_sd)
        cred.check_sd_covers_truth(truth_sd, truth)
    canyons = tuple(tuple(c) for c in scoring.get("canyons_s", cred.CANYONS_S))
    runs, summaries, failed, problems = {}, {}, [], {}
    for cell, item in root.protocol["cells"].items():
        path = root.path / cell
        if not (path / "summary.json").exists():
            failed.append(cell)
            problems[cell] = ["not run"]
            continue
        summary = load_json(path / "summary.json")
        issues = cell_problems(root, cell, item, summary)
        if issues:
            failed.append(cell)
            problems[cell] = issues
            continue
        runs[cell] = cred.load_run(path, truth, truth_sd, canyons=canyons)
        summaries[cell] = summary
    report = score_cells(runs, summaries, scoring, failed)
    report.update(
        commit=root.manifest["commit"],
        root=str(root.path),
        truth_sha256=sha(truth_path),
        truth_sd_sha256=sha(args.truth_sd) if truth_sd is not None else None,
        cell_problems=problems,
        roles={c: i["role"] for c, i in root.protocol["cells"].items()},
    )
    if "reference_sd" in scoring:  # Deep: no reference SDs (D56 R2)
        report["reference_sd"] = scoring["reference_sd"]
    out.mkdir()
    write_new(out / "score.json", report)
    with (out / "tables.md").open("x") as handle:
        handle.write(tables(report))
    append_record(
        root.path,
        {
            "step": "score",
            "output": "scores/score.json",
            "failed_or_missing": failed,
            "cross_check_flagged": report["cross_check_flagged"],
        },
    )
    print(f"Scores: {out / 'score.json'} and {out / 'tables.md'}")
    if failed:
        print(f"Failed or missing cells (reported): {failed}")
    return 0


def show(args) -> int:
    root = Root(args.root)
    for cell, item in root.protocol["cells"].items():
        summary = root.path / cell / "summary.json"
        state = load_json(summary)["status"] if summary.exists() else "pending"
        if state == "pending" and "reuse" in item:
            state = "pending (reuse candidate: run check-reuse)"
        print(f"{cell:10s} {item['role']:18s} map={item['map']!s:20s} {state}")
    return 0


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("plan", help="create a new protocol root and manifest (runs nothing)")
    p.add_argument("--repo", default=".")
    p.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    p.add_argument("--raw", required=True, help="the dataset's raw directory")
    p.add_argument("--component", required=True, help="Pinned RTKLIB-py checkout")
    p.add_argument("--rtklib", help="RTKLIB .pos for the same-epoch comparison (as Stage C)")
    p.add_argument("--max-epochs", type=int, help="truth-free smoke on the first N epochs")
    p.add_argument("--output-root", type=Path, help=f"default {RESULTS}")
    p.add_argument("--tag", help="suffix for a second root at the same commit")
    p.add_argument("--allow-dirty", action="store_true", help="development only; recorded")
    for name, help_text in (
        ("stage1", "goGPS + quadratic WLS solve with --vce primary and r10 (= G-L2)"),
        ("normalize", "write the normalized primary map (D50)"),
        ("ablate", "write the D54 dominant-track ablation map (truth-free)"),
        ("carry", "D52: copy unchanged solves from an earlier root (--source ROOT)"),
        ("reestimate", "D52: VCE maps for the A cells on the saved stage-1 system"),
        ("solver-check", "D51: frozen and Förstner-only VCE on the saved linearization; verdict"),
        ("final", "final L2/Cauchy solves (default: all A cells)"),
        ("check-reuse", "compatibility check for the U-L2, U-C and G-C Stage C outputs"),
        ("validate-start", "D49 F uniform-start validation: stage1, relin, then compare"),
        ("status", "list cells and their state"),
        ("score", "D53: frozen accuracy and credibility scoring of every cell (reads truth)"),
    ):
        q = sub.add_parser(name, help=help_text)
        q.add_argument("--root", type=Path, required=True)
        if name == "final":
            q.add_argument("cells", nargs="*")
        if name == "validate-start":
            q.add_argument("part", choices=["stage1", "relin", "compare"])
        if name == "carry":
            q.add_argument("--source", required=True, help="earlier root to carry from")
        if name == "reestimate":
            q.add_argument("--spec", help="one spec only (primary or r10); default both")
        if name == "score":
            q.add_argument("--truth", required=True, help="the dataset's raw reference file")
            q.add_argument(
                "--truth-sd", type=Path, help="Medium: UrbanNav_TST_GT_raw_with_std.txt; Deep: none"
            )
        if name == "solver-check":
            q.add_argument("part", choices=["run", "evaluate"])
            q.add_argument("--spec", help="run: primary or r10")
            q.add_argument("--variant", choices=["frozen", "forstner"], help="run: solver")
    args = parser.parse_args(argv)
    if args.command == "plan":
        plan(args)
        return
    handlers = {
        "stage1": stage1,
        "normalize": normalize,
        "ablate": ablate,
        "final": final,
        "check-reuse": check_reuse,
        "solver-check": solver_check,
        "carry": carry,
        "reestimate": reestimate,
        "validate-start": validate_start,
        "status": show,
        "score": score,
    }
    raise SystemExit(handlers[args.command](args))


if __name__ == "__main__":
    main()
