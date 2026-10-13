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

- User merged [PR #7](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/7); fetched main `3d42078b6493f66d273993c20760de477bb20ec4`. The normalized GPS measurement boundary is implemented; full provider and fusion estimator remain incomplete.
- User authorized parameter investigation and confirmed public data only. Branch `codex/parameter-findings`; pushed and open for review in [PR #8](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/8), findings commit `e7dcdcc0c49bbc91d914ed745390b118c4d65a2e` plus this handoff update. Consult PR for live state.
- [Parameter findings](../notes/2026-10-13-parameter-findings.md) recover original-paper Allan methodology, likely noise-export behavior and manufacturer Q definitions. They expose IMU-model and lever-arm-precision source conflicts. No physical mapping or calibrated noise defaults adopted.
- Updated [calibration contract](calibration-contract.md), prior resolution note and D14. Four specific author questions are ready; no external messages sent.
- Checks: source revisions/hashes, historical tool comparison, PDF text/visual review, local file links and diff checks. Documentation only; no estimator/scientific tests rerun. Prior adapter validation remains at its recorded revision.

## Open questions and blockers

Production ephemeris-provider wiring/initializer and full-drive failure coverage remain separate from the implemented measurement boundary. Antenna/receiver choice, SPAN reference point, noise definitions and truth quality/covariance still block a claimed calibrated real-fusion baseline. No source search or sensitivity proposal proves those facts. Calibration defaults remain absent.

## Next executable task

Seek the four dataset-specific clarifications in the parameter findings: signed antenna/truth-point mapping, IMU identity and calibration/export definitions, IE profile and reference uncertainty. Contact requires user authorization; draft questions are already prepared. Independently, implement provider wiring and initialization checks against the verified GPS correction/rejection contract, then synthetic preintegration/noise scaling checks with explicitly declared units. Missing provenance does not block these engineering checks. Real fusion acceptance still requires justified calibration/receiver policy and a frozen short segment; exploratory runs must be labelled and cannot open weighting experiments.
