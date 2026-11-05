# Revised uncertainty-model comparison

**Status: VCE family selected; bounded feasibility implementation next. No VCE model or final experiment runner implemented.** See [accepted handoff](../../docs/vce-handoff.md). The read-only Deep input audit utility is available; it does not run positioning.

Goal: separate satellite variance modelling from robust loss on Medium, then evaluate frozen methods on Deep. Governing protocol: [sprint 03](../../docs/sprints/03-uncertainty-model-comparison.md). Current work: [status](../../docs/status.md).

## Implementation contract

- Add the accepted mathematical specification, exact versioned configs, dataset manifests and a reproducible runner before any comparative batch.
- Cases: U-L2, U-C, G-L2, G-C, A-L2, A-C. Keep dataset-specific physical/input settings distinct from algorithm parameters; verify matched settings automatically.
- Proposed output root: `results/full_sequence/uncertainty_model_comparison/<dataset>/<protocol-id>/<case>/`. Record commit, clean-tree status, input/config hashes, runtime, convergence, variance-map diagnostics and scoring support. Never overwrite historical runs.
- Run command: **pending implementation**. Do not invoke old D39 scripts under new labels or invent a command before the runner exists.
- Existing D39 hybrids and D40 probes remain under their original folders with their original semantics. Reuse baseline outputs only after the protocol compatibility check.

## First implementation deliverable

The bounded VCE checkpoint: source-backed derivation, satellite-component estimability, synthetic checks, sparse cost assessment and short smoke workflow. Preliminary goGPS + quadratic WLS; shared fixed VCE map for final L2/Cauchy. Numerical choices remain to be frozen without truth fitting. The owner runs substantial dataset jobs unless separately authorized. No new real-data computations were performed as part of repository preparation.
