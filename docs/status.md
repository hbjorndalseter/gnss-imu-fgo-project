# Current execution state

Updated: 20 October 2026. Maintained at meaningful checkpoints under [AGENTS.md](../AGENTS.md). This file is the authoritative execution state; [overview](project-overview.md) owns research scope and the [sprint](sprints/01-baseline-readiness.md) owns acceptance criteria.

## Current milestone

[Sprint 01: baseline readiness](sprints/01-baseline-readiness.md). Two-segment GNSS model/solution discrepancy resolved; provider and antenna position/clock initializer now implemented and diagnostically checked; synthetic-tested runtime fusion graph now available; timestamp slicing, real initialization and sensor calibration remain before a real tightly coupled baseline. No tightly coupled baseline or weighting experiment is accepted as complete.

## Accepted state and evidence

- User-approved workflow: repository for execution state, Notion for literature notes, Miro for the visual roadmap. See D01 in [decisions](decisions.md).
- Research scope and data/reference documentation remain valid inputs. Existing code, stack, configs and tests are available for assessment; their presence or prior test success does not establish current scientific validity.
- Earlier repository alignment is on main via [PR #1](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/1), merge `9d34cebd9d2a5d8a713c2a08ec690888c8ea7f54`. [Historical review](repository-review.md) records checks at its inspected revision, not acceptance of the implementation foundation.
- Prior audit and RTKLIB notes are reported historical evidence. They are not newly reproduced results or mandatory steps for the eventual approach. See the evidence index in [notes](../notes/README.md).

## Active work / handoff

- PR #9 merged; current base main `ae41720`. Provider and antenna position/clock initialization are now on main. Previous references to #9 as open are superseded.
- User authorized continuing on 20 October. Branch `codex/synthetic-runtime-fusion`; runtime graph and evidence pushed and open for review in [PR #10](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/10). Branch progress is not accepted main state.
- [Runtime fusion evidence](../notes/2026-10-20-runtime-fusion.md): short batch pose/velocity/bias/clock graph, explicit frame/lever/noise/priors, refreshed GNSS corrections, IMU preintegration and elapsed-time bias walk. Code-free epochs retain motion states with null clock.
- Synthetic accelerating/outage cases optimize in three iterations, recover known ideal motion within 0.001 m and repeat identically excluding runtime. Known starting pose/velocity/bias disclosed. 43 pytest tests and Ruff pass, including turning, bias scaling/whitening and independent code derivative checks. No real fusion or uncertainty calibration claimed.
- [Provider evidence](../notes/2026-10-20-provider-initialization.md) retains full-recording and 377-row C comparisons; not rerun for this graph-only change.
- [Parameter findings](../notes/2026-10-13-parameter-findings.md) and [calibration contract](calibration-contract.md) still govern open physical/noise/reference gates. Author questions remain prepared, not sent.

## Open questions and blockers

Runtime graph mechanics are synthetic-tested. Timestamp-based IMU interval splitting, real velocity/attitude/bias initialization and a justified short segment remain incomplete. The graph assumes a short fixed local frame/gravity, independent clock per observed epoch and fixed seed admission; real-segment suitability and performance remain untested. Antenna/receiver choice, SPAN reference point, noise definitions and truth quality/covariance still block a claimed calibrated real-fusion baseline. Calibration defaults remain absent.

## Next executable task

Implement timestamp-based IMU slicing with exact GNSS boundaries and gap accounting, plus a documented initialization policy. Establish or justify/bound calibration/receiver/reference policy and freeze a versioned short segment before accepting real fusion. Author clarification can proceed with existing questions when sending is authorized. Exploratory real runs must be labelled and cannot open weighting experiments.
