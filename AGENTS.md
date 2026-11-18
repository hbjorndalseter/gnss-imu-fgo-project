# Working on this project

## Report phase (from 10 Nov 2026)

- **The experiments are complete (D59).** No new experiment, cell, diagnostic or rerun unless the owner asks. Until the 15 Nov cutoff only correctness repairs, each with a decision brief; after that, none.
- **The frozen state is the tag `evaluation-frozen` (`4b6011a`).** Numbers and claims come from the [report evidence index](docs/report-evidence.md), the [score tables](notes/scores/README.md) and the [results log](notes/results.md), never from memory or a new computation. A claim needs the D59 wording.
- **The report lives in its own repository (`Project-Assignment`)** with its own rules; this repository supplies evidence, figures (`experiments/uncertainty_model_comparison/report_figures.py`) and methods material (the [VCE derivation](experiments/vce_feasibility/derivation.md), the contracts).
- **Code removal after the cutoff follows [D60](docs/decisions.md#d60--nov-10--repository-cleanup-for-the-report-phase).** After it, the Medium carry from existing roots no longer applies; reproduce frozen results from the tag.

## Resume for report writing

1. Confirm the local checkout and revision; preserve unfinished work. Read [current work](docs/status.md#now), then use [local navigation](docs/local-navigation.md) for the question at hand.
2. Open only the relevant contracts, decisions and saved evidence. The [report evidence index](docs/report-evidence.md) maps claims to authority; it does not replace the underlying evidence. Do not preload every sprint, experiment guide or results entry.
3. **Only [status](docs/status.md#now) assigns current work.** Next-step text elsewhere is historical unless status activates it. Report writing does not activate development procedures below.
4. Consult windowed-era material only for a specific finding: code and experiments at `legacy-windowed-v1` (`5be4a71`); frozen evidence log last on main at `1f25d85`.

## Local report navigation

- Use [local navigation](docs/local-navigation.md) to map a report question to its methods, decisions and saved evidence. The full project is not just the files tracked by Git.
- For local agents, use the owner-provided experiment checkout and the separate report checkout; confirm the root/revision and check required evidence exists. Do not assume a fresh clone, worktree or old project mirror includes ignored results.
- Default searches omit ignored files. Inspect relevant `results/`, `data/` or `sources/` paths explicitly (or use scoped `rg --files --hidden --no-ignore`). Load selected evidence, not whole graphs or raw datasets. Missing evidence must be disclosed; never rerun a completed experiment to fill an access gap without the owner asking.
- Preserve existing documents, historical pointers, raw inputs and frozen outputs. Navigation improvements do not authorize moving, deleting or recomputing evidence.

## Where things live (keep the repo slim)

The repo holds what a result depends on and what an auditor needs; everything descriptive lives elsewhere and is linked in one line.

| Place | Holds |
| --- | --- |
| Repo | Code, configs, tests, run commands; acceptance criteria and pre-declared thresholds (their Git timestamp is the proof they came before the results); a short dated decision log; a compact results log tied to commits; model contracts as rules, not history |
| Notion ("Prosjektoppgave") | Literature, reading notes, the user's research question, the sources list for the report, agent literature notes (labelled) |
| Google Drive (Documents) | Decision notes and reviews (e.g. go/no-go, D35), report drafts; the user exports them there for persistence |
| Miro | The user's static master plan and one agent-maintained progress frame |
| Figma ("Dataflow & research") | Figures of the data flow and workflow for the report; user-created, not yet reviewed, may contain errors |

When a repo document grows a narrative (provenance stories, literature tables, superseded results), move it out or replace it with a permalink to the commit that has it. Never delete information without leaving such a pointer.

## Stay anchored to the research goal

- **The goal is owned by the user.** The research question is the Notion "Working research question" and the [overview](docs/project-overview.md) comparison sequence. Agents do not edit the research question, the Notion reading notes or user-authored Miro content unless asked. Agent-maintained Miro/Notion content is labelled as such.
- **Every PR states its link to the goal** through the [PR template](.github/pull_request_template.md): the comparison-sequence step, a plain-language summary, what was verified versus assumed, and what would make it wrong.
- **Revised study:** Medium is development; Deep is frozen evaluation after an exposure audit. Harsh is not required. Separate variance models from robust losses and relative weighting from absolute scale. A failed adaptive candidate is not a failed research project. VCE with bounded published residual-scale fallback and a two-stage offline architecture is now accepted (D42); the method and its evaluation are fixed by [decisions](docs/decisions.md) D44–D55 and [sprint 03](docs/sprints/03-uncertainty-model-comparison.md). Accuracy is primary, uncertainty secondary. No ground-truth parameter fitting. No open-ended estimator search: the VCE spec is frozen and D52 was the last VCE change.
- **Explain decisions before asking for them.** Whenever the owner must decide, first write or update a [decision brief](docs/decision-briefs/README.md): what is decided, why it comes up, options with consequences (including cost and the real-time aspect), the recommendation and what drives it, and where each argument comes from (source, measurement or labelled agent reasoning). Keep superseded recommendations visible (D45).
- **Merging a PR is not a scientific decision.** Record a decision as user-accepted only when the user stated it in conversation; otherwise as proposed.

## Work and validate

- **Branches and PRs:** `claude/` for Claude, `codex/` for Codex; focused PRs against main; the user merges. Code deletion, stack replacement and substantial restructuring need a separately agreed assessment; documentation consolidation does not authorize removing runtime or reference code.
- **Data:** keep `sources/` and raw sensor/reference files immutable; keep large outputs, credentials and machine files out of Git; keep ground truth out of fitting and held-out tuning, and disclose any truth-based initialization.
- **Physics:** numerical convergence and synthetic checks are not physical accuracy or calibrated uncertainty. Do not invent missing noise, mounting or reference defaults; use dataset- and maintainer-reported values.
- **Checks:** use [testing](docs/testing.md). Documentation edits need the link checker (`python tools/check_repository_links.py`), a consistency read and a diff check. Report what actually ran.
- **External writes** (Notion, Miro, Drive) need the user's authorization; the repo owns execution state and is not silently overridden by them.

## Development procedures only if explicitly reopened

These retained procedures apply only when the owner explicitly authorizes implementation or experimental work. They do not override the completed-study boundary above.

- New experiments go under [experiments](experiments/README.md), one folder each with its goal, step, command and output location. Log results in [notes/results.md](notes/results.md).
- **Diagnostics are time-boxed.** After three consecutive PRs that leave the same sprint gate open, stop and give the user a short go/no-go note (what was learned, the simplest explanation, the options). Do not start a fourth without an answer.
- **Simplest explanation first.** Before a detailed diagnosis, state the most mundane cause that fits (weak geometry, too few satellites, wrong input) and test it.
- **Script-first** (user preference): implement the reproducible workflow, unit tests and small smoke checks; the user runs substantial real-data computations locally unless they authorize agent-run testing, in which case store commands and results. Review compact reports first; do not rerun completed batches or load large outputs without a specific question.
- **Keep documentation aligned** with every implementation change (contracts, run guides, status, results), distinguishing historical results from checks of the changed revision.
- **Results log:** one compact entry per meaningful result with tested commit, inputs/commands, outcome/limits and output location; no dated narrative per handoff. Consequential choices go to decisions, not inferred from code existence.

## Checkpoint and finish

Update status at meaningful checkpoints: outcome, checks and limits, branch/PR and pushed/merged state, blockers and the next concrete task. Commit documentation with its work, report anything unpushed, and leave merging to the user.
