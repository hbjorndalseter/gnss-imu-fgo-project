"""Stage C step 4 pass driver (D39): per-epoch code-variance maps from a previous run.

    compute_maps.py PREVIOUS_RUN_DIR PRIOR_RUN_DIR --mode m|f|mf --window rule|61 \
        --output CASE/passN_maps.json

PREVIOUS_RUN_DIR holds the run whose post-fit residuals are used (pass 0 for pass 1,
pass 1 for pass 2); PRIOR_RUN_DIR holds pass 0, whose code_variances_m2 are the fixed
prior v0 and whose residuals set the window rule. Writes the maps and, beside them,
<output stem>_report.json; refuses to overwrite either. Truth is never read.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from gnss_imu_fgo.estimation.adaptive_reliability import variance_maps, window_from_residuals

ACCEPTED_STATUS = ("optimized", "iteration_limit")


def sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_run(run_dir: Path) -> tuple[dict, dict]:
    run_dir = Path(run_dir)
    summary = json.loads((run_dir / "summary.json").read_text())
    if summary.get("status") not in ACCEPTED_STATUS:
        raise ValueError(f"{run_dir} did not finish: status {summary.get('status')!r}")
    graph = json.loads((run_dir / "graph.json").read_text())
    return graph, summary


def report_path(output: Path) -> Path:
    return output.with_name(output.stem + "_report.json")


def revision() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unavailable"


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("previous", type=Path, help="run whose residuals are used")
    parser.add_argument("prior", type=Path, help="pass-0 run (prior variances, window rule)")
    parser.add_argument("--mode", required=True, choices=("m", "f", "mf"))
    parser.add_argument("--window", required=True, choices=("rule", "61"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    out, rep = args.output, report_path(args.output)
    for path in (out, rep):
        if path.exists():
            parser.error(f"{path} exists; choose a fresh path to preserve evidence")

    previous, previous_summary = load_run(args.previous)
    prior_graph, _ = load_run(args.prior)
    prior_maps = prior_graph.get("code_variances_m2")
    if prior_maps is None:
        raise ValueError(f"{args.prior}/graph.json has no code_variances_m2 (not a goGPS run)")
    rule_window, l_e = window_from_residuals(prior_graph, prior_maps)
    window = rule_window if args.window == "rule" else 61
    maps, report = variance_maps(previous, prior_maps, mode=args.mode, window=window, l_e=l_e)
    report.update(
        window_choice=args.window,
        rule_window=rule_window,
        previous_run=str(args.previous),
        previous_graph_sha256=sha(Path(args.previous) / "graph.json"),
        previous_status=previous_summary["status"],
        previous_code_variances_file=previous_summary.get("code_variances_file"),
        prior_run=str(args.prior),
        prior_graph_sha256=sha(Path(args.prior) / "graph.json"),
        code_revision=revision(),
        truth_read=False,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(maps, allow_nan=False) + "\n")
    report["maps_sha256"] = sha(out)
    rep.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(
        f"{out}: mode {args.mode}, W {window} (rule {rule_window}, L_e {l_e}), "
        f"{report['observations']} codes, short-track {report['fallbacks']['short_track']}, "
        f"m median {report['m_percentiles'][2]:.2f}, f median {report['f_percentiles'][2]:.2f}"
    )


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        sys.exit(f"compute_maps: {error}")
