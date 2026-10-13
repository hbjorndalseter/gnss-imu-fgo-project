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

- Calibration audit PR #6 merged by user. User authorized the minimal adapter and targeted calibration-resolution work, with persistent progress tracking.
- Branch: `codex/minimal-gnss-adapter`; pushed and open for review in [PR #7](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/7) at handoff; consult PR for live state. Implementation commit `e71d6264fb65a49c9071d3d4ca7ca127bb1df125` plus this handoff-link update. [Adapter contract](gnss-adapter.md), [implementation evidence](../notes/2026-10-13-adapter-progress.md), [metrics/hashes](../notes/2026-10-13-adapter-summary.json), [calibration resolution/policy proposal](../notes/2026-10-13-calibration-resolution.md).
- Completed: runtime normalized GPS C1C measurement boundary, explicit correction/variance terms and rejection reasons, constant-variance separation and focused failure-mode tests. Independent provider/C comparison passes for 377 records in the previously selected segments.
- Source clarification: bounded targeted review did not resolve physical antenna mapping, SPAN point/sign or noise/Q semantics. Four precise clarification questions and a proposed sensitivity policy are recorded; none became a silent default.
- Checks: 29 tests, Ruff, source/reference hash and documentation/diff checks pass. No new dependencies, upstream patches, raw-data changes, receiver switch or author messages. Full local validation output is ignored; compact evidence is versioned.

## Open questions and blockers

Production ephemeris-provider wiring/initializer and full-drive failure coverage remain separate from the implemented measurement boundary. Antenna/receiver choice, SPAN reference point, noise definitions and truth quality/covariance still block a claimed calibrated real-fusion baseline. No source search or sensitivity proposal proves those facts. Calibration defaults remain absent.

## Next executable task

Resolve or explicitly approve a defensible exploratory calibration/receiver policy using the four targeted questions and sensitivity proposal. Provider wiring and dimensional-noise conversion tests can progress independently; keep the verified correction contract and explicit rejected observations. After calibration policy is justified, freeze a short real GNSS/IMU interval and validate a constant-weight graph. Do not silently adopt ambiguous vectors, tune on held-out truth or claim covariance credibility.
