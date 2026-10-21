# Minimal GPS code adapter

`gnss_imu_fgo.gnss.code_measurement` is the runtime measurement boundary used by the provider, initializer and fusion graph. The explicit external loader/provider is implemented; its checkout is not installed or vendored. [Historical independent adapter comparison](../experiments/completed/adapter_validation/check.py) and [current provider validation](../experiments/completed/provider_validation/README.md) remain available.

## Contract

`GpsCode` carries satellite identity, continuous GPS receive/transmit/TOE seconds (since GPS epoch, never bare SOW/UTC), raw GPS C1C metres, optional C/N0 dB-Hz, health, unrotated transmit-time satellite ECEF position, satellite-clock/TGD seconds, RINEX accuracy metres, atmosphere/elevation and provenance. A caller must compute atmosphere/elevation at the receiver position supplied to `evaluate_code`; refreshing these when that position changes is provider responsibility. Stale corrections must not be presented as fresh observations. Satellite position must not already include Earth rotation because the boundary applies it exactly once.

Input receiver position is **antenna ECEF**, not IMU/body position. Ambiguous mounting transformations are not part of this interface. Receiver clock bias is metres. Missing ephemerides, unhealthy/stale records, unsupported satellite/accuracy, missing code/provenance, nonfinite values and low elevation are returned as explicit unusable results. Invalid variance/policy settings raise errors rather than silently recovering. Defaults are the existing 10° mask/7200 s age diagnostic policy, not experimentally optimized thresholds.

`CodeResult` separates usable observation from position convergence/quality. Its terms preserve raw/code-bias-corrected code, geometric range, Earth rotation, satellite-clock and group-delay corrections, atmosphere, predicted code, residual, chosen/reference variance, ephemeris age and elevation. Residual sign is corrected observation minus prediction. Usable does not mean LOS, accurate or sufficient for an epoch solution.

Reference variance reproduces the pinned C diagnostic convention. A positive `constant_variance_m2` changes only variance; no robust/adaptive weighting experiment is performed by this API. Neither mode asserts calibrated uncertainty. Downstream solvers must expose their own convergence and validity states, retain rejection counts and avoid silently borrowing native pntpos status.

## Proven checks and limits

[Adapter evidence](../notes/evidence.md#provider-and-fusion-checks) records comparison with 377 C measurement records in the two preselected Medium segments; correction/residual/variance agreement passed existing thresholds. Tests cover failure reasons, correction ownership/clock sign and variance separation. That historical adapter-only result did not include provider/initialization. Those are now implemented as described below; real fusion and covariance credibility remain unvalidated.

## Provider and initializer (20 October 2026)

`gnss.load.load_gps` explicitly loads a clean pinned external component in a fresh process; `gnss.provider.GpsProvider` supplies GPS C1C records through checked broadcast primitives. It selects one ephemeris per observation and refreshes atmosphere/elevation at the requested antenna position. `estimation.initialize.initialize_position` takes a position-to-records callback and an approximate antenna ECEF seed, estimating position and clock metres with explicit numerical status and constant variance. It does not initialize velocity, attitude or IMU biases, or certify position quality. See [provider evidence](../notes/evidence.md#provider-and-fusion-checks) and [reproduction](../experiments/completed/provider_validation/README.md). This supersedes the earlier statement that no provider or position/clock initializer exists; real fusion and calibration gates remain open.

## Deterministic broadcast selection

The provider runs the pinned selector from a zero cursor on a private shallow navigation view with a separate cursor array. The original broadcast data and navigation cursor are left unchanged. This preserves the upstream nearest-TOE and tie behavior of a fresh search while making A→B→A, reverse and trial-pose evaluations repeatable. `satellite_state` is shared by code and Doppler: selection occurs at the raw-code transmit estimate, and the selected record is retained through satellite-clock correction and drift differencing. The external checkout is unchanged. Synthetic transition checks include identical factor cost/Jacobians; impact on the archived Medium runs is not yet established. See the [foundation repair record](../experiments/completed/repository_review/report.md#repair-contract-and-validation).

The [bounded selection-impact diagnostic](../experiments/completed/selection_impact/report.md) compares the exact historical provider with current code on the original frozen windows under fixed call orders. It checks identical loader/code-model hashes and records both source versions explicitly; it does not relax normal compatibility guards or reproduce archived optimizer/extra Doppler selection traces.
