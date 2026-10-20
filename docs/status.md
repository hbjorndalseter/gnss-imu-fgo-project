# Current execution state

Updated 20 October 2026. Read this and [AGENTS](../AGENTS.md) to resume; retrieve detailed evidence only when needed. PRs #13–#22 are merged; main `f4d9f17` includes the foundation fixes. The bounded selection-impact comparison is committed as `f1816a4` and pushed on `codex/selection-impact-comparison` in [PR #23](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/23), pending user merge; validation and next user action are below.

## Implemented and checked

The active `src/gnss_imu_fgo/` package supplies GPS C1C corrections, exact IMU slicing, explicit initialization, short batch fusion and post-run reference evaluation. [Single-interval guide](real-baseline.md), [multi-interval workflow](medium-workflow.md) and [GNSS audit](medium-gnss-audit.md) document the user commands. The bounded dense QR covariance recovery permits the short manufacturer-noise cases without changing physical settings. Last validation: **163 tests and Ruff pass**. Canonical ephemeris selection, fresh output guards, bound graph/admission replay and paired metric export are implemented. Fusion factors, physical/noise settings and the displacement velocity policy are unchanged.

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

Build a **truth-independent, frozen initialization comparison**. The user completed the Doppler inventory: all 60 selected epochs and prior input hashes match. Five windows have 4–9 usable pairs; 0210 has three throughout. Maximum clock-step discrepancy is 2.28e-9 m/s. Exact provenance is in `records.doppler-inventory-user-results` in [evidence](../notes/evidence.json). Do not rerun the inventory.

The [isolated Doppler velocity/clock diagnostic](../experiments/doppler_initialization/README.md#isolated-velocity-and-receiver-clock-diagnostic) is now implemented and synthetically tested. It uses per-epoch code fixes, estimates three ECEF velocity components plus receiver clock rate, reports rank/conditioning/residual degrees of freedom and retains failures. A separate header-position solve reports sensitivity and never supplies a fallback. No runtime seed is changed, no truth is loaded, no uncertainty is calibrated. The first-order fixed-transmit-state model omits full transmit-time and atmosphere-rate derivatives.

The user completed `results/doppler_velocity_01/review.json`: all 60 epochs retained, 50 solves, ten position/three-satellite failures in 0210, five four-satellite solutions without residual redundancy. Window 0540 reaches +19.33 m/s up and 5.87 m/s position sensitivity. Input/plan/inventory/detail hashes match. Do not rerun it or treat it as a validated replacement initializer.

**F1–F4 repairs are implemented and verified.** The [repair contract](reviews/foundation-review.md#repair-contract-and-validation) records deterministic zero-cursor selection shared by code/Doppler, fresh protected outputs (including older writers), original graph/preparation hash bindings and admission/count checks, and explicit paired/all-epoch metric support. Regression checks use disposable fixtures; the actual pinned selector gives zero A→B→A state/cost/Jacobian change. Prepared and graph-only synthetic CLIs pass. A completed synthetic baseline test binds both repeated graphs. One real source-index-80 Doppler smoke passes using the existing inventory with an explicit historical label; no full real workflow/audit/fusion was rerun.

**Next user action:** run the [new bounded selection-impact command](selection-impact.md#run-the-new-comparison), producing `results/selection_impact_01/review.json`. It uses the original full plan/batch link and exact fingerprint-checked legacy provider from Git, verifies unchanged loader/code-model hashes, and compares actual selection/state/code inputs under four predeclared call orders. The existing frozen windows and failed observations remain included; no position/velocity solve, IMU/truth load, scoring or fusion occurs. The agent ran only indices 100–101 in smoke mode: 104 legacy/current satellite comparisons and 52 revisits per model were identical; canonical invariants passed and the report is incomplete. The full 60-epoch comparison remains for the user.

Review the compact full result before any new initialization/fusion run. Archived F1 impact remains unestablished; controlled schedules are not exact archived optimizer replay, and the original Doppler extra reselection/drift path is not reconstructed. New audits require original manifests/admission; old unbound runs remain historical and cannot be retroactively certified. Normal workflow/audit source guards are unchanged. Do not regenerate the completed inventory/survey/plan/batches or weaken those guards. Independent physical-model checks still precede runtime Doppler use; scientific baseline acceptance remains false.

**Working preference:** script-first delivery. Implement scripts/tests and only small smoke checks; the user runs substantial local computations, then the agent reviews compact summaries. Open focused PRs against main; the user merges. Keep this preference in the next chat.

## Scientific gates still open

[Calibration contract](calibration-contract.md) retains signed antenna/truth-point geometry, actual IMU/noise definitions, initialization uncertainty, timing/AHRS dependence, truth export/quality/covariance and local-model suitability. Four author questions are prepared, not sent. Broadcast navigation supplies satellite/correction inputs; `ground_truth/UrbanNav_TST_GT_raw.txt` supplies evaluation reference. Estimated antenna versus raw exported reference point remains unresolved. Full-drive fusion, final held-out evaluation and weighting comparisons stay gated by the [sprint](sprints/01-baseline-readiness.md).
