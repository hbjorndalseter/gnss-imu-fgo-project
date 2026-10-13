# Current execution state

Updated: 13 October 2026. Maintained at meaningful checkpoints under [AGENTS.md](../AGENTS.md). This file is the authoritative execution state; [overview](project-overview.md) owns research scope and the [sprint](sprints/01-baseline-readiness.md) owns acceptance criteria.

## Current milestone

[Sprint 01: baseline readiness](sprints/01-baseline-readiness.md). Assessment deliverable complete; next gate: decide the proposed implementation direction before implementing or replacing the estimator. No tightly coupled baseline or weighting experiment is accepted as complete.

## Accepted state and evidence

- User-approved workflow: repository for execution state, Notion for literature notes, Miro for the visual roadmap. See D01 in [decisions](decisions.md).
- Research scope and data/reference documentation remain valid inputs. Existing code, stack, configs and tests are available for assessment; their presence or prior test success does not establish current scientific validity.
- Earlier repository alignment is on main via [PR #1](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/1), merge `9d34cebd9d2a5d8a713c2a08ec690888c8ea7f54`. [Historical review](repository-review.md) records checks at its inspected revision, not acceptance of the implementation foundation.
- Prior audit and RTKLIB notes are reported historical evidence. They are not newly reproduced results or mandatory steps for the eventual approach. See the evidence index in [notes](../notes/README.md).

## Active work / handoff

- Previous workflow update merged by user via [PR #2](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/2); this assessment starts from main `30596b0`.
- Task: Sprint 01 gate 1 implementation-foundation assessment. Comparison deliverable complete; direction decision remains open. No implementation/baseline gate completed.
- Branch: `codex/implementation-foundation-assessment`. Pushed and open for review in [PR #3](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/3) at handoff; see PR for live merge state. Assessment commit: `be300da4e75e0e6a54324722a77643f759fce13b` plus this handoff link update.
- Evidence: [comparison, pinned sources and file-level proposal](../notes/2026-10-13-implementation-foundation.md).
- Recommendation: established GNSS components + small GTSAM graph. RTKLIB-py is a feasibility candidate, not an adopted dependency. D09 is proposed in [decisions](decisions.md).
- Checks: candidate source/license inspection and installed GTSAM API probe; documentation links/whitespace checked. No candidate builds or real-data experiments. Code/config/dependencies/data unchanged.

## Open questions and blockers

User direction decision is needed before dependency adoption or substantial implementation changes. GNSS-component integration, correction ownership, lever-arm factor handling, input access and calibration remain unverified. Existing data/results are not accepted progress merely because they exist. The assessment recommends no immediate deletions.

## Next executable task

Discuss D09 and approve/revise the implementation direction. If approved, run the bounded component feasibility gate described in the assessment: pinned GNSS adapter with satellite/correction comparisons and a synthetic raw-GNSS/IMU graph including lever arm and marginals. Record approval before dependent changes; no adaptive tuning or large stack migration is authorized by this assessment.
