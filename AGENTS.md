# Working on this project

Read README.md, docs/project-overview.md, docs/sprints/01-baseline-readiness.md and docs/decisions.md before implementation. Inspect existing code and notes; preserve useful work.

- Use a dedicated `codex/` branch and PR. Keep changes focused; do not restructure the repository without a concrete need.
- Treat `sources/` and all raw sensor/reference files as read-only. Never commit raw data, generated results, credentials or machine-specific environment files.
- Keep established code facts, previously recorded measurements, planned experiments and unresolved assumptions distinct. Do not mark a milestone complete without commands, configuration and evidence.
- Reproduce the conventional tightly coupled baseline before tuning robust/adaptive weighting. ML and smartphone transfer are conditional later work.
- Keep ground truth out of measurement fitting and weight tuning on held-out evaluation data. Disclose any truth-based initialization and its interval.
- Use the existing `src/gnss_imu_fgo/`, `config/`, `tests/`, `notes/` and `results/` layout. Record time scales, units, frames, transform direction, reference points and covariance conventions explicitly.
- Run `uv sync --locked`, the import smoke check in README, `uv run pytest`, and `uv run ruff check .` when relevant. Data checks additionally require configured local inputs; report unavailable checks honestly.
- At handoff, record changed files, exact commands/outcomes, dataset provenance, unresolved blockers and the next executable task. Update the sprint status and decision log when evidence warrants it.
