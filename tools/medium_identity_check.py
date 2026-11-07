"""Compare a rerun Medium solve with the same cell of a scored root (D56 T2, end to end).

Applies the protocol's declared reuse identity (`reuse.identity` in
protocol_medium.json: positions within 1 um, final cost within 1e-9 relative, equal
iterations) to `graph.json`, and reports SHA-256 equality of `graph.json`, the stage-1
linearization and the VCE maps where both runs have them. Reads only run outputs; no truth.

    python tools/medium_identity_check.py NEW_RUN_DIR REFERENCE_RUN_DIR \\
        [--maps-reference ROOT/stage1_vce] [--protocol PROTOCOL]

Exit status 1 if the declared identity fails.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from gnss_imu_fgo.uncertainty_comparison import graph_identity

DEFAULT_PROTOCOL = Path("experiments/uncertainty_model_comparison/protocol_medium.json")
FILES = ("graph.json", "vce_linearization.npz")


def sha(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def check(new: Path, reference: Path, declared: dict, maps_reference: Path | None = None) -> dict:
    report = {
        "new": str(new),
        "reference": str(reference),
        "declared": declared,
        "identity": graph_identity(
            json.loads((new / "graph.json").read_text()),
            json.loads((reference / "graph.json").read_text()),
            declared,
        ),
        "sha256_equal": {},
    }
    maps_reference = maps_reference or reference
    names = set(FILES) | {
        p.name for d in (new, maps_reference) for p in d.glob("vce_code_variances_*.json")
    }
    for name in sorted(names):
        base = maps_reference if name.startswith("vce_code_variances_") else reference
        a, b = sha(new / name), sha(base / name)
        if a and b:
            report["sha256_equal"][name] = a == b
        else:
            report["sha256_equal"][name] = f"only in {'new' if a else 'reference'}"
    return report


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    parser.add_argument(
        "--maps-reference",
        type=Path,
        help="directory with the reference VCE maps (default: REFERENCE_RUN_DIR), e.g. the "
        "root's stage1_vce/ for a G-L2 rerun",
    )
    args = parser.parse_args(argv)
    declared = json.loads(args.protocol.read_text())["reuse"]["identity"]
    declared = {k: v for k, v in declared.items() if k != "source"}
    report = check(args.new, args.reference, declared, args.maps_reference)
    print(json.dumps(report, indent=2))
    if not report["identity"]["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
