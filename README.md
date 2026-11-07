# GNSS/IMU factor graph experiments

Research code for the project assignment *Adaptive Per-Satellite Reliability for GNSS/IMU Factor Graph Optimization*: how conventional, robust and adaptive per-satellite weighting affect accuracy and uncertainty consistency in tightly coupled low-cost GNSS/IMU FGO. Development data: UrbanNav HK-Medium-Urban-1.

**Current stage (7 Nov 2026): Medium comparison scored; Deep adapter next.** The six-cell comparison (uniform / goGPS / VCE-adaptive × L2 / Cauchy) ran on Medium with the evaluation frozen before scoring (D53). The adaptive result is under the pre-declared investigation (D54). Next is the frozen evaluation on HK-Deep. [Status](docs/status.md) assigns the next task; [sprint 03](docs/sprints/03-uncertainty-model-comparison.md) is the governing protocol and [decisions](docs/decisions.md) the authority. Report drafting runs alongside; the deadline is 16 Dec 2026.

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
| `config/`, `data/` | Frozen assumptions, noise values, RTKLIB configuration and the Medium/Deep dataset manifests. |
| `docs/` | Status, scope, decisions and decision briefs, sprints (acceptance), model and sensor contracts, testing ([index](docs/README.md)). |
| `notes/` | `results.md`, the results log. |
| `results/` | Local outputs, excluded from Git: `full_sequence/` (current) and `legacy_windowed/`. |

## Data and sources

The [manifest](data/UrbanNav-HK-Medium-Urban-1.manifest.yaml) locates the UrbanNav inputs, which are not in Git. Keep raw observations, IMU, truth and `sources/` immutable; write derived data under `processed/` and reports under `results/`.

The repository owns execution state and is kept slim: literature lives in Notion, decision notes in Google Drive, the plan on Miro and workflow figures in Figma ([where things live](AGENTS.md#where-things-live-keep-the-repo-slim)).

The windowed-era code, experiments and documentation (13–21 Oct 2026) are preserved at commit `5be4a71` (branch `claude/legacy-windowed-v1`).
