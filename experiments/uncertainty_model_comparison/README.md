# Revised uncertainty-model comparison

**Status: VCE feasibility checkpoint implemented in [vce_feasibility](../vce_feasibility/README.md) (verdict proposed, numerical choices not frozen). No final experiment runner implemented.** See [accepted handoff](../../docs/vce-handoff.md). The read-only Deep input audit utility is available; it does not run positioning.

Goal: separate satellite variance modelling from robust loss on Medium, then evaluate frozen methods on Deep. Governing protocol: [sprint 03](../../docs/sprints/03-uncertainty-model-comparison.md). Current work: [status](../../docs/status.md).

## Implementation contract

- Add the accepted mathematical specification, exact versioned configs, dataset manifests and a reproducible runner before any comparative batch.
- Cases: U-L2, U-C, G-L2, G-C, A-L2, A-C. Keep dataset-specific physical/input settings distinct from algorithm parameters; verify matched settings automatically.
- Proposed output root: `results/full_sequence/uncertainty_model_comparison/<dataset>/<protocol-id>/<case>/`. Record commit, clean-tree status, input/config hashes, runtime, convergence, variance-map diagnostics and scoring support. Never overwrite historical runs.
- Run command: **pending implementation**. Do not invoke old D39 scripts under new labels or invent a command before the runner exists.
- Existing D39 hybrids and D40 probes remain under their original folders with their original semantics. Reuse baseline outputs only after the protocol compatibility check.

## First implementation deliverable

The bounded VCE checkpoint is done: [derivation and verdict](../vce_feasibility/derivation.md). Its section 9 lists the owner decisions needed before configs here are frozen. Preliminary start weights follow [D43](../../docs/decisions.md#d43--nov-5--preliminary-start-weights-assessed-not-fixed); the shared fixed VCE map for final L2/Cauchy is unchanged. The owner runs substantial dataset jobs unless separately authorized.

## Draft VCE specs

`configs/vce_primary.json` (`min_redundancy` 20; also run with the normalized map, D50) and `configs/vce_sensitivity_r10.json` (10, native only) are FROZEN since 5 Nov (D47–D50). Their values and rationale are in the [frozen-spec brief](../../docs/decision-briefs/2026-11-05-vce-frozen-spec.md). Change them only by a new owner decision, never after seeing accuracy.
