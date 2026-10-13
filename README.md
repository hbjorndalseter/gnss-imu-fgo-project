# Project Assignment

Experimental workspace for studying per-satellite GNSS measurement uncertainty in tightly coupled GNSS/IMU factor graph optimization (FGO) under urban conditions.

## Current status and handoff

Research direction reconciled on 13 October 2026: low-cost GNSS + MEMS IMU, a validated tightly coupled baseline first, then controlled weighting experiments assessing accuracy and covariance credibility. GSDC is a later cross-device validation candidate; learned weighting is optional and novelty remains provisional.

Start with [project overview](docs/project-overview.md), [Sprint 01 execution workflow](docs/sprints/01-baseline-readiness.md), [architecture](docs/architecture.md), and [decision log](docs/decisions.md). Agent working rules are in [AGENTS.md](AGENTS.md). See the [repository review](docs/repository-review.md) for verified checks and remaining blockers.

Existing code supports input audit and GNSS-only reference evaluation. The prior notes record completed data/navigation checks and an RTKLIB run; these results require reproduction on a new machine. There is no tightly coupled FGO trajectory yet. The Miro sprint is less specific than the repository evidence; the sprint document preserves both the useful progress and unresolved calibration gates.

## First milestone

Build and validate one baseline trajectory on **UrbanNav-HK-Medium-Urban-1** using the continuous u-blox F9P splitter observations, the Xsens IMU, and ground truth. Check timestamps, units, coordinate frames, data gaps, and satellite navigation data before interpreting position error.

The local dataset paths for the first run are listed in [`config/medium_baseline.yaml`](config/medium_baseline.yaml). The dataset inventory is in [`data/UrbanNav-HK-Medium-Urban-1.manifest.yaml`](data/UrbanNav-HK-Medium-Urban-1.manifest.yaml). The baseline config gives the paths used for this experiment. The matching broadcast navigation file is listed in the config, with source and validation details in [`notes/navigation-data.md`](notes/navigation-data.md).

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
| `notes/` | Decisions, validation findings, and protocols |
| `sources/` | Read-only project references, excluded from Git |

The input readers, audit, and GNSS-only reference evaluation are implemented. Satellite prediction and factor graph estimation remain to be built.

## Set up the Python environment

Install `uv`, then from this repository run:

```sh
uv sync --locked
uv run python -c "import georinex, gtsam, numpy, pyproj; print('Environment ready')"
```

`uv sync --locked` creates or updates the local `.venv/` using the committed `uv.lock`. Select `.venv/bin/python` as the interpreter in VS Code.

Validate the installed environment with `uv run pytest` and `uv run ruff check .`; an import check alone does not prove GTSAM optimization works. Python is constrained to 3.12 by `pyproject.toml`. RTKLIB is external to the Python lockfile; see its build instructions in the reference note. Raw datasets and RTKLIB outputs are not bundled, so setup alone cannot reproduce the data run.

## Baseline input audit

Run the first data check with:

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

Use the same trajectory segments and metrics across methods. See `PROJECT_REFERENCE.md` for the agreed scope.

## Data handling

Keep raw observations, IMU records, ground truth, and skymasks immutable. Write derived data under `processed/`, recording its inputs and parameters. Do not commit raw data or generated results.
