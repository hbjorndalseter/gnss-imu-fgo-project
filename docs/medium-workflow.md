# Survey and run multiple Medium intervals

This workflow broadens development beyond the original nine-second discovery interval. It surveys reception/motion indicators without reading truth fields, freezes a selection, runs short diagnostic graphs, and produces compact review files. It does not run a full-drive graph or certify sensor calibration.

## Run the complete workflow locally

From the repository root, after updating to the workflow PR and installing the locked environment, reuse the two paths from your earlier runs:

```sh
MEDIUM_RAW=/absolute/path/to/HK-Medium-Urban-1/raw
COMPONENT=/absolute/path/to/RTKLIB-py

uv run python -m gnss_imu_fgo.workflow all \
  --raw "$MEDIUM_RAW" --component "$COMPONENT" \
  --output results/medium_workflow_01
```

The component remains pinned to `5d8968d85902b94e29e5b221e5f7ba35b22ca8a4`. Choose a fresh output directory. Default work is six development windows × two frozen configurations × two repetitions: **24 short optimizations**, plus the full-recording GNSS survey. Missing selection categories are reported explicitly; they do not cause the script to substitute other intervals. Both configurations use their zero-lever `base` case; this is a white-noise sensitivity comparison, not a weighting experiment. No full-drive graph or automatic parameter tuning is performed.

The command runs survey, selection and batch execution in separate processes. It prints progress while storing each job's detailed console output separately. Keep code/configuration unchanged during a batch. Source and raw-input changes invalidate the frozen plan. This first script version requires a fresh output for another invocation; it does not resume an interrupted batch automatically. Existing evidence is never overwritten by a new invocation.

## Files to review or share

For `results/medium_workflow_01/`:

- **`batch/review.md`**: short per-interval/configuration results table, including failures and incomplete coverage.
- **`batch/review.json`**: compact machine-readable handoff with reception/motion indicators, interval boundaries, fused and GNSS-seed errors, truth-quality counts, repeat/iteration/covariance-method information, source/input hashes and failure messages. Start with this file for agent review; the large graphs are unnecessary initially.
- **`plan/overview.json`** and **`plan/windows.csv`**: selected interval indicators, temporal reservation, and every candidate's pool or technical exclusion reason.
- `survey/overview.json` and `survey/epochs.csv`: recording-wide availability, signal strength, PDOP, initialization residuals and numerical failures.
- `survey/survey.json`: larger detailed survey and IMU norm indicators, with no truth positions/errors; keep locally unless deeper investigation needs it.
- `batch/metrics.csv`: convenient comparison table. `batch/batch.json` is the checkpoint used to regenerate compact reports.
- `batch/window_NNNN_configuration/run/`: original runner outputs, configuration/input provenance, plots and error/trajectory files. The sibling `config.yaml` and `console.log` retain the exact job settings and output.

Checkpoints update after every job. A failed job remains counted and later planned jobs still run. A nonzero final exit means a job failed or a category was unfilled; inspect the review files rather than rerunning immediately. `failure.json` identifies a failed stage. An interrupted batch retains pending/running entries; these are not successful runs. No average of only successful intervals is reported. JSON checkpoints are replaced atomically; reports can be regenerated from the last saved batch checkpoint.

## What the selection means

The default policy is frozen in [medium_workflow.yaml](../config/medium_workflow.yaml):

1. Candidate windows have **10 original GNSS epochs**, normally nine seconds, on a ten-epoch grid. Invalid cadence, incomplete tails, unsupported IMU/AHRS interpolation edges and source gaps above 0.02 s are recorded as technical exclusions. GNSS initialization failure/poor reception is retained as an indicator, not a reason to remove a development window.
2. The last **25% of recording time** is reserved from this workflow's batch. A **30 s guard on each side** of the temporal split separates development and reserved candidates. The previously inspected discovery interval and a **10 s margin** are excluded.
3. Eligible development time is divided into **three temporal bins**. Categories cycle through bins early/middle/late/early/middle/late; there are up to two selected windows per bin. Selection is deterministic, non-overlapping, and breaks equal scores by earliest start. An unavailable category stays unfilled rather than silently moving to another bin.
4. Within the assigned bin, choose stronger reception, weaker reception, larger reception variation, higher gyro activity, quieter IMU activity and larger GNSS displacement respectively. These are relative measured proxies, **not confirmed open-sky/occlusion labels, true velocity or stationary detection**. The sky mask is not interpreted automatically because its mapping has not been established here.

The engineering reception score per epoch is `median CN0 + 2*usable satellites - min(residual RMS,100)/5 - min(PDOP,100)`. Missing CN0 becomes 0; unavailable residual RMS/PDOP become 100. A window's reception score is the median of epoch scores; transition ranking uses their standard deviation. Gyro activity is RMS of recorded gyro-vector norm; quieter IMU ranking maximizes `-std(accel norm) - 10*gyro RMS`. GNSS displacement is the distance between numerically converged endpoint fixes and can be contaminated by GNSS errors. No truth error or Q category enters these rankings. The weights/caps are disclosed selection heuristics, not calibrated measurement variances. Candidate indicators and failed initializations remain in the saved plan/survey.

The plan embeds the original diagnostic and manufacturer-noise configurations. Batch execution changes only the segment boundaries/count/purpose. It retains their existing initialization, physical settings, input hashes, reference policy and scientific limitations. Per-job raw/config/source hashes and selected original indices are checked against the frozen plan. Truth is parsed only by the existing runner after optimization, for selected development windows.

**Reservation is workflow-local, not proof of an unseen final test set.** Earlier Medium analyses may already have inspected these times. This script cannot establish historical independence. Scientific gates and a provenance audit are required before a separate final evaluation protocol; reserved windows cannot be optimized or scored by this workflow's batch command.

## Run or inspect stages separately

To inspect interval choices before spending time on the graphs:

```sh
uv run python -m gnss_imu_fgo.workflow survey \
  --raw "$MEDIUM_RAW" --component "$COMPONENT" \
  --output results/medium_survey_01

uv run python -m gnss_imu_fgo.workflow plan \
  --survey results/medium_survey_01/survey.json \
  --output results/medium_plan_01

uv run python -m gnss_imu_fgo.workflow run \
  --plan results/medium_plan_01/plan.json \
  --raw "$MEDIUM_RAW" --component "$COMPONENT" \
  --output results/medium_batch_01
```

`--repeat 1` on `all` or `run` reduces computation, but supplies no repeatability check. The default is 2. Changing the policy before selection requires a new plan; changes after seeing development truth errors are development decisions and must not be represented as predeclared held-out evaluation.

A small path/parser check can use `survey --limit 12` with a fresh output. Such a survey is explicitly incomplete and **cannot select intervals**. The implementation handoff used this limited real-data check, synthetic selection/launcher tests and the unit suite; it did not run the full survey or development batch.

Regenerate a compact report without running any estimation:

```sh
uv run python -m gnss_imu_fgo.workflow summarize \
  --batch results/medium_workflow_01/batch/batch.json \
  --output results/medium_review_01
```

After the full local run, review `batch/review.md` and provide the location of `batch/review.json` plus `plan/overview.json`. These are enough for an initial cross-interval review; retain every detailed job directory, including failures.


## Follow-up without rerunning graphs

If the batch retains GNSS initialization failures or large position discrepancies, use the [saved GNSS/initialization audit](../experiments/completed/medium_gnss_audit/report.md). It reads the frozen development results and raw observations, compares correction residuals and displacement-based seeds after the run, and produces another compact review. It leaves the completed batch and reserved windows intact.

## Explicit metric support

New batches declare `metric_schema_version: 2`. Job `metrics` retains all-reference-matched fused RMSE; `paired_fused_metrics` and `gnss_seed_metrics` both use common epochs. `metric_epoch_counts` records `fused_all_matched` and `common`; the exporter checks paired counts agree. Compact tables show all-fused error separately from paired fused/GNSS error and common count. CSV adds paired horizontal RMSE and both epoch counts; existing `horizontal_m`, `vertical_abs_m` and `three_d_m` columns remain all-fused values. Legacy summaries without paired fields/counts display those comparisons as unavailable rather than reconstructing them from aggregate values. The ten completed historical jobs had equal 10/10 support, so this repair does not explain their RMSE. Do not rerun them.
