# Run the checks yourself

Run commands from the repository root. Python 3.12 and `uv` are required. `uv sync --locked` installs the package and dependencies into `.venv`; it does not install the external GNSS component or download UrbanNav data.

## First run: no dataset needed

```sh
uv sync --locked
uv run pytest
uv run ruff check .
uv run python tools/check_repository_links.py
uv run python tools/synthetic_fusion.py --output results/full_sequence/synthetic_fusion.json
```

Expected: all tests, Ruff and the link check pass. The synthetic run prints three solves (no outage, outage, doubled code sigma) with position errors near machine precision and `repeat_identical_without_runtime: true`. The older prepared-input check (`tools/prepared_fusion.py`) was retired from main under D60 and is at the tag `evaluation-frozen`. Output paths must be new: the scripts refuse to overwrite an existing file. These are ideal synthetic scenarios; they check mechanics, not real accuracy or calibrated uncertainty.

## External GNSS component

Real-data commands need a separate clean RTKLIB-py checkout at the pinned revision:

```sh
git clone https://github.com/rtklibexplorer/RTKLIB-py.git /path/to/RTKLIB-py
git -C /path/to/RTKLIB-py checkout 5d8968d85902b94e29e5b221e5f7ba35b22ca8a4
```

Do not modify the checkout or use a moving branch. Run each command that loads it in a fresh Python process, because upstream uses global imports.

## RTKLIB single-point reference (exit criterion 2)

Requires the RTKLIB `rnx2rtkp` binary and the Medium raw files listed in the [manifest](../data/UrbanNav-HK-Medium-Urban-1.manifest.yaml). Build `rnx2rtkp` from C RTKLIB 2.4.3 b34 (`180043ee`), and the chi-square-disabled variant with `experiments/rtklib_reference/disable-chisquare.patch`; see the [experiment README](../experiments/rtklib_reference/README.md) for build notes and results.

```sh
RNX2RTKP=/path/to/rnx2rtkp MEDIUM_RAW=/absolute/path/to/HK-Medium-Urban-1/raw \
  experiments/rtklib_reference/run.sh results/full_sequence/rtklib_reference/no_chi2
```

The evaluator matches the nearest GPST truth epoch within 0.5 s and applies no physical reference-point correction. It reports horizontal, vertical and 3D RMSE/mean/STD/max and availability over the 787 truth epochs.

## Full-sequence fused run (exit criterion 3)

Needs the external GNSS component, the Medium raw files and, for the same-epoch comparison, an RTKLIB `.pos` from the step above. Takes about 12 minutes on one core.

```sh
MEDIUM_RAW=/absolute/path/to/HK-Medium-Urban-1/raw COMPONENT=/path/to/RTKLIB-py \
RTKLIB_POS=results/full_sequence/rtklib_reference/no_chi2/f9p_all.pos \
  experiments/full_sequence_baseline/run.sh results/full_sequence/fused_baseline/base
```

Outputs: `summary.json` (metrics, counts, hashes), `graph.json` (full solution), `trajectory.csv` and `errors.png`. See the [experiment README](../experiments/full_sequence_baseline/README.md).

## Uncertainty-model comparison (sprint 03)

The protocol runner `python -m gnss_imu_fgo.uncertainty_comparison` (plan, carry, VCE steps, final cells, `score`) is described with its current run flow in the [experiment README](../experiments/uncertainty_model_comparison/README.md). Every step refuses to run if HEAD differs from the root's planned commit, so do not merge while a root still has steps to run. `--max-epochs N` on `plan` gives a truth-free smoke of the whole chain.

## Deep adapter checks and the Medium identity proof (D56)

Commands and expected outcomes are in the [experiment README](../experiments/uncertainty_model_comparison/README.md#deep-adapter-d56): the ROS IMU reader check against Medium's own export, the truth-blind Deep readiness report and smoke, the solve-input fingerprints of every Medium solve at two revisions (`tools/solve_input_fingerprint.py`), and the end-to-end rerun comparison (`tools/medium_identity_check.py`). Deep runs refuse anything but `--max-epochs` until the Deep evaluation is frozen.

## If a command fails

- Import failure: run `uv sync --locked` and use this repository's `.venv`, not a system Python.
- Missing raw or reference file: check the manifest and your variables; a clone contains no data or results.
- Wrong component revision or conflicting imports: use the pinned clean checkout and a fresh process.
- IMU support/gap error: keep the failure and inspect the interval. Do not extrapolate or relax thresholds to obtain a pass.
- Solver error or iteration limit: keep the report and inputs; numerical completion alone does not establish navigation quality.

Legacy commands for the windowed experiments are in the [pre-cleanup testing guide](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/5be4a719b0ff6df780e6845a65266b8cd74c23e0/docs/testing.md).
