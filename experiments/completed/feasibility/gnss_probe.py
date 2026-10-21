"""Read-only GPS component probe; pinned external RTKLIB-py checkout required."""

import argparse
import csv
import importlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from gnss_imu_fgo.io.output import check_new_file, write_new_text

PIN = "5d8968d85902b94e29e5b221e5f7ba35b22ca8a4"


def gps_ionosphere(path):
    gps_ion = np.zeros((2, 4))
    found = set()
    with path.open() as stream:
        for line in stream:
            if "END OF HEADER" in line:
                break
            if line[:4] in ["GPSA", "GPSB"]:
                index = 0 if line[:4] == "GPSA" else 1
                gps_ion[index] = [
                    float(line[5 + 12 * k : 17 + 12 * k].replace("D", "E")) for k in range(4)
                ]
                found.add(index)
    if found != {0, 1}:
        raise ValueError("GPS ionosphere coefficients required for this probe")
    return gps_ion


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--component", type=Path, required=True)
    p.add_argument("--observations", type=Path, required=True)
    p.add_argument("--navigation", type=Path, required=True)
    p.add_argument("--reference", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--spp-reference", type=Path)
    args = p.parse_args()
    args.output = check_new_file(
        args.output,
        inputs=[args.observations, args.navigation, args.reference],
        protected=[args.component, args.observations.parent, args.navigation.parent],
    )
    if args.spp_reference and args.output == args.spp_reference.resolve():
        raise ValueError("Output aliases SPP reference")
    revision = subprocess.check_output(
        ["git", "-C", str(args.component), "rev-parse", "HEAD"], text=True
    ).strip()
    if revision != PIN:
        raise ValueError("Wrong RTKLIB-py revision")
    for path in [args.observations, args.navigation, args.reference]:
        if not path.is_file():
            raise FileNotFoundError(path)
    sys.path.insert(0, str(args.component / "src"))
    cfg = importlib.import_module("config_f9p")
    sys.modules["__ppk_config"] = cfg  # upstream config convention; no checkout writes
    gn = importlib.import_module("rtkcmn")
    gn.tracelevel(0)
    rn = importlib.import_module("rinex")
    eph = importlib.import_module("ephemeris")
    init = importlib.import_module("rtkpos").rtkinit
    cfg.gnss_t = [gn.uGNSS.GPS]
    nav = init(cfg)
    decoder = rn.rnx_decode(cfg)
    decoder.decode_obsfile(nav, str(args.observations), 30)
    decoder.decode_nav(str(args.navigation), nav)
    # Mixed navigation headers include QZSA/B after GPSA/B. Upstream overwrites
    # the GPS coefficients with QZSS values; restore GPS explicitly at boundary.
    gps_ion = gps_ionosphere(args.navigation)
    nav.ion = gps_ion
    position = gn.ecef2pos(decoder.pos)
    with args.reference.open() as stream:
        reference = {
            (round(float(row["sow"]), 6), int(row["sat"])): row for row in csv.DictReader(stream)
        }
    differences = {
        key: []
        for key in ["code_m", "cn0_dbhz", "position_m", "clock_s", "range_m", "iono_m", "trop_m"]
    }
    rejects, rows = [], []
    for obs in decoder.obslist:
        sow = gn.time2gpst(obs.t)[1]
        rs, _, clocks, health = eph.satposs(obs, nav)
        for i, sat in enumerate(obs.sat):
            if obs.P[i, 0] <= 0:
                continue
            selected = eph.seleph(nav, obs.t, int(sat))
            age = abs(gn.timediff(obs.t, selected.toe)) if selected is not None else float("inf")
            if selected is None or health[i] != 0 or age > 7200 or not np.any(rs[i, :3]):
                rejects.append([sow, int(sat), "missing/unhealthy/stale"])
                continue
            ref = reference.get((round(sow, 6), int(sat)))
            if ref is None or int(ref["health"]) != 0:
                rejects.append([sow, int(sat), "unmatched/unhealthy C reference"])
                continue
            distance, direction = gn.geodist(rs[i, :3], decoder.pos)
            az, el = gn.satazel(position, direction)
            iono = gn.ionmodel(obs.t, position, az, el, nav.ion) if el > 0 else 0.0
            trop = sum(gn.tropmodel(obs.t, position, el, 0.7)[:2])
            delta = [
                abs(obs.P[i, 0] - float(ref["code"])),
                abs(obs.S[i, 0] - float(ref["cn0"])),
                np.linalg.norm(rs[i, :3] - [float(ref[k]) for k in ["x", "y", "z"]]),
                abs(clocks[i] - float(ref["clock_s"])),
                abs(distance - float(ref["range_m"])),
                abs(iono - float(ref["iono_m"])),
                abs(trop - float(ref["trop_m"])),
            ]
            for key, value in zip(differences, delta, strict=True):
                differences[key].append(float(value))
            rows.append(
                {
                    "sow": sow,
                    "sat": int(sat),
                    "code_m": obs.P[i, 0],
                    "cn0_dbhz": obs.S[i, 0],
                    "position_ecef_m": rs[i, :3].tolist(),
                    "clock_s": clocks[i],
                    "age_s": age,
                }
            )
    maxima = {key: max(value, default=None) for key, value in differences.items()}
    tolerances = dict(zip(differences, [1e-5, 0.01, 0.1, 1e-9, 0.1, 0.1, 0.1], strict=True))
    result = {
        "revision": revision,
        "epochs": len(decoder.obslist),
        "matched": len(rows),
        "rejected": rejects,
        "max_differences": maxima,
        "tolerances": tolerances,
        "records": rows,
        "passed": bool(rows)
        and len(rows) == len(reference)
        and all(maxima[k] <= v for k, v in tolerances.items()),
        "c_reference_records": len(reference),
    }
    if args.spp_reference:
        # Diagnostic only: upstream SPP has different weighting and mapping.
        spp = importlib.import_module("pntpos")
        reference_spp = {}
        for line in args.spp_reference.read_text().splitlines():
            if not line or line.startswith("%"):
                continue
            fields = line.split()
            stamp = np.datetime64(fields[0].replace("/", "-") + "T" + fields[1])
            sow = float((stamp - np.datetime64("2021-05-16T00:00:00")) / np.timedelta64(1, "s"))
            reference_spp[round(sow, 2)] = np.array([float(x) for x in fields[2:5]])
        nav.cnr_min = [0, 0]
        nav.elmin = np.deg2rad(10.0)
        nav.x[:3] = decoder.pos
        distances = []
        solutions = 0
        for obs in decoder.obslist:
            solution = spp.pntpos(obs, nav)
            if solution.stat == gn.SOLQ_SINGLE:
                solutions += 1
                sow = gn.time2gpst(obs.t)[1]
                nearest = min(reference_spp, key=lambda t: abs(t - sow)) if reference_spp else None
                ref = (
                    reference_spp[nearest]
                    if nearest is not None and abs(nearest - sow) <= 0.02
                    else None
                )
                if ref is not None:
                    distances.append(float(np.linalg.norm(solution.rr[:3] - ref)))
        result["standalone_diagnostic"] = {
            "python_solutions": solutions,
            "c_solutions": len(reference_spp),
            "matched_solutions": len(distances),
            "max_3d_difference_m": max(distances, default=None),
            "median_3d_difference_m": float(np.median(distances)) if distances else None,
            "accepted": False,
            "reason": "Native SPP mapping/variance and validity logic not aligned; no equivalence claim",
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_new_text(args.output, json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "records"}, indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
