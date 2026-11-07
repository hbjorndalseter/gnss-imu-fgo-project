# Decision brief: repository cleanup before Deep (7 Nov 2026)

Requested by the owner on 7 Nov: a clean, structured repository before the transfer to Deep. This brief is the read-only inventory and the proposed cleanup, made before any change. Format: [decision briefs](README.md). Inventory at main `939b71a`.

## What is decided

Which files are deleted, retired (moved out with a permalink to the commit that has them, as AGENTS.md requires), rewritten or kept; and whether any code is removed. AGENTS.md: "Code deletion, stack replacement and substantial restructuring need a separately agreed assessment; documentation consolidation does not authorize removing runtime or reference code." This brief is that assessment.

## What the inventory found (measured)

- **174 tracked files:** 43 Markdown files (about 62,000 words), 36 package modules, 27 test files, and 12 experiment folders.
- **The experiment folders are in good shape.** Each README states its goal, step, command and output, and links its result. They hold the pre-declared cases and thresholds whose Git timestamps prove they came before the results (AGENTS.md, D36). They stay.
- **The clutter is in the entry points, two superseded handoffs and one stray file:**
  - `docs/variables.md` is not documentation. It is a pasted terminal session containing the owner's hostname and absolute home paths. No other file needs it.
  - `README.md` ("Current stage: preparing the revised Medium → Deep comparison… VCE feasibility… is the next task"), `experiments/README.md` ("full cells not run yet") and `docs/README.md` describe the state of 5 Nov.
  - `docs/status.md` has accumulated a history section ("Planned steps", "Evidence and state") that duplicates the results log and decisions.
  - `docs/vce-handoff.md` (5 Nov planning handoff) is superseded by D42–D54, sprint 03 and the derivation, but is still linked from 9 files as if current.
  - `experiments/stage_c_adaptive/outcome-and-open-questions.md` is a 4 Nov handoff whose open task was settled by D40–D42.
- **The contracts lag the code.**
  - `runtime-fusion.md` does not describe the per-row code-variance-map input or the Cauchy loss that every A/C cell uses.
  - `architecture.md` lacks `evaluation/comparison_score.py` and the D54 diagnostics script.
  - `testing.md` has no pointer to the comparison runner.
- **Legacy code.**
  - `baseline.py` (the windowed-era runner) and the configs `config/medium_diagnostic.yaml` and `config/medium_manufacturer_noise.yaml` are imported or used by nothing current. They are preserved on branch `claude/legacy-windowed-v1`.
  - `estimation/bootstrap.py`, `estimation/prepare.py` and `io/rinex.py` are older but still used: by `tools/prepared_fusion.py` (the README's no-data check) and by tests (`test_doppler_fusion.py` borrows a scenario from `test_bootstrap.py`).
- **A constraint found while checking (measured, from the protocol).** The carry rule treats every change under `src/`, `config/` and the cell configs as a solve-path change, and only the runner and scoring module may differ. Deleting even an unused module under `src/` or `config/` would make **every future Medium carry from the existing roots refuse**. A Medium defect repair or one more Medium cell would then need a full rerun (hours) or a protocol amendment.
- **Outside Git, on the owner's machine:**
  - `results/agent_sync/` holds two sync bundles;
  - `…/vce-medium-v1-6819abe` holds only a plan;
  - the void roots `…-305a560` and `…-b866a42` are the evidence behind D51 and D52.

## Decision C1: documentation

Proposed actions, one per file:

| Action | Files | Why |
| --- | --- | --- |
| **Delete** | `docs/variables.md`, `.vscode/settings.json` | A terminal paste with machine paths, and a machine/editor file. AGENTS.md: keep machine files out of Git. No information is lost (both stay in Git history). |
| **Retire with a permalink** | `docs/vce-handoff.md`, `experiments/stage_c_adaptive/outcome-and-open-questions.md` | Superseded handoffs. Every link to them is replaced by a link to the decision that superseded them (D42–D54, D40), plus a one-line permalink to the last commit that holds them. |
| **Rewrite, short and current** | `README.md`, `docs/README.md`, `experiments/README.md`, `docs/status.md` | The entry points. Status becomes current state, the next task, and links only. History stays in the results log, the decisions and the Git permalinks of earlier status versions. |
| **Update to the code** | `docs/runtime-fusion.md`, `docs/architecture.md`, `docs/testing.md`, `docs/project-overview.md` (steps 4–5 text) | Code-variance-map input and Cauchy; `comparison_score.py` and the diagnostics script; the comparison runner; the current comparison state. |
| **Compress** | `experiments/uncertainty_model_comparison/README.md` | Keep the declaration, the current run flow and the outputs. Replace the per-amendment "previous flow" sections with one permalink. |
| **Mark historical in the first line, otherwise unchanged** | `docs/sprints/01-…`, `docs/sprints/02-…`, `experiments/stage_c_*`, `experiments/vce_feasibility/README.md` | They govern their own experiments and hold pre-declared thresholds. |
| **Keep unchanged** | `AGENTS.md` (reviewed for stale lines only), `docs/decisions.md`, all decision briefs, `notes/results.md`, `docs/calibration-contract.md`, `docs/gnss-adapter.md`, `docs/deep-input-readiness.md`, `experiments/vce_feasibility/derivation.md` | The audit trail and active contracts. The briefs are the D45 record; the derivation is draft methods material. |

**Options:**

- **(a) As in the table. Recommended.**
- **(b) Also move the decision briefs to Drive, with one link each.** This is slimmer, but D45 placed the briefs in the repo so that each recommendation is timestamped before its decision. Moving them would weaken that proof.

## Decision C2: code

- **(a) Keep all code now. Recommended.**
  - Mark `baseline.py` and its two configs as legacy in `architecture.md` (already partly done).
  - Revisit after Deep, when no Medium carry can be needed any more.
  - For: no solve-path change, so Medium carry and defect repairs stay possible. Every module is tested, and `bootstrap.py` and `prepare.py` are still used.
  - Against: about 500 lines of legacy runner stay on main until mid-December.
- **(b) Delete `baseline.py`, `config/medium_diagnostic.yaml` and `config/medium_manufacturer_noise.yaml` now, and add them to the carry rule's `may_change` (a protocol amendment).**
  - For: slimmer now.
  - Against: an amendment of the frozen protocol for a cosmetic gain, and a weaker carry check.
- **(c) Also remove `bootstrap.py`, `prepare.py`, `rinex.py` and the tests and tool that use them.** Not recommended: it breaks the README's no-data check and needs test refactoring, for no scientific gain.

## Decision C3: result folders on the owner's machine (outside Git)

- **(a) Delete `results/agent_sync/` and the plan-only root `…-6819abe`; keep the void roots (D51/D52 evidence) and every scored root. Recommended.**
- **(b) Leave everything as it is.**
- Either way, the void roots stay. Deleting them would remove the evidence behind two decisions.
- Deleting needs the owner's permission in the shell prompt, or the owner can delete the folders themselves.

## Timing and order

- **No merge until the running D54 chain has finished.** Every step of a root refuses to run if HEAD differs from the root's planned commit.
- The cleanup is one documentation-only PR, merged before the Deep adapter PR, so the adapter rebases onto the cleaned structure.
- Agent cost: about 3–4 h. Nothing here changes a result, a configuration or a declared threshold.

## Where each argument comes from

- **Measured:** the inventory commands on `939b71a` (file list, last-commit dates, reference counts, the import graph) and the carry rule in `protocol_medium.json`.
- **Rules:** AGENTS.md (slim repo, permalinks, code deletion needs an assessment, machine files out of Git); D36; D45.
- **Agent reasoning:** the classifications, the cost estimate and the recommendation to defer code removal.

## Status

**Owner-decided 7 Nov:** C1 (a), C2 (a), C3 (a), recorded as [D55](../decisions.md#d55--nov-7--repository-cleanup-before-deep).
