# Decision brief: freezing the Deep evaluation (7 Nov 2026)

Sprint 03 Gate 2 requires, before any Deep scoring, a committed freeze of "the selected algorithm, all matrix configs, scale sensitivity, source hashes, exposure record, reference treatment, metric definitions, output schema, selection rule and failure/rerun policy", and says that "the owner decides whether the specification matches the intended scientific question; code completion or PR merging does not substitute for this decision". This brief lists what the freeze commits and asks for that decision. Format: [decision briefs](README.md). No Deep accuracy, coverage or ranking exists.

## What the freeze commits

Everything below is in [`protocol_deep.json`](../../experiments/uncertainty_model_comparison/protocol_deep.json) and the files it pins. Freezing sets its `freeze` record to `frozen` with the decision ID; from then on `full_sequence` and the runner accept Deep runs that read truth, and only under that committed file.

| Gate 2 item | Frozen as | Source |
| --- | --- | --- |
| Algorithm | The VCE specs `vce_primary.json` and `vce_sensitivity_r10.json` (SHA-256 pinned), the D51 solver and the D52 cap, unchanged from Medium; the report-only repair of 7 Nov (null start value) is the only code change since | D44–D52, D56 |
| Matrix configs | Ten cells on the six Deep configs in `configs/deep/`, each a copy of its Medium config differing only in `dataset`, input hashes and calibration citation (tested); matched settings checked at `plan` | D56 P1, C1 |
| Scale sensitivity | A-L2-r10, A-C-r10 (D48) and the normalized diagnostic A-L2-norm, A-C-norm (D50) | D53 G2-4 |
| Source hashes | Observations, navigation, IMU and reference file hashes in every Deep config (from the readiness manifest); Deep calibration files cited by hash | readiness audit, D56 |
| Exposure record | [Deep exposure record](../deep-exposure-record.md): clean; two disclosures | D56 X1 |
| Reference treatment | Accuracy at the antenna point, credibility at the IMU point, 0.6 m point allowance; all Q codes scored, Q strata diagnostic; no reference SDs | D53 G2-1, D56 R1, R2 |
| Metrics | The D53 scorer unchanged: primary contrasts P1–P5, exploratory E1–E4 and U1–U4, 30 s and 60 s blocks, 4,000 draws, seed 0, claim rule, T2 rule, 0.1 m cross-check; no canyon split; no Deep-specific exclusion | D53, D56 E1, E2 |
| Output schema | `scores/score.json` and `tables.md` as on Medium, plus `reference_sd` and `quality_strata` | D56 |
| Selection rule | None: all ten cells are reported, A is the primary method and the sensitivity cells never replace it; headline claims need the same class on Medium and Deep | D53 G2-2, G2-4 |
| Failure and rerun policy | A cells run only if their spec passes the Deep solver check (convergence, estimability, Förstner agreement); otherwise they are reported failed, with no second repair. A genuine defect allows a documented repair and a rerun of every affected cell; a performance-driven change makes Deep development data and ends the independence claim | D51, D56 E3, sprint 03 Gate 3 |

## Decision F1: freeze now, before the Deep runs

| Option | Consequence |
| --- | --- |
| **(a) Freeze as declared, before any Deep solve that feeds the evaluation** | The gate outcomes (solver check, convergence) and all accuracy are unknown when the freeze is decided, so none can influence it. Then you run the whole chain in one frozen root. |
| (b) First run the Deep solver check on the full-length truth-free linearization, then freeze | Truth-free, but the freeze would be decided knowing whether the A cells pass their gate. It invites the question of whether the rule would have been frozen the same way had they failed. |

**Recommendation: (a).** The point of a freeze is that nothing about Deep outcomes informs it.

**What the smokes already show (truth-free; agent, 7 Nov).** On a 60-epoch segment the solver check failed for both specs: both routes converged, but the repaired and Förstner-only maps differed by more than the declared bound (max |Δ log θ| 0.13 for primary, 0.43 for r10, against 0.1). This is not a defect: the check exists to catch exactly this. It is still a signal that on full Deep the A cells may be reported failed under D51, in which case the report has no Deep A results, only the U and G cells. That segment is 4% of the drive, so it says nothing certain about the full-drive verdict. The rule does not change either way, and this brief recommends freezing it as it stands.

**Cost.** One frozen root: stage 1 (the full-length truth-free G-L2 run is measuring this now), the re-estimates, four solver-check runs, nine final cells, and `score`. Medium per-cell times scaled by 1,534/786 epochs give roughly 6–12 h in total. That is an estimate until your runtime run finishes.

## Status

Owner-decided 7 Nov: F1 (a), "ok freeze" ([D57](../decisions.md#d57--nov-7--deep-evaluation-frozen)). The freeze record is in `protocol_deep.json`; the [run flow](../../experiments/uncertainty_model_comparison/README.md#deep-frozen-run-d56-d57) applies after it is merged.
