# Project Assignment

Experimental workspace for studying per-satellite GNSS measurement uncertainty in tightly coupled GNSS/IMU factor graph optimization (FGO) under urban conditions.

## First milestone

Build and validate one baseline trajectory on **UrbanNav-HK-Medium-Urban-1** using one low-cost GNSS receiver, the Xsens IMU, and ground truth. Confirm timestamps, units, coordinate frames, data gaps, and navigation/orbit data before interpreting position error. The current dataset inventory is in `UrbanNav-HK-Medium-Urban-1.manifest.yaml`.

## Layout

| Path | Purpose |
| --- | --- |
| `code/` | Parsers, processing, estimation, evaluation, and reusable scripts |
| `data/UrbanNav/HK-Medium-Urban-1/raw/` | Local, immutable input data; never commit or edit in place |
| `data/UrbanNav/HK-Medium-Urban-1/processed/` | Derived data with recorded inputs and parameters |
| `results/` | Generated figures, metrics, and experiment runs |
| `notes/` | Version-controlled decisions, protocols, and findings |
| `sources/` | Read-only ChatGPT project references, excluded from Git |

The existing Medium dataset is stored outside this repository in the NTNU OneDrive folder named in the manifest. Do not duplicate the large raw dataset into Git. The `data/` layout is ready for local data or links when the first pipeline is implemented.

## Experiment order

1. Baseline tightly coupled FGO and ground-truth evaluation on HK-Medium-Urban-1.
2. Fixed, elevation, and C/N₀-based weighting.
3. Robust loss.
4. Adaptive per-satellite covariance or reliability.
5. Held-out evaluation on HK-Deep-Urban-1.

Use the same trajectory segments and metrics across methods. See `PROJECT_REFERENCE.md` for the agreed scope and further dataset guidance.

## Data handling

- Keep raw observations, IMU records, ground truth, and skymasks immutable.
- Write conversions and synchronized data to `processed/`, with source paths and parameters recorded for each run.
- Keep raw data, generated data, and results out of Git; commit code, configuration, documentation, and small reproducibility assets.
- A RINEX navigation file is not listed in the Medium inventory. Locate suitable navigation/orbit data before implementing pseudorange positioning.
