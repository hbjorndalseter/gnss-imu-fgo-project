"""Read the needed RINEX observations and scan navigation-message epochs."""

from __future__ import annotations

import gzip
import re
import warnings
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import georinex as gr

_NAV_RECORD = re.compile(r"^([A-Z]\d{2})\s+\d{4}\s")


def load_gps_code_observations(path: str | Path):
    """Load GPS L1 C/A pseudorange and signal strength from RINEX 3.

    GeoRINEX currently emits xarray future warnings for ordinary observation
    concatenation. They are suppressed only during this library call.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        data = gr.load(path, use={"G"}, meas=["C1C", "S1C"])
    if "C1C" not in data:
        raise ValueError("No GPS C1C pseudorange observations found")
    return data


def scan_navigation_epochs(path: str | Path) -> dict[str, list[datetime]]:
    """Index RINEX 3 navigation record headers without loading all orbit fields."""
    opener = gzip.open if str(path).endswith(".gz") else open
    records: dict[str, list[datetime]] = defaultdict(list)
    with opener(path, "rt", errors="replace") as stream:
        for line in stream:
            if "END OF HEADER" in line:
                break
        else:
            raise ValueError("RINEX navigation header is incomplete")
        for line in stream:
            match = _NAV_RECORD.match(line)
            if match is None:
                continue
            try:
                epoch = datetime.strptime(line[4:23], "%Y %m %d %H %M %S")  # noqa: DTZ007
            except ValueError:
                continue
            records[match.group(1)].append(epoch)
    if not records:
        raise ValueError("No RINEX navigation records found")
    return dict(records)
