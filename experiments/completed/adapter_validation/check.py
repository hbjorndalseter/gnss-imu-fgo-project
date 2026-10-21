"""Validate the public measurement boundary using pinned provider and C records."""

import argparse
import csv
import importlib
import json
import runpy
import subprocess
import sys
from pathlib import Path

from gnss_imu_fgo.gnss.code_measurement import GpsCode, evaluate_code
from gnss_imu_fgo.io.output import check_new_file, write_new_text

PIN = "5d8968d85902b94e29e5b221e5f7ba35b22ca8a4"


def absolute(gn, time):
    week, sow = gn.time2gpst(time)
    return week * 604800.0 + sow


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ["component", "observations", "navigation", "reference", "output"]:
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    a.output = check_new_file(
        a.output,
        inputs=[a.observations, a.navigation, a.reference],
        protected=[a.component, a.observations.parent, a.navigation.parent],
    )
    if (
        subprocess.check_output(
            ["git", "-C", str(a.component), "rev-parse", "HEAD"], text=True
        ).strip()
        != PIN
    ):
        raise ValueError("Unexpected provider revision")
    sys.path.insert(0, str(a.component / "src"))
    cfg = importlib.import_module("config_f9p")
    sys.modules["__ppk_config"] = cfg
    gn = importlib.import_module("rtkcmn")
    gn.tracelevel(0)
    eph = importlib.import_module("ephemeris")
    cfg.gnss_t = [gn.uGNSS.GPS]
    nav = importlib.import_module("rtkpos").rtkinit(cfg)
    decoder = importlib.import_module("rinex").rnx_decode(cfg)
    decoder.decode_obsfile(nav, str(a.observations), 330)
    decoder.decode_nav(str(a.navigation), nav)
    nav.ion = runpy.run_path(str(Path(__file__).parents[1] / "feasibility/gnss_probe.py"))[
        "gps_ionosphere"
    ](a.navigation)
    with a.reference.open() as f:
        reference = {(int(r["epoch"]), int(r["sat"])): r for r in csv.DictReader(f)}
    errors = {"residual_m": [], "variance_m2": [], "corrected_code_m": []}
    reasons = {}
    matched = 0
    for epoch in list(range(30)) + list(range(300, 330)):
        obs = decoder.obslist[epoch]
        rs, _, clocks, health = eph.satposs(obs, nav)
        for i, sat in enumerate(obs.sat):
            if obs.P[i, 0] <= 0:
                continue
            tx = gn.timeadd(obs.t, -obs.P[i, 0] / gn.rCST.CLIGHT)
            selected = eph.seleph(nav, tx, int(sat))
            if selected is None:
                raise ValueError("Missing ephemeris in validation fixture")
            tx = gn.timeadd(tx, -eph.ephclk(tx, selected))
            pos = gn.ecef2pos(decoder.pos)
            _, direction = gn.geodist(rs[i, :3], decoder.pos)
            az, el = gn.satazel(pos, direction)
            ion = gn.ionmodel(obs.t, pos, az, el, nav.ion) if el > 0 else 0.0
            trop = sum(gn.tropmodel(obs.t, pos, el, 0.7)[:2])
            record = GpsCode(
                f"G{int(sat):02}",
                absolute(gn, obs.t),
                absolute(gn, tx),
                absolute(gn, selected.toe),
                float(obs.P[i, 0]),
                float(obs.S[i, 0]),
                tuple(rs[i, :3]),
                float(clocks[i]),
                float(selected.tgd[0]),
                float(selected.sva),
                int(health[i]),
                float(ion),
                float(trop),
                float(el),
                f"RTKLIB-py@{PIN}; C1C/S1C; broadcast GPS; GPSA/B selected",
            )
            result = evaluate_code(record, decoder.pos, 0.0)
            reasons[result.reason] = reasons.get(result.reason, 0) + 1
            if not result.usable:
                continue
            ref = reference[(epoch, int(sat))]
            matched += 1
            for key, col in [
                ("residual_m", "residual"),
                ("variance_m2", "variance"),
                ("corrected_code_m", "corrected_code"),
            ]:
                errors[key].append(abs(result.terms[key] - float(ref[col])))
            constant = evaluate_code(record, decoder.pos, 0.0, constant_variance_m2=25.0)
            assert constant.terms["residual_m"] == result.terms["residual_m"]
            assert constant.terms["variance_m2"] == 25.0
    report = {
        "matched": matched,
        "reference_records": len(reference),
        "reasons": reasons,
        "max_difference": {k: max(v) for k, v in errors.items()},
        "constant_variance_changes_only_weight": True,
    }
    a.output.parent.mkdir(parents=True, exist_ok=True)
    write_new_text(a.output, json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    assert matched == len(reference)
    assert max(errors["residual_m"]) < 0.1 and max(errors["variance_m2"]) < 0.01


if __name__ == "__main__":
    main()
