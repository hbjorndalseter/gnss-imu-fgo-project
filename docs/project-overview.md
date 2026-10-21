# Research scope

Investigate how adaptive per-satellite GNSS measurement uncertainty affects tightly coupled low-cost GNSS/MEMS-IMU FGO in difficult urban conditions. Evaluate accuracy, availability, uncertainty consistency and computational cost. This is the project assignment, not a commitment to a later thesis method. Adaptive weighting alone is not an established novelty claim; ML is optional.

Use UrbanNav HK-Medium-Urban-1 for development. Plan HK-Deep for held-out environmental evaluation after the baseline; Harsh is a later stress test with reference-quality caveats. Tunnel is optional. GSDC smartphone/cross-device and GICI external validation are later possibilities, not first-pipeline prerequisites. The bounded [GSDC feasibility assessment](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/5be4a719b0ff6df780e6845a65266b8cd74c23e0/experiments/completed/dataset_feasibility/report.md) recommends retaining UrbanNav; no dataset migration has been made. The splitter receiver's geodetic antenna must not be described as a demonstrated low-cost antenna setup.

## Comparison sequence

1. Validate a reproducible constant-variance GNSS/IMU baseline.
2. Compare uniform, elevation and C/N0 variance models.
3. Add robust losses as a separate controlled dimension.
4. Add adaptive satellite reliability from declared features/history, with predeclared bounds/fallbacks and tuning splits.
5. Evaluate held-out performance and failure modes; justify broader or learned extensions from the results.

A bounded classical weighting comparison was run on the windowed development set ([legacy report](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/5be4a719b0ff6df780e6845a65266b8cd74c23e0/experiments/completed/observation_quality/report.md)); it does not count as Stage C, which runs on the full sequence after the baseline passes.

Freeze factors, corrections, initialization, segment and solver settings across the intended comparisons. Keep ground truth out of fitting/reliability features and held-out tuning; disclose any diagnostic truth-based initialization. Report common-epoch errors and full-run availability, horizontal mean/RMSE/median/p95, vertical/3D errors, runtime and failures. Distinguish all-computed and convergence-qualified paired supports. Covariance diagnostics require a justified reference-error model; post-fit residuals are not automatically innovations, and local Gaussian marginals are not calibrated uncertainty.

[Literature notes](https://app.notion.com/p/3d0f72fee97380c1a065d876e8727e77) cover Wang, Suzuki, Chen and CredibleDFGO. Earlier external retrieval was partial; external notes remain provisional. A fresh, repository-local [CredibleDFGO v2 review](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/5be4a719b0ff6df780e6845a65266b8cd74c23e0/experiments/completed/observation_quality/report.md#credibledfgo-literature-comparison) now records protocol differences and matching metric definitions. Do not infer receiver transfer or a matched benchmark from scene/date alone. [Miro](https://miro.com/app/board/uXjVHi9FIME=/) is the visual roadmap; the repo owns execution state.

See [status](status.md) for progress, [architecture](architecture.md) for implemented modules, [baseline criteria](sprints/01-baseline-readiness.md) for acceptance, and [decisions](decisions.md) for authority.

Stage B is judged by the [exit criterion](sprints/01-baseline-readiness.md#exit-criterion-user-agreed-21-oct-2026-d28) ([D28](decisions.md#d28--oct-21--numeric-baseline-exit-criterion-on-the-full-sequence)) on a continuous stretch of Medium. The [Miro master plan](https://miro.com/app/board/uXjVHi9FIME=/) holds the user-owned plan and timeline to the 16 December 2026 report deadline; the repo owns execution state.
