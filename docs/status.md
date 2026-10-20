# Current execution state

Updated 20 October 2026. Read this first; consult other documents only for the task at hand. [Research scope](project-overview.md) and [baseline acceptance](sprints/01-baseline-readiness.md) remain authoritative for their subjects.

## Implemented and checked

PRs #1–#11 are merged; implementation base `5934df6`. Active `src/gnss_imu_fgo/` includes the GPS provider/correction boundary, position/clock initializer, exact IMU slicing, explicit initialization policy and short batch GNSS/IMU graph. Synthetic end-to-end preparation repeats identically, including an outage. Most recent engineering checkpoint: 53 tests and Ruff passed.

Read-only Medium diagnostics: 786 GNSS epochs, 753 numerical position/clock convergence results, 33 insufficient-satellite epochs; 784 integrable IMU edges, first edge rejected outside support. All 377 retained C reference measurements match within declared tolerances. These establish engineering checks, not accepted real positioning accuracy. [Compact evidence](../notes/evidence.md); exact historical hashes/metrics are separate JSON.

## Current branch

`hjalmar/docs-alignment`, based on main `5934df6`, with the user’s cleanup commit `1cdae7f` integrated: documentation consolidation and reproducible testing handoff authorized by the user. Documentation alignment is committed and pushed on this branch; the user will create the PR. Source, tests, dependencies and raw inputs are unchanged. Verification: locked offline sync, all 53 tests, Ruff and both documented synthetic commands pass; all relative file/heading links and archived summary/hash checks pass. This documentation update does not create new real-data scientific acceptance. Optional real-data/C-reference commands were not rerun during this alignment.

## Remaining gates

No calibrated real fused baseline, weighting improvement or uncertainty credibility is accepted. Signed antenna/truth-point mapping, IMU/noise semantics, actual initial attitude/velocity/bias and their uncertainty, reference quality/export settings and a versioned short real segment remain unresolved. [Calibration contract](calibration-contract.md) contains four unsent author questions. Supplying initial-condition values to an API does not validate their provenance.

The graph also needs real-segment suitability/performance assessment for fixed local gravity/frame, seed-fixed satellite admission and repeated finite-difference provider evaluation. A fused truth-alignment/error/coverage/runtime reporting workflow remains pending; the old RTKLIB evaluator is not that workflow.

## Next task

Use [testing](testing.md) to reproduce local unit/synthetic checks and optional read-only diagnostics. Before real fusion, establish or explicitly bound the calibration/initialization/reference assumptions and freeze exact segment/configuration. Then run, evaluate and repeat a short constant-variance baseline before full-drive or weighting experiments. No author contact, receiver change or calibrated defaults are authorized implicitly by this documentation work.
