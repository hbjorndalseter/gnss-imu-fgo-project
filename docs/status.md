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

## Real-run investigation

User runs on merged main `31a2018` reproduced exactly, with five-iteration convergence and ten truth matches. [Investigation](medium-investigation.md) records a mean -31.143 m vertical discrepancy, independently checked coordinate conversion and large G07 differential residuals at low CN0. A read-only saved-run investigation command now retains correction terms, elevations, CN0, height checks and hashes. It changes no observations or physical settings.

The separate manufacturer-white-noise hypothesis failed during marginal covariance extraction after optimization, near bias `b2`; an experimental QR attempt also failed and was not adopted. Failure reporting now distinguishes marginal covariance extraction from optimization. Original diagnostic settings/results remain intact. This work is committed and pushed on `codex/medium-residual-investigation` in [PR #14](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/14), targeting main. 64 tests, Ruff, diff and changed-document link-target checks pass; the base rerun exactly matches the user graph. No scientific acceptance follows.

## Next task

Diagnose linearized rank/scaling and observability in the manufacturer-noise marginal failure. Audit G07 observations/correction terms independently, without truth-selected exclusions. Obtain signed geometry/truth-export/calibration clarification, then freeze defensible assumptions before a separate held-out evaluation. Full-drive extension and weighting comparisons remain gated.
