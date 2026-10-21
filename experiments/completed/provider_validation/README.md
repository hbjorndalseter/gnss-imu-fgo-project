# Provider and initialization validation

**Status: completed bounded work.** Follow [current status](../../../docs/status.md) before running any real-data command.

Run from repository root in the locked Python environment:

```sh
uv run python experiments/completed/provider_validation/check.py \
  --component /path/to/RTKLIB-py \
  --observations /path/to/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs \
  --navigation /path/to/BRDM00DLR_S_20211370000_01D_MN.rnx \
  --reference results/gnss_discrepancy/c-measurements.csv \
  --output results/provider_validation/report.json
uv run pytest
uv run ruff check .
```

The external component must be at `5d8968d85902b94e29e5b221e5f7ba35b22ca8a4` with clean tracked files. It is neither installed nor vendored. Its flat module imports require a fresh process; the loader refuses existing conflicting imports. GPS C1C/S1C only, explicit GPSA/B, no native pntpos or truth input. Reference CSV reproduction is documented in [discrepancy validation](../gnss_discrepancy/README.md). Maximum 100000 decoded epochs; current Medium has 786.

The check compares all retained C measurement rows at the RINEX approximate antenna position using the original <0.1 m residual and <0.01 m² variance tolerances, plus <0.00001 m corrected code. It separately initializes every decoded epoch from that same approximate header seed and zero clock, with constant variance 25 m², 15 iterations and 0.001 m joint position/clock update tolerance. This variance is a diagnostic choice, not calibrated sensor noise. Each iteration refreshes atmosphere/elevation; final residuals/rejections refer to the returned estimate. Output retains per-epoch status, antenna ECEF, clock, usable count and residual RMS, including failures. No warm-start, truth alignment, outlier rejection or accuracy acceptance is implied.

Focused synthetic tests check position/clock recovery, geometry rank, insufficient observations, duplicate satellites, exhaustion, correction refresh and GPS-week rollover. Preintegration tests declare independent synthetic continuous densities, check stationary gravity cancellation, rate invariance and quadratic covariance scaling. Existing raw-code/IMU/lever-arm synthetic graph is also exercised by pytest. These checks do not establish UrbanNav noise definitions, physical mounting, real fusion or calibrated uncertainty.

Output preflight now rejects existing artifacts, input aliases and protected raw/component/source trees. Choose a new output file or build/result directory for each run; historical results are preserved. These historical checks do not certify the repaired runtime on new real windows.

## Selection impact after the foundation fix

Use the [bounded selection-impact guide](../selection_impact/report.md) for the current legacy-versus-canonical comparison. It uses the original full workflow plan and batch provenance, fixed call schedules and no truth/fusion/position fitting. The new handoff file is `results/selection_impact_01/review.json`; do not rerun the earlier provider/C-reference or real fusion workflows for this step.
