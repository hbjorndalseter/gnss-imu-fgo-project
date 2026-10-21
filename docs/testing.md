# Run the checks yourself

Run commands from the repository root. Python 3.12 and `uv` are required. `uv sync --locked` installs the package and dependencies into `.venv`; it does not install the external GNSS component or download UrbanNav data.

## First run: no dataset needed

```sh
uv sync --locked
uv run pytest
uv run ruff check .
uv run python tools/check_repository_links.py
uv run python tools/prepared_fusion.py --output results/full_sequence/synthetic_prepared.json
```

Expected: all tests, Ruff and the link check pass. The prepared run prints `optimized`, a position error below 0.001 m, a recorded inertial-outage fallback and `repeat_identical: true`. Output paths must be new: the scripts refuse to overwrite an existing file. These are ideal synthetic scenarios; they check mechanics, not real accuracy or calibrated uncertainty.

## External GNSS component

Real-data commands need a separate clean RTKLIB-py checkout at the pinned revision:

```sh
git clone https://github.com/rtklibexplorer/RTKLIB-py.git /path/to/RTKLIB-py
git -C /path/to/RTKLIB-py checkout 5d8968d85902b94e29e5b221e5f7ba35b22ca8a4
```

Do not modify the checkout or use a moving branch. Run each command that loads it in a fresh Python process, because upstream uses global imports.

## RTKLIB single-point reference (exit criterion 2)

Requires the RTKLIB `rnx2rtkp` binary and the Medium raw files listed in the [manifest](../data/UrbanNav-HK-Medium-Urban-1.manifest.yaml). The existing configuration is GPS-only; the all-constellation configuration is the next task.

```sh
MEDIUM_RAW=/absolute/path/to/HK-Medium-Urban-1/raw
mkdir -p results/full_sequence
rnx2rtkp -k config/medium_rtklib_gps_single.conf \
  -o results/full_sequence/rtklib_gps_single.pos \
  "$MEDIUM_RAW/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs" \
  "$MEDIUM_RAW/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx"
uv run python -m gnss_imu_fgo.evaluation.rtklib_reference \
  results/full_sequence/rtklib_gps_single.pos \
  --truth "$MEDIUM_RAW/ground_truth/UrbanNav_TST_GT_raw.txt" \
  --output results/full_sequence/rtklib_gps_single_summary.json
```

The evaluator matches the nearest GPST truth epoch within 0.5 s and applies no physical reference-point correction.

## If a command fails

- Import failure: run `uv sync --locked` and use this repository's `.venv`, not a system Python.
- Missing raw or reference file: check the manifest and your variables; a clone contains no data or results.
- Wrong component revision or conflicting imports: use the pinned clean checkout and a fresh process.
- IMU support/gap error: keep the failure and inspect the interval. Do not extrapolate or relax thresholds to obtain a pass.
- Solver error or iteration limit: keep the report and inputs; numerical completion alone does not establish navigation quality.

Legacy commands for the windowed experiments are in the [pre-cleanup testing guide](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/5be4a719b0ff6df780e6845a65266b8cd74c23e0/docs/testing.md).
