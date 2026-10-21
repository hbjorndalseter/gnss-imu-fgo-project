# GNSS/IMU factor graph experiments

Research code for adaptive per-satellite GNSS uncertainty in tightly coupled low-cost GNSS/IMU factor graph optimization (FGO). UrbanNav Medium is the first development dataset; establish a trustworthy fused baseline before scientific weighting claims. A bounded classical engineering comparison is complete; physical acceptance remains open.

**The engineering pipeline is runnable and tested on synthetic data and a short real diagnostic. A calibrated fused baseline is not yet validated.** See [current status and continuation plan](docs/status.md) for progress, artifact locations, remaining gates and the next conversation’s steps.

## Start and test

From the repository root, with `uv` installed:

```sh
uv sync --locked
uv run pytest
uv run ruff check .
uv run python experiments/completed/prepared_fusion/run.py --output results/prepared_fusion/synthetic.json
```

Python 3.12 is required. The synthetic command needs no UrbanNav data or external GNSS checkout and exercises timestamp slicing → initialization → GNSS/IMU graph, including an outage. It checks ideal-data mechanics, not real accuracy. [Testing guide](docs/testing.md) explains expected outputs, real-data diagnostics and troubleshooting.

The [saved comparison](experiments/completed/fusion_contribution/report.md) shows that pooled fusion gains are dominated by one window, while large vertical drift remains. The optional [direct Doppler correction](experiments/completed/fusion_contribution/report.md#doppler-correction-on-the-original-development-support) reduces the demonstrated vertical drift and improves pooled development discrepancies; substantial absolute errors remain. The subsequent [frozen Galileo E1 comparison](experiments/completed/fusion_contribution/report.md#completed-frozen-comparison-results) improves pooled development discrepancies on the same 50 epochs but retains large height errors and two vertical regressions. [Status](docs/status.md#planned-steps-for-the-next-conversation) assigns the remaining baseline diagnosis. Paper replication and the frozen 46-window expansion are paused. See [status](docs/status.md#planned-steps-for-the-next-conversation) before launching any real-data command. The [real-baseline](docs/real-baseline.md) and [multi-interval](docs/medium-workflow.md) guides preserve reproduction procedures; completed workflows do not need rerunning. `config/medium_diagnostic.yaml` freezes the diagnostic assumptions separately from input inventories.

## Code and documents

`src/gnss_imu_fgo/` is the active installable Python package, used by experiments and tests. Keep it.

| Location | Responsibility |
| --- | --- |
| `src/gnss_imu_fgo/io/` | Xsens/truth/RINEX readers; strict timestamped IMU slicing |
| `src/gnss_imu_fgo/gnss/` | GPS correction/rejection boundary; external pinned provider/loader |
| `src/gnss_imu_fgo/estimation/` | Position/clock initialization, explicit seed preparation and batch fusion |
| `src/gnss_imu_fgo/evaluation/` | Historical RTKLIB evaluator plus bounded fused diagnostic metrics and plots |
| `src/gnss_imu_fgo/{audit,time}.py` | Input audit and explicit time conversions |
| [`experiments/`](experiments/README.md), `tests/` | Active/queued, completed and paused investigations with local guides; regression checks |
| `config/`, `data/` | Input/reference settings and dataset manifest; large inputs excluded |
| `results/` | Generated local outputs, excluded from Git |
| `docs/status.md` | Short authoritative execution state and next task |
| `docs/architecture.md`, `docs/runtime-fusion.md`, `docs/gnss-adapter.md` | Current implementation and model contracts |
| `docs/calibration-contract.md` | Physical/noise/reference conventions and unresolved questions |
| `docs/project-overview.md`, `docs/sprints/01-baseline-readiness.md`, `docs/decisions.md` | Research scope, acceptance criteria and decision authority |
| `notes/evidence.md`, `notes/evidence.json` | Compact findings; exact historical metrics/hashes on demand |

## Data and storage

The [manifest](data/UrbanNav-HK-Medium-Urban-1.manifest.yaml) locates existing UrbanNav inputs, including the acquired broadcast navigation file. Do not assume a fresh checkout contains them. `config/medium_baseline.yaml` and `medium_f9p_outage.yaml` are input inventories, not executable fused estimator configurations.

Keep raw observations, IMU, truth and synced `sources/` immutable. Write derived data under `processed/` and generated reports under `results/`, recording provenance. Use the local project for large files/processing, connected Drive for selected backups/results, ChatGPT project sources for small references, and Git for code/configuration/documentation. Do not duplicate the entire raw dataset or every intermediate into Git/Drive.

The repository owns execution state, Notion holds literature notes and Miro the visual roadmap. [AGENTS.md](AGENTS.md) keeps that workflow concise. External pages are not synchronized automatically.
