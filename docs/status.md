# Current execution state

## At a glance

- **Accepted:** accuracy-first satellite weighting study; uncertainty secondary; Medium development → frozen Deep evaluation; no required Harsh.
- **Method:** VCE first, published residual-scale fallback if infeasible; two-stage offline graph, fixed variance map for final L2/Cauchy. No ground-truth fitting. Preliminary start weights (uniform vs goGPS) are assessed, not fixed ([D43](decisions.md#d43--nov-5--preliminary-start-weights-assessed-not-fixed)).
- **VCE checkpoint done (proposed verdict): feasible within scope**, fallback not triggered. Start weights act through the linearization point: uniform single pass is not converged; one relinearization brought it onto the goGPS-start result on the 120 s smoke (r = 10); on 60 epochs at r = 20 the pooling partition followed the start instead. Temporal correlation makes per-satellite precision unreliable; Doppler variance factor ≈ 2.5. [Derivation and verdict](../experiments/vce_feasibility/derivation.md).
- **Decisions:** VCE spec FROZEN (D44, D46–D50; [design brief](decision-briefs/2026-11-05-vce-design.md), [frozen-spec brief](decision-briefs/2026-11-05-vce-frozen-spec.md)); sprint 03 Gate 0 closed for the variance model. D51 (6 Nov): repair the VCE scoring step once, gated by a solver check ([brief](decision-briefs/2026-11-06-vce-nonconvergence.md)). Two agent implementation notes in D51 await the owner's confirmation. D52 decided the [iteration-cap brief](decision-briefs/2026-11-06-vce-iteration-cap.md).
- **Runner (step 2):** merged (PR #79, `305a560`) and run by the owner on full Medium. **VCE did not converge** (goGPS primary, r = 10 and uniform relinearized; scoring phase unstable), so the A cells are invalid by D49 C, the D49 F reading is void and the U-L2 identity missed its tolerance by 0.24 mm, rejecting reuse. No accuracy has been read. [Results log](../notes/results.md).
- **Deep:** inputs checked; runner not Deep-ready (CSV adapter, input paths, 1 ms timestamp phase, reference treatment). [Audit](deep-input-readiness.md).
- **Writing:** begin stable methods/history now; substantial drafting around 11 Nov, no later than 15 Nov. Due 16 Dec.

Updated 6 Nov 2026. PR #80 (non-convergence brief) is merged. PR #81 (brief explained further) is open. PRs #81–#84 merged (main `a73e53a`). D52 Medium runs finished 6 Nov; results not yet reviewed (handoff below). [Drive planning history](https://docs.google.com/document/d/1nmiDqrcS3NbdG3-6rtjzY8E-QG2-4bwA0BWhLv3U7oI/edit).

## Handoff: owner runs finished (6 Nov, 15:54 UTC); results not yet reviewed

**Active root:** `results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-a73e53a/`, at main `a73e53a` (PR #84 merged). The chain is complete:

- **Carried from `vce-medium-v1-b866a42`** (hash-checked; solve code unchanged): G-L2, U-L2, U-C, G-C, `start_validation/uniform_stage1`, and the frozen solver-check runs.
- **VCE re-estimated (D52) on the saved stage-1 system** `70165975…`: primary converged in 312 iterations, r10 in 348.
- **Solver check (`solver_check/result.json`):** both specs **pass**. The repaired maps equal the Förstner-only maps (315 and 483 iterations) to below 1e-5; the frozen solver reproduced the failure; the component normal matrix is nonsingular (minimum eigenvalue 2.6 and 1.35).
- **Normalized map written;** the six A cells optimized at `a73e53a` (786 epochs, clean tree). U/G cells were run at `b866a42`.
- **D49 F:** `start_validation/result.json` gives the verdict **`dependence_disclosed`** by the pre-declared rule. Its statistics have not been reviewed. By D49 F the dependence is disclosed and the owner decides what follows, with no change to the primary method.

**Next (agent, new conversation): review the results from the repo, step by step,** in this order:

1. run health: all summaries, iterations, VCE reports in `stage1_vce/`, the normalization report;
2. the solver check;
3. D49 F: the statistics and what they mean; the owner decides what follows;
4. **Gate 2 before any results summary:** propose the frozen metric hierarchy, reference point and masks (decision brief) and get the owner's decision;
5. accuracy and credibility of all ten cells from this root.

Never read A-cell accuracy from the void roots `vce-medium-v1-305a560` and `…-b866a42` (the latter has no A cells).

- **Open for the owner:** confirm the two agent implementation notes in D51: the scoring-to-scoring reading of "previous step", and estimability as a check criterion.
- **In parallel:** step 3, the Deep adapter.
- **Housekeeping:** `results/agent_sync/` holds two small sync bundles (ignored by Git) that the owner can delete. Agent shell notes: the cloud workspace has push access; the owner's Linux VM needs `UV_PROJECT_ENVIRONMENT` set to a VM-local environment; shell calls stop after 3 minutes.

## Resume here

Read `AGENTS.md`, this file, [VCE handoff](vce-handoff.md), [VCE feasibility derivation](../experiments/vce_feasibility/derivation.md), [sprint 03](sprints/03-uncertainty-model-comparison.md), then only relevant model contracts/code. Section 7 of the derivation lists the decisions; the [experiment README](../experiments/uncertainty_model_comparison/README.md) describes the runner.

## Planned steps for the next conversation

1. Done: VCE spec FROZEN (D49, D50; [brief](decision-briefs/2026-11-05-vce-frozen-spec.md)). Gate 0 closed for the variance model.
2. Implemented in PR #79 (merged): the six cells from [`protocol_medium.json`](../experiments/uncertainty_model_comparison/protocol_medium.json); stage 1 (= G-L2) estimating the primary and r = 10 specs on one linearization; the normalized diagnostic (D50); a manifest, non-overwriting roots and an append-only run log; the reuse check for U-L2/U-C/G-C (metadata, reviewed solve-path commits, full-drive G-L2 identity); and the D49 F validation, prepared but not run.
   Owner-run on full Medium 6 Nov: VCE not converged; see the results log. D51 repair implemented with the solver check and convergence gates; the 60-epoch smoke passes.
   Owner-run at `b866a42` (6 Nov): the repaired VCE converged steadily but stopped at the 100-iteration cap. **D52 (6 Nov):** cap 1,000 with a hard stop: the last VCE change, on Medium and Deep. Implemented with `carry` and `reestimate` (no graph re-solve); the 60-epoch smoke passes.
   **Next (owner, after merging):** a new root at the merge commit. Run in order:
   1. plan;
   2. carry from `vce-medium-v1-b866a42`;
   3. in parallel: reestimate ×2, Förstner-only check ×2, validate-start relin;
   4. evaluate;
   5. normalize and the A cells of each passing spec;
   6. validate-start compare.

   Then the agent reads the results. Deep preparation (step 3) starts in parallel. Do not open A-cell accuracy from root `vce-medium-v1-305a560`.
3. Prepare the dataset-parameterized runner and deterministic Deep CSV conversion/time handling using [readiness findings](deep-input-readiness.md). Keep raw data immutable; preserve timestamps rather than snapping them. Validate without ranking candidates on Deep.
4. After the step-2 Medium runs (full sequence: expect roughly 10–30 min per VCE spec beside the nonlinear solve), freeze code/configs/scoring and audit prior exposure before all six Deep cases.
5. Write continuously using the Drive chapter plan; derivation sections 2–4 are draft methods material. Keep negative hybrids and D40 probes as separate historical evidence.

## Evidence and state

- [Results log](../notes/results.md): comparison-runner smoke (60 epochs), VCE synthetic checks and truth-free Medium smoke (5 Nov). D32–D40 unchanged.
- [D43](decisions.md#d43--nov-5--preliminary-start-weights-assessed-not-fixed) records the owner's start-weight amendment; [D42](decisions.md#d42--nov-5--accuracy-first-vce-with-bounded-fallback) the accepted direction; D41 initial planning authority.
- [Previous status](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/7673bb4a1a06a0e8a5b28a347749e267439c0b3a/docs/status.md) and [earlier status](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/ed31869bb61239b2c1b856a24b857a9b67ad1f8b/docs/status.md) preserve history.
- Step 2 adds `uncertainty_comparison.py` (protocol runner), `vce.from_graph_specs` with a linearization fingerprint, repeatable `--vce NAME=PATH`, the A-cell final configs and 25 tests; behaviour without the new options is unchanged.
- The VCE checkpoint added `estimation/vce.py`, an output-only `vce_spec` hook in `solve_batch`, `--vce` and truth-free `--max-epochs` options in `full_sequence`, and `experiments/vce_feasibility/`. Existing runtime behaviour, configs and historical results are unchanged when the new options are not used.

Validation for step 2: 228 tests pass (cloud and the owner's Linux VM); Ruff clean; link checker and diff check in the PR. The 60-epoch truth-free smoke of the whole chain was run by the agent; no truth was read, no accuracy scored, no Deep input used. Earlier checkpoint: 203 tests, synthetic checks and the 120-epoch smoke.
