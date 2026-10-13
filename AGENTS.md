# Working on this project

## Start each session

1. Check repository root, branch, worktree status and recent commits. Preserve unfinished changes. Identify any active branch/PR in `docs/status.md`; do not assume main contains unmerged work. Fetch current remote state when available; report stale/offline context.
2. Read `docs/status.md`, then the relevant sprint and `docs/decisions.md`. Read README for navigation/setup and `docs/project-overview.md` for research scope. Follow links to evidence as needed; do not reconstruct state from chat alone.
3. Confirm the task and acceptance criteria. Distinguish accepted user decisions from agent proposals. If instructions conflict, apply the user's latest direction, record consequential supersession and resolve material ambiguity before dependent work.

## During work

- Use a dedicated `codex/` branch and PR. Keep changes focused and respect other unfinished work. Code deletion, stack replacement and substantial restructuring require the separately agreed assessment/review before execution.
- Keep `docs/status.md` as the authoritative execution state. Notion holds literature notes; Miro is the visual roadmap. Neither overrides repository execution state silently. Record adopted changes and their source in the repo; external writes require authorization.
- Treat `sources/` and raw sensor/reference files as read-only. Do not commit raw data, bulky generated artifacts, credentials or machine-specific environment files.
- Existing implementation, tests, configs and stack are candidates for reassessment, not constraints or proof of progress. Preserve valid data/research documentation; revise execution guidance when decisions change.
- Validate the tightly coupled baseline before weighting experiments. Keep ground truth out of measurement fitting and held-out weight tuning; disclose truth-based initialization.
- Record consequential findings as they happen in dated `notes/` entries using `notes/README.md`. Use the decision log for accepted choices and supersession. State verified, reported, proposed, blocked or superseded explicitly.
- Run checks appropriate to the change. For existing Python code, consult README for locked setup, pytest and Ruff. Documentation-only work requires file-link, consistency and diff checks; do not claim unrun scientific validation.

## Checkpoint and finish

Update `docs/status.md` after meaningful milestones and before handoff, not after every minor edit. Keep it concise; link detailed evidence rather than copying it. Record:

- Task outcome and affected files; implementation progress separately from documentation progress.
- Checks run with outcomes, limitations and evidence links; failed/unrun checks and blockers.
- Branch/PR and whether work is local, pushed, open for review or merged. Identify unfinished changes; never mark a proposed result as accepted main state.
- The next executable task, its inputs and expected deliverable.

Commit documentation with the work it describes. If work cannot be committed/pushed, say exactly where it remains. Before the final reply, ensure the state record matches the checkout and report any mismatch. A chat summary complements this record; it does not replace it.
