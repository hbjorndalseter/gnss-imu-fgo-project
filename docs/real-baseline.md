# Run the real Medium diagnostic

The complete command now exists: `python -m gnss_imu_fgo.baseline`. It loads real GNSS/IMU, validates the fixed segment, prepares seeds, runs batch fusion, then reads truth for evaluation and saves reports/CSVs/plots. It does **not** certify a calibrated baseline. Every summary records `classification: diagnostic_only` and `accepted_real_baseline: false`.

## Setup and first run

From the repository root:

```sh
uv sync --locked
uv run pytest
uv run ruff check .
```

Use a clean RTKLIB-py checkout pinned to `5d8968d85902b94e29e5b221e5f7ba35b22ca8a4` and the existing Medium `raw/` folder; [testing](testing.md#read-only-medium-timestamp-diagnostic) explains component setup. Set these to real paths:

```sh
MEDIUM_RAW=/absolute/path/to/HK-Medium-Urban-1/raw
COMPONENT=/absolute/path/to/RTKLIB-py
```

First check paths, hashes, segment coverage and initialization without optimization:

```sh
uv run python -m gnss_imu_fgo.baseline \
  --raw "$MEDIUM_RAW" --component "$COMPONENT" \
  --output results/medium_preflight --preflight
```

Then run the base diagnostic twice to assess reproducibility:

```sh
uv run python -m gnss_imu_fgo.baseline \
  --raw "$MEDIUM_RAW" --component "$COMPONENT" \
  --output results/medium_base --repeat 2
```

Run all predeclared lever/noise cases, without selecting a preferred calibration from truth error:

```sh
uv run python -m gnss_imu_fgo.baseline \
  --raw "$MEDIUM_RAW" --component "$COMPONENT" \
  --output results/medium_sensitivity --case all --repeat 2
```

Each invocation is a fresh process. Choose a **new output directory for each invocation**; existing output directories are refused to preserve evidence. `--case` accepts `base`, `lever_plus`, `lever_minus`, `noise_high`, or `all`. `--repeat` is 1 by default or 2 for exact graph-output comparison. Full-drive extension is not an accepted next step until the short-segment limitations are resolved.

## Frozen diagnostic protocol

[config/medium_diagnostic.yaml](../config/medium_diagnostic.yaml) is runnable and distinct from the older input-inventory YAML files. Default segment: GPS week 2158, SOW **95594.006–95603.006 inclusive**, ten original GNSS epochs (indices 1–10), nine seconds of IMU. This is an existing discovery/debugging interval, not held-out evaluation. It excludes the first unsupported IMU edge for the already-established coverage reason, not favorable truth performance. Counts, boundaries, regular cadence and all four raw input SHA-256 values must match; no silent dropping, extension or segment reselection.

Initialization uses the checked first GNSS antenna fix, an interpolated Xsens AHRS quaternion as an assumed body-to-ENU seed, a five-second offline GNSS position difference for velocity, and explicit zero accel/gyro bias. AHRS is used only for the initial seed, never as an independent factor or truth. GNSS-derived priors are correlated with GNSS factors; local marginals are not statistically calibrated. Later seeds use the existing explicit GNSS/inertial policy. No truth positions/attitudes enter fitting or initialization; truth positions are parsed after optimization.

Current parameter values are **engineering hypotheses**, not estimated sensor calibration or justified uncertainty bounds:

| Item | Base diagnostic | Interpretation |
| --- | --- | --- |
| Code variance | 100 m² | Constant variance; 10° mask / 7200 s ephemeris-age policy |
| Accel/gyro white density | 0.1 (m/s²)/√Hz; 0.01 (rad/s)/√Hz | Not a conversion of UrbanNav `_n` |
| Accel/gyro bias-walk density | 0.01 / 0.001 in corresponding bias units per √s | Brownian hypothesis; not UrbanNav `_w` bias instability |
| Initial attitude / position prior sigmas | 0.2 rad / 30 m per axis | Regularization assumptions, not validated independent measurements |
| Velocity / accel-bias / gyro-bias prior sigmas | 10 m/s / 0.2 m/s² / 0.02 rad/s | Supplied-seed uncertainty hypotheses |
| Maximum IMU source gap | 0.02 s | Explicit diagnostic threshold; no extrapolation |
| Lever arm | Zero in base | Placeholder with unresolved physical mapping |

Lever cases use both signs of the published `[0,0.86,-0.31]` m solely as interpretation sensitivities; they do not assign that vector to the splitter antenna. `noise_high` doubles continuous white and bias-walk densities with other settings unchanged. These cases do not bound every possible calibration error and are not weighting-method comparisons. Do not choose the lowest-error case as calibration.

## Read the outputs

- Root `summary.json`: status, assumptions/config, selected original indices, input/config/source hashes, code revision/dirty state, component/environment, per-case metrics, runtime and raw-file immutability check.
- Each case's `preparation.json`: initialization provenance, starting velocity/rotation, frame and IMU piece counts.
- `graph-1.json` (and `graph-2.json`): trajectory, velocity/bias/clock, residuals, IMU-position marginals, rejection/slicing information, costs and optimizer iterations; retained before evaluation/plotting.
- `report.json`: final graph, repeat result, per-run timings and raw-reference metrics.
- `trajectory.csv`, `errors.csv`, `diagnostics.png`: estimates, aligned discrepancies and readable plots. These are local outputs excluded from Git.

`completed` requires no optimizer iteration-limit flag and, when requested, identical repeated graph output. It is numerical completion, **not physical accuracy acceptance**. Errors/iteration/repeat failures exit nonzero with a root failure report identifying phase and error; already-written case artifacts remain. Existing outputs, raw data, component checkout and synced sources are protected from output writes.

Reference positions are linearly interpolated in ECEF only inside truth support and across gaps ≤1.1 s. All Q categories are retained; interpolated rows use the worse bracketing Q. Metrics include horizontal, absolute vertical and 3D RMSE/median/p95/max, Q strata, truth-match coverage and common-epoch GNSS-seed/fused comparisons. Reported point is estimated antenna versus raw truth export; its physical offset is unresolved. These are point-qualified discrepancies, not corrected IMU errors. No covariance coverage/NEES claim is made. A failed batch must be counted as failed; do not report only successful cases/segments.

## What remains scientifically open

The runner/testing workflow is implemented. A validated real baseline still needs the signed antenna/truth mapping, documented noise interpretation, justified initial-state/reference uncertainty and suitability of the short local-frame model. [Calibration contract](calibration-contract.md) retains the author questions and sources. The current diagnostic is the way to inspect execution and failure behavior while those questions remain open; it does not establish scientific acceptance or demonstrate a positioning gain. The later user-authorized [classical engineering comparison](../experiments/completed/observation_quality/report.md) includes robust loss under fixed controls; adaptive weighting and physical acceptance remain gated.

## Investigate saved results

To inspect satellite residuals and the vertical discrepancy without changing or refitting a saved trajectory:

```sh
uv run python -m gnss_imu_fgo.evaluation.investigate \
  --run results/medium_base --raw "$MEDIUM_RAW" --component "$COMPONENT" \
  --output results/medium_investigation
```

The output `investigation.json` records input/artifact hashes, signed vertical discrepancies, ellipsoidal heights, an independent WGS84 forward-coordinate check, and satellite-level residuals/elevation/CN0. It evaluates the original correction model at reference positions and removes one equal-weight receiver clock per epoch. This is post-run evaluation, not a fit of geometry, noise or trajectory. The unresolved reference point remains a limitation. Fresh output directories are required; input/results/component/source folders are protected. Failures retain `failure.json`.

A separate manufacturer-nominal white-noise hypothesis is available:

```sh
uv run python -m gnss_imu_fgo.baseline \
  --config config/medium_manufacturer_noise.yaml \
  --raw "$MEDIUM_RAW" --component "$COMPONENT" \
  --output results/medium_manufacturer_noise --repeat 2
```

This changes only the white-noise densities and their explanatory provenance relative to the original configuration. Bias evolution, gravity, priors, geometry, interval and input hashes remain the original hypotheses. Nominal spectral density is treated as continuous density for sensitivity only; spectral conventions, device identity and effective filtering remain unverified. The 2020 brochure's bias stability is not converted to Brownian bias walk.

**Current outcome:** all four manufacturer-noise cases complete reproducibly with the bounded dense QR covariance fallback. The original GTSAM extraction failures remain recorded in evidence. Each `graph-N.json` records `covariance_diagnostics`: default GTSAM method or the fallback's rank, condition, inverse-residual and original error. Oversized/rank-deficient systems remain failures. This numerical recovery does not calibrate the noise model or fix the ~31 m vertical discrepancy. See [investigation findings](../experiments/completed/gnss_discrepancy/report.md#covariance-recovery-follow-up) and [numerical policy](runtime-fusion.md#short-graph-covariance-recovery).


## Broader development coverage

After checking the original short diagnostic, use the [multi-interval local workflow](medium-workflow.md) to survey reception/motion indicators and run frozen short graphs across several development periods. It reserves later windows from this workflow, retains poor reception/failures, and creates compact review files. This does not lift the full-drive graph or final-evaluation scientific gates. The full computation is intended for the user to run locally.

## Artifact schema after the foundational repairs

New completed case summaries include `artifact_sha256` for preparation and every repeated graph. Graphs retain the original satellite admission under `code_admission_schema: 1`. Preserve these outputs together with the original summary/configuration. The current audit requires those original bindings; it does not authenticate old artifacts by hashing them for the first time. Historical Medium outputs stay associated with their tested revisions. Changed source hashes intentionally block silently running an old frozen plan under repaired code: do not rerun or reselect the completed workflows merely to satisfy the guard. First assess the selection repair on the existing frozen inputs under an explicit before/after comparison.
