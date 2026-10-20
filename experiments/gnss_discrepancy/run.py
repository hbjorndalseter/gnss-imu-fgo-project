"""Build pinned C diagnostics and run the two predetermined segments."""

import argparse
import subprocess
import sys
from pathlib import Path

from gnss_imu_fgo.io.output import check_new_file


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ["rtklib", "component", "observations", "navigation", "output"]:
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    a.output = check_new_file(
        a.output, protected=[a.component, a.rtklib, a.observations.parent, a.navigation.parent]
    )
    a.output.mkdir(parents=True, exist_ok=False)
    directory = Path(__file__).resolve().parent
    build = a.output.resolve() / "build"
    subprocess.run(
        [
            sys.executable,
            str(directory.parent / "feasibility/build_reference.py"),
            "--rtklib",
            str(a.rtklib),
            "--output",
            str(build),
        ],
        check=True,
    )
    source = build / "rtklib/src"
    objects = sorted(
        str(p)
        for p in (build / "rtklib/app/rnx2rtkp/gcc").glob("*.o")
        if p.name not in ["rnx2rtkp.o", "postpos.o", "pntpos.o"]
    )
    executable = build / "discrepancy-probe"
    subprocess.run(
        [
            "cc",
            "-O2",
            "-DENAGLO",
            "-DENAQZS",
            "-DENAGAL",
            "-DNFREQ=3",
            "-I" + str(source),
            str(directory / "c_probe.c"),
            *objects,
            "-lm",
            "-o",
            str(executable),
        ],
        check=True,
    )
    measurements = a.output / "c-measurements.csv"
    solutions = a.output / "c-solutions.csv"
    subprocess.run(
        [
            str(executable),
            str(a.observations),
            str(a.navigation),
            str(measurements),
            str(solutions),
        ],
        check=True,
    )
    subprocess.run(
        [
            sys.executable,
            str(directory / "investigate.py"),
            "--component",
            str(a.component),
            "--observations",
            str(a.observations),
            "--navigation",
            str(a.navigation),
            "--c-measurements",
            str(measurements),
            "--c-solutions",
            str(solutions),
            "--output",
            str(a.output / "report.json"),
        ],
        check=True,
    )


if __name__ == "__main__":
    main()
