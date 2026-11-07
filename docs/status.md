# Current execution state

## At a glance

- **Accepted:** accuracy-first satellite weighting study; uncertainty secondary; Medium development → frozen Deep evaluation; no required Harsh.
- **Method:** VCE first, published residual-scale fallback if infeasible; two-stage offline graph, fixed variance map for final L2/Cauchy. No ground-truth fitting. Preliminary start weights (uniform vs goGPS) are assessed, not fixed ([D43](decisions.md#d43--nov-5--preliminary-start-weights-assessed-not-fixed)).
- **VCE checkpoint done (proposed verdict): feasible within scope**, fallback not triggered. Start weights act through the linearization point: uniform single pass is not converged; one relinearization brought it onto the goGPS-start result on the 120 s smoke (r = 10); on 60 epochs at r = 20 the pooling partition followed the start instead. Temporal correlation makes per-satellite precision unreliable; Doppler variance factor ≈ 2.5. [Derivation and verdict](../experiments/vce_feasibility/derivation.md).
- **Decisions:** VCE spec FROZEN (D44, D46–D50; [design brief](decision-briefs/2026-11-05-vce-design.md), [frozen-spec brief](decision-briefs/2026-11-05-vce-frozen-spec.md)); sprint 03 Gate 0 closed for the variance model. D51 (6 Nov): repair the VCE scoring step once, gated by a solver check ([brief](decision-briefs/2026-11-06-vce-nonconvergence.md)). The two D51 implementation notes are confirmed (D53). D52 decided the [iteration-cap brief](decision-briefs/2026-11-06-vce-iteration-cap.md).
- **Runner (step 2):** D52 chain run by the owner on full Medium at `a73e53a` (root `vce-medium-v1-a73e53a`). VCE converged (primary 312, r10 348 iterations); solver check passes for both specs; all ten cells optimized; D49 F verdict `dependence_disclosed` (median 0.117, p95 1.77, driven by the pooling partition). Scored by the frozen D53 step in root `vce-medium-v1-23deeff` (7 Nov): A ≈ 5 m vs G 8.7 m; investigation before belief (D34). [Results log](../notes/results.md).
- **Deep:** inputs checked; runner not Deep-ready (CSV adapter, input paths, 1 ms timestamp phase, reference treatment). [Audit](deep-input-readiness.md).
- **Writing:** begin stable methods/history now; substantial drafting around 11 Nov, no later than 15 Nov. Due 16 Dec.

Updated 6 Nov 2026. PR #80 (non-convergence brief) is merged. PR #81 (brief explained further) is open. PRs #81–#84 merged (main `a73e53a`). D52 Medium runs finished and reviewed 6 Nov (no accuracy read); Gate 2 brief on branch `claude/gate2-evaluation-freeze` (handoff below). [Drive planning history](https://docs.google.com/document/d/1nmiDqrcS3NbdG3-6rtjzY8E-QG2-4bwA0BWhLv3U7oI/edit).

## Handoff: D54 implemented; owner runs the ablation cell (7 Nov)

**Scored root:** `vce-medium-v1-23deeff` (D53 scores; [results log](../notes/results.md)). The owner chose the [investigation](decision-briefs/2026-11-07-medium-results-investigation.md) option (c) with (b), recorded as [D54](decisions.md#d54--nov-7--d34-investigation-of-the-medium-a-cell-gain-diagnostics-and-one-ablation-cell).

- **(b) done** (agent, truth-free): the A weight acts like 1.8 effective satellites; C27 + G21 carry 95% of it in the canyons. There is no per-system offset. The forward accelerometer bias ranks with the gap error.
- **(c) implemented** on branch `claude/ablation-and-diagnostics`: the `ablate` step, the A-L2-ablate cell and the D1/D2 reading; tests only.

**After merging, the owner runs** the [current flow](../experiments/uncertainty_model_comparison/README.md#run-owner-on-the-mac-from-the-repository-root-after-merging):

1. `plan`;
2. `carry` from `…-23deeff`;
3. `ablate`;
4. `final A-L2-ablate` (about 15 min);
5. `score`;
6. the mechanism-diagnostics script.

**Then the agent** reads the ablation reading (D1) and checks that every D53 number reproduces. Never read A-cell accuracy from the void roots `vce-medium-v1-305a560` and `…-b866a42`; `…-6819abe` holds only a plan.

- **In parallel:** step 3, the Deep adapter.
- **Housekeeping:** `results/agent_sync/` holds two small sync bundles (ignored by Git) that the owner can delete. `G-L2/vce_code_variances_*.json` in the active root are the carried non-converged b866a42 maps, unused by any cell. Agent shell notes: the cloud workspace has push access; the owner's Linux VM needs `UV_PROJECT_ENVIRONMENT` set to a VM-local environment; shell calls stop after 3 minutes.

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

   Done 6 Nov (owner-run, root `vce-medium-v1-a73e53a`); the agent reviewed the health, solver check and D49 F results without reading accuracy. **Gate 2 decided (D53)**, implemented on branch `claude/ustart-and-score`; the owner runs carry, the two ustart cells and `score`. Deep preparation (step 3) starts in parallel. Do not open A-cell accuracy from root `vce-medium-v1-305a560`.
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
