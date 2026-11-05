# Current execution state

## At a glance

- **Accepted:** accuracy-first satellite weighting study; uncertainty secondary; Medium development → frozen Deep evaluation; no required Harsh.
- **Method:** VCE first, published residual-scale fallback if infeasible; two-stage offline graph, fixed variance map for final L2/Cauchy. No ground-truth fitting. Preliminary start weights (uniform vs goGPS) are assessed, not fixed ([D43](decisions.md#d43--nov-5--preliminary-start-weights-assessed-not-fixed)).
- **VCE checkpoint done (proposed verdict): feasible within scope**, fallback not triggered. Start weights act through the linearization point: uniform single pass is not converged; one relinearization brings it onto the goGPS-start result. Temporal correlation makes per-satellite precision unreliable; Doppler variance factor ≈ 2.5. [Derivation and verdict](../experiments/vce_feasibility/derivation.md).
- **Decisions:** [brief](decision-briefs/2026-11-05-vce-design.md). Doppler fixed at 1 m/s for all cells (D44, decided). All four decided: Doppler 1 m/s (D44), offline estimator accepted (D46), goGPS start and track ends at any dropout (D47), no relinearization and `min_redundancy` 20 with sensitivity 10 (D48).
- **Deep:** inputs checked; runner not Deep-ready (CSV adapter, input paths, 1 ms timestamp phase, reference treatment). [Audit](deep-input-readiness.md).
- **Writing:** begin stable methods/history now; substantial drafting around 11 Nov, no later than 15 Nov. Due 16 Dec.

Updated 5 Nov 2026. PR #77 (VCE feasibility and decisions D43–D48) is merged (main `4f958c8`); the frozen-spec proposal is on `claude/vce-frozen-spec`. [Drive planning history](https://docs.google.com/document/d/1nmiDqrcS3NbdG3-6rtjzY8E-QG2-4bwA0BWhLv3U7oI/edit).

## Resume here

Read `AGENTS.md`, this file, [VCE handoff](vce-handoff.md), [VCE feasibility derivation](../experiments/vce_feasibility/derivation.md), [sprint 03](sprints/03-uncertainty-model-comparison.md), then only relevant model contracts/code. Section 7 of the derivation separates accepted decisions from unresolved numerical choices.

## Planned steps for the next conversation

1. Done: VCE spec FROZEN (D49, D50; [brief](decision-briefs/2026-11-05-vce-frozen-spec.md)). Gate 0 closed for the variance model.
2. **Next:** wire the frozen specs into the runner. That means: the six cells, the normalized diagnostic (map rescaled to geometric mean 100 m²), and the threshold-10 sensitivity computed on the same stage-1 graph without re-solving it; a manifest of cells; non-overwriting outputs; compatibility checks for reusing U/G outputs. Also prepare the one-off uniform-start validation (D49 F) for the owner to run.
3. Prepare the dataset-parameterized runner and deterministic Deep CSV conversion/time handling using [readiness findings](deep-input-readiness.md). Keep raw data immutable; preserve timestamps rather than snapping them. Validate without ranking candidates on Deep.
4. Owner-run Medium experiments (full sequence: expect roughly 10–30 min of VCE per stage-1 pass beside the nonlinear solve), then freeze code/configs/scoring and audit prior exposure before all six Deep cases.
5. Write continuously using the Drive chapter plan; derivation sections 2–4 are draft methods material. Keep negative hybrids and D40 probes as separate historical evidence.

## Evidence and state

- [Results log](../notes/results.md): VCE synthetic checks and truth-free Medium smoke (5 Nov). D32–D40 unchanged.
- [D43](decisions.md#d43--nov-5--preliminary-start-weights-assessed-not-fixed) records the owner's start-weight amendment; [D42](decisions.md#d42--nov-5--accuracy-first-vce-with-bounded-fallback) the accepted direction; D41 initial planning authority.
- [Previous status](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/7673bb4a1a06a0e8a5b28a347749e267439c0b3a/docs/status.md) and [earlier status](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/ed31869bb61239b2c1b856a24b857a9b67ad1f8b/docs/status.md) preserve history.
- This checkpoint adds `estimation/vce.py`, an output-only `vce_spec` hook in `solve_batch`, `--vce` and truth-free `--max-epochs` options in `full_sequence`, and `experiments/vce_feasibility/`. Existing runtime behaviour, configs and historical results are unchanged when the new options are not used.

Validation for this checkpoint: 203 tests pass (10 new VCE tests); Ruff clean; link checker and diff check in the PR. Synthetic checks and the 120-epoch truth-free Medium smoke (8 runs + 2 relinearization runs) were run by the agent with the owner's authorization; no truth was read, no accuracy scored, no Deep input used.
