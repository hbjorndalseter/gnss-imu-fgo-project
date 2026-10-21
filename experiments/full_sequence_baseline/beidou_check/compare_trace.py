import re
import sys
from pathlib import Path

import numpy as np

from gnss_imu_fgo.gnss.beidou import (
    C,
    calendar_gps_seconds,
    parse_navigation,
    parse_observations,
    satellite_clock_polynomial,
    satellite_position_clock,
    select_ephemeris,
)

nav = parse_navigation(sys.argv[1])
obs = parse_observations(sys.argv[2])
rows = []
for line in Path(sys.argv[3]).read_text().splitlines():
    m = re.match(
        r"4 (\d+)/(\d+)/(\d+) (\d+):(\d+):([\d.]+) sat=\s*(\d+) rs=\s*(\S+)\s+(\S+)\s+(\S+) dts=\s*(\S+)",
        line,
    )
    if m:
        t = calendar_gps_seconds(*[int(x) for x in m.groups()[:5]], float(m.group(6)))
        rows.append(
            (
                t,
                int(m.group(7)),
                np.array([float(m.group(i)) for i in (8, 9, 10)]),
                float(m.group(11)) * 1e-9,
            )
        )
OFF = 105
dp, dc, n, geo = [], [], 0, 0
for t, sat, rs, dts in rows:
    prn = sat - OFF
    rx = min(obs, key=lambda k: abs(k - t))
    code = obs[rx][prn][0]
    if not np.isfinite(code):
        skipped = globals().get("skipped", 0) + 1
        globals()["skipped"] = skipped
        continue
    tx = rx - code / C
    eph = select_ephemeris(nav, prn, tx)
    tx -= satellite_clock_polynomial(eph, tx)
    pos, clk = satellite_position_clock(eph, tx)
    assert abs(tx - t) < 1e-6, tx - t
    dp.append(np.linalg.norm(pos - rs))
    dc.append(abs(clk - dts))
    n += 1
    geo += prn <= 5 or prn >= 59
print(f"compared {n} satellite states ({geo} GEO), prns {sorted({s - OFF for _, s, _, _ in rows})}")
print(
    f"max position difference {max(dp) * 1000:.3f} mm (RTKLIB prints 1 mm resolution); max clock difference {max(dc) * 1e12:.3f} ps (prints 1 ps)"
)
print("skipped (no B1I code; RTKLIB used B2I):", globals().get("skipped", 0))
