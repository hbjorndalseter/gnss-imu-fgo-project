"""Medium runner for the uncertainty-model comparison (sprint 03 Gate 2, status step 2).

Runs the declared cells of experiments/uncertainty_model_comparison/protocol_medium.json with
the FROZEN VCE specs (D44, D46-D50) through the existing full-sequence runner:

- stage 1: goGPS + quadratic WLS solve with --vce for the primary (r = 20) and the r = 10
  sensitivity spec, both on ONE linearization of the same graph (D48); its trajectory is G-L2;
- the normalized diagnostic: the primary map times one constant to a geometric mean of the
  configured code_variance_m2 (100 m2) over all code rows (D50);
- final L2 and Cauchy solves with each fixed map (A cells, D42);
- a compatibility check before reusing the Stage C uniform/goGPS outputs;
- the one-off uniform-start validation with its pre-declared reading (D49 F), run by the owner.

Every run gets a fresh output directory under one protocol root; nothing is overwritten and
every step is appended to runs.jsonl. This module never reads ground truth: maps, the
normalization and the start validation use only VCE outputs. The final solves score truth
after optimization exactly as every earlier full-sequence run (unless --max-epochs is set).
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
RESULTS = Path("results/full_sequence/uncertainty_model_comparison/medium")
STAGE1_CELL = "G-L2"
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
    for cell, item in cells.items():
        if item["map"] not in maps:
            raise ValueError(f"Cell {cell} uses an undeclared map {item['map']!r}")
    if not cells[protocol["stage1"]["cell"]].get("stage1"):
        raise ValueError("The stage-1 cell must be marked stage1")
    return protocol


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

    def map_path(self, name: str) -> Path:
        if name == self.protocol["normalized"]["name"]:
            return self.path / "maps" / f"{name}.json"
        return self.path / STAGE1_CELL / f"vce_code_variances_{name}.json"

    def verified_map(self, name: str) -> Path:
        """Map file whose hash matches the one recorded when it was written."""
        path = self.map_path(name)
        if name == self.protocol["normalized"]["name"]:
            record = self.path / "maps" / f"{name}.report.json"
        else:
            record = self.path / STAGE1_CELL / "summary.json"
        if not record.exists():
            raise SystemExit(f"Map {name} missing or changed: {record} not written yet")
        recorded = load_json(record)
        recorded = (
            recorded["map_sha256"]
            if "map_sha256" in recorded
            else recorded.get("vce_map_sha256", {}).get(name)
        )
        if not path.exists() or sha(path) != recorded:
            raise SystemExit(f"Map {name} missing or changed: {path}")
        return path

    def command(self, config, output, *, code_variances=None, case=None, vce=()):
        m = self.manifest
        cmd = [sys.executable, "-m", "gnss_imu_fgo.full_sequence", "--config", str(config)]
        cmd += ["--raw", m["raw"], "--component", m["component"], "--output", str(output)]
        if m["rtklib"]:
            cmd += ["--rtklib", m["rtklib"]]
        if code_variances is not None:
            cmd += ["--code-variances", str(code_variances), "--case", case]
        for name in vce:
            cmd += ["--vce", f"{name}={self.repo / self.protocol['vce_specs'][name]['path']}"]
        if m["max_epochs"] is not None:
            cmd += ["--max-epochs", str(m["max_epochs"])]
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
    root = (repo / (args.output_root or RESULTS) / name).resolve()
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
        else "medium_development",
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
    cmd = root.command(root.repo / s["config"], root.path / STAGE1_CELL, vce=s["vce"])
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
    sv = root.protocol["start_validation"]
    base = root.path / "start_validation"
    first, second = base / "uniform_stage1", base / "uniform_relin"
    if args.part == "stage1":
        cmd = root.command(root.repo / sv["uniform_config"], first, vce=[sv["spec"]])
        return root.run("validate-start stage1", cmd, first)
    if args.part == "relin":
        source = first / f"vce_code_variances_{sv['spec']}.json"
        recorded = load_json(first / "summary.json")["vce_map_sha256"][sv["spec"]]
        if sha(source) != recorded:
            raise SystemExit(f"Uniform-start map changed: {source}")
        cmd = root.command(
            root.repo / sv["relinearization_config"],
            second,
            code_variances=source,
            case="uniform_start_relinearized",
            vce=[sv["spec"]],
        )
        return root.run("validate-start relin", cmd, second)
    uniform_map = second / f"vce_code_variances_{sv['spec']}.json"
    if sha(uniform_map) != load_json(second / "summary.json")["vce_map_sha256"][sv["spec"]]:
        raise SystemExit(f"Relinearized map changed: {uniform_map}")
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
    p.add_argument("--raw", required=True, help="HK-Medium-Urban-1/raw directory")
    p.add_argument("--component", required=True, help="Pinned RTKLIB-py checkout")
    p.add_argument("--rtklib", help="RTKLIB .pos for the same-epoch comparison (as Stage C)")
    p.add_argument("--max-epochs", type=int, help="truth-free smoke on the first N epochs")
    p.add_argument("--output-root", type=Path, help=f"default {RESULTS}")
    p.add_argument("--tag", help="suffix for a second root at the same commit")
    p.add_argument("--allow-dirty", action="store_true", help="development only; recorded")
    for name, help_text in (
        ("stage1", "goGPS + quadratic WLS solve with --vce primary and r10 (= G-L2)"),
        ("normalize", "write the normalized primary map (D50)"),
        ("final", "final L2/Cauchy solves (default: all A cells)"),
        ("check-reuse", "compatibility check for the U-L2, U-C and G-C Stage C outputs"),
        ("validate-start", "D49 F uniform-start validation: stage1, relin, then compare"),
        ("status", "list cells and their state"),
    ):
        q = sub.add_parser(name, help=help_text)
        q.add_argument("--root", type=Path, required=True)
        if name == "final":
            q.add_argument("cells", nargs="*")
        if name == "validate-start":
            q.add_argument("part", choices=["stage1", "relin", "compare"])
    args = parser.parse_args(argv)
    if args.command == "plan":
        plan(args)
        return
    handlers = {
        "stage1": stage1,
        "normalize": normalize,
        "final": final,
        "check-reuse": check_reuse,
        "validate-start": validate_start,
        "status": show,
    }
    raise SystemExit(handlers[args.command](args))


if __name__ == "__main__":
    main()
