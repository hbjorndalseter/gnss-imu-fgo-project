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

- Feasibility PR #4 merged by user; user authorized resolving the GNSS discrepancy while avoiding fragile dependencies/forced fixes.
- Task complete: two-segment measurement/weight/validity diagnosis. [Evidence](../notes/2026-10-13-gnss-discrepancy.md), [metrics/hashes](../notes/2026-10-13-gnss-discrepancy-summary.json), [reproduction](../experiments/gnss_discrepancy/README.md).
- Branch: `codex/gnss-discrepancy`; pushed and open for review in [PR #5](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/5) at handoff; see PR for live state. Investigation commit `e897e36adf6a683da9ee60c8322a060571216c7c` plus this handoff-link update. Experimental diagnostics/tests and documentation only; no upstream edits, production-source/config/dependency changes or data deletion.
- Outcome: double troposphere mapping and different weighting explain native solution shifts; RINEX accuracy interpretation also needed alignment for reference variance. Explicit model agrees with C on 377 satellite records and 37 accepted solutions in two predetermined segments; all 60 acceptance decisions match. Native success reporting is not trusted.
- Checks: 12 tests, Ruff, end-to-end reproduction and documentation/diff checks pass. Full diagnostic outputs remain local/ignored with persistent compact metrics/hashes. No real fused baseline accepted.

## Open questions and blockers

Standalone discrepancy is resolved for the two tested segments. Native pntpos is excluded from the proposed runtime path; production adapter/initializer still must be scoped and validated. Real sensor calibration, time/frame/reference points, input failure modes, full-drive behavior and uncertainty credibility remain open. See D11 for the minimal-component recommendation.

## Next executable task

Inspect Medium receiver/IMU calibration and document the time/frame/reference-point contract; define the minimal explicit GPS measurement/validity adapter and its failure-mode tests from the resolved findings. Keep C as offline reference and diagnostic code isolated. Promote only necessary tested components, then freeze a short real fused sequence. No adaptive tuning or stack migration is needed from this evidence.
