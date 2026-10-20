# Current execution state

Updated 20 October 2026. Read this first; use [testing](testing.md) for commands and [real-baseline guide](real-baseline.md) for real-data execution. The [sprint](sprints/01-baseline-readiness.md) still defines scientific acceptance.

## Completed engineering

Active `src/gnss_imu_fgo/` supplies provider/corrections, exact IMU slicing, initialization, short batch fusion and qualified reference evaluation. The real-data CLI `python -m gnss_imu_fgo.baseline` now runs preflight, a frozen Medium diagnostic, repeat checks and declared lever/noise sensitivities. It saves configuration/source/input provenance, failure reports, graph/preparation JSON, trajectory/error CSVs and a diagnostic plot. Raw input hashes are checked before/after; outputs cannot overwrite existing runs or write into raw/component/source folders.

The real runner is merged in PR #13 (`31a2018`); the saved-run investigation is merged in PR #14 (`3a9d00f`). Current work starts from that merged state on `codex/medium-covariance-conditioning` and adds bounded covariance recovery. Earlier documentation alignment and implementation history remain in Git and the evidence record.

## Checks and interpretation

75 tests and Ruff pass. Prior provider/engineering checks retain 377-row C agreement, 753/33 numerical GNSS convergence/failure counts and 784 valid IMU edges. Synthetic tests pass. Real diagnostic uses predeclared original indices 1–10, GPS week 2158 SOW 95594.006–95603.006, with declared assumptions. Exact real runs/repetition, metrics and artifact hashes are recorded under [evidence](../notes/evidence.md#real-data-diagnostic).

A completed run is still **diagnostic only**, with `accepted_real_baseline: false`. Unverified AHRS/velocity/bias priors, lever hypotheses and continuous noise settings are not calibrated estimates or statistically justified bounds. Raw truth-point discrepancies are not corrected IMU errors. No method gain, covariance credibility or held-out performance is claimed.

## Remaining scientific gates

Signed antenna/truth-point mapping, IMU/noise definitions, actual initial-state uncertainty, truth quality/export/covariance, and short local-frame/model suitability remain open in the [calibration contract](calibration-contract.md). Four author questions are prepared, not sent. Initial seed priors reuse GNSS information; no independent-posterior calibration claim follows. The diagnostic protocol is frozen for reproducibility, not accepted as a scientific calibration policy.

## Real-run investigation

User runs on merged main `31a2018` reproduced exactly, with five-iteration convergence and ten truth matches. [Investigation](medium-investigation.md) records a mean -31.143 m vertical discrepancy, independently checked coordinate conversion and large G07 differential residuals at low CN0. A read-only saved-run investigation command now retains correction terms, elevations, CN0, height checks and hashes. It changes no observations or physical settings.

PR #14 is merged at `3a9d00f`. Its original manufacturer-white-noise failure was traced to per-pose covariance extraction after optimization. The full whitened system has numerical rank 160/160 and condition number about 234240 in current tangent units. The short-graph covariance recovery now uses bounded dense QR only after GTSAM's indeterminate-system error, with rank/inversion/positive-covariance checks. No physical settings, factors or optimization results are changed.

All four manufacturer-noise cases complete with identical repeats; the vertical discrepancy persists (~31.154 m RMSE). All four original diagnostic graph contents remain numerically unchanged, with only covariance-method metadata added. 75 tests, Ruff and real original/manufacturer repeat runs pass. Work is committed and pushed on `codex/medium-covariance-conditioning` in [PR #15](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/15), targeting main; [investigation](medium-investigation.md#covariance-recovery-follow-up) and [runtime policy](runtime-fusion.md#short-graph-covariance-recovery) explain bounds and remaining uncertainty. No calibrated-baseline acceptance follows.

## Next task

The bounded short-graph covariance failure is resolved. Audit G07 observations/correction terms independently, without truth-selected exclusions. Obtain signed geometry/truth-export/calibration clarification, then freeze defensible assumptions before a separate held-out evaluation. Full-drive extension and weighting comparisons remain gated.
