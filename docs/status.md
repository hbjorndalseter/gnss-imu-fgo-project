# Current execution state

Updated 20 October 2026. Read this and [AGENTS](../AGENTS.md) to resume; retrieve detailed evidence only when needed. PRs #13–#18 are merged; main `1c8e035` includes the audit-results handoff. Doppler inventory/mechanics implementation is committed as `278d1d5` and pushed on `codex/doppler-initialization-investigation` in [PR #19](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/19), pending user merge.

## Implemented and checked

The active `src/gnss_imu_fgo/` package supplies GPS C1C corrections, exact IMU slicing, explicit initialization, short batch fusion and post-run reference evaluation. [Single-interval guide](real-baseline.md), [multi-interval workflow](medium-workflow.md) and [GNSS audit](medium-gnss-audit.md) document the user commands. The bounded dense QR covariance recovery permits the short manufacturer-noise cases without changing physical settings. Last implementation validation: **95 tests and Ruff pass**; no new runtime change is part of this handoff.

Everything remains **diagnostic only**, with `accepted_real_baseline: false`. Numerical convergence, residual replay and local marginals do not establish physical accuracy or calibrated uncertainty. GNSS-derived seed priors reuse GNSS information. Truth is used after optimization; it never selects windows or initializes/fits the graph.

## User-run results already available

Local checkout: `/Users/hjalmarbjorndalseter/Programmering/gnss-imu-fgo-project`.

- `results/medium_workflow_01/batch/review.json`: six development windows, two noise configurations, identical repeats for ten completed jobs. Two jobs failed first-position initialization in window 0210: only three GPS codes throughout. All categories filled; 16 windows reserved from fusion/truth scoring. Successful horizontal RMSE spans 4.46–47.58 m and vertical RMSE 22.51–110.41 m. Manufacturer-noise results are almost identical.
- `results/medium_workflow_01/plan/overview.json`: frozen selection/indicators. Labels are relative reception/motion proxies, not verified obstruction categories. Reservation is workflow-local, not proof of historical test independence.
- `results/medium_gnss_audit_01/review.json`: **full audit completed**, all six windows audited, all 60 reference epochs matched, original failures retained, raw hashes unchanged, reserved windows unscored. Saved fused residuals replay within 1.87e-9 m. This establishes implementation consistency, not independent correction-model correctness.

Do not ask the user to rerun the completed workflows. Read compact reviews first; retrieve `epochs.json` or individual graphs only for a specific question. The agent ran only limited smoke checks; the full results above were computed by the user.

## Key finding: unreliable displacement-based velocity seeds

The saved five-second GNSS-displacement vertical velocity versus reference displacement average is:

| Window | Seed up m/s | Reference average up m/s |
| --- | ---: | ---: |
| 0100 | -8.111 | 0.008 |
| 0540 | 117.996 | 0.003 |
| 0080 | -4.729 | -0.028 |
| 0300 | -5.893 | 0.005 |
| 0480 | -29.763 | -0.007 |

Changing GNSS position errors contaminate the velocity seeds. The audit does not quantify how much of the final fused error this causes. Interval-average reference displacement at an unresolved export point is not independent instantaneous velocity truth. Large satellite differential residuals also remain (some >100 m); carrier continuity evidence is limited by missing/flagged observations. Signed vertical discrepancies vary: do not treat the original -31 m result as a fixed offset. Detailed interpretation: [audit results](medium-gnss-audit.md#reviewed-user-results). Exact hashes and paths: `records.medium-gnss-audit-user-results` in [evidence](../notes/evidence.json).

## Next task

Build a **truth-independent, frozen initialization comparison**. The [Doppler investigation](../experiments/doppler_initialization/README.md) now supplies a frozen-window inventory command and synthetic range-rate/clock/sign checks. The pinned component decodes D1C in Hz and supplies satellite velocity but discards clock drift; the diagnostic explicitly differences relativistic satellite clock bias. Agent validation: 102 tests and Ruff pass; one-epoch smoke at source index 80 found seven usable pairs, with clock-step differences below 8.94e-10 m/s. The full inventory is for the user to run locally; it has not been run by the agent. Next review that compact report, then implement and synthetically validate an isolated velocity/clock solver with explicit geometry/failure reporting before freezing a runtime comparison. No Doppler velocity solver or replacement policy has been implemented/validated yet. Verify mechanics on synthetic known-motion cases before proposing runtime use. Retain the current GNSS-displacement initializer as control; do not substitute reference velocity, assume zero motion, tune by truth error or change the selected windows to remove failures. Subsequent truth comparisons remain development diagnostics, not held-out gains.

**Working preference:** script-first delivery. Implement scripts/tests and only small smoke checks; the user runs substantial local computations, then the agent reviews compact summaries. Open focused PRs against main; the user merges. Keep this preference in the next chat.

## Scientific gates still open

[Calibration contract](calibration-contract.md) retains signed antenna/truth-point geometry, actual IMU/noise definitions, initialization uncertainty, timing/AHRS dependence, truth export/quality/covariance and local-model suitability. Four author questions are prepared, not sent. Broadcast navigation supplies satellite/correction inputs; `ground_truth/UrbanNav_TST_GT_raw.txt` supplies evaluation reference. Estimated antenna versus raw exported reference point remains unresolved. Full-drive fusion, final held-out evaluation and weighting comparisons stay gated by the [sprint](sprints/01-baseline-readiness.md).
