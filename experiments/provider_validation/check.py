"""Verify provider against retained C rows and exercise full-recording initialization."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from gnss_imu_fgo.estimation.initialize import initialize_position
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.io.output import check_new_file, write_new_text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("component", "observations", "navigation", "reference", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.output = check_new_file(
        args.output,
        inputs=[args.observations, args.navigation, args.reference],
        protected=[args.component, args.observations.parent, args.navigation.parent],
    )
    provider, decoder = load_gps(
        args.component, args.observations, args.navigation, max_epochs=100000
    )
    with args.reference.open() as stream:
        expected = {(int(r["epoch"]), int(r["sat"])): r for r in csv.DictReader(stream)}
    errors, matched, reasons, solutions = [], set(), Counter(), []
    for index, obs in enumerate(decoder.obslist):
        results = provider.evaluate(obs, decoder.pos, 0.0)
        for result in results:
            reasons[result.reason] += 1
            key = (index, int(result.satellite[1:]))
            if key in expected:
                assert result.usable, (key, result.reason)
                row = expected[key]
                errors.append(
                    {
                        k: abs(result.terms[k] - float(row[c]))
                        for k, c in (
                            ("residual_m", "residual"),
                            ("variance_m2", "variance"),
                            ("corrected_code_m", "corrected_code"),
                        )
                    }
                )
                matched.add(key)
        solution = initialize_position(
            lambda p, epoch=obs: provider.records(epoch, p), decoder.pos, constant_variance_m2=25.0
        )
        solutions.append({"epoch": index, "gps_s": provider.absolute(obs.t), **asdict(solution)})
    maxima = {key: max(row[key] for row in errors) for key in errors[0]} if errors else {}
    report = {
        "epochs": len(decoder.obslist),
        "matched": len(matched),
        "reference_records": len(expected),
        "max_difference": maxima,
        "rejections_at_header_position": dict(reasons),
        "initialization_status": dict(Counter(s["reason"] for s in solutions)),
        "seed": "RINEX approximate antenna ECEF; zero clock; no truth",
        "variance_m2": 25.0,
        "solutions": solutions,
        "input_sha256": {
            name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name, path in (
                ("observations", args.observations),
                ("navigation", args.navigation),
                ("reference", args.reference),
            )
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_new_text(args.output, json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "solutions"}, indent=2))
    assert len(matched) == len(expected) > 0
    assert maxima["residual_m"] < 0.1 and maxima["variance_m2"] < 0.01
    assert maxima["corrected_code_m"] < 1e-5


if __name__ == "__main__":
    main()
