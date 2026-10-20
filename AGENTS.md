# Working on this project

## Resume with little context

1. Check root, branch, worktree and remote state. Preserve unfinished work. Read [status](docs/status.md) and [README](README.md); then only task-relevant contracts/acceptance criteria. Do not load every historical note or the full evidence JSON.
2. Current state belongs in status; scope in [overview](docs/project-overview.md), implementation in [architecture](docs/architecture.md), model/physical conventions in the contracts, acceptance in the [sprint](docs/sprints/01-baseline-readiness.md), authority in [decisions](docs/decisions.md).
3. Read the relevant section of [evidence](notes/evidence.md) when needed; retrieve exact `records` keys from `notes/evidence.json` selectively. Historical hashes/results refer to their tested revisions, not necessarily current code.

## Work and validate

- Use a dedicated `codex/` branch and PR unless the user specifies otherwise. Current docs alignment uses **`hjalmar/docs-alignment`; the user creates the PR**. Preserve existing work. Code deletion, stack replacement and substantial restructuring follow a separately agreed assessment; documentation consolidation does not authorize removing runtime/reference code.
- Keep `sources/` and raw sensor/reference files immutable. Exclude large outputs, credentials and machine environment files from Git. Keep ground truth out of fitting/held-out tuning; disclose diagnostic truth-based initialization.
- Validate the real tightly coupled baseline before weighting experiments. Numerical convergence/synthetic checks are not physical accuracy or calibrated uncertainty. Do not invent missing noise/mounting/reference defaults.
- Use [testing](docs/testing.md) for relevant checks. Documentation edits require relative-link/anchor, consistency and diff checks. Run documented user-facing commands when validating a testing handoff; report what actually ran, not new scientific acceptance.
- Record meaningful results compactly in the existing evidence section/JSON, with tested revision, inputs/commands, outcome/limits and artifact hashes/locations. Avoid a dated narrative for every handoff. Preserve historical provenance in Git/JSON. Accepted consequential choices belong in decisions, not inferred from code existence.
- Repo owns execution state; Notion literature and Miro roadmap do not silently override it. External writes require authorization.

## Checkpoint and finish

Update status at meaningful checkpoints: implementation versus documentation outcome, checks/limits, branch/PR and local/pushed/merged state, blockers and next concrete task. Commit documentation with its work. Report uncommitted/unpushed state if applicable. Follow explicit user branch/PR preferences; for this alignment push the named branch and leave PR creation to the user.
