# Current execution state

Updated 20 October 2026. PRs #13–#29 are merged; main `dff60c9` includes the controlled fusion comparison. Repository-informed classical observation-quality baselines are on `codex/observation-quality-baselines`, merged in [PR #29](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/29). The paper comparison is on `codex/credibledfgo-comparison`. UrbanNav and original results remain unchanged; optional per-code variance maps/Huber loss preserve default runtime behavior.

## Implemented and checked

The active `src/gnss_imu_fgo/` package supplies GPS C1C corrections, exact IMU slicing, explicit initialization, short batch fusion and post-run reference evaluation. [Single-interval guide](real-baseline.md), [multi-interval workflow](medium-workflow.md) and [GNSS audit](medium-gnss-audit.md) document the user commands. The bounded dense QR covariance recovery permits the short manufacturer-noise cases without changing physical settings. Last validation: **202 tests and Ruff pass**. Canonical ephemeris selection, fresh output guards, bound graph/admission replay and paired metric export are implemented. Fusion factors, physical/noise settings and the displacement velocity policy are unchanged.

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

The user completed `results/selection_impact_01/review.json`: all six windows/60 epochs and four call schedules are covered; canonical invariants pass. All 2,864 legacy/current satellite comparisons and 1,432 revisits per model show zero selection, usability, state or numerical differences. Report/detail hashes and original plan/batch hashes were verified; recorded current source hashes match the reviewed source. Inputs are reported unchanged; no reserved epochs, truth, IMU, fitting, fusion or seed changes were used. This gives no evidence that the cursor defect explains the frozen-window errors under these schedules; it does not reconstruct archived optimizer calls or validate physical models. Those independent model/mechanics checks were subsequently completed in the research checkpoint below.

Do not rerun completed workflows or retroactively certify old unbound artifacts. Scientific baseline acceptance remains false.

**Working preference:** script-first delivery by default. For this investigation the user authorized complete agent-run testing; preserve all results and commands. Earlier completed workflows remain unchanged. Open focused PRs against main; the user merges. Keep this preference in the next chat.

## Scientific gates still open

[Calibration contract](calibration-contract.md) retains signed antenna/truth-point geometry, actual IMU/noise definitions, initialization uncertainty, timing/AHRS dependence, truth export/quality/covariance and local-model suitability. Four author questions are prepared, not sent. Broadcast navigation supplies satellite/correction inputs; `ground_truth/UrbanNav_TST_GT_raw.txt` supplies evaluation reference. Estimated antenna versus raw exported reference point remains unresolved. Full-drive fusion, final held-out evaluation and scientific weighting acceptance stay gated by the [sprint](sprints/01-baseline-readiness.md).

## Research reference checkpoint

[Reference comparison](reference-comparison.md) now runs separate pinned C/Python decoding/model/position checks on all six frozen windows. Final full run at source `2ed9a13`: 60 epochs, identical masks and code residuals within 1.17e-8 m; 50 equal-weight position solves agree within 0.285 mm. Native RTKLIB accepts only 25 epochs (23 residual-test rejections, two GDOP failures, ten insufficient-satellite failures). This separates numerical convergence from native quality acceptance. Header-position Doppler differences are small and mainly explained by a documented rate Earth-rotation convention; no runtime model is changed. Analytic simultaneous turning/acceleration IMU refinement and exact-rotation rate checks pass. All 168 tests, Ruff and both synthetic CLIs pass, with logs saved. All outputs, raw C CSVs, build logs and research snapshots are stored in `results/reference_comparison/`. Exact final-run provenance and validation are in `records.research-reference-comparison` in [evidence](../notes/evidence.json).

The offline staged bootstrap below now implements a position/velocity alternative, retaining failed windows and reporting coverage separately. Reuse the checked GNSS mechanics; do not expand into more internal replay diagnostics or claim that default RTKLIB thresholds are calibrated. No new fused trajectory, accepted Doppler initializer or accuracy gain is established by this comparison.

## Dataset feasibility checkpoint

The user authorized choosing the next step. The [bounded GSDC assessment](dataset-assessment.md) inspected a pinned public Pixel 7 Pro unit-test fixture and ten published pipeline files (212,489 bytes total). It contains five GNSS/reference epochs but no accelerometer/gyro samples or IMU file; vertical reference uncertainty is empty. It cannot validate a fused baseline or full-drive quality. Published smartphone processing also has clock repairs, synchronization/mounting/offset assumptions, staged initialization and additional factors; it is not a lower-effort drop-in replacement. Full GSDC data and the MATLAB estimator were not run. The final bounded audit, all 172 tests and Ruff pass; command logs and outputs are saved. Recommendation: retain UrbanNav and borrow staged GNSS position/velocity initialization, keeping GSDC as a later cross-device candidate. Exact evidence is in `records.gsdc-dataset-feasibility` in [JSON](../notes/evidence.json).

## Staged bootstrap checkpoint

The full staged GNSS bootstrap retained six frozen windows/60 epochs. All 15 sensitivity cases over five windows converged from both declared starts; the three-satellite window retained three explicit failed cases (50/60 fitted epochs per motion sensitivity). Maximum between-start position difference was 9.16e-05 m and velocity difference 9.01e-06 m/s. Fitting loaded no truth or IMU; current code/rate admissions/states were evaluated from immutable raw inputs, with saved isolated solutions used only as starting values. No old isolated diagnostic was rerun. Three motion scales (0.1/1/10 m), code sigma 10 m and rate sigma 1 m/s remain uncalibrated hypotheses, not selected using reference errors. A separate frozen-output evaluation retains all Q/categories and compares identical position supports. Window 0540 horizontal RMSE discrepancy falls from 150.14 m (saved per-epoch code positions) to 16.68–22.39 m; vertical falls from 349.74 m to 93.28–99.43 m. Window 0300 vertical worsens from 35.55 m to 39.79–43.53 m. These are GNSS bootstrap/raw-reference discrepancies, not new fused accuracy results; antenna/export-point and reference uncertainty remain unresolved. All 183 tests, Ruff and prepared/synthetic CLIs pass. Runtime seeds/fusion, original results and scientific acceptance remain unchanged. All outputs, errors, commands and validation logs are stored under results/staged_bootstrap/.

[Run guide, model and all-case comparison](staged-bootstrap.md). Next concrete task: controlled fusion seed-substitution with otherwise fixed settings, reporting every declared sensitivity and failure; no reference-based scale selection or independent-prior claim.

## Controlled fusion checkpoint

The full controlled fusion comparison retained 36 attempts (six windows, three bootstrap scales, two arms). Thirty executable attempts optimized twice with exactly identical repeat outputs; six three-satellite/bootstrap-failed attempts remain explicit. All arms have 50/60 output epochs. Warm-start-only objectives match across all bootstrap scales in each window; archived factor counts and support are preserved. Changing only starting values reproduces archived trajectories within 0.001648 m, with pooled horizontal/vertical raw-reference RMSE 25.703/73.374 m versus archived 25.703/73.374 m. Recentering first pose/velocity prior means changes trajectories by up to 28.62 m but yields only modest pooled discrepancy changes: horizontal 25.474–25.529 m, vertical 69.342–70.082 m. At motion sigma 1 m, 0480 horizontal worsens slightly (47.58 to 47.71 m). Both position and velocity prior means change in that arm, so effects cannot be assigned to velocity alone. This argues against a poor optimizer starting point as the main explanation for the large errors; prior centres matter, but do not resolve persistent GNSS/reference discrepancies. No Doppler/bootstrap-motion factors were added to fusion, no old baseline/isolated/bootstrap fitting was repeated, and no case was selected from reference errors. Truth was parsed only by the separate post-fit evaluator. All 191 tests, Ruff and both synthetic CLIs pass; default solver behavior is preserved. Original results, runtime initialization and scientific acceptance remain unchanged. All graphs/preparations/repeats/failures, commands and validation logs are stored under results/fusion_seed_comparison/.

[Detailed protocol and all-case table](fusion-seed-comparison.md). Next concrete task: GNSS observation-quality and persistent satellite-discrepancy assessment with predeclared baseline handling; stop extending seed-only diagnostics. Engineering reproducibility is established for these cases, while physical/reference calibration and uncertainty acceptance remain open.

## Observation-quality implementation checkpoint

[Repository-informed baseline improvement](observation-quality.md) inspects pinned RTKLIB, GraphGNSSLib and Suzuki quality pipelines, then implements a fixed six-case uniform/elevation/CN0 × L2/Huber comparison. Original priors, starting states, admission and IMU/noise/solver settings remain fixed. Uniform/L2 reuses bound repeat results; only five new policies are computed. Quality weights/fallbacks/caps and robust influence are stored. No phone-specific hard masks, truth fitting, adaptive reliability or covariance calibration is introduced. Full outcomes and validation belong in `records.observation-quality-baselines`; the first failed runner attempt is preserved.

The completed six-policy comparison retains 36 attempts: 25 optimized, five iteration limits and six original geometry failures. All 30 executable cases have identical repeats; each policy has 50/60 computed epochs. Elevation/Huber converges on all five executable windows: horizontal discrepancy 25.70 → 21.48 m, vertical 73.37 → 82.54 m. CN0 worsens pooled discrepancies; uniform/Huber’s modest pooled improvement includes two iteration limits. No default replacement is supported. All 202 tests, Ruff and both synthetic CLIs pass; complete outputs, failed attempt, pinned sources, plot and command logs are stored under `results/observation_quality/`. Exact all-computed/converged paired summaries and hashes are in the evidence record.

**Next concrete task:** predeclare broader development coverage for the unchanged classical policies, with convergence/coverage and both axes reported, before further truth scoring. Resolve physical/reference/noise gates before scientific acceptance or adaptive weighting. This bounded baseline family is complete; do not extend threshold or seed-only searches to obtain favorable results.

Delivery state: user explicitly authorized pushing the branch and opening its PR after the initial automatic approval rejection. The branch was pushed and [PR #29](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/29) has since been merged by the user. All local work and validation are complete.

The user-supplied [CredibleDFGO paper comparison](observation-quality.md#credibledfgo-literature-comparison) is documented. Saved-output horizontal mean/median/P95 were calculated for all six policies without fitting or reserved scoring. The literature numbers are contextual: exact epochs, constellations, estimator, preprocessing and reference conventions are not matched.
