# Research scope

Investigate how adaptive per-satellite weighting affects tightly coupled low-cost GNSS/MEMS-IMU FGO in difficult urban conditions. Position accuracy is primary; uncertainty consistency is secondary, with availability and computational cost reported. This is the project assignment, not a commitment to a later thesis method. Adaptive weighting alone is not an established novelty claim; ML is optional.

Use UrbanNav HK-Medium-Urban-1 for development. Use HK-Deep for frozen held-out environmental evaluation after checking prior exposure. Harsh is not required for this project iteration (user clarification, 5 Nov 2026). Tunnel, GSDC smartphone/cross-device and GICI external validation are outside the revised scope. The bounded [GSDC feasibility assessment](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/5be4a719b0ff6df780e6845a65266b8cd74c23e0/experiments/completed/dataset_feasibility/report.md) recommends retaining UrbanNav; no dataset migration has been made. The splitter receiver's geodetic antenna must not be described as a demonstrated low-cost antenna setup.

## Comparison sequence

This records the study sequence, now completed through frozen Deep evaluation (D59). It is context for the report, not instructions to run new work; [status](status.md#now) holds the current task.

1. Validate a reproducible constant-variance GNSS/IMU baseline.
2. Compare uniform, elevation and C/N0 variance models.
3. Add robust losses as a separate controlled dimension.
4. Compare a VCE-based adaptive satellite variance model (with declared preliminary-weighting dependencies, D43) against uniform and goGPS under matched L2/Cauchy losses, with declared scale handling, features/history, bounds/fallbacks and tuning splits. Keep the existing goGPS-based adaptive hybrid as historical evidence.
5. Evaluate held-out performance and failure modes; justify broader or learned extensions from the results.

A bounded classical weighting comparison was run on the windowed development set ([legacy report](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/5be4a719b0ff6df780e6845a65266b8cd74c23e0/experiments/completed/observation_quality/report.md)); it does not count as Stage C, which runs on the full sequence after the baseline passes.

Freeze factors, corrections, initialization, segment and solver settings across the intended comparisons. Keep ground truth out of fitting/reliability features and held-out tuning; disclose any diagnostic truth-based initialization. Report common-epoch errors and full-run availability, horizontal mean/RMSE/median/p95, vertical/3D errors, runtime and failures. Distinguish all-computed and convergence-qualified paired supports. Covariance diagnostics require a justified reference-error model; post-fit residuals are not automatically innovations, and local Gaussian marginals are not calibrated uncertainty.

Literature, reading notes and the source list live in [Notion](https://app.notion.com/p/3d0f72fee97380c1a065d876e8727e77); the plan and timeline to the 16 December 2026 deadline are on the [Miro master plan](https://miro.com/app/board/uXjVHi9FIME=/). The repo owns execution state ([AGENTS.md](../AGENTS.md#where-things-live-keep-the-repo-slim)).

The adaptive model is VCE (D42), specified and frozen by D44–D52; the evaluation is frozen by D53, and the Medium results and their investigation are in the [results log](../notes/results.md) (D54). The completed [protocol](sprints/03-uncertainty-model-comparison.md) separates relative weighting from absolute uncertainty scale. Method failure is a research outcome, not failure to complete the project. The owner-owned Notion question remains unchanged.

See [status](status.md) for progress, [architecture](architecture.md) for modules, the sprints for acceptance ([Stage B](sprints/01-baseline-readiness.md), historical [Stage C](sprints/02-weighting-comparison.md), complete [revised comparison](sprints/03-uncertainty-model-comparison.md)) and [decisions](decisions.md) for authority.
