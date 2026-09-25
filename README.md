# Project Assignment

Experimental workspace for studying per-satellite GNSS measurement uncertainty in tightly coupled GNSS/IMU factor graph optimization (FGO) under urban conditions.

## First milestone

Build and validate one baseline trajectory on **UrbanNav-HK-Medium-Urban-1** using u-blox F9P observations, the Xsens IMU, and ground truth. Check timestamps, units, coordinate frames, data gaps, and satellite navigation data before interpreting position error.

The local dataset paths for the first run are listed in [`config/medium_baseline.yaml`](config/medium_baseline.yaml). The dataset inventory is in [`data/UrbanNav-HK-Medium-Urban-1.manifest.yaml`](data/UrbanNav-HK-Medium-Urban-1.manifest.yaml). The baseline config gives the paths used for this experiment. The matching broadcast navigation file is listed in the config, with source and validation details in [`notes/navigation-data.md`](notes/navigation-data.md).

## Layout

| Path | Purpose |
| --- | --- |
| `config/` | Version-controlled experiment inputs |
| `src/gnss_imu_fgo/io/` | Observation, IMU, and ground-truth readers |
| `src/gnss_imu_fgo/gnss/` | Satellite states and measurement corrections |
| `src/gnss_imu_fgo/estimation/` | Pseudorange factors, IMU integration, and graph construction |
| `src/gnss_imu_fgo/evaluation/` | Position metrics and plots |
| `src/gnss_imu_fgo/time.py`, `coordinates.py` | Time and frame conversions when implemented |
| `tests/` | Focused validation tests |
| `data/` | Local raw and processed datasets; only the small inventory manifest and placeholders are versioned |
| `results/` | Generated experiment outputs, excluded from Git |
| `notes/` | Decisions, validation findings, and protocols |
| `sources/` | Read-only project references, excluded from Git |

The `src/` folders are a package scaffold. They do not yet implement parsing, estimation, or evaluation.

## Set up the Python environment

Install `uv`, then from this repository run:

```sh
uv sync --locked
uv run python -c "import georinex, gtsam, numpy, pyproj; print('Environment ready')"
```

`uv sync --locked` creates or updates the local `.venv/` using the committed `uv.lock`. Select `.venv/bin/python` as the interpreter in VS Code.

## Experiment order

1. Validate and synchronize one receiver's GNSS observations, Xsens IMU, ground truth, and the downloaded navigation data.
2. Produce and check a GNSS-only reference, then a tightly coupled FGO baseline.
3. Compare constant, elevation, and C/N₀ measurement covariance models.
4. Add a robust loss as a separate experiment dimension.
5. Add adaptive per-satellite covariance/reliability and evaluate on held-out HK-Deep-Urban-1.

Use the same trajectory segments and metrics across methods. See `PROJECT_REFERENCE.md` for the agreed scope.

## Data handling

Keep raw observations, IMU records, ground truth, and skymasks immutable. Write derived data under `processed/`, recording its inputs and parameters. Do not commit raw data or generated results.
