# Repository alignment review — 13 October 2026

Inspected main commit `514b3c40e59480c947691dad044bcbfa36196c8b`, including all source modules, tests, configs, setup/lockfile, README and evidence notes. Compared with the current user scope, Miro frames 01/02/05/06/07 and available Notion project/reading notes. Notion retrieval was partial (truncated, two unknown blocks); paper-level claims are not independently reverified here.

Preserved all source code, configs, tests, dependencies and prior evidence. Added execution guidance rather than a second scaffold. The only ignore-rule change permits the repository's new AGENTS.md to be versioned. The ChatGPT project mirror and its sources were not edited.

## Verification in this review

Environment: Darwin arm64, Python 3.12.2, uv 0.12.19, locked GTSAM 4.3.0.

- `uv sync --locked` succeeded (using a temporary UV_CACHE_DIR); lockfile unchanged.
- Import smoke check for georinex, gtsam, numpy and pyproj passed.
- `uv run pytest` equivalent `.venv/bin/python -m pytest`: 4 existing tests passed.
- `uv run ruff check .` equivalent `.venv/bin/ruff check .`: passed.
- Minimal GTSAM Point3 prior graph optimized from zero to [1,2,3] within 1e-6; marginal covariance matched identity within 1e-9. This verifies basic solver operation, not inertial factors or the proposed baseline.
- Documentation relative file links resolved; `git diff --check` passed.

## Limits and next action

The fresh checkout contains raw-data placeholders, not the sensor files or prior RTKLIB outputs. No data audit, RTKLIB rerun, real GNSS/IMU graph or uncertainty experiment was performed. Prior reported results remain attributed to existing notes. Calibration, measurement-model validation and a real baseline are open gates, not completed work. Restore configured inputs and reproduce the audit as the first sprint action.

Planning sources: [Miro](https://miro.com/app/board/uXjVHi9FIME=/), [Notion project notes](https://app.notion.com/p/3d0f72fee97380c1a065d876e8727e77), and the supplied continuation of “Find Papers And Keywords”. Miro and Notion were read only.
