# Current execution state

Updated 20 October 2026. PRs #13–#30 are merged. Main `ccb9f51` was the base of PR #30, not a fresh main-head check. [PR #30](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/30) merged the literature comparison; branch `codex/documentation-handoff` contains the subsequent documentation alignment and continuation plan for separate review. Verify remote/PR state before continuing, since the user merges independently.

## Resume here

Read `AGENTS.md`, this file, then [observation quality](observation-quality.md), especially the completed comparison and CredibleDFGO sections. Read only relevant evidence records; do not reload or rerun the full historical investigation. Keep documents aligned with implementation and preserve all commands/results. The user authorized complete agent-run testing for this investigation. Use focused branches/PRs; the user merges. Do not send prepared author questions without explicit authorization.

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

1. **Audit comparison compatibility first.** Establish whether the paper's exact TST epoch list, admission/correction rules, reference interpolation and antenna/export-point convention can be recovered from public material or supplied artifacts. Record confirmed facts and unknowns; do not assume matching date/scene means matching data support. Keep this a bounded protocol review, not another broad repository search.
2. **Freeze a development validation plan before scoring.** Specify development intervals, exclusions, reference policy, all six unchanged classical policies, convergence criterion and solver budget, repeats, paired and full-selected coverage, failure reporting and runtime. Report horizontal mean/median/P95 **and** RMSE, vertical/3D discrepancies, and all-computed versus convergence-qualified paired supports. Preserve the original 16 reserved windows; do not silently reuse them as development data. If suitable additional development support is unavailable, document that constraint before redefining any split.
3. **Use a matching GNSS-only arm for a paper-facing comparison**, alongside the GPS/IMU arm, once its protocol is specified. This arm is planned, not implemented or executed. Multi-constellation support is also not implemented; assess its required scope before promising paper replication. If exact protocol recovery is impossible, keep comparisons contextual and report our reproducible development benchmark separately.
4. **Execute only the declared, feasible development comparison**, save graphs/repeats/failures, commands, source/config/input hashes and separate post-fit reference reports. Keep truth out of fitting/features and preserve original artifacts. Do not search new thresholds, seed scales or solver budgets until a favorable result appears. Diagnose convergence as engineering behavior without silently replacing the frozen results.
5. **Resolve or explicitly bound physical/reference/noise uncertainty before acceptance.** Only then consider full-drive scientific acceptance, adaptive reliability or independent held-out evaluation. Proper scoring/coverage diagnostics may be planned, but NLL/ES or local marginals alone do not establish calibration or integrity.

Steps 1–2 are the immediate task. Steps 3–5 are the planned sequence, not completed work or a new acceptance decision. No additional fits, reserved scoring, dataset change or learning were performed during the paper/documentation handoff.

## Artifacts and provenance

Original user-run artifacts remain in the original checkout: `results/medium_workflow_01`, `medium_gnss_audit_01`, `doppler_velocity_01`, and `selection_impact_01`. The Doppler inventory is already complete; do not ask the user to rerun it. Six frozen development windows are 0100, 0210, 0540, 0080, 0300 and 0480. Each has ten epochs; 0210 has only three admitted GPS codes.

Agent-run artifacts are in the editable checkout's `results/reference_comparison`, `staged_bootstrap`, `fusion_seed_comparison` and `observation_quality`. The last contains `final/review.json`, `reference/review.json`, full bound case artifacts, `research/manifest.json`, validation command/log records, plots, the preserved failed `run01`, and `paper-comparison.json`. No old workflow needs rerunning.

[Compact evidence](../notes/evidence.md) provides findings; [JSON](../notes/evidence.json) holds exact provenance. Retrieve keys selectively: `research-reference-comparison`, `gsdc-dataset-feasibility`, `staged-gnss-bootstrap`, `fusion-seed-comparison`, `observation-quality-baselines` (including `paper_comparison`). Historical test counts/revisions in these records remain historical. No external Notion/Miro update was made; the repository owns execution state.
