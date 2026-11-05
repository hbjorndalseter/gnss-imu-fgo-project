# Current execution state

## At a glance

- **Direction:** revised satellite-uncertainty comparison; Medium development → frozen Deep evaluation. Harsh is not required. Preparation authorized 5 Nov ([D41](decisions.md#d41--nov-5--prepare-revised-medium-to-deep-comparison)).
- **Scientific scope:** compare variance families under matched L2/Cauchy losses; keep goGPS + Cauchy as a strong comparator. The standalone adaptive formula and scale protocol are not yet frozen.
- **Evidence retained:** Stage B physical baseline; classical/robust comparisons; negative D39 hybrids; D40 sandwich and diagnostic F. These are historical evidence, not validation of the new design.
- **Writing:** begin the outline and stable methods now; substantial drafting from 11 Nov, no later than 15 Nov. Due 16 Dec 2026.
- **Readiness:** documentation prepared; new model/runner and Deep manifest not implemented. No new solves in this preparation task.

Updated 5 November 2026. [Detailed research and writing plan](https://docs.google.com/document/d/1nmiDqrcS3NbdG3-6rtjzY8E-QG2-4bwA0BWhLv3U7oI/edit).

## Resume here

Read `AGENTS.md`, this file and [sprint 03](sprints/03-uncertainty-model-comparison.md). The [overview](project-overview.md) owns scope; physical conventions remain in the [calibration contract](calibration-contract.md). [Sprint 02](sprints/02-weighting-comparison.md) governs historical Stage C results, not the active work queue.

Local data and saved outputs remain under `~/Programmering/gnss-imu-fgo-project/data/` and `results/`; pinned RTKLIB-py is `~/Programmering/RTKLIB-py`. Deep raw files were not found in the local data/UrbanNav tree during preparation; locate or acquire and hash them before readiness can be claimed.

## Planned steps for the next conversation

1. **Next concrete task: gate-0 specification.** Define an independent residual-history variance model, its absolute scale versus relative weights, fallback, passes, residual estimator and Cauchy interaction. Bring a compact mathematical design and its tradeoffs to the owner; do not silently recycle goGPS × m × f as an independent model.
2. In parallel with writing, inventory Deep inputs and prior exposure; validate time, reference and calibration metadata without scoring candidate performance on Deep.
3. After the scientific specification is accepted, implement tests and the dataset-parameterized runner in [uncertainty_model_comparison](../experiments/uncertainty_model_comparison/README.md); perform smoke checks, then owner-run Medium development.
4. Freeze code, configs, scoring and exposure record; run all six cells on Deep. Report failures and uncertainty as well as accuracy. Harsh is out of scope.
5. Write continuously: outline/source ledger and methods now; results as evidence becomes fixed. The dated Drive plan owns narrative scheduling; this file owns execution order.

Do not launch diagnostic F as the next task: it was completed in PR #74. Existing diagnostic/probe scripts remain available for a specific justified question.

## Evidence and history

- [Results log](../notes/results.md) retains all original numbers and limitations; [decisions](decisions.md) retains D32–D40 unchanged.
- [Previous status at f363cea](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/f363cea35ad59cdc018970d54833ae82e8da7230/docs/status.md) preserves the complete chronological checkpoint list, including PR #74 diagnostic F; no scientific evidence is deleted by this consolidation.
- [Audit](https://docs.google.com/document/d/1gEf8mgpnKZplJiH2ucQCKlKyjQOp2RvwMNIefhCWbhk) and [options map](https://docs.google.com/document/d/1KXEgktTlFhcMaVgfCN6U7MEKfv24hOLOjlJdDHifbts) remain dated work history, not new experimental results.
- Windowed-era evidence remains at `1f25d85` / branch `claude/legacy-windowed-v1`; consult only for a specific provenance question.

## Preparation checkpoint

Branch: `codex/revised-medium-deep-plan`, based on `f363cea` (includes PR #74). Documentation-only preparation; source, tests, scientific configs, raw data and saved outputs unchanged. Validation: repository link checker passed (154 links, zero errors); diff whitespace check passed; consistency review completed. No runtime tests or dataset solves were needed for these documentation-only changes. Changes are prepared for a focused PR; user merges.
