# Project overview

Status reconciled on 13 October 2026. Objective: study per-satellite GNSS measurement uncertainty in tightly coupled low-cost GNSS + MEMS IMU FGO, assessing both positioning accuracy and covariance credibility.

## Evidence and current state

Repository inspection establishes that readers, time conversion, input audit and RTKLIB reference evaluation exist. `gnss/` and `estimation/` contain placeholders; there is no implemented tightly coupled estimator. Python 3.12, uv lockfile and GTSAM dependency already exist; solver import and operation must be checked on the execution machine.

Prior repository notes record a continuous F9P splitter sequence (786 epochs), Xsens inputs, GPS/UTC offset checks, downloaded broadcast navigation provenance and an RTKLIB GPS-only reference (406/787 matched epochs; median horizontal error 7.31 m). These are recorded prior results, not a newly reproduced FGO result. Preserve [input audit](../notes/baseline-input-audit.md), [navigation provenance](../notes/navigation-data.md) and [reference protocol](../notes/gnss-only-reference.md).

Miro still labels the sprint as data audit and the sensor pair unresolved. The repository has progressed further: use its splitter configuration as the provisional first input pair, but verify mounting, timing and calibration before accepting fusion readiness. The older `PROJECT_REFERENCE.md` statement that navigation data must be located is superseded by the repository's navigation note; verify availability on each machine.

## Research conclusions versus hypotheses

The [Notion reading notes](https://app.notion.com/p/3d0f72fee97380c1a065d876e8727e77) record four reviewed core papers: Wang 2025, Suzuki 2023, Chen 2023 and CredibleDFGO 2026. Their project implications are conventional and robust/adaptive baselines before learned weighting, and evaluation beyond RMSE. This is a synthesis of project notes, not a fresh systematic review or independent replication. Some note entries are incomplete or speculative; cross-device transfer must not be inferred from “should work” comments. The retrieved Notion page was truncated and reported two unknown blocks.

Adaptive weighting alone is not an established novelty claim. Whether it improves tightly coupled fusion beyond robust losses, and whether credible covariance transfers across devices, remain experimental questions. Learned/context-aware methods are optional extensions, not prerequisites.

## Planned comparisons

First validate one tightly coupled baseline on UrbanNav-HK-Medium-Urban-1. Then compare uniform/constant variance, elevation variance, C/N0 variance, a separately controlled robust loss, and residual-based adaptive per-satellite variance. Freeze graph, corrections, initialization, segments and solver settings while varying the intended component; record robust/no-robust combinations explicitly. Define formulas, bounds and tuning segments before evaluating.

Report horizontal RMSE, median and 95th percentile, vertical/3D errors, failures, coverage and runtime. Compare both common valid epochs and full-run availability so dropping hard epochs cannot masquerade as improvement. Plan position covariance coverage and, where assumptions support them, NEES/NIS; do not call post-fit residual statistics innovation tests. Correlated smoothing estimates and uncertain ground truth require qualified interpretation.

Use HK-Deep as a later held-out environment; GSDC is later cross-device smartphone validation, conditional on compatible raw GNSS, IMU and reference data. It is not required for the first baseline. Reserve harsh/tunnel and ML expansion for demonstrated need.

## Documentation responsibilities

[README](../README.md) is the entry point; [sprint](sprints/01-baseline-readiness.md) is the executable handoff; [architecture](architecture.md) describes existing versus proposed components; [decisions](decisions.md) records adopted choices and open gates. Existing `notes/` retain detailed evidence. [Miro](https://miro.com/app/board/uXjVHi9FIME=/) remains the visual roadmap; no Miro/Notion changes are implied by this repository update.
