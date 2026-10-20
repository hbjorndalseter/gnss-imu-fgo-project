"""Read-only investigation of a completed diagnostic; never fits a trajectory.

Reference-position residuals remove one common receiver clock per epoch only.
They are diagnostic discrepancies at an unresolved physical reference point.
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from pyproj import Transformer

from gnss_imu_fgo.baseline import dump, sha
from gnss_imu_fgo.evaluation.fused import interpolate_reference
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.io.medium import load_ground_truth


def wgs84_ecef(longitude_deg, latitude_deg, height_m):
    """Independent WGS84 forward formula, to audit axis order and height usage."""
    lon, lat = np.deg2rad([longitude_deg, latitude_deg])
    e2 = (1 / 298.257223563) * (2 - 1 / 298.257223563)
    n = 6378137.0 / np.sqrt(1 - e2 * np.sin(lat) ** 2)
    return np.array(
        [
            (n + height_m) * np.cos(lat) * np.cos(lon),
            (n + height_m) * np.cos(lat) * np.sin(lon),
            (n * (1 - e2) + height_m) * np.sin(lat),
        ]
    )


def statistics(values):
    a = np.asarray(values, dtype=float)
    if not len(a) or not np.all(np.isfinite(a)):
        raise ValueError("Finite nonempty diagnostic values required")
    return {
        "count": len(a),
        "mean": float(a.mean()),
        "rms": float(np.sqrt(np.mean(a**2))),
        "min": float(a.min()),
        "max": float(a.max()),
    }


def clock_center(results):
    """Separate common clock from differential residuals with equal code weights."""
    usable = [r for r in results if r.usable]
    if len(usable) < 4:
        raise ValueError("At least four usable codes required for reference diagnostic")
    clock = float(np.mean([r.terms["residual_m"] for r in usable]))
    return clock, {r.satellite: r.terms["residual_m"] - clock for r in usable}


def investigate(run, raw, component, case):
    summary = json.loads((run / "summary.json").read_text())
    if summary["status"] != "completed" or summary["classification"] != "diagnostic_only":
        raise ValueError("A completed diagnostic run is required")
    if case not in summary["results"]:
        raise ValueError("Case must be present in the saved run")
    directory = run / case
    graph = json.loads((directory / "graph-1.json").read_text())
    prep = json.loads((directory / "preparation.json").read_text())
    files = {
        "observations": raw / "gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs",
        "navigation": raw / "gnss/BRDM00DLR_S_20211370000_01D_MN.rnx",
        "truth": raw / "ground_truth/UrbanNav_TST_GT_raw.txt",
        "imu": raw / "imu/xsense_imu_medium_urban1_update.txt",
    }
    before = {k: sha(p) for k, p in files.items()}
    if before != summary["input_sha256"]:
        raise ValueError("Inputs differ from the saved run")
    provider, decoder = load_gps(
        component, files["observations"], files["navigation"], max_epochs=100000
    )
    obs_by_time = {round(provider.absolute(o.t), 6): o for o in decoder.obslist}
    truth = load_ground_truth(files["truth"])
    refs = interpolate_reference(
        truth,
        [e["gps_s"] for e in graph["epochs"]],
        max_gap_s=summary["config"]["reference"]["max_interpolation_gap_s"],
    )
    transform = Transformer.from_crs(4978, 4979, always_xy=True)
    forward = Transformer.from_crs(4979, 4978, always_xy=True)
    independent = []
    for row in truth.itertuples():
        independent.append(
            np.linalg.norm(
                wgs84_ecef(row.longitude_deg, row.latitude_deg, row.height_m)
                - forward.transform(row.longitude_deg, row.latitude_deg, row.height_m)
            )
        )
    rows, sats, up = [], defaultdict(lambda: defaultdict(list)), []
    rotation = np.asarray(prep["enu_to_ecef"])
    policy = summary["measurement_policy"]
    for epoch, ref in zip(graph["epochs"], refs, strict=True):
        if ref["ecef_m"] is None:
            raise ValueError("Reference support incomplete; no silent dropping")
        obs = obs_by_time[round(epoch["gps_s"], 6)]
        evaluated = provider.evaluate(
            obs,
            ref["ecef_m"],
            0.0,
            constant_variance_m2=summary["config"]["settings"]["code_variance_m2"],
            min_elevation_rad=np.deg2rad(policy["min_elevation_deg"]),
            max_ephemeris_age_s=policy["max_ephemeris_age_s"],
        )
        clock, centered = clock_center(evaluated)
        records = {r.satellite: r for r in provider.records(obs, ref["ecef_m"])}
        terms = {}
        for result in evaluated:
            if not result.usable:
                terms[result.satellite] = {"rejection": result.reason}
                continue
            sat = result.satellite
            terms[sat] = {
                **result.terms,
                "clock_removed_residual_m": centered[sat],
                "cn0_dbhz": records[sat].cn0_dbhz,
            }
            sats[sat]["reference_clock_removed_m"].append(centered[sat])
            sats[sat]["elevation_deg"].append(np.rad2deg(result.terms["elevation_rad"]))
            if records[sat].cn0_dbhz is not None:
                sats[sat]["cn0_dbhz"].append(records[sat].cn0_dbhz)
        for sat, value in epoch["code_residuals_m"].items():
            sats[sat]["fused_postfit_m"].append(value)
        height = transform.transform(*epoch["antenna_ecef_m"])[2]
        ref_height = transform.transform(*ref["ecef_m"])[2]
        vertical = float((rotation.T @ (np.asarray(epoch["antenna_ecef_m"]) - ref["ecef_m"]))[2])
        up.append(vertical)
        rows.append(
            {
                "gps_s": epoch["gps_s"],
                "quality": ref["quality"],
                "fused_ellipsoid_height_m": height,
                "reference_ellipsoid_height_m": ref_height,
                "height_difference_m": height - ref_height,
                "local_up_difference_m": vertical,
                "reference_clock_only_m": clock,
                "codes": terms,
            }
        )
    unchanged = before == {k: sha(p) for k, p in files.items()}
    if not unchanged:
        raise ValueError("Raw inputs changed during investigation")
    return {
        "classification": "diagnostic_only",
        "accepted_real_baseline": False,
        "source_run": str(run.resolve()),
        "source_case": case,
        "source_code_revision": summary["code_revision"],
        "artifact_sha256": {
            str(p.relative_to(run)): sha(p)
            for p in [
                run / "summary.json",
                directory / "graph-1.json",
                directory / "preparation.json",
            ]
        },
        "input_sha256": before,
        "raw_files_unchanged": unchanged,
        "independent_ecef_max_difference_m": float(max(independent)),
        "signed_up_difference_m": statistics(up),
        "reference_policy": summary["config"]["reference"]["policy"],
        "interpretation": "Reference positions used only for post-run evaluation; equal-weight clock removal is not calibration, outlier selection or trajectory fitting. Height audit checks implementation consistency, not source datum correctness.",
        "satellites": {
            s: {k: statistics(v) for k, v in fields.items()} for s, fields in sats.items()
        },
        "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "raw", "component", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--case", default="base")
    args = parser.parse_args()
    output = args.output.resolve()
    if any(
        output.is_relative_to(p.resolve())
        for p in (args.run, args.raw, args.component, Path("sources"))
    ):
        parser.error("Output must be outside original results and immutable input folders")
    if output.exists():
        parser.error("Choose a fresh output directory")
    output.mkdir(parents=True)
    try:
        report = investigate(args.run, args.raw, args.component, args.case)
    except Exception as error:
        dump(output / "failure.json", {"status": "failed", "error": str(error)})
        raise
    dump(output / "investigation.json", report)
    print(
        json.dumps(
            {
                k: report[k]
                for k in (
                    "independent_ecef_max_difference_m",
                    "signed_up_difference_m",
                    "satellites",
                )
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
