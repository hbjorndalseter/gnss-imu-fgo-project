"""Fingerprint everything a full-sequence run passes to the batch solver, without solving.

D56 T2: shows that a code change leaves Medium solves unchanged. For every solve recorded
in a result root, the command is rebuilt from that run's `summary.json` (config, code-variance
map and VCE specs located by their recorded SHA-256), `gnss_imu_fgo.full_sequence.main` runs
up to the solver call, and the solver's inputs are hashed instead of optimized:

- epoch times, and each epoch's GNSS records evaluated at its seed antenna position;
- every IMU interval's samples; the seeds; the frame; the settings;
- the Doppler controls, code-variance map, loss, VCE specs and remaining keyword arguments
  (a linearization output path is reduced to whether one was requested).

Floats are hashed by their exact binary value (`float.hex`). Run it once per code revision
(put that revision's `src` first on PYTHONPATH) and compare the JSON outputs: equal hashes
mean the solver receives identical inputs. It never reads truth (the runner reads truth only
after the solver) and writes only to a temporary directory and stdout.

    PYTHONPATH=<checkout>/src python tools/solve_input_fingerprint.py ROOT \\
        --repo <checkout> --raw HK-Medium-Urban-1/raw --component RTKLIB-py \\
        [--spec-dir DIR] [--runs A-L2 ...] > fingerprint.json
    python tools/solve_input_fingerprint.py --compare old.json new.json

Each solve needs a fresh process (the GNSS component uses global imports); the tool starts
one per run.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

CONFIG_GLOBS = ("config/*.yaml", "experiments/*/configs/*.yaml")
VCE_GLOBS = ("experiments/*/configs/*.json",)
MAP_GLOBS = ("**/vce_code_variances_*.json", "maps/*.json")


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def by_hash(base: Path, patterns) -> dict[str, Path]:
    found = {}
    for pattern in patterns:
        for path in sorted(base.glob(pattern)):
            found.setdefault(sha(path), path)
    return found


def solve_runs(root: Path) -> list[str]:
    """Run directories of a root that hold a full-sequence solve (not the reestimate step)."""
    runs = []
    for summary in sorted(root.glob("**/summary.json")):
        data = json.loads(summary.read_text())
        if "config_sha256" in data and "graph_sha256" in data:
            runs.append(str(summary.parent.relative_to(root)))
    return runs


def rebuild_command(
    root: Path, run: str, repo: Path, raw: Path, component: Path, output: Path, spec_dirs=()
):
    """The run's command, its files found by the SHA-256 its summary recorded.

    `spec_dirs` adds VCE spec files of earlier revisions (a run carried from an older commit
    used that commit's spec files, e.g. extracted with `git show REV:path`).
    """
    summary = json.loads((root / run / "summary.json").read_text())
    configs, maps = by_hash(repo, CONFIG_GLOBS), by_hash(root, MAP_GLOBS)
    specs = by_hash(repo, VCE_GLOBS)
    for extra in spec_dirs:
        for key, path in by_hash(Path(extra), ("*.json",)).items():
            specs.setdefault(key, path)
    config = configs.get(summary["config_sha256"])
    if config is None:
        raise FileNotFoundError(
            f"{run}: no config in {repo} with SHA-256 {summary['config_sha256']}"
        )
    cmd = ["--config", str(config), "--raw", str(raw), "--component", str(component)]
    cmd += ["--output", str(output)]
    variances = summary.get("code_variances_file")
    if variances:
        path = maps.get(variances["sha256"])
        if path is None:
            raise FileNotFoundError(f"{run}: code-variance map {variances['sha256']} not in {root}")
        cmd += ["--code-variances", str(path), "--case", variances["case"]]
    for name, item in (summary.get("vce_files") or {}).items():
        path = specs.get(item["sha256"])
        if path is None:
            raise FileNotFoundError(f"{run}: VCE spec {name} {item['sha256']} not in {repo}")
        cmd += ["--vce", f"{name}={path}"]
    if summary.get("vce_file"):
        path = specs.get(summary["vce_file"]["sha256"])
        if path is None:
            raise FileNotFoundError(
                f"{run}: VCE spec {summary['vce_file']['sha256']} not in {repo}"
            )
        cmd += ["--vce", str(path)]
    if "vce_linearization_file_sha256" in summary:
        cmd += ["--save-linearization"]
    if summary.get("max_epochs") is not None:
        cmd += ["--max-epochs", str(summary["max_epochs"])]
    return cmd


# ------------------------------------------------------------- one run, in its own process


def canonical(value):
    import gtsam
    import numpy as np

    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return float(value).hex()
    if isinstance(value, np.ndarray):
        return {"shape": list(value.shape), "values": [canonical(v) for v in value.ravel()]}
    if isinstance(value, dict):
        return {str(k): canonical(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
    if isinstance(value, (list, tuple)):
        return [canonical(v) for v in value]
    if isinstance(value, Path):
        return "<path>"
    if isinstance(value, gtsam.Pose3):
        return {"Pose3": canonical(value.matrix())}
    if isinstance(value, gtsam.Rot3):
        return {"Rot3": canonical(value.matrix())}
    if isinstance(value, gtsam.imuBias.ConstantBias):
        return {"ConstantBias": canonical(value.vector())}
    if dataclasses.is_dataclass(value):
        fields = {f.name: canonical(getattr(value, f.name)) for f in dataclasses.fields(value)}
        return {type(value).__name__: fields}
    raise TypeError(f"No canonical form for {type(value).__name__}")


def digest(value) -> str:
    text = json.dumps(canonical(value), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


class _Captured(Exception):
    pass


def fingerprint_one(argv) -> dict:
    import gnss_imu_fgo.full_sequence as fs

    captured = {}

    def capture(epochs, imu_intervals, seeds, frame, settings, **kwargs):
        records = [
            (epoch.gps_s, tuple(epoch.records_at(frame.antenna(seed.pose))))
            for epoch, seed in zip(epochs, seeds, strict=True)
        ]
        kwargs = dict(kwargs)
        kwargs["vce_linearization_path"] = kwargs.get("vce_linearization_path") is not None
        parts = {
            "epochs": digest(records),
            "imu_intervals": digest(imu_intervals),
            "seeds": digest(seeds),
            "frame": digest(frame),
            "settings": digest(settings),
            **{f"kw:{name}": digest(value) for name, value in sorted(kwargs.items())},
        }
        captured.update(
            module=fs.__file__,
            epochs=len(epochs),
            gnss_epochs=sum(bool(r) for _, r in records),
            parts=parts,
            total=hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest(),
        )
        raise _Captured

    fs.solve_batch = capture
    try:
        fs.main(argv)
    except SystemExit:
        pass
    if not captured:
        raise SystemExit("The run stopped before the solver; see its summary.json")
    return captured


def compare(a: dict, b: dict) -> dict:
    """Per-run equality of two fingerprint reports; every run must be present and equal."""
    runs = sorted(set(a["runs"]) | set(b["runs"]))
    result = {}
    for run in runs:
        x, y = a["runs"].get(run, {}), b["runs"].get(run, {})
        if "total" not in x or "total" not in y:
            result[run] = "missing or failed"
        elif x["total"] == y["total"]:
            result[run] = "identical"
        else:
            parts = sorted(k for k in x["parts"] if x["parts"][k] != y["parts"].get(k))
            result[run] = f"differs: {parts}"
    return {
        "revisions": [a.get("code_revision"), b.get("code_revision")],
        "runs": result,
        "all_identical": all(v == "identical" for v in result.values()),
    }


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?")
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--raw", type=Path)
    parser.add_argument("--component", type=Path)
    parser.add_argument("--runs", nargs="*", help="run directories (default: every solve)")
    parser.add_argument(
        "--spec-dir", action="append", default=[], type=Path, help="extra VCE spec directory"
    )
    parser.add_argument("--one", help=argparse.SUPPRESS)  # internal: JSON argv of one run
    parser.add_argument("--compare", nargs=2, type=Path, metavar=("A.json", "B.json"))
    args = parser.parse_args(argv)
    if args.compare:
        a, b = (json.loads(p.read_text()) for p in args.compare)
        result = compare(a, b)
        print(json.dumps(result, indent=2))
        if not result["all_identical"]:
            raise SystemExit(1)
        return
    if args.one is not None:
        print(json.dumps(fingerprint_one(json.loads(args.one))))
        return
    if not (args.root and args.repo and args.raw and args.component):
        parser.error("ROOT, --repo, --raw and --component are required")
    root, repo = args.root.resolve(), args.repo.resolve()
    report = {"root": str(root), "repo": str(repo), "runs": {}}
    try:
        report["code_revision"] = subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
        ).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        report["code_revision"] = "unavailable"
    for run in args.runs or solve_runs(root):
        with tempfile.TemporaryDirectory() as tmp:
            try:
                cmd = rebuild_command(
                    root,
                    run,
                    repo,
                    args.raw.resolve(),
                    args.component.resolve(),
                    Path(tmp) / "run",
                    args.spec_dir,
                )
            except FileNotFoundError as error:
                report["runs"][run] = {"error": [str(error)]}
                print(f"{run}: {error}", file=sys.stderr, flush=True)
                continue
            done = subprocess.run(
                [sys.executable, __file__, "--one", json.dumps(cmd)],
                capture_output=True,
                text=True,
                check=False,
                cwd=repo,
            )
        if done.returncode != 0:
            report["runs"][run] = {"error": done.stderr.strip().splitlines()[-1:]}
        else:
            shown = ["<tmp>" if c.startswith(tmp) else c for c in cmd]
            report["runs"][run] = {"command": shown, **json.loads(done.stdout.splitlines()[-1])}
        print(
            f"{run}: {report['runs'][run].get('total', report['runs'][run].get('error'))}",
            file=sys.stderr,
            flush=True,
        )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
