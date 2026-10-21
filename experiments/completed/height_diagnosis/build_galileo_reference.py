"""Build a fresh pinned Galileo-capable C reference without changing upstream."""

import argparse
import json
import shutil
import subprocess
from pathlib import Path

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.io.output import check_new_file

PIN = "180043ee24b6d2b168f98b64be15f69d50046b1a"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rtklib", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if (
        subprocess.check_output(
            ["git", "-C", str(args.rtklib), "rev-parse", "HEAD"], text=True
        ).strip()
        != PIN
    ):
        raise ValueError("Wrong C reference revision")
    if subprocess.check_output(
        ["git", "-C", str(args.rtklib), "status", "--porcelain", "--untracked-files=no"], text=True
    ).strip():
        raise ValueError("C reference tracked files modified")
    output = check_new_file(args.output, protected=[args.rtklib])
    output.mkdir(parents=True, exist_ok=False)
    root = output / "rtklib"
    for relative in ("src", "app/consapp/rnx2rtkp"):
        shutil.copytree(
            args.rtklib / relative,
            root / relative,
            ignore=shutil.ignore_patterns("*.o", "rnx2rtkp"),
        )
    common = root / "src/rtkcmn.c"
    common.write_text(
        common.read_text().replace(
            "#define _POSIX_C_SOURCE 199309", "#define _POSIX_C_SOURCE 200809L"
        )
    )
    build = root / "app/consapp/rnx2rtkp/gcc"
    commands = [["make", "-C", str(build), "-j4", "LDLIBS=-lm"]]
    with (output / "build.log").open("x") as log:
        subprocess.run(commands[0], check=True, stdout=log, stderr=log)
        objects = sorted(
            str(p) for p in build.glob("*.o") if p.name not in ("rnx2rtkp.o", "postpos.o")
        )
        probe = Path(__file__).with_name("galileo_probe.c")
        commands.append(
            [
                "cc",
                "-O2",
                "-DENAGLO",
                "-DENAQZS",
                "-DENAGAL",
                "-DENACMP",
                "-DENAIRN",
                "-DNFREQ=5",
                "-I" + str(root / "src"),
                str(probe),
                *objects,
                "-lm",
                "-o",
                str(output / "galileo-probe"),
            ]
        )
        subprocess.run(commands[1], check=True, stdout=log, stderr=log)
    (output / "manifest.json").write_text(
        json.dumps(
            {
                "revision": PIN,
                "commands": commands,
                "upstream_source_sha256": {
                    str(p.relative_to(args.rtklib)): sha(p)
                    for p in (args.rtklib / "src").glob("*.[ch]")
                },
                "probe_sha256": sha(probe),
                "binary_sha256": sha(output / "galileo-probe"),
                "only_disposable_source_change": "POSIX feature macro for platform compatibility",
            },
            indent=2,
        )
        + "\n"
    )
    print("Built", output / "galileo-probe")


if __name__ == "__main__":
    main()
