# Current execution state

Updated 20 October 2026. Verified main `03f9cc9` includes merged PRs #13–#33. The saved-artifact fusion-contribution audit is complete on `codex/fusion-contribution-audit`; no fits or historical workflows reran. The next task is vertical objective-balance replay on saved windows 0300 and 0480. Paper replication and 46-window execution remain paused; the user merges the review PR.

## Resume here

Read `AGENTS.md`, this file, then only the contracts and saved evidence needed for the fusion-contribution question below. The [observation-quality comparison](observation-quality.md) is complete; its paper review is context, not the active workstream. Read only relevant evidence records; do not reload or rerun the full historical investigation. Keep documents aligned with implementation and preserve all commands/results. The user authorized complete agent-run testing for this investigation. Use focused branches/PRs; the user merges. Do not send prepared author questions without explicit authorization.

The editable checkout used in this conversation is `/Users/hjalmarbjorndalseter/.codex/.chatgpt-projects/g-p-6a997b8244a08191b116bcd00d7b6c64/repository-review`. Original user checkout/data are `/Users/hjalmarbjorndalseter/Programmering/gnss-imu-fgo-project`; raw inputs are under `data/UrbanNav/HK-Medium-Urban-1/raw`. Synced project `sources/` and raw/reference files remain immutable. Results are local and ignored by Git: a fresh clone will not contain them. Check availability before claiming reproduction.

## Completed and verified

- Foundation repairs: deterministic fresh-cursor ephemeris selection, protected fresh outputs, bound graph/preparation/admission replay and explicit paired/all-epoch metrics. Frozen-window selector comparisons showed no numerical impact; do not reopen cursor diagnostics without new evidence.
- Independent pinned C RTKLIB comparison: 60 epochs, code residual agreement within 1.17e-8 m; 50 equal-weight position solutions within 0.285 mm. Native quality accepts only 25 epochs. Numerical model agreement is distinct from physical accuracy and native acceptance. [Reference guide](reference-comparison.md).
- Doppler inventory and isolated velocity diagnostic are complete: 50/60 solves; the three-satellite window 0210 remains failed. Staged GNSS bootstrap and all declared sensitivities/starts are complete. [Bootstrap guide](staged-bootstrap.md).
- Controlled fusion seed substitution is complete: 30 executable cases repeated identically; starting values alone reproduce archived fusion within 1.65 mm. Changing first prior means has modest effects and does not resolve large discrepancies. Stop seed-only extensions. [Controlled comparison](fusion-seed-comparison.md).
- The bounded GSDC assessment supports retaining UrbanNav; the inspected smartphone fixture has no IMU data. No dataset migration or full GSDC estimator run occurred. [Assessment](dataset-assessment.md).
- Repository-informed classical policies are complete: uniform/elevation/CN0 × L2/Huber, original non-quality controls fixed. Of 36 attempts, 25 optimized, five hit the fixed iteration budget and six retain geometry failure. All 30 executable cases have identical repeats; each policy supplies 50/60 selected epochs. Uniform/L2 graphs were reused, not refitted. [Full protocol/results](observation-quality.md).

Latest runtime validation: **202 tests and Ruff pass**, plus prepared and synthetic CLI checks. Tests establish engineering behavior, not scientific acceptance. Optional variance maps/Huber preserve default behavior; runtime initialization and physical/noise defaults are unchanged.

## Current findings and limits

Uniform/L2 pooled horizontal/vertical raw-reference RMSE is **25.70/73.37 m**. Elevation/Huber converges on all five executable windows and gives **21.48/82.54 m**: horizontal improves, vertical worsens. CN0 policies worsen pooled discrepancies. Uniform/Huber's modest all-computed improvement includes two iteration-limited cases. Converged-only subsets are compared against matching uniform epochs, never the full baseline. No policy is selected as a default replacement.

The user-supplied [CredibleDFGO review](observation-quality.md#credibledfgo-literature-comparison) is complete. Our horizontal mean/median/P95 were calculated from saved errors, with RMSE parity checked and no fitting repeated. Uniform mean is 19.59 m; elevation/Huber mean is 16.25 m. These are contextual literature comparisons: exact epochs, constellations, estimator, preprocessing and reference conventions are not matched. Do not compare our RMSE against the paper's mean or claim a benchmark ranking.

`accepted_real_baseline: false` remains in force. Signed antenna/truth-point mapping, reference quality/uncertainty, actual IMU/noise definitions, timing/AHRS dependence, initialization uncertainty and local-model suitability remain open in the [calibration contract](calibration-contract.md). Local Gaussian/robust marginals are not calibrated uncertainty. GNSS-derived priors reuse GNSS information. Full-drive acceptance, adaptive learning and final held-out performance claims remain gated by the [sprint](sprints/01-baseline-readiness.md).

## Planned steps for the next conversation

### Active priority: explain fusion before expanding coverage

**Question: what does IMU fusion contribute relative to a matching GPS-only solution on the existing six development windows, and what unresolved assumptions limit interpretation?** This is a diagnostic question, not a paper replication or a new method comparison.

The [saved-artifact audit](fusion-contribution.md) answers the descriptive comparison without a new GPS-only fit: 50/60 paired epochs, code-only versus fusion H/V RMSE 71.45/166.14 versus 25.70/73.37 m. The reduction is dominated by 0540; on the other 40 epochs H/V changes from 27.33/62.62 to 26.24/62.77 m. This contrasts complete systems, not IMU influence alone. Exact final initializer satellite identities are missing, although counts agree.

1. Diagnose persistent vertical motion in **0300 and 0480** using saved original and recentered-prior graphs/preparations. In 0480 vertical error changes by about -216 m over nine seconds, and prior recentering does not remove the large trend. Do not reopen seed-only searches.
2. Implement read-only factor replay only if the saved outputs lack the necessary residual breakdown. Reproduce saved objective costs, then report code, first priors, preintegration and bias-walk contributions and vertical sensitivities with source/input/admission bindings. Retain both windows and stop on replay mismatch; do not refit or change settings to obtain agreement.
3. Use that evidence to identify a concrete implementation/model issue or a specific unresolved physical/timing/noise requirement. No broader scoring, new comparator fit or adaptive method is the next step. A causal IMU-only ablation would require a separately frozen factor/prior/support protocol.

Current validation: five new metric-audit tests and Ruff pass; the saved-artifact CLI reproduces stored RMSE. No raw truth was loaded or new reference scoring performed. Full historical runtime validation remains 202 tests/Ruff/synthetic checks at its recorded revision; the complete suite was not rerun for this audit.

### Preserved but paused

The [bounded compatibility audit and broader validation protocol](protocols/development-validation.md) and [46-window manifest](../config/development_validation_plan.json) remain intact as completed planning work from PR #32. Exact paper epochs/preprocessing/reference conventions were not recovered; the literature comparison remains contextual. The additional 460-epoch execution, dedicated broader runner, paper-facing GPS-only arm and multi-constellation replication are paused. Resuming them requires an explicit scope decision after the diagnosis; the frozen plan is not an execution instruction.

The six completed development windows and all 16 reserved windows remain protected. No new fits, truth scoring, historical reruns, reserved evaluation, dataset change or learning ran during the cleanup or subsequent saved-artifact audit. The 202-test/Ruff/synthetic results remain historical runtime validation; the latest audit adds only saved-artifact aggregation and focused engineering checks.

## Artifacts and provenance

Original user-run artifacts remain in the original checkout: `results/medium_workflow_01`, `medium_gnss_audit_01`, `doppler_velocity_01`, and `selection_impact_01`. The Doppler inventory is already complete; do not ask the user to rerun it. Six frozen development windows are 0100, 0210, 0540, 0080, 0300 and 0480. Each has ten epochs; 0210 has only three admitted GPS codes.

Agent-run artifacts are in the editable checkout's `results/reference_comparison`, `staged_bootstrap`, `fusion_seed_comparison` and `observation_quality`. The last contains `final/review.json`, `reference/review.json`, full bound case artifacts, `research/manifest.json`, validation command/log records, plots, the preserved failed `run01`, and `paper-comparison.json`. No old workflow needs rerunning.

[Compact evidence](../notes/evidence.md) provides findings; [JSON](../notes/evidence.json) holds exact provenance. Retrieve keys selectively: `research-reference-comparison`, `gsdc-dataset-feasibility`, `staged-gnss-bootstrap`, `fusion-seed-comparison`, `observation-quality-baselines` (including `paper_comparison`). Historical test counts/revisions in these records remain historical. Earlier experiment handoffs made no external updates. This cleanup synchronizes Miro progress/priority with the repository; Notion is unchanged. The repository remains authoritative for execution state.
