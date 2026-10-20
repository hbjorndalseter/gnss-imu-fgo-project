# Current execution state

Updated 20 October 2026. Read this first; use [testing](testing.md) for commands and [real-baseline guide](real-baseline.md) for real-data execution. The [sprint](sprints/01-baseline-readiness.md) still defines scientific acceptance.

## Completed engineering

Active `src/gnss_imu_fgo/` supplies provider/corrections, exact IMU slicing, initialization, short batch fusion and qualified reference evaluation. The real-data CLI `python -m gnss_imu_fgo.baseline` now runs preflight, a frozen Medium diagnostic, repeat checks and declared lever/noise sensitivities. It saves configuration/source/input provenance, failure reports, graph/preparation JSON, trajectory/error CSVs and a diagnostic plot. Raw input hashes are checked before/after; outputs cannot overwrite existing runs or write into raw/component/source folders.

PRs #1–#11 are merged at `5934df6`. Documentation alignment was pushed on `hjalmar/docs-alignment` with user cleanup preserved. Current branch `codex/real-baseline-runner` starts from that aligned state; code commit `3b2ffc3` implements the real runner. Implementation, run guide and evidence are committed and pushed on this branch. The user creates the PR; no automatic merge or publication.

## Checks and interpretation

59 tests and Ruff pass. Prior provider/engineering checks retain 377-row C agreement, 753/33 numerical GNSS convergence/failure counts and 784 valid IMU edges. Synthetic tests pass. Real diagnostic uses predeclared original indices 1–10, GPS week 2158 SOW 95594.006–95603.006, with declared assumptions. Exact real runs/repetition, metrics and artifact hashes are recorded under [evidence](../notes/evidence.md#real-data-diagnostic).

A completed run is still **diagnostic only**, with `accepted_real_baseline: false`. Unverified AHRS/velocity/bias priors, lever hypotheses and continuous noise settings are not calibrated estimates or statistically justified bounds. Raw truth-point discrepancies are not corrected IMU errors. No method gain, covariance credibility or held-out performance is claimed.

## Remaining scientific gates

Signed antenna/truth-point mapping, IMU/noise definitions, actual initial-state uncertainty, truth quality/export/covariance, and short local-frame/model suitability remain open in the [calibration contract](calibration-contract.md). Four author questions are prepared, not sent. Initial seed priors reuse GNSS information; no independent-posterior calibration claim follows. The diagnostic protocol is frozen for reproducibility, not accepted as a scientific calibration policy.

## Next task

The planned runnable testing workflow is complete. User can reproduce preflight, base/repeat and the four declared sensitivity cases using [the guide](real-baseline.md). Inspect reports/plots and retain failures. Establish or bound physical/calibration/initialization/reference assumptions before accepting a short baseline or extending to full Medium and weighting comparisons. Do not tune calibration by held-out truth error or select the lowest-error sensitivity case as truth.
