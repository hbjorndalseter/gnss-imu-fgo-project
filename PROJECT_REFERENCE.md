# Project Assignment — working reference

> Current execution guidance (13 October 2026): see [current status](docs/status.md), [project overview](docs/project-overview.md) and [Sprint 01](docs/sprints/01-baseline-readiness.md). Execution choices in this historical reference are candidates for reassessment, not current implementation constraints. This reference preserves earlier scope and storage context. Navigation data has since been acquired and documented in [navigation provenance](notes/navigation-data.md); older acquisition statements below describe the original inventory, not the current repository status.

## Scope

This project assignment investigates how per-satellite GNSS measurement uncertainty affects tightly coupled GNSS/IMU Factor Graph Optimization (FGO) in difficult urban conditions. Build a validated experimental framework and compare conventional, robust, and adaptive weighting against reference trajectories. Evaluate positioning error, behavior during degraded GNSS, measurement consistency, and computational cost. This is the project assignment, not a commitment to a later master's thesis method. Machine learning is optional; the adaptive method can be statistical or rule based.

## Data and order

Start with **UrbanNav-HK-Medium-Urban-1** for development and debugging, using one low-cost GNSS receiver, the Xsens IMU, ground truth, and later the skymask. Use **HK-Deep-Urban-1** for a harder, held-out evaluation. Reserve **HK-Harsh-Urban-1** for a later stress test because its ground truth needs care; a tunnel trajectory is optional for outage and reacquisition analysis. GICI and the Google Smartphone Decimeter Challenge are possible later external validation datasets, not prerequisites for the first pipeline. The current Medium inventory is in `UrbanNav-HK-Medium-Urban-1.manifest.yaml`; it lists no navigation file, so locate suitable navigation/orbit data before pseudorange positioning.

## Where things live

- **Local project folder:** primary place for large raw data, processing, code execution, and intermediate experiments. The current Medium dataset is inventoried under the user's OneDrive-synced NTNU project folder; use its manifest to locate files rather than assuming a new path exists.
- **Google Drive / Project Assignment:** shared backup and selected reproducible outputs, including key processed datasets, plots, reports, and this reference. Avoid duplicating every large intermediate file.
- **ChatGPT Project sources:** small, durable references such as the formal assignment description, papers, and this working plan when added there. Do not upload the full raw dataset.
- **Git/GitHub:** version-controlled code, configuration, documentation, and small reproducibility assets; exclude large raw and generated data.

Suggested logical layout (adapt to the existing local folder):

```text
ProjectAssignment/
├── data/UrbanNav/HK-Medium-Urban-1/{raw,processed}/
├── code/
├── results/
└── notes/
```

Treat `raw/` as immutable. Never modify downloaded observations, IMU records, ground truth, or skymasks in place. Put parsing, synchronization, conversion, filtering, and derived files in `processed/`; record their inputs and parameters.

## Which mode to use

- **Chat:** theory, paper discussion, FGO/factor design, planning, and interpreting results.
- **Work on Mac:** inspect explicitly granted local folders and data, prepare analyses, and handle multi-file non-repository work.
- **Codex:** implement, test, and maintain code in the repository. Use it when an actual coding workflow is needed. Large data access alone does not require Codex.

## First milestone and experiment sequence

First, make **one complete, trustworthy baseline** on HK-Medium-Urban-1: read one receiver's GNSS observations plus Xsens IMU, establish time alignment and needed navigation data, run a tightly coupled FGO trajectory, and plot/quantify position error against ground truth. Check units, coordinate frames, timestamps, and data gaps before extending the method.

Then change one method at a time: **baseline FGO → fixed/elevation/C/N₀ weighting → robust loss → adaptive per-satellite covariance/reliability → held-out HK-Deep evaluation**. Compare each stage with the same trajectory segments, metrics, and ground truth. Use the findings to decide whether broader datasets or an ML extension are justified.

This reference summarizes the agreed workflow. The formal scope is in the connected Drive document **Prosjektbeskrivelse**; the local project also contains the source PDF **Adaptive Per-Satellite Reliability for GNSS_IMU FGO.pdf**.
