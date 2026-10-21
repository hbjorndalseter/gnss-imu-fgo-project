# Legacy cleanup: keep/retire assessment

**Status: approved by the user on 21 Oct 2026 ([D29](decisions.md#d29--oct-21--legacy-cleanup-for-full-sequence-work)) and executed.** Required by `AGENTS.md` before code deletion or substantial restructuring.

## Why

[D28](decisions.md#d28--oct-21--numeric-baseline-exit-criterion-on-the-full-sequence) moves Stage B from six 10-epoch windows to continuous full-sequence evaluation. Almost all existing experiments are diagnostics of those windows. The working tree holds about 7,500 lines of package code, 6,400 lines of experiment scripts, 5,000 lines of tests and 47,000 words of documentation. That volume is what every agent and reviewer reads first, and most of it no longer drives decisions.

## Safety net

1. The last pre-cleanup state is commit **`5be4a71`** on main, also named by branch **`claude/legacy-windowed-v1`**. Every removed file, experiment, command, result reference and hash stays reproducible from it. (Creating Git tags is not permitted from the agent session; the user can add a tag with `git tag legacy-windowed-v1 5be4a71 && git push origin legacy-windowed-v1`.)
2. `notes/evidence.json` and `notes/evidence.md` stay in the repo, unchanged, as the frozen legacy record. Their paths resolve against commit `5be4a71`.
3. Raw data and `sources/` are untouched.

## Package code (`src/gnss_imu_fgo/`)

Decided from the import graph: a module is kept when the full-sequence tightly coupled pipeline or the exit-criterion evaluation needs it.

| Module | Lines | Decision | Reason |
| --- | ---: | --- | --- |
| `io/medium.py`, `io/imu.py`, `io/rinex.py`, `io/output.py`, `time.py` | 272 | **Keep** | Xsens/truth/RINEX readers, IMU slicing, output and time conversions. Needed by any pipeline. |
| `gnss/code_measurement.py`, `gnss/provider.py`, `gnss/load.py`, `gnss/galileo.py`, `gnss/range_rate.py` | 641 | **Keep** | Pseudorange and Doppler modelling over the pinned RTKLIB-py component. Core of the GNSS factors. |
| `gnss/quality.py` | 58 | **Keep** | Elevation/C/N0 variance and Huber weight; needed in Stage C. |
| `estimation/fusion.py`, `estimation/doppler.py`, `estimation/marginals.py` | 641 | **Keep** | The factor graph: code, Doppler and IMU preintegration factors, solver and covariance. |
| `estimation/initialize.py`, `estimation/prepare.py`, `estimation/bootstrap.py` | 496 | **Keep** | GNSS position/clock/velocity initialization and seed preparation. Needed to start a full-sequence graph. |
| `evaluation/fused.py` | 124 | **Keep** | Reference interpolation and error metrics (RMSE, mean, percentiles). Needed for the exit criterion. |
| `evaluation/rtklib_reference.py` | 121 | **Keep** | Scores an RTKLIB solution against UrbanNav truth. This is exit criterion 2. |
| `baseline.py` | 495 | **Keep, then adapt** | The only wiring from real Medium data into the graph. Becomes the starting point for the full-sequence runner; its window-specific parts are removed in that later PR. |
| `workflow.py` | 777 | Retire | Survey, planning and batch runner for the windowed development set. |
| `audit.py` | 172 | Retire | One-off Stage A input audit; completed, no tests. |
| `evaluation/batch_audit.py`, `bootstrap.py`, `bootstrap_reference.py`, `doppler.py`, `fusion_seed_comparison.py`, `fusion_seed_reference.py`, `investigate.py`, `observation_quality.py`, `observation_quality_reference.py`, `reference_comparison.py`, `selection_impact.py` | 3,700 | Retire | Each serves one completed windowed investigation. Stage C will be rebuilt on the full sequence; the reusable weighting logic is in `gnss/quality.py`. |

Result: about 2,850 lines kept, about 4,650 retired.

## Experiments (`experiments/`)

| Item | Decision | Reason |
| --- | --- | --- |
| All 24 folders under `completed/`, `paused/`, `active/` | Retire | Bounded windowed investigations; findings live in `notes/evidence.*` and at commit `5be4a71`. |
| `experiments/README.md`, `path-map.json` | Replace | New short README for full-sequence experiments. The path map is only needed for the retired layout. |

## Tests (`tests/`)

| Tests | Decision |
| --- | --- |
| `test_code_measurement`, `test_correctness_oracles`, `test_doppler_fusion`, `test_fused_evaluation`, `test_imu_slicing`, `test_initialize`, `test_marginals`, `test_nav_scan`, `test_preintegration_scaling`, `test_provider`, `test_time_and_coordinates` | **Keep** as they are. |
| `test_runtime_fusion`, `test_galileo`, `test_prepared_fusion`, `test_graph_controls`, `test_bootstrap` | **Keep the parts that test kept modules.** Drop only the functions that import retired experiments or evaluation modules, so kept code does not lose coverage. |
| The remaining 24 test files, including `test_workflow` | Retire with the code they test. |

The cleanup PR reports the test count before and after, and every remaining test must pass.

## Configuration (`config/`)

| File | Decision | Reason |
| --- | --- | --- |
| `medium_diagnostic.yaml` | Keep | Frozen physical/noise assumptions read by `baseline.py`. |
| `medium_manufacturer_noise.yaml` | Keep | Xsens noise values the graph needs. |
| `medium_rtklib_gps_single.conf` | Keep | Basis for the all-constellation RTKLIB configuration. |
| `development_validation_plan.json`, `doppler_fusion.json`, `galileo_fusion.json`, `observation_quality.json`, `medium_bootstrap.json`, `medium_workflow.yaml`, `medium_baseline.yaml`, `medium_f9p_outage.yaml` | Retire | Frozen protocols and inventories of completed windowed work. |

## Documentation

| File | Decision |
| --- | --- |
| `README.md`, `AGENTS.md`, `CLAUDE.md`, PR template | Keep; update paths. |
| `docs/status.md` | Rewrite short: the "At a glance" summary, the next task and a pointer to commit `5be4a71`. Windowed history stays at that commit. |
| `docs/project-overview.md`, `docs/sprints/01-baseline-readiness.md`, `docs/decisions.md` | Keep; trim references to retired files. |
| `docs/calibration-contract.md` | Keep in full. It holds the real findings on antenna offsets, reference point and noise. |
| `docs/runtime-fusion.md`, `docs/gnss-adapter.md` | Keep; they define the factor and GNSS models of kept code. |
| `docs/architecture.md`, `docs/testing.md` | Rewrite to the kept modules and tests. |
| `docs/medium-workflow.md`, `docs/real-baseline.md` | Retire; windowed run guides. |
| `notes/evidence.md`, `notes/evidence.json` | Keep unchanged as the frozen legacy record. New full-sequence results get a short new log. |

## Local results (user's machine, not in Git)

Move the existing result folders into `results/legacy_windowed/` and write new runs to `results/full_sequence/`. One command, given in the cleanup PR; nothing is deleted.

## Finding for the next task

The GNSS provider supports GPS C1C and Galileo E1 only. GLONASS and BeiDou are not implemented. Exit criterion 2 can run RTKLIB directly with all constellations. Adding GLONASS/BeiDou factors to our graph is new Stage B work, needed to test the all-constellation explanation inside the fused baseline.

## Execution order after approval

1. Name the snapshot (branch `claude/legacy-windowed-v1` at `5be4a71`).
2. One cleanup PR doing the removals and documentation rewrites above, with tests passing.
3. Local results move.
4. Start the all-constellation RTKLIB check on the clean base.

## As executed

- Two synthetic scenario scripts that kept tests depend on moved instead of being retired: `experiments/completed/synthetic_fusion/run.py` → `tools/synthetic_fusion.py` and `experiments/completed/prepared_fusion/run.py` → `tools/prepared_fusion.py`.
- Seven test functions in `test_graph_controls.py` and `test_bootstrap.py` were dropped because they tested retired evaluation modules; all other tests in the five mixed files stayed.
- Tests: 278 before, 96 after, all passing.
- Links to removed files in kept documents, including the frozen evidence log, now point to the same file at commit `5be4a71`.
