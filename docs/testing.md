# Run the checks yourself

Run commands from the repository root after checking out the documentation branch (or main after it is merged). Python 3.12 and `uv` are required. `uv sync --locked` installs the existing package/dependencies into `.venv`; it does not install the external GNSS component or download UrbanNav inputs.

## First run: no dataset needed

```sh
uv sync --locked
uv run pytest
uv run ruff check .
uv run python experiments/completed/prepared_fusion/run.py --output results/prepared_fusion/synthetic.json
uv run python experiments/completed/synthetic_fusion/run.py --output results/synthetic_fusion/report.json
```

Expected: the suite and Ruff pass. The latest recorded runtime validation is 202 passing tests; that historical count is not a new run or a fixed acceptance requirement. The prepared run prints `optimized`, position error below 0.001 m, the explicitly recorded inertial outage fallback and `repeat_identical: true`. The graph-only experiment checks complete-code, outage and increased-code-noise cases and repeats the outage result excluding wall time. Results are JSON under ignored `results/`; outputs must be fresh: rerunning the same output path is refused. Choose another `--output` to preserve earlier reports.

These are ideal synthetic scenarios with known initial attitude/velocity/bias. They validate engineering mechanics and finite local marginals, not real accuracy, initialization observability or calibrated uncertainty. No actual sensor trajectory is loaded by these two commands. Tests import `src/gnss_imu_fgo` and exercise the active package, plus retained historical regression harnesses.

## Read-only Medium timestamp diagnostic

You need the existing [manifest](../data/UrbanNav-HK-Medium-Urban-1.manifest.yaml) inputs and a separate clean RTKLIB-py source checkout. For a new component checkout:

```sh
git clone https://github.com/rtklibexplorer/RTKLIB-py.git /path/to/RTKLIB-py
git -C /path/to/RTKLIB-py checkout 5d8968d85902b94e29e5b221e5f7ba35b22ca8a4
```

Replace `/path/to/...` and the following variables with real locations; do not use a moving branch or alter tracked component files. Its license/notices stay in that external checkout. No package installation or vendor copy is needed. Each loader command is a fresh Python process because upstream uses global flat imports.

```sh
COMPONENT=/absolute/path/to/RTKLIB-py
MEDIUM_RAW=/absolute/path/to/HK-Medium-Urban-1/raw
uv run python experiments/completed/prepared_fusion/check_medium_slicing.py \
  --component "$COMPONENT" \
  --imu "$MEDIUM_RAW/imu/xsense_imu_medium_urban1_update.txt" \
  --observations "$MEDIUM_RAW/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs" \
  --navigation "$MEDIUM_RAW/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx" \
  --max-gap-s .02 --output results/prepared_fusion/medium_slicing.json
```

For the recorded inputs, expected: 314194 IMU rows, 786 GNSS epochs, 784 valid edges, zero duration error, first edge explicitly rejected because it starts before IMU support. Maximum source gap about 0.010218 s under the declared 0.02 s **diagnostic** gap policy. Check input SHA-256 against the preparation record in [evidence JSON](../notes/evidence.json). A successful diagnostic includes that reported first-edge failure; it must not extrapolate to hide it. This checks coverage only and never runs real fusion or loads truth.

## GPS provider/reference comparison

Use the same component and raw-data variables. This command also requires `results/gnss_discrepancy/c-measurements.csv`; regenerate it through [the discrepancy runner](../experiments/completed/gnss_discrepancy/README.md) if absent. That runner additionally needs pinned C RTKLIB `71db0ffa0d9735697c6adfd06fdf766d0e5ce807`, a C compiler and make; it builds in disposable output.

```sh
uv run python experiments/completed/provider_validation/check.py \
  --component "$COMPONENT" \
  --observations "$MEDIUM_RAW/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs" \
  --navigation "$MEDIUM_RAW/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx" \
  --reference results/gnss_discrepancy/c-measurements.csv \
  --output results/provider_validation/report.json
```

Expected for matching pinned inputs: 377 reference rows, max residual difference <0.1 m and variance difference <0.01 m², plus exact code agreement within 1e-5 m; 753 numerically converged / 33 insufficient-satellite epochs. These are related-model agreement and convergence counts, not accepted positioning fixes. [GPS contract](gnss-adapter.md) explains ownership and limitations.

## Historical reference and diagnostics

The commands in this section and the completed workflow sections below are reproduction references, not a resume checklist. Check [status](status.md) and saved outputs first; do not rerun completed user batches or agent investigations for a handoff.

Retain [feasibility](../experiments/completed/feasibility/README.md), [discrepancy](../experiments/completed/gnss_discrepancy/README.md), [calibration audit](../experiments/completed/calibration_readiness/README.md) and [adapter comparison](../experiments/completed/adapter_validation/README.md) for specialized reproduction. They are not extra mandatory steps before running synthetic tests. Some old harnesses remain called by tests/reference generation; don't delete them merely because the runtime path supersedes their implementation.

To reproduce the historical full-drive GPS-only evaluation after making pinned `rnx2rtkp` available, using the same `MEDIUM_RAW` variable:

```sh
mkdir -p results/medium_baseline
rnx2rtkp -k config/medium_rtklib_gps_single.conf \
  -o results/medium_baseline/rtklib_gps_single.pos \
  "$MEDIUM_RAW/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs" \
  "$MEDIUM_RAW/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx"
uv run python -m gnss_imu_fgo.evaluation.rtklib_reference \
  results/medium_baseline/rtklib_gps_single.pos \
  --truth "$MEDIUM_RAW/ground_truth/UrbanNav_TST_GT_raw.txt" \
  --output results/medium_baseline/rtklib_gps_single_summary.json
```

The disposable C builder in feasibility handles the documented macOS POSIX/link adaptation. This evaluator matches nearest GPST truth within 0.5 s and omits physical reference-point corrections; it is historical reference scoring, not fused-baseline validation. [Evidence](../notes/evidence.md#gnss-reference-and-discrepancy) retains measured outcomes.

`uv run python -m gnss_imu_fgo.audit` remains an optional input-inventory command. Its default config expects raw files under the repository's `data/` layout; use `--config` with a local YAML based on `config/medium_baseline.yaml` and absolute input paths if using external raw storage. Put machine-specific configuration under ignored `results/`, retain required fields and outputs, and do not commit it. It checks coverage rather than producing a position solution.

## Run the real diagnostic

A complete real-data command is now available: see [real-baseline instructions](real-baseline.md) for preflight, a repeated frozen-segment run, sensitivity cases and outputs. It requires the actual Medium raw files and pinned component. The command always labels the result diagnostic: calibration/reference assumptions remain unresolved, so numerical completion does not accept the scientific baseline.

## If a command fails

- Import failure: run `uv sync --locked` from this repo; do not run experiments with an unrelated system Python. Existing installations can use `.venv/bin/python` directly for the same interpreter.
- Missing raw/reference file: check the manifest and command variables; a clone contains placeholders, not data/results. Regenerate C CSV via its runner.
- Wrong/modified component revision or conflicting imports: use the pinned clean checkout and a fresh process; don't bypass loader checks.
- IMU support/gap error: retain the failure and inspect the interval. Do not extrapolate, reorder timestamps or relax thresholds just to obtain a pass.
- Solver/provider error or iteration-limit flag: keep the report/inputs; numerical completion alone does not establish navigation quality.


## Local multi-interval workflow

Use [the multi-interval guide](medium-workflow.md) for the complete local command and staged execution. Automated tests cover deterministic truth-independent selection, temporal reservation and disjointness, technical exclusions, weak reception retention, frozen configuration execution, failure continuation, provenance checks and compact reporting. The original implementation handoff used a limited `survey --limit 12` smoke check. The full user survey/development batch is now complete and retained; see [status](status.md#artifacts-and-provenance). Incomplete surveys cannot select intervals. No broader real-data success or calibrated-baseline acceptance is inferred from the unit suite.


The [post-run GNSS/initialization audit](../experiments/completed/medium_gnss_audit/report.md) is tested for clock-only residual centering with fewer than four codes, geometric rank loss, carrier/LLI/gap handling, same-interval seed checks, failed-window retention, saved-residual replay mismatch, frozen-provenance/model guards and incomplete smoke reporting. Its original implementation smoke check was limited to two epochs in one selected development window; that check did not run fusion or the full audit. Completed later workflows are recorded in status.

## Doppler initialization mechanics

The [Doppler investigation guide](../experiments/completed/doppler_initialization/README.md) supplies the truth-free frozen-window inventory command and a one-epoch smoke option. Seven new tests cover known-motion range derivatives, Doppler/clock signs, clock differencing, reserved-window rejection and missing-observation retention. No Doppler velocity solver or runtime seed change is included.

The isolated `solve.py` command and smoke option are in the same guide. Thirteen additional tests validate known-motion/clock recovery, rank/conditioning failures, residual redundancy, missing/nonfinite inputs, provider clock units, ENU conversion and inventory binding. Run `uv run pytest -q tests/test_doppler_velocity.py` for this subset. Solver success is numerical only; runtime initialization and fusion are unchanged.

## Foundational regression checks

`uv run pytest -q tests/test_foundation_fixes.py tests/test_baseline_protocol.py` checks provider call-order independence, cursor isolation on exceptions, output aliases/protected directories/existing files, older writer preflights, bound artifact hashes, original admission and replay counts, code-free epochs and paired metric support. A completed synthetic baseline CLI test binds preparation and both repeated graphs in its saved summary, then detects a changed artifact.

For the actual pinned selector on disposable transition fixtures, run the [repository regression checker](../experiments/completed/repository_review/report.md#repair-contract-and-validation). It loads no real raw data. The prepared and synthetic commands above also passed after the repairs. Only a one-epoch real Doppler smoke was run, using the existing inventory as explicitly historical provenance; no full user workflow was repeated. These checks are not physical baseline acceptance.

## Frozen selection-impact comparison

The [selection-impact guide](../experiments/completed/selection_impact/report.md) preserves the reproduction command and original smoke scope. `uv run pytest -q tests/test_selection_impact.py` covers exact historical source loading, model/source/input bindings, fixed call schedules, cursor isolation, failure retention, output integrity and incomplete/canonical-failure reporting. The agent ran only indices 100–101 with `--smoke`; the full user 60-epoch comparison is now complete; see [status](status.md#completed-and-verified). Do not rerun it for handoff. This comparison does not solve position/velocity or rerun any existing workflow.

## Research reference comparison

[Reference comparison](../experiments/completed/reference_comparison/report.md) documents the complete bounded C/Python run authorized for agent execution. `uv run pytest -q tests/test_reference_comparison.py` checks the analytic rotating/accelerating IMU oracle, exact-rotation rate oracle, frozen epoch coverage/time guards and separate native quality/rejection accounting. The full test suite and real comparison logs are retained under `results/reference_comparison/`; this adds no runtime initializer or fusion changes.

## Dataset feasibility

[Dataset assessment](../experiments/completed/dataset_feasibility/report.md) documents the bounded pinned download and schema audit. `uv run pytest -q tests/test_dataset_feasibility.py` checks that missing/empty IMU and missing reference uncertainty cannot become fusion readiness, and malformed/empty timestamp tables cannot become valid coverage. The real fixture audit stores five GNSS/reference epochs and explicitly reports no IMU validation; no GSDC estimator or full training drive has been run.

## Staged GNSS bootstrap

[Staged bootstrap](../experiments/completed/staged_bootstrap/report.md) gives the truth-free fitting and separate post-fit evaluation commands. `uv run pytest -q tests/test_bootstrap.py` checks independent known-acceleration position/velocity/clock recovery, atmospheric/rate/motion derivatives, initial rank loss, four-satellite redundancy, frozen-admission failure, invalid policy/timing, archived seed/source/hash binding and common-support post-fit metrics. The user authorized complete agent-run testing; full results and validation logs are retained. This adds no runtime initializer, adaptive weighting or calibrated covariance.

## Controlled fusion seeds

[Controlled seed comparison](../experiments/completed/fusion_seed_comparison/report.md) supplies complete fitting and separate reference commands. `uv run pytest -q tests/test_graph_controls.py` checks unchanged default behavior, fixed-objective warm starts, controlled support/code-free epochs, integration-bias coverage, original artifact binding and paired/failure metric support. Full real cases retain all sensitivities and repeat each executable fit twice. Commands, graphs, failures and validation logs are stored under `results/fusion_seed_comparison/`.

## Classical observation quality

[Observation-quality baselines](../experiments/completed/observation_quality/report.md) documents the repository review, fixed six-policy protocol and separate reference evaluation. `uv run pytest -q tests/test_observation_quality.py` checks variance versus sigma scaling, fallbacks/caps, standardized Huber cost, unchanged uniform solutions, fixed support and known-outlier influence. Full outputs and command logs are retained; no adaptive reliability or calibrated uncertainty claim is made.

## Saved fusion-contribution audit

The [metric-only audit](../experiments/completed/fusion_contribution/report.md#reproduce-the-metric-audit-only) aggregates existing paired code/fused reports without raw truth or optimization. Run `.venv/bin/pytest -q tests/test_fusion_contribution.py` for five focused provenance/pairing/failure tests. The real audit command completed on saved artifacts; it does not replace or rerun the original workflows. [Status](status.md) records the next vertical objective-balance diagnosis.

## Saved vertical factor replay

Follow [the replay command](../experiments/completed/fusion_contribution/report.md#replay-command-and-checks) for the four declared saved objectives. `.venv/bin/pytest -q tests/test_vertical_replay.py` checks objective reconstruction, coherent-velocity invariance, analytic clock profiling and mismatch refusal. This is a diagnostic replay, not optimization, raw-truth evaluation or a historical workflow rerun.

## Optional Doppler correction

The [declared fit/evaluate commands](../experiments/completed/fusion_contribution/report.md#run-the-declared-correction-and-separate-reference-evaluation) ran on the original six windows; preserve those outputs rather than rerunning them for handoff. `.venv/bin/pytest -q tests/test_doppler_fusion.py tests/test_doppler_fusion_protocol.py` checks eleven new measurement/factor/protocol behaviors. The full suite now passes 223 tests and Ruff; paired results and limits are in the linked report.

## Current baseline correctness audit

The [A1–A4 plan and checkpoints](../experiments/completed/correctness_audit/report.md) distinguish verified declared-model behavior from remaining physical assumptions. Nine independent-oracle cases and current Doppler saved-objective/reference replay pass; the full suite passes 232 tests and Ruff. Use the linked bounded commands; no historical fit or external-reference workflow rerun is needed.

## Window 0300 height diagnosis

The [bounded diagnosis command](../experiments/completed/fusion_contribution/report.md#reproduce-the-bounded-height-diagnostic) replays saved residuals and reports offset/drift and local clock/height geometry without optimization. `.venv/bin/pytest -q tests/test_height_diagnosis.py` covers three algebra/degeneracy/projection checks. The full suite passes 235 tests and Ruff. The separate raw-header/matching check parsed only the existing frozen reference timestamps; no new trajectory or reference scores were fitted.

The [saved code-to-height sensitivity command](../experiments/completed/fusion_contribution/report.md#reproduce-the-saved-sensitivity-check) reads only the bound diagnosis JSON; it runs no historical workflow or optimizer. `tests/test_code_height_sensitivity.py` checks independent signed recovery, common clock mode, minimum-norm scale and height-unobservable rejection. A successful run writes ten diagnostic rows to a fresh output; it does not validate physical accuracy or generate a corrected estimate.

The [multi-constellation inventory command](../experiments/completed/fusion_contribution/report.md#reproduce-the-signal-and-message-inventory) validates hashes and original indices, reads selected raw signal fields and navigation metadata, and writes a fresh report without fitting or truth. `tests/test_constellation_inventory.py` uses four independent fixtures. Counts and message presence are not estimator admission or accuracy.

The [Galileo boundary verification](../experiments/completed/fusion_contribution/report.md#reproduce-galileo-boundary-checks) adds a separately pinned C build (Galileo PRNs through 36), frozen-support GPS/mixed observable exports and a compare-only command. Twelve `tests/test_galileo.py` cases cover scalar/BGD/SISA/source handling, independent separate-clock recovery with/without GPS Doppler, exact empty-extension report parity, anchor rejection and clock derivatives. The final suite is 255 tests; historical optimization workflows are not rerun.

The [frozen Galileo comparison](../experiments/completed/fusion_contribution/report.md#run-the-declared-comparison) separates preflight/replay, fitting and reference evaluation. Its 14 protocol guards bring the suite to 269 tests. Preflight is the appropriate no-optimizer check: it binds the declared historical/current source bridge and saved objectives, then freezes all Galileo additions. Fit requires the exact resulting plan hash; completed fits must not be rerun.


## Saved mixed 0480 height replay

The [bounded mixed replay](../experiments/completed/fusion_contribution/report.md#reproduce-the-mixed-saved-height-replay) reconstructs the existing objective and profiles both independent code-clock groups. Run `.venv/bin/pytest -q tests/test_mixed_height_replay.py` for independent clock coupling/curvature and translation-preservation checks. The full suite passes 271 tests and Ruff. The real replay command completed without optimizer use, raw truth parsing, new scoring or changes to any completed fit.


## Repository organization checks

Run `.venv/bin/python tools/check_repository_links.py` from the repository root for local Markdown links and heading anchors. The [experiment index](../experiments/README.md) and [path map](../experiments/path-map.json) describe relocated entry points. Current commands use the new paths; historical evidence JSON, frozen configs and generated artifacts retain original paths and hashes. Source/runner guards may reject historical replay after path edits; use the recorded revision rather than relaxing guards or regenerating completed results.


## Bounded baseline-foundations review

The [active review report](../experiments/active/baseline_foundations/README.md) gives the no-fit raw-bracket/residual command and saved-report summary command. `.venv/bin/pytest -q tests/test_baseline_foundations.py` checks independent WGS84 axes, separate-clock spatial recovery, rank degeneracy and refusal to present rank-deficient Galileo as a full 3D solution. Full validation passes 275 tests and Ruff. The real diagnostic scans to and analyzes only the first 0480 raw reference bracket, reconstructs admitted GNSS residuals and reuses saved errors; it runs no optimizer or new trajectory scoring.


## Admitted GPS code/Doppler consistency

Follow the [bounded consistency commands](../experiments/active/baseline_foundations/code-doppler.md#reproduce-this-diagnostic-only). `tests/test_code_doppler_consistency.py` checks an independent known code-bias/correction identity, common-clock cancellation and fixed-field RINEX C1C/D1C/S1C/time selection. The full suite passes 278 tests and Ruff. Actual residual/closure and independent raw-verification commands ran without truth, optimizer use, new trajectory scoring or changes to saved fits.
