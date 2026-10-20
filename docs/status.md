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

- PR #10 merged at base main `dae94d8`; runtime fusion graph is on main. Previous references to #10 as open are superseded.
- User requested finishing the remaining engineering points before broader document/repository alignment. Branch `codex/imu-slicing-initialization`, pushed and open in [PR #11](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/11), implements timestamp slicing, explicit seed policy and end-to-end preparation. This checkpoint records evidence only; consolidated handoff/docs are deferred as requested.
- [Preparation evidence](../notes/2026-10-20-preparation.md): original timestamps strictly validated; exact GNSS boundaries split with left-held samples; no extrapolation; original gaps checked before clipping. Explicit attitude/velocity/bias/antenna provenance required; first GNSS fix required; subsequent insufficient fixes retain inertial seed with status; other numerical failures stop.
- Full Medium read-only diagnostic: 314194 IMU rows, 786 GNSS epochs, 784 valid intervals, first edge rejected for missing initial IMU support, zero duration error. Maximum source gap 0.010218 s under the declared 0.02 s diagnostic policy. No real fusion or latency acceptance.
- Synthetic timestamp-to-seed-to-graph run repeats identically and meets 0.001 m position criterion including outage. 53 pytest tests, Ruff and diff checks pass. No raw/dependency/calibration changes or external messages.

## Open questions and blockers

Engineering APIs for provider, initialization, graph, exact slicing and explicit preparation are implemented and tested. Real attitude/velocity/bias estimation and their uncertainty are not established by requiring supplied initial conditions. Signed antenna/truth offsets, noise conversion and reference quality still prevent a validated real baseline. The gap threshold is diagnostic, not calibrated timing tolerance. No real fusion has been accepted and weighting experiments remain gated.

## Next executable task

The planned engineering batch is complete on this branch. Next phase is consolidated document/repository alignment and a reproducible testing handoff, as requested by the user. Keep synthetic self-tests distinct from any explicitly qualified real-data diagnostic. A real run still requires a frozen segment and justified or bounded calibration, initialization and reference policy.
