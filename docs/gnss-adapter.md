# Minimal GPS code adapter

`gnss_imu_fgo.gnss.code_measurement` is the first small runtime measurement boundary, not a full RINEX pipeline or estimator. No external component is installed by it. The pinned RTKLIB-py provider is exercised separately in [validation](../experiments/adapter_validation/check.py); production loader choice remains explicit work.

## Contract

`GpsCode` carries satellite identity, continuous GPS receive/transmit/TOE seconds (since GPS epoch, never bare SOW/UTC), raw GPS C1C metres, optional C/N0 dB-Hz, health, unrotated transmit-time satellite ECEF position, satellite-clock/TGD seconds, RINEX accuracy metres, atmosphere/elevation and provenance. A caller must compute atmosphere/elevation at the receiver position supplied to `evaluate_code`; refreshing these when that position changes is provider responsibility. Stale corrections must not be presented as fresh observations. Satellite position must not already include Earth rotation because the boundary applies it exactly once.

Input receiver position is **antenna ECEF**, not IMU/body position. Ambiguous mounting transformations are not part of this interface. Receiver clock bias is metres. Missing ephemerides, unhealthy/stale records, unsupported satellite/accuracy, missing code/provenance, nonfinite values and low elevation are returned as explicit unusable results. Invalid variance/policy settings raise errors rather than silently recovering. Defaults are the existing 10° mask/7200 s age diagnostic policy, not experimentally optimized thresholds.

`CodeResult` separates usable observation from position convergence/quality. Its terms preserve raw/code-bias-corrected code, geometric range, Earth rotation, satellite-clock and group-delay corrections, atmosphere, predicted code, residual, chosen/reference variance, ephemeris age and elevation. Residual sign is corrected observation minus prediction. Usable does not mean LOS, accurate or sufficient for an epoch solution.

Reference variance reproduces the pinned C diagnostic convention. A positive `constant_variance_m2` changes only variance; no robust/adaptive weighting experiment is performed by this API. Neither mode asserts calibrated uncertainty. Downstream solvers must expose their own convergence and validity states, retain rejection counts and avoid silently borrowing native pntpos status.

## Proven checks and limits

[Adapter evidence](../notes/2026-10-13-adapter-progress.md) records comparison with 377 C measurement records in the two preselected Medium segments; correction/residual/variance agreement passed existing thresholds. Tests cover failure reasons, correction ownership/clock sign and variance separation. No receiver switch, real IMU fusion, production ephemeris decoder, velocity/clock initializer or covariance credibility is claimed. The full calibration contract remains unresolved.
