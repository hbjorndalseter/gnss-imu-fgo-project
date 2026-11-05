# Current execution state

## At a glance

- **Accepted:** accuracy-first satellite weighting study; uncertainty secondary; Medium development → frozen Deep evaluation; no required Harsh.
- **Method:** VCE first, published residual-scale fallback if infeasible; two-stage offline graph, goGPS + quadratic WLS preliminary, fixed variance map for final L2/Cauchy. No ground-truth fitting.
- **Next:** one bounded VCE feasibility implementation/checkpoint. Read [accepted decisions and handoff](vce-handoff.md); do not reopen estimator selection from scratch.
- **Deep:** core downloads checked; missing navigation and calibration acquired from official sources. Existing runner is not Deep-ready: CSV adapter, input paths, 1 ms timestamp-phase issue and reference treatment remain. [Audit](deep-input-readiness.md).
- **Writing:** begin stable methods/history now; substantial drafting around 11 Nov, no later than 15 Nov. Due 16 Dec.

Updated 5 Nov 2026. PR #75 is merged (main `ed31869`); this follow-up uses `codex/vce-decisions-deep-handoff`. [Drive planning history](https://docs.google.com/document/d/1nmiDqrcS3NbdG3-6rtjzY8E-QG2-4bwA0BWhLv3U7oI/edit).

## Resume here

Read `AGENTS.md`, this file, [VCE handoff](vce-handoff.md), [sprint 03](sprints/03-uncertainty-model-comparison.md), then only relevant model contracts/code. The VCE handoff distinguishes accepted direction from unresolved numerical choices and corrects drift in earlier proposals.

## Planned steps for the next conversation

1. Implement the bounded VCE feasibility checkpoint in `docs/vce-handoff.md`: derivation, rank/redundancy, nonnegative handling, synthetic checks and sparse cost estimate. Use goGPS + quadratic WLS as preliminary; keep the final six-cell comparison.
2. Resolve numerical design choices from theory/synthetic checks, record them before a comparative batch. No tuning to Medium reference errors. If VCE is unsuitable, make one bounded published-fallback recommendation; no broad method search.
3. Prepare the dataset-parameterized runner and deterministic Deep CSV conversion/time handling using [readiness findings](deep-input-readiness.md). Keep raw data immutable. Preserve timestamps rather than silently snapping them. Validate without ranking candidate performance on Deep.
4. Owner-run Medium experiments, then freeze code/configs/scoring and audit prior exposure before all six Deep cases. Real-data full runs need separate authorization; no such runs occurred during this handoff.
5. Write continuously using the Drive chapter plan. Accuracy results need not wait for calibrated covariance. Keep negative hybrids and D40 probes as separate historical evidence.

## Evidence and state

- [Results log](../notes/results.md) and D32–D40 unchanged; diagnostic F already completed in PR #74.
- [D42](decisions.md#d42--nov-5--accuracy-first-vce-with-bounded-fallback) records the later accepted decisions; D41 records initial planning authority.
- [Previous status](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/ed31869bb61239b2c1b856a24b857a9b67ad1f8b/docs/status.md) and [earlier chronological status](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/f363cea35ad59cdc018970d54833ae82e8da7230/docs/status.md) preserve history.
- This preparation changes docs and adds a read-only audit utility/manifest. Estimator runtime code and historical configs/results are unchanged. New provider input files remain local and ignored by Git. Checks and open PR are reported in the handoff; user merges.

Validation for this handoff: read-only Deep audit reproduced exactly after formatting; all 22 original input hashes unchanged; pinned GPS/Galileo/BeiDou loader parsed 1,534 epochs; expected grid incompatibility recorded. Repository Ruff and diff checks passed; link checker found 170 links and zero errors. No estimator solves or truth-based performance scores were run.
