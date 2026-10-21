# Controlled fusion seed comparison

This diagnostic uses the [staged bootstrap](../staged_bootstrap/report.md) on the original
six development windows. It runs all three motion sensitivities with unchanged
original diagnostic/base sensor noise, prior sigmas, gravity, zero lever arm,
IMU intervals, code support and graph factors. No Doppler/bootstrap motion factor
is added to fusion. Original batches and bootstrap fits are not rerun.

## Two separate questions

The existing solver centres first pose/velocity/bias priors on the first seed.
Changing a seed normally changes both starting values and the objective. This
experiment separates those effects:

| Arm | Starting positions/velocities/clocks | First pose/velocity prior means | Code support / IMU integration biases |
| --- | --- | --- | --- |
| `warm_start_only` | Staged bootstrap | Original saved preparation | Original |
| `recenter_first_prior` | Same staged bootstrap | Bootstrap first pose/velocity | Original |

First attitude and bias remain the original AHRS/zero-bias hypotheses in both
arms. Later starting attitudes are reconstructed from the same IMU slices and
biases as original preparation. No new GNSS position/velocity solve is needed.
The recentered arm changes both position and velocity prior centres; its effects
cannot be attributed to velocity alone. New GNSS-derived priors remain
correlated with the GNSS factors and do not acquire calibrated uncertainty.

`GraphControls` is an explicit optional `solve_batch` argument that pins prior
means, per-epoch satellite admission and IMU preintegration bias points apart
from optimizer starting values. Default calls are unchanged. Controlled admitted
measurements must remain present/usable; invalid support fails explicitly.
Objective hashes bind controls, settings, source, raw GNSS/IMU and timestamps.
The warm-start-only objective hash must match across all motion sensitivities
within a window. Factor counts/support must match the archived graph.

## Provenance and execution

The original full plan/batch, audit hash manifest, saved preparation, graph and
summary are checked. Archived graph residual keys provide the original support
when the older graph has no explicit admission field; those old artifacts remain
historical and are not given retroactive certification. New graphs have explicit
admissions. Bootstrap window hashes, source compatibility and all raw input
hashes are verified. Truth is hashed for integrity but never parsed by fitting.

```sh
uv run python -m gnss_imu_fgo.evaluation.fusion_seed_comparison \
  --workflow /absolute/path/to/results/medium_workflow_01 \
  --audit /absolute/path/to/results/medium_gnss_audit_01 \
  --bootstrap results/staged_bootstrap/final \
  --component "$COMPONENT" --raw "$MEDIUM_RAW" \
  --output results/fusion_seed_comparison/new-fit
```

The full protocol has 36 attempts: six windows × three sensitivities × two
arms. Each executable attempt is optimized twice and repeat equality is
reported. Bootstrap failures retain their selected epochs but create no fused
trajectory. Solver, admission, covariance and iteration-limit failures remain
visible; a successful other repeat does not erase an attempt's failure.
`--smoke` runs only the first window at motion sigma 1 m, once per arm, with
`complete: false`.

Every attempt stores preparation, each completed graph and a result JSON;
root `review.json` binds artifacts, raw/config/source inputs and original graph
provenance. The control JSON stores original prior centres, settings and support.
All outputs must be fresh and outside input/result trees. Exceptions retain
failure evidence. Completion is protocol execution, not baseline acceptance.

## Separate reference comparison

After freezing all fits:

```sh
uv run python -m gnss_imu_fgo.evaluation.fusion_seed_reference \
  --comparison results/fusion_seed_comparison/new-fit \
  --truth "$MEDIUM_RAW/ground_truth/UrbanNav_TST_GT_raw.txt" \
  --output results/fusion_seed_comparison/new-reference
```

The evaluator verifies original/controlled artifacts before loading reference,
then scores all cases against archived fused positions on paired epoch support.
It does not rerun old fusion. All-reference and common-epoch coverage are
separate; failures have zero new/paired support and remain in selected counts.
All Q categories and the original 1.1 s reference interpolation bound are kept.
Antenna/exported-reference point and reference uncertainty remain unresolved.

Warm-arm final costs share an objective with one another; recentered-arm costs
have changed prior centres and are not cross-arm objective comparisons. All
motion sensitivities and failed windows are reported; no setting is selected
from reference results. The current runtime initializer remains unchanged.

## Validation and stored results

Synthetic tests check controlled/default equality, warm-start perturbation with
fixed priors/support, code-free epochs, missing/duplicate admission and bias
coverage. Post-fit tests guard paired support, failed attempts and original
artifact hash binding. The two-arm real smoke completes on window 0100; the
warm arm's final cost agrees with the saved original to about 2e-9.

Full fit/reference outputs, smoke evidence, commands and test logs are stored
under `results/fusion_seed_comparison/`. Exact final provenance belongs in
`records.fusion-seed-comparison` in [evidence](../../../notes/evidence.json).

## Reviewed full result

At source `6ba8300`, all 30 executable attempts optimized twice with identical
repeat output. Six weak-window attempts remained bootstrap failures; coverage
is 50/60 epochs per arm/scale. Warm-arm objective hashes agree within each
window, with original factor counts and admissions preserved.

| Arm / motion sigma m | Paired epochs | Horizontal RMSE m | Vertical RMSE m | Max archived trajectory difference m |
| --- | ---: | ---: | ---: | ---: |
| Archived fused reference | 50 | 25.703 | 73.374 | 0 |
| warm_start_only / 0.1 | 50 | 25.703 | 73.374 | 0.001075 |
| warm_start_only / 1.0 | 50 | 25.703 | 73.374 | 0.001056 |
| warm_start_only / 10.0 | 50 | 25.703 | 73.374 | 0.001648 |
| recenter_first_prior / 0.1 | 50 | 25.474 | 69.342 | 28.620363 |
| recenter_first_prior / 1.0 | 50 | 25.491 | 69.377 | 28.589696 |
| recenter_first_prior / 10.0 | 50 | 25.529 | 70.082 | 28.396944 |

These pooled numbers use the same 50 matched epochs; failed-window coverage is
reported separately. Warm-start replacement reproduces archived positions
within 1.65 mm: better starting values do not meaningfully alter the solution
under the original objective. Recentered prior means have an effect, but leave
large absolute discrepancies. Some outcomes worsen: at motion sigma 1 m,
0480 horizontal RMSE changes from 47.58 to 47.71 m. All three scales are retained;
no winner or production initializer is selected.

The initial optimizer state is therefore unlikely to be the main source of
these errors. This closes the controlled seed comparison; further seed-only
experiments have little support. Next assess GNSS observation quality and
persistent satellite-dependent discrepancies using declared engineering
baselines, preserving physical/reference and uncertainty limitations.

All 191 tests, Ruff and both synthetic CLIs pass. Fit, separate reference,
validation and smoke artifacts are stored locally with exact hashes in the
linked evidence record. This remains an engineering diagnostic baseline, not
calibrated accuracy or uncertainty acceptance.
