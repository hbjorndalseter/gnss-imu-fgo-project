# Sprint 01 — baseline readiness

Status: active; tightly coupled FGO not implemented. Start from `config/medium_baseline.yaml`. Preserve the recorded audit and independent GNSS-only result; verify them on the execution machine before relying on them. No adaptive tuning in this sprint.

## 1. Restore and verify inputs

Read `notes/baseline-input-audit.md`, `notes/navigation-data.md` and `notes/gnss-only-reference.md`. Locate raw data using `data/UrbanNav-HK-Medium-Urban-1.manifest.yaml`; its root is a prior machine location, not guaranteed access. Populate the config-relative `raw/gnss`, `raw/imu` and `raw/ground_truth` paths by local copies or links to immutable originals. Use a separate local config if paths differ; do not overwrite raw inputs or commit large files.

Run `uv run python -m gnss_imu_fgo.audit`. For the original receiver, use `--config config/medium_f9p_outage.yaml --output results/medium_baseline/outage_input_audit.json` to avoid confusing reports. Record command, commit, config, input checksums, counts, gaps and common overlap in a dated `notes/` entry. Compare with prior counts and investigate differences. Verify navigation checksum against the recorded provenance; missing navigation is a local availability blocker, not an unresolved acquisition task by default.

Acceptance: readable inputs, increasing timestamps, documented common interval and navigation coverage for used GPS observations. If missing/incompatible, record exact path/error and next retrieval/conversion step; do not substitute a different dataset silently. This audit does not verify IMU calibration, orbital predictions or pseudorange corrections.

## 2. Validate environment

Run README setup/import check, `uv run pytest` and `uv run ruff check .`. Record OS, architecture, Python, uv and installed GTSAM version. Then construct and optimize a minimal GTSAM graph and check finite values/marginals before declaring solver readiness. Preserve lockfile unless a demonstrated incompatibility requires a documented change. RTKLIB is a separately installed executable; its build provenance is in the reference note.

Acceptance: locked environment, focused tests and solver smoke example pass; record any wheel/build limitation with reproducible error.

## 3. Resolve calibration and freeze a segment

Confirm F9P splitter antenna assignment, antenna-to-IMU transform direction, truth reference point, IMU axes, gyro/accel units, quaternion convention, gravity and noise parameter definitions. Resolve truth quality codes and height datum or document a defensible sensitivity/quality policy. GPS week 2158 and the recorded 18 s GPS–UTC offset are dataset-specific evidence, not a universal conversion constant. Common timestamps alone do not prove synchronization; inspect offset/latency and motion consistency.

Choose a short continuous segment inside audited overlap with sufficient observations and motion. Record exact GPS week/start/end, exclusions, matching tolerance and initialization source in a versioned config or note. Keep the remainder available for later evaluation. Do not invent an interval before inspecting current inputs.

Acceptance: explicit units/frames/time/reference points and a reproducible segment. Unresolved mounting/noise assumptions block trustworthy fusion interpretation.

## 4. Validate GNSS measurement model

Implement satellite ephemeris selection, health/age checks, position/clock, transmit-time iteration, Earth rotation and agreed atmospheric/code corrections under `gnss/`. Compare selected satellite states, corrections, residuals and epoch positions against independently inspected RTKLIB outputs. Set numerical tolerances before accepting comparisons and justify them. Reproduce the existing RTKLIB protocol where available; record binary commit/build and coverage, not only errors.

Acceptance: focused model tests and documented independent comparisons pass; explain discrepancy with the prior reference. A navigation-header scan alone cannot pass this gate.

## 5. Specify and run tightly coupled baseline

Write the state/factor equations, priors, clock/bias evolution, IMU preintegration noise and initialization choices described in `../architecture.md`; then implement the short graph under `estimation/`. Use a documented constant GNSS variance first. Validate stationary/gravity behavior and synthetic motion constraints, then the frozen real segment. Disclose any truth-based initialization; never feed truth into measurement fitting.

Acceptance: repeatable finite trajectory, plausible residuals and position covariance, convergence report, aligned error plots, coverage/failure counts and runtime. Extend to the full Medium drive only after the short segment passes. Set project-specific acceptance tolerances before inspecting final results; no unsupported accuracy threshold is imposed here.

## Sprint exit and handoff

Store generated trajectory, residuals, marginals, plots and metrics under `results/medium_baseline/`; commit a small dated summary in `notes/` with exact commands, commit/config, input hashes, segment, solver settings, metrics and known limitations. Evaluate common-epoch accuracy and full-run availability. Document uncertainty diagnostic assumptions; covariance credibility remains unverified until tested. Repeat the run to check reproducibility. Only then mark the baseline gate complete and open uniform/elevation/C/N0, robust and adaptive experiments.

At every handoff record completed gates with evidence, failed/unrun checks, blocking questions and one next executable task. Current next task: restore configured local inputs and reproduce the input audit, then resolve calibration and validate the GNSS satellite model. No baseline trajectory or adaptive result is claimed by this documentation update.
