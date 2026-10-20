"""Build a pinned C RTKLIB probe in a disposable output tree (macOS/Linux)."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

PIN = "71db0ffa0d9735697c6adfd06fdf766d0e5ce807"


from gnss_imu_fgo.io.output import check_new_file


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rtklib", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output = check_new_file(args.output, protected=[args.rtklib])
    args.output.mkdir(parents=True, exist_ok=False)
    revision = subprocess.check_output(
        ["git", "-C", str(args.rtklib), "rev-parse", "HEAD"], text=True
    ).strip()
    if revision != PIN:
        raise ValueError("Wrong C RTKLIB revision")
    root = args.output.resolve() / "rtklib"
    for relative in ["src", "app/rnx2rtkp"]:
        shutil.copytree(
            args.rtklib / relative,
            root / relative,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("*.o", "rnx2rtkp"),
        )
    # Only disposable build copy changes; upstream checkout is left intact.
    source = root / "src/rtkcmn.c"
    source.write_text(
        source.read_text().replace(
            "#define _POSIX_C_SOURCE 199309", "#define _POSIX_C_SOURCE 200809L"
        )
    )
    build = root / "app/rnx2rtkp/gcc"
    command = ["make", "-C", str(build), "-j4"]
    if sys.platform == "darwin":
        command.append("LDLIBS=-lm")
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "build.log").open("w") as log:
        subprocess.run(command, stdout=log, stderr=log, check=True)
        objects = sorted(
            str(p) for p in build.glob("*.o") if p.name not in ["rnx2rtkp.o", "postpos.o"]
        )
        subprocess.run(
            [
                "cc",
                "-O2",
                "-DENAGLO",
                "-DENAQZS",
                "-DENAGAL",
                "-DNFREQ=3",
                "-I" + str(root / "src"),
                str(Path(__file__).with_name("rtklib_probe.c")),
                *objects,
                "-lm",
                "-o",
                str(args.output / "rtklib-probe"),
            ],
            stdout=log,
            stderr=log,
            check=True,
        )
    print("Built", args.output / "rtklib-probe", "and", build / "rnx2rtkp")


if __name__ == "__main__":
    main()
