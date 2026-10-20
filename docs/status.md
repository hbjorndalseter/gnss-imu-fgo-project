# Current execution state

Updated: 20 October 2026. Maintained at meaningful checkpoints under [AGENTS.md](../AGENTS.md). This file is the authoritative execution state; [overview](project-overview.md) owns research scope and the [sprint](sprints/01-baseline-readiness.md) owns acceptance criteria.

## Current milestone

[Sprint 01: baseline readiness](sprints/01-baseline-readiness.md). Two-segment GNSS model/solution discrepancy resolved; provider and antenna position/clock initializer now implemented and diagnostically checked; runtime fusion graph and real sensor calibration remain before a real tightly coupled baseline. No tightly coupled baseline or weighting experiment is accepted as complete.

## Accepted state and evidence

- User-approved workflow: repository for execution state, Notion for literature notes, Miro for the visual roadmap. See D01 in [decisions](decisions.md).
- Research scope and data/reference documentation remain valid inputs. Existing code, stack, configs and tests are available for assessment; their presence or prior test success does not establish current scientific validity.
- Earlier repository alignment is on main via [PR #1](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/1), merge `9d34cebd9d2a5d8a713c2a08ec690888c8ea7f54`. [Historical review](repository-review.md) records checks at its inspected revision, not acceptance of the implementation foundation.
- Prior audit and RTKLIB notes are reported historical evidence. They are not newly reproduced results or mandatory steps for the eventual approach. See the evidence index in [notes](../notes/README.md).

## Active work / handoff

- PR #8 merged on 13 October; current base main `d34f14a`. Prior references to #8 as open are superseded.
- User authorized next provider/initialization and synthetic work on 20 October. Branch `codex/gnss-provider-initialization`; implementation and evidence pushed and open for review in [PR #9](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/9). This is proposed branch progress, not accepted main state.
- [Provider evidence](../notes/2026-10-20-provider-initialization.md): explicit pinned external loader, GPS C1C provider, refreshed corrections and antenna position/clock initializer implemented. All 377 retained C rows match; full 786-epoch diagnostic yields 753 numerically converged and 33 insufficient-satellite epochs. These are not accuracy-accepted fixes.
- 37 tests and Ruff pass, including synthetic recovery/failure, rollover, stationary preintegration and continuous-density/rate scaling. Existing two-node synthetic fusion also passes. No raw/dependency/calibration-default changes.
- [Parameter findings](../notes/2026-10-13-parameter-findings.md) and [calibration contract](calibration-contract.md) still govern physical/noise/reference gates. Four author questions remain prepared; no external messages sent.

## Open questions and blockers

Runtime fusion graph assembly, velocity/attitude/bias initialization and bias-process validation remain incomplete. Provider/position-clock initialization now has diagnostic full-recording coverage, but numerical convergence does not establish navigation quality. Antenna/receiver choice, SPAN reference point, noise definitions and truth quality/covariance still block a claimed calibrated real-fusion baseline. Calibration defaults remain absent.

## Next executable task

Add synthetic bias evolution and nonstationary motion/initialization checks, then minimal runtime GNSS/IMU graph assembly using explicit units and supplied calibration. Resolve or justify/bound calibration/receiver/reference policy and freeze a versioned short segment before real-fusion acceptance. Author clarification can proceed with the existing four questions when sending is authorized. Exploratory real runs must be labelled and cannot open weighting experiments.
