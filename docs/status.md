# Current execution state

Updated: 13 October 2026. Maintained at meaningful checkpoints under [AGENTS.md](../AGENTS.md). This file is the authoritative execution state; [overview](project-overview.md) owns research scope and the [sprint](sprints/01-baseline-readiness.md) owns acceptance criteria.

## Current milestone

[Sprint 01: baseline readiness](sprints/01-baseline-readiness.md). Bounded feasibility complete; controlled GNSS solution and real sensor calibration remain before a real tightly coupled baseline. No tightly coupled baseline or weighting experiment is accepted as complete.

## Accepted state and evidence

- User-approved workflow: repository for execution state, Notion for literature notes, Miro for the visual roadmap. See D01 in [decisions](decisions.md).
- Research scope and data/reference documentation remain valid inputs. Existing code, stack, configs and tests are available for assessment; their presence or prior test success does not establish current scientific validity.
- Earlier repository alignment is on main via [PR #1](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/1), merge `9d34cebd9d2a5d8a713c2a08ec690888c8ea7f54`. [Historical review](repository-review.md) records checks at its inspected revision, not acceptance of the implementation foundation.
- Prior audit and RTKLIB notes are reported historical evidence. They are not newly reproduced results or mandatory steps for the eventual approach. See the evidence index in [notes](../notes/README.md).

## Active work / handoff

- Assessment PR #3 merged by user. D09 authorized explicitly for bounded feasibility; no blanket production adoption.
- Task: component and synthetic-fusion feasibility completed. Evidence: [findings](../notes/2026-10-13-foundation-feasibility.md), [compact metrics/hashes](../notes/2026-10-13-feasibility-summary.json), [reproduction](../experiments/feasibility/README.md).
- Branch: `codex/foundation-feasibility`; pushed and open for review in [PR #4](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/4) at handoff; see PR for live merge state. Feasibility commit `614cec92e3a7954be8a65e329aead28fc2810fe6` plus this handoff-link update. Source/config/dependencies unchanged; isolated experimental scripts and focused tests added. No data deletion.
- Outcome: adapted GNSS primitives pass on 200 records/30 Medium epochs; synthetic lever-arm fusion/Jacobians/marginals pass. Stock Python SPP is not accepted: 23.49 m median difference from C on 11 shared solutions. D10 is a conditional-go recommendation, not acceptance of a baseline.
- Checks: seven tests, Ruff, repeated component/synthetic runs and C reference build passed. Full local artifacts ignored under results/feasibility, reproducible commands and hashes retained in Git.

## Open questions and blockers

Mixed GPS/QZSS ionosphere-header defect is handled explicitly in prototype boundary. Native pntpos mapping/variance/validity discrepancies remain unresolved; do not use it as an accepted initializer/baseline. Real IMU calibration, reference points, controlled standalone model, Earth-scale graph and uncertainty credibility remain open.

## Next executable task

Review D10 and agree the controlled code-only adapter/estimator scope (exclude native Python pntpos or select a narrow C boundary). Then extend failure-mode tests and resolve sensor calibration before real fused graph work. No adaptive tuning or full baseline completion is claimed.
