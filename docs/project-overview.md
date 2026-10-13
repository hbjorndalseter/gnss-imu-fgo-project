# Project overview

Status reconciled on 13 October 2026. Objective: study per-satellite GNSS measurement uncertainty in tightly coupled low-cost GNSS + MEMS IMU FGO, assessing both positioning accuracy and covariance credibility.

## Execution and evidence

[Current status](status.md) owns accepted progress, active work and next action. Existing code and prior results do not constrain the implementation foundation; [Sprint 01](sprints/01-baseline-readiness.md) begins with an options assessment. [Evidence notes](../notes/README.md) retain data provenance and historical findings for selective reuse. Verify any evidence before relying on it in the selected pipeline.

## Research conclusions versus hypotheses

The [Notion reading notes](https://app.notion.com/p/3d0f72fee97380c1a065d876e8727e77) record four reviewed core papers: Wang 2025, Suzuki 2023, Chen 2023 and CredibleDFGO 2026. Their project implications are conventional and robust/adaptive baselines before learned weighting, and evaluation beyond RMSE. This is a synthesis of project notes, not a fresh systematic review or independent replication. Some note entries are incomplete or speculative; cross-device transfer must not be inferred from “should work” comments. The retrieved Notion page was truncated and reported two unknown blocks.

Adaptive weighting alone is not an established novelty claim. Whether it improves tightly coupled fusion beyond robust losses, and whether credible covariance transfers across devices, remain experimental questions. Learned/context-aware methods are optional extensions, not prerequisites.

## Planned comparisons

First validate one tightly coupled baseline on UrbanNav-HK-Medium-Urban-1. Then compare uniform/constant variance, elevation variance, C/N0 variance, a separately controlled robust loss, and residual-based adaptive per-satellite variance. Freeze graph, corrections, initialization, segments and solver settings while varying the intended component; record robust/no-robust combinations explicitly. Define formulas, bounds and tuning segments before evaluating.

Report horizontal RMSE, median and 95th percentile, vertical/3D errors, failures, coverage and runtime. Compare both common valid epochs and full-run availability so dropping hard epochs cannot masquerade as improvement. Plan position covariance coverage and, where assumptions support them, NEES/NIS; do not call post-fit residual statistics innovation tests. Correlated smoothing estimates and uncertain ground truth require qualified interpretation.

Use HK-Deep as a later held-out environment; GSDC is later cross-device smartphone validation, conditional on compatible raw GNSS, IMU and reference data. It is not required for the first baseline. Reserve harsh/tunnel and ML expansion for demonstrated need.

## Documentation responsibilities

[README](../README.md) is the entry point; [status](status.md) owns execution state; [sprint](sprints/01-baseline-readiness.md) owns task outcomes and acceptance criteria; [architecture](architecture.md) describes existing versus proposed components; [decisions](decisions.md) records adopted choices and open gates. Existing `notes/` retain detailed evidence. [Miro](https://miro.com/app/board/uXjVHi9FIME=/) remains the visual roadmap; no Miro/Notion changes are implied by this repository update.
