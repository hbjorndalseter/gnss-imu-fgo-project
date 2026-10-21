# Development validation protocol

**Paused under [D22](../../../docs/decisions.md#d22--oct-20--diagnose-fusion-contribution-before-expansion).** Preserve this protocol and its manifest as planning provenance; do not execute or implement its broader runner from this document. [Current status](../../../docs/status.md#planned-steps-for-the-next-conversation) prioritizes fusion-contribution diagnosis on existing support. The original steps below describe the deferred sequence.

Frozen 20 October 2026 before additional fitting or reference scoring. Steps 1–2 of the [continuation plan](../../../docs/status.md#planned-steps-for-the-next-conversation) are documented here; steps 3–5 remain future work. Machine-readable interval identities, GPS times, original indices and source/config hashes are in the [frozen manifest](../../../config/development_validation_plan.json).

## Bounded compatibility audit

The [paper v2](https://arxiv.org/html/2605.06100v2), §§2.1, 2.4, 3.1–3.2, identifies TST by date and count (558 epochs), F9P observations and SPAN-CPT reference. It uses constellation clocks, pseudorange-only five-epoch batches without temporal factors, generic satellite-clock/atmospheric corrections and common preprocessing/convergence across methods. It does not provide exact TST timestamps, receiver filename/hash, complete admission/correction settings, numerical convergence thresholds, reference interpolation or antenna/export-point mapping. Its EN horizontal metrics are mean/median/P95; they are not RMSE. No executable protocol or epoch artifact was recovered from the paper links or a bounded title/code search on 20 October. This is a recovery limit, not proof that no public code exists.

The [dataset README](https://github.com/IPNL-POLYU/UrbanNavDataset#urbannav-hk-medium-urban-1) provides multiple receivers, calibration links and 1 Hz postprocessed reference, rather than the paper's selected epoch list. [Dataset issue 11](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/11) documents a missing-data period in the ordinary F9P file and recommends the alternative F9P with geodetic antenna. Consequently receiver identity can change time support; 558 epochs must not be reconstructed by guessing a trim or equating it with our splitter receiver. Public extrinsics do not resolve the signed receiver/export-point assignment in our [calibration contract](../../../docs/calibration-contract.md).

| Compatibility item | Outcome / required evidence |
| --- | --- |
| Exact TST support | Unrecovered; need ordered GPS timestamps and raw file hashes, with rejected epochs/reasons |
| Admissions and corrections | Generic model confirmed; need signal choices, masks, health/ephemeris, ionosphere/troposphere, clock and bias conventions |
| Reference matching | Unrecovered; need time scale, interpolation/gap rules, Q handling and reference file identity |
| Physical comparison point | Unrecovered; need antenna assignment, signed transform and IE export settings |
| Estimator | Known mismatch: current GPS/IMU versus paper multi-constellation pseudorange-only |

Decision for this protocol: retain a contextual literature comparison. No matched replication or benchmark ranking is supported. No author question was sent. Recovery can be reopened if a specific timestamp/config/export artifact is supplied; do not repeat a broad repository search.

## Development support and exclusions

Read only the saved `medium_workflow_01/plan/windows.csv` and compact overview: 79 candidates comprise 52 development, 16 reserved and 11 excluded. The six already selected development windows remain the completed historical cohort. Freeze **all remaining 46 development windows / 460 selected epochs**, in original chronological order, without quality or truth-based ranking. Exact identities and boundaries are in the manifest. Preserve all 11 technical/discovery/split exclusions and all 16 reserved IDs; neither reserved observations nor truth were scored here. Additional eligible development support is available, so no split is redefined.

The original 25% temporal reservation, 30 s split guard, discovery interval with 10 s margin, ten-epoch grid and IMU/AHRS support exclusions remain authoritative. This is additional development support within an already surveyed recording, not evidence of historically unseen test data. Report the old 60 selected epochs separately; never rerun them or pool them into a new independent validation claim.

Raw GNSS/IMU/reference directories and saved plan files are locally available. Their contents were not reprocessed. Execution must reverify the manifest bindings and all expected raw hashes from `medium_diagnostic.yaml` before graph construction; this documentation check does not certify current raw-file hashes or numerical feasibility for every window. Unavailable or changed inputs block execution rather than trigger replacement windows.

## Fixed estimator and budget

Evaluate all six policies in `observation_quality.json`, unchanged: uniform/elevation/CN0 crossed with L2/Huber. Preserve its 100 m² base variance, elevation law, 45 dB-Hz reference, multiplier caps, missing-CN0 fallback and standardized Huber k=1.345. Freeze weights at original GNSS seed antenna positions before fitting. No truth enters seeds, features, admission, variance generation or solver controls.

Use the diagnostic `base` configuration: splitter receiver, GPS corrections/provider pin, original per-epoch GNSS initialization, AHRS seed, GNSS-difference velocity, zero biases, zero-lever placeholder, original priors/noise and IMU slices. Every policy in a window must share one bound preparation, admission support, priors and starts. The completed seed-substitution experiment is not a prerequisite to regenerate. Never substitute truth or retry seeds on failed geometry.

Run two repeats per policy/window: **276 declared cases, at most 552 new short optimizations**. All policies, including uniform/L2, need new fits on this new support; no archived graph covers it. Reuse only exact already-completed artifacts for the same bound case if interrupted. GTSAM LM keeps 30 iterations and relative/absolute error tolerances 1e-8. Freeze source revision, dependencies and complete effective settings before starting.

Use the existing conservative qualification: finite output, successful admission/residual replay and numerical/covariance checks, and fewer than 30 iterations. This engineering label is not a stationarity proof. A result at the budget stays iteration-limited even if its final change is small. Retain all computed trajectories; no increased budgets, new seeds, threshold search or dropped hard windows. Compare repeats excluding timing; retain both and flag any mismatch rather than choose the better result.

## Reference and reporting contract

Evaluate only after graph/settings manifests are frozen, in a separate post-fit process. Use the existing raw truth file, time conversion and bounded ECEF interpolation (maximum gap 1.1 s), all Q categories, and the estimated antenna versus unshifted exported point. No extrapolation, invented offset or reference-quality filtering. Report Q counts and unmatched/rejected reference epochs with reasons. The physical mismatch remains unresolved; label results raw-reference discrepancies.

Report per-window and pooled epoch-level horizontal mean, median, P95 and RMSE; signed vertical bias, vertical absolute mean/median/P95 and RMSE; 3D norm mean/median/P95 and RMSE. Use NumPy linear percentiles, equal weight per matched epoch and explicit counts; no averaging window percentiles. Empty support produces null metrics, not zero. Keep both repeats' metrics and use repeat 1 as the declared main report, without selecting by discrepancy.

For each policy report selected (460), attempted, computed, reference-matched and convergence-qualified counts. Report full-selected coverage even when errors exist only on a subset. Against uniform/L2 report (a) all-computed common reference epochs and (b) common reference epochs where both graphs qualify. Recompute baseline metrics on each exact paired support; include ordered epoch IDs/hash and denominators. Also report the six-way all-computed and qualified intersections. Do not compare smaller qualified subsets against the full baseline. Show per-window results alongside pooled values so failure concentration is visible.

Retain preparation/geometry, optimization, iteration-limit, covariance, binding, reference-match and repeat failures, including every failed attempt and its stage. No success-only replacement denominator. Record preparation, optimization, covariance, replay and post-fit wall times, total run wall time, hardware/library versions and artifact reuse separately. No runtime estimate is claimed before this cohort runs. Interrupted work remains pending, not failed or successful; resume only missing exact cases in a fresh bound continuation record.

## Execution handoff

This freezes a protocol, not a working broader-comparison CLI. The existing observation-quality runner is bound to historical seed-control artifacts and must not be pointed at fabricated controls. Step 3 must specify the matching GPS-only arm and implement a dedicated new-window preparation/runner with binding, reservation guards, failure retention and paired metric checks. Multi-constellation replication remains separately unimplemented. Step 4 may then execute only this declared feasible development benchmark. No new fit, truth scoring, reserved evaluation, runtime default or scientific acceptance changed in steps 1–2.
