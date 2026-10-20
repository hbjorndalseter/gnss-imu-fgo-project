"""Fetch a bounded, pinned GSDC schema sample and inspected reference sources.

No Kaggle login, full dataset download, source execution or estimator changes.
"""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

from gnss_imu_fgo.io.output import check_new_file, write_new_text

SAMPLE_REPO = "Stanford-NavLab/gnss_lib_py"
SAMPLE_PIN = "3a5c43cdf9121b68414ec87cd3666b761f0faf8d"
SAMPLE_ROOT = "data/unit_test/google_decimeter_2023/2023-09-07-18-59-us-ca/pixel7pro"
REFERENCE_REPO = "taroz/gsdc2023"
REFERENCE_PIN = "29923f9f370f09ebc00f96d8cca375007a18e7d5"
SAMPLE_FILES = ("device_gnss.csv", "gnss_log.txt", "ground_truth.csv")
REFERENCE_FILES = (
    "README.md",
    "run_fgo.m",
    "preprocessing.m",
    "fgo_gnss.m",
    "fgo_gnss_imu.m",
    "parameters.m",
    "functions/imuprocessing.m",
    "functions/deviceimu2imu.m",
    "functions/add_position_offset.m",
    "functions/gnsslog2obs.m",
)
MAX_FILE_BYTES = 2_000_000


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = check_new_file(args.output)
    output.mkdir(parents=True, exist_ok=False)
    records = []
    try:
        for kind, repo, pin, files in (
            ("sample", SAMPLE_REPO, SAMPLE_PIN, SAMPLE_FILES),
            ("reference", REFERENCE_REPO, REFERENCE_PIN, REFERENCE_FILES),
        ):
            for name in files:
                upstream = f"{SAMPLE_ROOT}/{name}" if kind == "sample" else name
                url = f"https://raw.githubusercontent.com/{repo}/{pin}/{upstream}"
                with urlopen(
                    Request(url, headers={"User-Agent": "gnss-dataset-assessment"}), timeout=30
                ) as response:
                    data = response.read(MAX_FILE_BYTES + 1)
                if len(data) > MAX_FILE_BYTES:
                    raise ValueError("Public sample exceeded bounded download size")
                target = output / kind / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(data)
                records.append(
                    {
                        "kind": kind,
                        "repository": repo,
                        "revision": pin,
                        "upstream_path": upstream,
                        "url": url,
                        "local_path": str(target.relative_to(output)),
                        "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest(),
                    }
                )
        write_new_text(
            output / "manifest.json",
            json.dumps(
                {
                    "complete": True,
                    "scope": "Public unit-test fixture, not a full training drive",
                    "files": records,
                },
                indent=2,
            )
            + "\n",
        )
        print(
            json.dumps(
                {"complete": True, "files": len(records), "bytes": sum(r["bytes"] for r in records)}
            )
        )
    except Exception as error:
        write_new_text(
            output / "failure.json",
            json.dumps({"complete": False, "downloaded": records, "error": str(error)}, indent=2)
            + "\n",
        )
        raise


if __name__ == "__main__":
    main()
