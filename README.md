# GNSS/IMU factor graph experiments

Research code for the project assignment _Adaptive Per-Satellite Reliability for GNSS/IMU Factor Graph Optimization_: how conventional, robust and adaptive per-satellite weighting affect accuracy and uncertainty consistency in tightly coupled low-cost GNSS/IMU FGO. Development data: UrbanNav HK-Medium-Urban-1.

## Start and test

From the repository root, with `uv` installed and Python 3.12:

```sh
uv sync --locked
uv run pytest
uv run ruff check .
uv run python tools/synthetic_fusion.py --output results/full_sequence/synthetic_fusion.json
```

The synthetic command needs no UrbanNav data and solves the GNSS/IMU graph on an analytic scenario, with and without a GNSS outage and with doubled code noise. It checks mechanics, not real accuracy. The [testing guide](docs/testing.md) covers the external GNSS component, the RTKLIB reference and troubleshooting.

## Layout

| Location            | Responsibility                                                                                                                                                                |
| ------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `src/gnss_imu_fgo/` | The package: readers, GNSS models, factor graph, initialization, evaluation, real-data runner. See [architecture](docs/architecture.md).                                      |
| `tests/`, `tools/`  | Regression tests; synthetic scenario scripts and the link checker.                                                                                                            |
| `experiments/`      | Full-sequence experiments, one folder each.                                                                                                                                   |
| `config/`, `data/`  | Frozen assumptions, noise values, RTKLIB configuration and the Medium/Deep dataset manifests.                                                                                 |
| `docs/`             | Status, scope, decisions and decision briefs, sprints (acceptance), model and sensor contracts, testing ([index](docs/README.md)).                                            |
| `notes/`            | `results.md`, the results log.                                                                                                                                                |
| `results/`          | Local outputs, excluded from Git: `full_sequence/` (all current result roots) and `legacy_windowed/medium_provenance/` (the Medium truth-SD export read by the scorer; keep). |

## Data and sources

The [manifest](data/UrbanNav-HK-Medium-Urban-1.manifest.yaml) locates the UrbanNav inputs, which are not in Git. Keep raw observations, IMU, truth and `sources/` immutable; write derived data under `processed/` and reports under `results/`.

The windowed-era code, experiments and documentation (13–21 Oct 2026) are preserved at the tag [`legacy-windowed-v1`](https://github.com/hbjorndalseter/gnss-imu-fgo-project/tree/legacy-windowed-v1) (`5be4a71`).
