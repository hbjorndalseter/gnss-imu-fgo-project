# Current execution state

Updated: 13 October 2026. Maintained at meaningful checkpoints under [AGENTS.md](../AGENTS.md). This file is the authoritative execution state; [overview](project-overview.md) owns research scope and the [sprint](sprints/01-baseline-readiness.md) owns acceptance criteria.

## Current milestone

[Sprint 01: baseline readiness](sprints/01-baseline-readiness.md). Two-segment GNSS model/solution discrepancy resolved; production adapter and real sensor calibration remain before a real tightly coupled baseline. No tightly coupled baseline or weighting experiment is accepted as complete.

## Accepted state and evidence

- User-approved workflow: repository for execution state, Notion for literature notes, Miro for the visual roadmap. See D01 in [decisions](decisions.md).
- Research scope and data/reference documentation remain valid inputs. Existing code, stack, configs and tests are available for assessment; their presence or prior test success does not establish current scientific validity.
- Earlier repository alignment is on main via [PR #1](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/1), merge `9d34cebd9d2a5d8a713c2a08ec690888c8ea7f54`. [Historical review](repository-review.md) records checks at its inspected revision, not acceptance of the implementation foundation.
- Prior audit and RTKLIB notes are reported historical evidence. They are not newly reproduced results or mandatory steps for the eventual approach. See the evidence index in [notes](../notes/README.md).

## Active work / handoff

- GNSS discrepancy PR #5 merged by user. User authorized calibration/data-readiness audit before baseline implementation.
- Audit completed on branch `codex/calibration-readiness`; pushed and open for review in [PR #6](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/6) at handoff; consult PR for live merge state. Audit commit `03e636b8d015ffb208c0a1559cb668e92d5d3788` plus this handoff-link update. [Contract](calibration-contract.md), [evidence](../notes/2026-10-13-calibration-readiness.md), [metrics/provenance](../notes/2026-10-13-calibration-summary.json), [reproduction](../experiments/calibration_readiness/README.md).
- Verified: raw/text IMU consistency, GPS/UTC pairs, full recording cadence/overlap, all selected GPS navigation health/age coverage, coarse motion consistency. Calibration files retrieved at pinned revision with unchanged local snapshots and persistent source hashes.
- Material qualification: splitter F9P uses a geodetic antenna. Its mapping to the published lever arm is unresolved. AHRS attitude is not reference truth; noise density/walk semantics and ground-truth Q/covariance are unconfirmed. D12 does not accept a calibrated baseline.
- Validation: 16 tests, Ruff, documentation/diff checks and raw-input before/after hashes pass. No raw data, production source or dependencies changed. Local report/snapshots remain ignored; evidence persists in Git.

## Open questions and blockers

Resolve physical splitter antenna/lever-arm assignment; SPAN export reference point and signed offset; IMU noise conversion; reference-quality/covariance policy and AHRS initialization dependence. Core data is available, but validated real-fusion readiness is false. The initial geodetic-antenna sequence is not an unqualified low-cost antenna experiment.

## Next executable task

Target the unresolved calibration/source questions and agree a documented uncertainty/sensitivity policy where direct evidence is unavailable. Minimal GPS adapter work can proceed independently using the resolved correction contract; do not apply ambiguous extrinsics/noise defaults. Once calibration policy and receiver choice are justified, freeze a short real GNSS/IMU segment and validate fusion. No author messages, large ROS-bag download, receiver switch or adaptive tuning is implied.
