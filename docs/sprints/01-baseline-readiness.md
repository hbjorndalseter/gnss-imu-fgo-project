# Sprint 01 — baseline readiness

Current progress, active branch and next task live in [status](../status.md). This document defines required outcomes. Existing code/results are assessment candidates, not accepted progress or required implementation choices. No adaptive tuning in this sprint.

## 1. Assess the implementation foundation

Read the [overview](../project-overview.md), [architecture requirements](../architecture.md), [decisions](../decisions.md), data inventory and historical evidence notes. Compare three approaches: adapt an existing tightly coupled GNSS/IMU implementation; combine established GNSS components with a custom graph; build the required pipeline.

Evaluate per-satellite factor/variance access, robust-loss control, covariance extraction and meaning, raw GNSS/IMU and UrbanNav support, calibration conventions, licensing, reproducible setup, maintenance effort and expected implementation cost. Inspect actual code/docs for candidate capabilities and cite revisions; label unknowns instead of assuming compatibility. Existing Python/GTSAM work is one candidate, not the default winner. A broad literature review or full prototype of every option is unnecessary.

Deliver a dated comparison note using [evidence format](../../notes/README.md), a recommended approach with rationale/risks, and a file-level keep/replace/remove proposal covering source, tests, configs and environment. Identify which existing evidence remains usable. Discuss substantial changes with the user before executing them.

Acceptance: traceable comparison, a clear recommendation and explicit unresolved questions. The recommendation alone does not approve a stack change. Record the selected direction and its authority in the decision log before dependent implementation.

## 2. Establish reproducible inputs and environment

After foundation selection, define setup/run commands and verify the chosen solver performs a minimal optimization and returns required covariance. Record platform, dependency revisions and checks. Use a lockfile or equivalent reproducible build; introduce tooling only for a demonstrated need.

Verify local access to UrbanNav Medium observations, IMU, navigation data and truth using the inventory. `config/medium_baseline.yaml` and prior audit tools may be reused if selected, otherwise provide an equivalent check. Confirm counts, cadence, gaps, coverage, time scales and common interval; retain input hashes and source provenance. The prior [navigation note](../../notes/navigation-data.md) records an acquired file, not a guarantee it is available on this machine.

Acceptance: executable setup and input-validation commands, required input coverage and explicit failed/unrun checks. Missing inputs block data-dependent gates; record retrieval/conversion steps without silently switching datasets.

## 3. Resolve calibration and freeze a segment

Confirm the chosen receiver/IMU pair, antenna assignment, transform direction, truth reference point/height datum/quality codes, axes, units, quaternion convention, gravity and noise parameter definitions. Common timestamps do not prove synchronization: inspect offset/latency and motion consistency. Prior GPS week and offset findings are dataset-specific reported evidence until checked.

Choose a short continuous segment after inspecting current inputs. Record exact time system/start/end, exclusions, matching tolerance, initialization and a held-out policy in versioned configuration/documentation. Document unresolved assumptions and their sensitivity; do not invent thresholds after seeing final outcomes.

Acceptance: explicit frame/time/reference-point contract and reproducible segment. Material calibration uncertainty must be resolved or its impact bounded before trusting fusion.

## 4. Validate the GNSS measurement path

Verify ephemeris selection/health/age, satellite position/clock, transmit-time treatment, Earth rotation and agreed atmospheric/code corrections, whether reused or newly implemented. Compare selected states, corrections, residuals and epoch solutions with an independent reference and predeclared justified tolerances. Existing RTKLIB notes are one reference candidate; building a second custom satellite model is not a requirement.

Acceptance: documented numerical comparisons and focused checks; explain discrepancies. Navigation-header coverage alone cannot establish measurement-model validity.

## 5. Validate the tightly coupled baseline

Specify state/factor equations, priors, clock/bias evolution, IMU preintegration noise, initialization and covariance extraction for the selected foundation. Use documented constant GNSS variance first. Check synthetic/stationary behavior and then the frozen real segment. Disclose truth-based initialization; never feed truth into measurement fitting or held-out tuning.

Acceptance: repeatable finite trajectory, residuals, position covariance, convergence report, aligned error plots, failures/coverage and runtime. Extend to the full Medium drive after the short segment passes. Report both common-epoch errors and full-run availability; qualify uncertainty diagnostics by their statistical assumptions.

## Exit and handoff

Store large outputs outside Git under the agreed artifact location. Commit a small evidence summary with code/config/input revisions, exact commands, metrics, limitations and artifact paths/checksums; state when outputs are local-only. Repeat the baseline run to assess reproducibility. Complete the baseline gate only with linked evidence; open weighting experiments afterward.

Follow AGENTS.md for checkpoints. Update status with completed gates, unfinished branch/PR, blockers and next executable task. Changes to the sprint's required outcomes must cite the corresponding decision rather than silently changing acceptance criteria.
