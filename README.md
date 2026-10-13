# Project Assignment

Experimental workspace for studying per-satellite GNSS measurement uncertainty in tightly coupled GNSS/IMU factor graph optimization (FGO) under urban conditions.

## Start here

Read [current execution state](docs/status.md) first, then [Sprint 01](docs/sprints/01-baseline-readiness.md). [AGENTS.md](AGENTS.md) defines session start, checkpoint and handoff rules. The repository owns execution state; Notion holds literature notes and Miro provides the visual roadmap.

[Project overview](docs/project-overview.md) defines research scope, [architecture](docs/architecture.md) defines capabilities to assess, and [decisions](docs/decisions.md) distinguishes accepted choices from proposals. [GNSS adapter contract](docs/gnss-adapter.md) describes the implemented measurement boundary. [Sensor calibration contract](docs/calibration-contract.md) records verified conventions and open readiness gates. [Evidence notes](notes/README.md) explain how findings and artifacts persist across sessions. Current progress belongs in status.md rather than duplicated summaries here.

## Research milestone

Establish a reproducible tightly coupled low-cost GNSS/MEMS IMU baseline on **UrbanNav-HK-Medium-Urban-1**, then compare weighting methods for accuracy and covariance credibility. First assess the implementation foundation: existing code, stack, configurations and tests are candidates for reuse or replacement. Substantial changes follow a separate reviewed decision.

The [dataset inventory](data/UrbanNav-HK-Medium-Urban-1.manifest.yaml) and [navigation provenance](notes/navigation-data.md) identify prior inputs. The existing [baseline config](config/medium_baseline.yaml) is one candidate path mapping; confirm machine access and calibration before use.

## Layout

| Path | Purpose |
| --- | --- |
| `config/` | Version-controlled experiment inputs |
| `src/gnss_imu_fgo/io/` | Observation, IMU, and ground-truth readers |
| `src/gnss_imu_fgo/gnss/` | Satellite states and measurement corrections |
| `src/gnss_imu_fgo/estimation/` | Pseudorange factors, IMU integration, and graph construction |
| `src/gnss_imu_fgo/evaluation/` | Position metrics and plots |
| `src/gnss_imu_fgo/time.py` | Implemented time conversions; a standalone coordinates module is not yet implemented |
| `tests/` | Focused validation tests |
| `data/` | Local raw and processed datasets; only the small inventory manifest and placeholders are versioned |
| `results/` | Generated experiment outputs, excluded from Git |
| `notes/` | Dated evidence, validation findings, and protocols; accepted choices live in docs/decisions.md |
| `sources/` | Read-only project references, excluded from Git |

This table describes existing assets, not an approved implementation design. See status.md for accepted progress and the sprint for reassessment.

## Existing Python candidate setup

Install `uv`, then from this repository run:

```sh
uv sync --locked
uv run python -c "import georinex, gtsam, numpy, pyproj; print('Environment ready')"
```

`uv sync --locked` creates or updates the local `.venv/` using the committed `uv.lock`. Select `.venv/bin/python` as the interpreter in VS Code.

Validate the installed environment with `uv run pytest` and `uv run ruff check .`; an import check alone does not prove GTSAM optimization works. Python is constrained to 3.12 by `pyproject.toml`. RTKLIB is external to the Python lockfile; see its build instructions in the reference note. Raw datasets and RTKLIB outputs are not bundled, so setup alone cannot reproduce the data run.

## Existing audit candidate

If the existing audit is selected for reuse, run:

```sh
uv run python -m gnss_imu_fgo.audit
```

It writes `results/medium_baseline/input_audit.json` locally. The separate `config/medium_f9p_outage.yaml` preserves the original F9P receiver file for an outage experiment. The findings and open modeling checks are summarized in [`notes/baseline-input-audit.md`](notes/baseline-input-audit.md). This audit validates the inputs; it does not produce a position solution. An independent RTKLIB GPS-only reference, including its measured coverage and errors, is documented in [`notes/gnss-only-reference.md`](notes/gnss-only-reference.md).

## Experiment order

1. Validate and synchronize one receiver's GNSS observations, Xsens IMU, ground truth, and the downloaded navigation data.
2. Produce and check a GNSS-only reference, then a tightly coupled FGO baseline.
3. Compare constant, elevation, and C/N₀ measurement covariance models.
4. Add a robust loss as a separate experiment dimension.
5. Add adaptive per-satellite covariance/reliability and evaluate on held-out HK-Deep-Urban-1.
6. Consider GSDC later for cross-device smartphone validation after verifying compatible inputs.

Keep robust loss as a controlled dimension; report common-epoch error and full-run coverage, runtime, and statistically justified covariance diagnostics. No accuracy gain, calibrated covariance or cross-device transfer has been demonstrated by this repository.

Use the same trajectory segments and metrics across methods. The project overview owns scope; `PROJECT_REFERENCE.md` retains historical storage context.

## Data handling

Keep raw observations, IMU records, ground truth, and skymasks immutable. Write derived data under `processed/`, recording its inputs and parameters. Do not commit raw data or generated results.
