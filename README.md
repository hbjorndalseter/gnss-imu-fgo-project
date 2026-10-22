# GNSS/IMU factor graph experiments

Research code for the project assignment *Adaptive Per-Satellite Reliability for GNSS/IMU Factor Graph Optimization*: how conventional, robust and adaptive per-satellite weighting affect accuracy and uncertainty consistency in tightly coupled low-cost GNSS/IMU FGO. Development data: UrbanNav HK-Medium-Urban-1.

**Current stage: the weighting comparison (Stage C).** The tightly coupled full-sequence baseline passed Stage B and is frozen (D32). [Status](docs/status.md) has the plain-language summary and the next task; [sprint 02](docs/sprints/02-weighting-comparison.md) has the falsification checks and declared expectations.

## Start and test

From the repository root, with `uv` installed and Python 3.12:

```sh
uv sync --locked
uv run pytest
uv run ruff check .
uv run python tools/prepared_fusion.py --output results/full_sequence/synthetic_prepared.json
```

The synthetic command needs no UrbanNav data and exercises IMU slicing, initialization and the GNSS/IMU graph, including an outage. It checks mechanics, not real accuracy. The [testing guide](docs/testing.md) covers the external GNSS component, the RTKLIB reference and troubleshooting.

## Layout

| Location | Responsibility |
| --- | --- |
| `src/gnss_imu_fgo/` | The package: readers, GNSS models, factor graph, initialization, evaluation, real-data runner. See [architecture](docs/architecture.md). |
| `tests/`, `tools/` | Regression tests; synthetic scenario scripts and the link checker. |
| `experiments/` | Full-sequence experiments, one folder each. |
| `config/`, `data/` | Frozen assumptions, noise values, RTKLIB configuration and the dataset manifest. |
| `docs/` | Status, scope, exit criterion, decisions, model contracts, calibration contract, testing. |
| `notes/` | `results.md` (current log) and the frozen windowed-era evidence. |
| `results/` | Local outputs, excluded from Git: `full_sequence/` (current) and `legacy_windowed/`. |

## Data and sources

The [manifest](data/UrbanNav-HK-Medium-Urban-1.manifest.yaml) locates the UrbanNav inputs, which are not in Git. Keep raw observations, IMU, truth and `sources/` immutable; write derived data under `processed/` and reports under `results/`.

The repository owns execution state. Notion holds literature notes, and the Miro master plan holds the user-owned plan, with one agent-maintained progress frame. [AGENTS.md](AGENTS.md) has the working rules.

The windowed-era code, experiments and documentation (13–21 Oct 2026) are preserved at commit `5be4a71` (branch `claude/legacy-windowed-v1`).
