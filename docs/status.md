# Current execution state

Updated: 13 October 2026. Maintained at meaningful checkpoints under [AGENTS.md](../AGENTS.md). This file is the authoritative execution state; [overview](project-overview.md) owns research scope and the [sprint](sprints/01-baseline-readiness.md) owns acceptance criteria.

## Current milestone

[Sprint 01: baseline readiness](sprints/01-baseline-readiness.md). Next gate: assess and recommend the implementation foundation before implementing or replacing the estimator. No tightly coupled baseline or weighting experiment is accepted as complete.

## Accepted state and evidence

- User-approved workflow: repository for execution state, Notion for literature notes, Miro for the visual roadmap. See D01 in [decisions](decisions.md).
- Research scope and data/reference documentation remain valid inputs. Existing code, stack, configs and tests are available for assessment; their presence or prior test success does not establish current scientific validity.
- Earlier repository alignment is on main via [PR #1](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/1), merge `9d34cebd9d2a5d8a713c2a08ec690888c8ea7f54`. [Historical review](repository-review.md) records checks at its inspected revision, not acceptance of the implementation foundation.
- Prior audit and RTKLIB notes are reported historical evidence. They are not newly reproduced results or mandatory steps for the eventual approach. See the evidence index in [notes](../notes/README.md).

## Active work / handoff

- Task: establish persistent agent workflow and reopen premature implementation commitments.
- Branch: `codex/persistent-agent-workflow`, based on main merge `9d34cebd9d2a5d8a713c2a08ec690888c8ea7f54`.
- Delivery: pushed and open for review in [PR #2](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/2) as of this handoff; workflow changes are in commit `cb298ad9d7d9896eae9c7e2478bfdf52551322fd` plus this handoff-link update. Consult the PR for live review/merge state. Presence of this file on a branch does not mean its changes are merged. After merge, the next session should close this handoff and record its own task.
- Changes: status record, session protocol, document ownership, decision authority, outcome-based sprint and evidence format. No code/data deletion or stack replacement.
- Validation: see [workflow update evidence](../notes/2026-10-13-agent-workflow.md). No data runs or scientific conclusions added.

## Open questions and blockers

Implementation foundation is undecided: adapt an existing tightly coupled implementation, combine established GNSS components with a custom graph, or build the required pipeline. Language/solver choice, receiver/IMU pair, calibration and covariance interpretation depend on that assessment. Raw-data availability on the next execution machine must be checked; this checkout has placeholders. These limit implementation readiness but do not block a documented options assessment.

## Next executable task

Prepare a versioned comparison note under `notes/` for the three approaches in Sprint 01 gate 1. Inspect candidate implementations and existing repo assets against per-satellite weighting access, covariance extraction, UrbanNav compatibility, licensing, reproducibility and effort. Deliver one recommendation, uncertainties and a file-level keep/replace/remove proposal for user discussion. Do not delete code, change the stack or treat the recommendation as approved.
