# Working on this project

## Resume with little context

1. Check root, branch, worktree and remote state. Preserve unfinished work. Read [status](docs/status.md) and [README](README.md); then only task-relevant contracts/acceptance criteria. Do not load every historical note or the full evidence JSON.
2. Current state belongs in status; scope in [overview](docs/project-overview.md), implementation in [architecture](docs/architecture.md), model/physical conventions in the contracts, acceptance in the [sprint](docs/sprints/01-baseline-readiness.md), authority in [decisions](docs/decisions.md).
3. **Only [status](docs/status.md#planned-steps-for-the-next-conversation) assigns current work.** Old next-step text in experiment/run guides is historical unless status explicitly activates it. The baseline is judged by the [exit criterion](docs/sprints/01-baseline-readiness.md#exit-criterion-user-agreed-21-oct-2026-d28) on a continuous stretch of Medium. Test the simplest explanation first, then do targeted diagnosis only where needed. No new weighting experiments until Stage B passes.
4. Use [the experiment index](experiments/README.md) for completed/paused work and [the path map](experiments/path-map.json) for historical locations. Keep experiment protocols/results beside their code; reserve `docs/` for general contracts, workflows, architecture, acceptance and current status. Do not rewrite frozen provenance or relax hash guards after moves.
5. Read the relevant section of [evidence](notes/evidence.md) when needed; retrieve exact `records` keys from `notes/evidence.json` selectively. Historical hashes/results refer to their tested revisions, not necessarily current code.

## Stay anchored to the research goal

- **The goal is owned by the user, not the agent.** The research question is the Notion "Working research question" and the [overview](docs/project-overview.md) comparison sequence. Agents do not edit the research question, the Notion reading notes, or user-authored Miro content unless the user asks for that specific edit. Agent-maintained Miro/Notion content must be labelled as agent-maintained so it is never mistaken for an independent check.
- **Every PR states its link to the goal.** Fill in the [PR template](.github/pull_request_template.md): which comparison-sequence step it advances, a plain-language summary a non-specialist reviewer can check, what was verified versus assumed, and what would make the work wrong.
- **Diagnostics are time-boxed.** When three consecutive PRs leave the same [sprint gate](docs/sprints/01-baseline-readiness.md) open, stop and give the user a short go/no-go note: what was learned, the simplest explanation consistent with the evidence, and the options (continue, accept with stated limits, change approach). Do not start a fourth without the user's answer.
- **Prefer the simplest explanation first.** Before a detailed diagnosis, state the most mundane cause that fits the evidence (e.g. weak geometry, too few satellites, wrong input) and test that first.
- **Merging a PR is not a scientific decision.** Record a decision as user-accepted only when the user stated it in conversation; otherwise record it as proposed.

## Work and validate

- User preference: **script-first**. Implement the full reproducible workflow, unit tests and small smoke checks; let the user run substantial real-data computations locally. The user may explicitly authorize complete agent-run testing; store all commands/results when doing so. Review compact reports first. Do not rerun completed user batches or load large epoch/graph outputs unless a specific unresolved question requires them.

- User preference: keep documentation aligned in every implementation change. Update affected contracts/run guides, current status and evidence with the code; distinguish historical results from checks of the changed revision.

- Use a dedicated branch and PR unless the user specifies otherwise: `codex/` for Codex, `claude/` for Claude. Existing `codex/` branch names in history stay as they are. Open focused PRs against main; the user merges. Preserve existing work. Code deletion, stack replacement and substantial restructuring follow a separately agreed assessment; documentation consolidation does not authorize removing runtime/reference code.
- Keep `sources/` and raw sensor/reference files immutable. Exclude large outputs, credentials and machine environment files from Git. Keep ground truth out of fitting/held-out tuning; disclose diagnostic truth-based initialization.
- Validate the real tightly coupled baseline before weighting experiments. Numerical convergence/synthetic checks are not physical accuracy or calibrated uncertainty. Do not invent missing noise/mounting/reference defaults.
- Use [testing](docs/testing.md) for relevant checks. Documentation edits require relative-link/anchor, consistency and diff checks. Run documented user-facing commands when validating a testing handoff; report what actually ran, not new scientific acceptance.
- Record meaningful results compactly in the existing evidence section/JSON, with tested revision, inputs/commands, outcome/limits and artifact hashes/locations. Avoid a dated narrative for every handoff. Preserve historical provenance in Git/JSON. Accepted consequential choices belong in decisions, not inferred from code existence.
- Repo owns execution state; Notion literature and Miro roadmap do not silently override it. External writes require authorization.

## Checkpoint and finish

Update status at meaningful checkpoints: implementation versus documentation outcome, checks/limits, branch/PR and local/pushed/merged state, blockers and next concrete task. Commit documentation with its work. Report uncommitted/unpushed state if applicable. Follow explicit user branch/PR preferences, attach created PRs to the task and leave merging to the user.
