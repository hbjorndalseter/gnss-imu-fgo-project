"""Export or compare frozen-support Galileo observables, never fit or load truth."""

import argparse
import csv
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.gnss.code_measurement import evaluate_code
from gnss_imu_fgo.gnss.galileo import evaluate_galileo
from gnss_imu_fgo.gnss.load import load_gps, load_gps_galileo
from gnss_imu_fgo.gnss.range_rate import collect_rates
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.workflow import source_hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["gps", "mixed", "compare"], required=True)
    parser.add_argument("--fit", type=Path)
    parser.add_argument("--component", type=Path)
    parser.add_argument("--gps", type=Path)
    parser.add_argument("--mixed", type=Path)
    parser.add_argument("--c-csv", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "compare":
        output = check_new_file(args.output, inputs=[args.gps, args.mixed, args.c_csv])
        gps, mixed = [json.loads(p.read_text()) for p in (args.gps, args.mixed)]
        if (
            gps["input_sha256"] != mixed["input_sha256"]
            or gps["source_sha256"] != mixed["source_sha256"]
        ):
            raise ValueError("GPS/mixed input or source binding differs")
        baseline = {(r["index"], r["satellite"]): r for r in gps["rows"]}
        mixed_gps = {
            (r["index"], r["satellite"]): r for r in mixed["rows"] if r["satellite"].startswith("G")
        }
        if gps["gps_rates"] != mixed["gps_rates"]:
            raise ValueError("GPS Doppler changed under mixed decoder/provider")
        if baseline != mixed_gps:
            raise ValueError("GPS records changed under opt-in decoder/provider")
        gal = {
            (r["index"], r["satellite"]): r
            for r in mixed["rows"]
            if r["satellite"].startswith("E") and r["pseudorange_m"] > 0
        }
        crows = list(csv.DictReader(args.c_csv.open()))
        if {(int(r["index"]), r["satellite"]) for r in crows} != set(gal):
            raise ValueError("Independent C/Python Galileo support differs")
        differences = {
            k: []
            for k in (
                "raw_code",
                "position_m",
                "clock_m",
                "bgd_m",
                "iono_m",
                "trop_m",
                "residual_m",
            )
        }
        admitted, rejected = 0, {}
        for cr in crows:
            r = gal[int(cr["index"]), cr["satellite"]]
            for ck, pk in [("source", "data_source_bits"), ("health", "health")]:
                if int(cr[ck]) != r[pk]:
                    raise ValueError("C/Python selected message differs")
            if abs(float(cr["toe"]) - r["toe_gps_s"] % 604800) > 1e-6:
                raise ValueError("C/Python selected TOE differs")
            receiver = mixed["receiver_ecef_m"]
            # Compare all raw/selected state terms, including rejected health cases.
            differences["raw_code"].append(abs(float(cr["raw_code"]) - r["pseudorange_m"]))
            differences["position_m"].append(
                float(
                    np.linalg.norm(
                        np.array([float(cr[k]) for k in ("x", "y", "z")]) - r["satellite_ecef_m"]
                    )
                )
            )
            for ck, pk, scale, name in [
                ("clock", "satellite_clock_s", 299792458.0, "clock_m"),
                ("bgd", "group_delay_s", 299792458.0, "bgd_m"),
                ("iono", "ionosphere_m", 1.0, "iono_m"),
                ("trop", "troposphere_m", 1.0, "trop_m"),
            ]:
                differences[name].append(abs(float(cr[ck]) - r[pk]) * scale)
            from gnss_imu_fgo.gnss.galileo import GalileoCode

            fields = {k: v for k, v in r.items() if k != "index"}
            result = evaluate_galileo(
                GalileoCode(**fields), receiver, 0.0, constant_variance_m2=100.0
            )
            if result.usable:
                admitted += 1
                differences["residual_m"].append(
                    abs(result.terms["residual_m"] - float(cr["residual"]))
                )
            else:
                rejected[result.reason] = rejected.get(result.reason, 0) + 1
        maximum = {k: max(v, default=0.0) for k, v in differences.items()}
        if any(v > 1e-4 for v in maximum.values()):
            raise ValueError("C/Python observable mismatch: " + str(maximum))
        result = {
            "complete": True,
            "input_sha256": {str(p): sha(p) for p in (args.gps, args.mixed, args.c_csv)},
            "gps_record_parity": len(baseline),
            "gps_rate_parity": len(gps["gps_rates"]),
            "galileo_records": len(gal),
            "usable_at_header_position": admitted,
            "rejections": rejected,
            "max_difference": maximum,
            "limits": "C RINEX/Kepler/clock/atmosphere primitives with explicit ICD I/NAV/BGD pairing. Native C pntpos BGD/variance are not used as an accuracy or variance oracle. Header-position observable comparison, no truth/trajectory fit.",
        }
    else:
        fit_path = args.fit / "review.json"
        if sha(fit_path) != "c132c75c1ba76762cff5230a137c33350d965b1674e9d0de343c6b6d3d381896":
            raise ValueError("Require original frozen development fit review")
        fit = json.loads(fit_path.read_text())
        obs = next(Path(p) for p in fit["input_sha256"] if p.endswith(".obs"))
        nav = next(Path(p) for p in fit["input_sha256"] if p.endswith(".rnx"))
        output = check_new_file(
            args.output, protected=[args.fit, args.component, obs.parent, nav.parent]
        )
        bound = {str(p): sha(p) for p in (fit_path, obs, nav)}
        if any(bound[str(p)] != fit["input_sha256"][str(p)] for p in (obs, nav)):
            raise ValueError("Frozen raw inputs changed")
        indices = sorted(i for c in fit["cases"] for i in c["source_indices"])
        loader = load_gps if args.mode == "gps" else load_gps_galileo
        provider, decoder = loader(args.component, obs, nav, max_epochs=max(indices) + 1)
        rows, rates = [], []
        for index in indices:
            rows.extend(
                {"index": index, **asdict(r)}
                for r in provider.records(decoder.obslist[index], decoder.pos)
            )
            support = [
                r.satellite
                for r in provider.records(decoder.obslist[index], decoder.pos)
                if evaluate_code(r, decoder.pos, 0.0, constant_variance_m2=100.0).usable
            ]
            collected, _ = collect_rates(provider, decoder.obslist[index], decoder.pos, support)
            rates.extend(
                {
                    "index": index,
                    "satellite": r.satellite,
                    "observed_mps": r.observed_mps,
                    "position": r.satellite_ecef_m.tolist(),
                    "velocity": r.satellite_velocity_ecef_mps.tolist(),
                    "clock_drift": r.satellite_clock_drift_sps,
                }
                for r in collected
            )
        if any(sha(Path(p)) != h for p, h in bound.items()):
            raise ValueError("Inputs changed during export")
        result = {
            "input_sha256": bound,
            "source_sha256": source_hashes(),
            "receiver_ecef_m": decoder.pos.tolist(),
            "rows": rows,
            "gps_rates": rates,
            "truth_loaded": False,
            "optimization_run": False,
        }
    write_new_text(output, json.dumps(result, indent=2, allow_nan=False) + "\n")
    print("Wrote", output)


if __name__ == "__main__":
    main()
