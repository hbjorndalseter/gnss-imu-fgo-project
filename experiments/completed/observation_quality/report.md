# Repository-informed observation-quality baselines

## Decision and bounded scope

The user requested a comparison with established implementations followed by a
concrete baseline improvement. The completed seed investigation showed that
starting values were not the main cause of large fused discrepancies. This
change adds reusable classical code weighting and robust loss to the existing
fusion API, with a fixed six-case comparison. It is an engineering baseline
improvement, not adaptive-weighting novelty, a calibrated uncertainty model or
an accepted physical baseline. The user authorized complete testing with stored
results. No dataset, physical transform or runtime default is silently changed.

## What was inspected

These are source-level findings in the named files, not complete reproductions
of three external systems. Exact snapshots and SHA256s are stored under
`results/observation_quality/research/manifest.json`.

| Reference | Relevant behavior | What transfers / what does not |
| --- | --- | --- |
| [RTKLIB `pntpos.c`](https://github.com/tomojitakasu/RTKLIB/blob/71db0ffa0d9735697c6adfd06fdf766d0e5ce807/src/pntpos.c) | Validity/elevation checks; elevation plus correction/ephemeris variance; residual and GDOP validation; optional one-satellite RAIM exclusion with enough redundant observations | Separate validity, weighting and solution acceptance. Native thresholds/noise assumptions are not automatically calibrated for our graph. Three satellites do not become a valid first position |
| [GraphGNSSLib GNSS tools](https://github.com/weisongwen/GraphGNSSLib/blob/d861802ce69de420b7d99f4becac44ed85be4c42/global_fusion/include/gnss_tools.h) and [fusion](https://github.com/weisongwen/GraphGNSSLib/blob/d861802ce69de420b7d99f4becac44ed85be4c42/global_fusion/include/gnss_estimator/psr_doppler_fusion.h) | Pseudorange weighting uses elevation and signal strength; optional Huber/Cauchy loss is separate from the variance | Compare classical weights and robust loss as separate factors. Its combined goGPS-derived constants, constellation model and GNSS/Doppler stack are not copied as a tuned UrbanNav F9P calibration |
| [Suzuki observation model](https://github.com/taroz/gsdc2023/blob/29923f9f370f09ebc00f96d8cca375007a18e7d5/functions/obserrmodel.m), [validity](https://github.com/taroz/gsdc2023/blob/29923f9f370f09ebc00f96d8cca375007a18e7d5/functions/exobs.m), [residual checks](https://github.com/taroz/gsdc2023/blob/29923f9f370f09ebc00f96d8cca375007a18e7d5/functions/exobs_residuals.m) | Elevation/SNR noise models, phone tracking flags, multipath/CN0 masks, code–Doppler consistency and residual checks; staged graph also has other measurements/constraints | Soft signal-quality weighting and standardized robust loss transfer. Android flags, phone-specific thresholds/clock repairs, carrier/base/height/stop information are not interchangeable with our inputs |

The previous pinned C RTKLIB comparison supplies the executed external numerical
reference. GraphGNSSLib and Suzuki are inspected for design; neither full stack
was built/run here. Published navigation performance is not treated as a
prediction for this standalone pseudorange/IMU graph. No external source is
vendored into runtime code or forked.

## Fixed policies

The [policy](../../../config/observation_quality.json) was written before new fitting
and is unchanged after reference scoring. Each model is crossed with ordinary
L2 and standardized Huber loss:

| Model | Frozen code variance |
| --- | --- |
| Uniform | 100 m² (existing diagnostic) |
| Elevation | `100 / sin(elevation)^2` m² |
| C/N0 | `100 * clip(10^((45 - CN0)/10), 0.1, 100)` m² |

The 45 dB-Hz reference and caps are explicit engineering assumptions, not values
estimated from truth or literal replication of the reviewed implementations.
The exponential has a variance denominator of 10 (equivalently sigma denominator
20). Missing C/N0 falls back to uniform with a recorded reason; nonfinite input
fails. Existing validity/elevation/health checks remain unchanged.

Weights are frozen at the archived original per-epoch GNSS seed antenna points,
not truth, final estimates or tuned residuals. Huber uses `k=1.345` on
`residual/sigma`, the conventional [GTSAM loss parameter](https://github.com/borglab/gtsam/blob/4.2/gtsam/linear/LossFunctions.h).
This differs from simply applying a metre-valued cutoff. Robust influence is
reported as `min(1,k/abs(residual/sigma))`; it never deletes a satellite.
All first priors, starting states, support, IMU slices, noise and solver settings
are the same for every case. Thus the six policies isolate declared code-noise
and loss changes. Changing variance magnitude as well as relative weighting is
part of the treatment, not a claim of isolated weighting-shape effects.

`GraphControls` optionally carries exact per-admitted-satellite variances and a
Huber parameter. Maps must match support and be finite/positive; default callers
remain unchanged. `gnss.quality` supplies the declared policies/fallbacks.
New graph metadata records applied variance maps/loss. Local robust-weighted
marginals are numerical information approximations, not calibrated covariance.

## Reproduce and retain failures

```sh
uv run python -m gnss_imu_fgo.evaluation.observation_quality \
  --control-comparison results/fusion_seed_comparison/final \
  --component "$COMPONENT" --raw "$MEDIUM_RAW" \
  --config config/observation_quality.json \
  --output results/observation_quality/new-fit
```

The bound warm-start-only / motion-sigma-1 case from the previous comparison
provides fixed starting states and the identical-objective uniform/L2 baseline.
Its two verified repeat graphs are reused byte-for-byte, not recomputed. The
other five policies are fitted twice in each executable window. All 36 attempts
(six policies × six windows), failed geometry, iteration limits, repeat
mismatches and numerical/admission/covariance failures remain visible.

The runner verifies original/control graph/preparation, raw/config/source and
plan bindings. Weights, fixed controls, all repeat graphs, post-fit standardized
residuals/influence, timings and result/failure JSONs are retained. An initial
protocol file preserves configuration/hash provenance before fitting. Input
and previous output trees are protected; output paths must be fresh.

```sh
uv run python -m gnss_imu_fgo.evaluation.observation_quality_reference \
  --comparison results/observation_quality/new-fit \
  --truth "$MEDIUM_RAW/ground_truth/UrbanNav_TST_GT_raw.txt" \
  --output results/observation_quality/new-reference
```

Truth is hashed only during fitting and parsed only by this separate evaluator
after all graphs/settings are frozen. Every policy is compared with uniform/L2
on common epochs, with full selected/fused coverage and failures also reported.
All computed trajectories and convergence-qualified subsets are both reported, with a matching uniform/L2 subset for each. Iteration-limited trajectories are never silently labelled converged. All Q categories and the original 1.1 s interpolation bound are retained.
Antenna/exported reference-point ambiguity and reference uncertainty remain.
No model is selected or tuned from these discrepancies; reserved windows are
not scored. Post-fit standardized residuals are not innovations or NLOS labels.

## Validation and stopping rule

Tests check unchanged uniform behavior, inverse-sine and C/N0 sigma/variance
semantics, explicit missing-data fallback/caps, standardized Huber cost,
outlier influence without deletion, complete variance/support maps and safe
artifact binding. The known-motion synthetic outlier test verifies that Huber
reduces a corrupted satellite's effect without reducing coverage.

The bounded decision is based on all six policies: quantify effects and failure
modes; do not add thresholds/scales until a favorable result appears. This closes
a classical baseline comparison, not a search for a best-looking short window.
Full outputs, source snapshots, failed attempts and validation logs are stored
under `results/observation_quality/`; exact provenance belongs in
`records.observation-quality-baselines` in [evidence](../../../notes/evidence.json).

## Completed development comparison

All 36 declared attempts are retained: 25 optimized, five reached the original
30-iteration limit, and six retain the three-satellite failure in window 0210.
The 30 executable cases have byte-identical repeats (50 new fits and ten reused
uniform/L2 graphs). Each policy supplies 50/60 selected epochs.

| Policy | H RMSE m | V RMSE m | Converged epochs | Iteration-limited windows |
| --- | ---: | ---: | ---: | --- |
| uniform_l2 | 25.70 | 73.37 | 50/60 | none |
| elevation_l2 | 22.09 | 78.39 | 40/60 | 0540 |
| cn0_l2 | 28.90 | 116.68 | 40/60 | 0540 |
| uniform_huber | 23.72 | 68.30 | 30/60 | 0540, 0480 |
| elevation_huber | 21.48 | 82.54 | 50/60 | none |
| cn0_huber | 28.17 | 117.48 | 40/60 | 0540 |

These pooled discrepancies include every computed fixed-budget trajectory; they
are not all converged accuracy results. For convergence-qualified comparisons,
elevation/L2 and CN0/L2 and CN0/Huber each cover 40 epochs, with matching
uniform/L2 H/V RMSE 26.24/62.77 m. Their respective H/V values are
15.29/61.39, 13.30/52.06 and 13.20/51.85 m. Uniform/Huber covers only
30 converged epochs: 12.85/34.37 m versus matching uniform/L2 12.78/34.50 m.
The reference report retains all subsets and per-window results. Comparing
these smaller supports against the full 50-epoch baseline would be misleading.

Elevation/Huber converges on all five executable windows and improves pooled
horizontal discrepancy, but worsens vertical discrepancy. Uniform/Huber shows
a modest all-computed improvement with two iteration limits. CN0 policies are
sensitive in window 0540 and worsen pooled vertical discrepancy substantially.
No policy establishes a sufficiently consistent improvement to replace the
default. Keep this completed family fixed rather than tune thresholds or solver
budgets from these reference results.

All 202 tests, Ruff and the prepared/synthetic CLI checks pass. Final fitting
uses content revision `7697f87`; reference aggregation/failure handling uses
`d99147e`. The initial runner failure is preserved in `run01`, including source
and stdout; it did not change the frozen six-policy configuration. Complete
outputs are `results/observation_quality/final`, `reference`, `research`,
`validation` and `plots` (PNG/PDF). `execution.json` and the evidence record bind
commands, inputs, sources and reports.

The broader development plan remains [frozen but paused](../../paused/development_validation/README.md)
for 46 additional windows. The [active priority](../../../docs/status.md#planned-steps-for-the-next-conversation)
is to diagnose fusion's contribution against matching GPS-only evidence on the
existing development support. Physical/reference and noise gates remain open;
no new threshold search or seed-only diagnostic is justified.

## CredibleDFGO literature comparison

[CredibleDFGO v2](https://arxiv.org/html/2605.06100v2), §§2.1, 2.4 and 3, uses UrbanNav TST (2021-05-17, 558 test epochs), multi-constellation pseudoranges, five-epoch batches and no inter-epoch factors. Table 3 reports horizontal mean/median/P95, not RMSE. TST values (m): elevation 10.82/7.58/36.76; GoGPS 7.73/5.40/20.02; CDFGO-ES 4.71/3.70/11.86. NLL/ES assess EN covariance credibility.

Our GPS/IMU estimator and 50 computed epochs from six selected development windows differ; ten selected epochs fail geometry. Matching recording/date alone does not establish identical epochs, preprocessing, reference-point handling or constellation support. Treat the published values as context, not a ranking. Our frozen policies give:

| Policy | Mean horizontal m | Median m | P95 m |
| --- | ---: | ---: | ---: |
| uniform_l2 | 19.59 | 15.47 | 58.72 |
| elevation_l2 | 16.45 | 11.08 | 49.94 |
| cn0_l2 | 19.55 | 10.08 | 70.04 |
| uniform_huber | 18.34 | 13.91 | 49.04 |
| elevation_huber | 16.25 | 11.65 | 47.86 |
| cn0_huber | 19.16 | 10.08 | 69.25 |

These values use `hypot(east,north)` from saved matched discrepancy rows. Iteration-limited cases remain included and flagged in the preceding table; no trajectory was recomputed. `results/observation_quality/paper-comparison.json` binds the source rows by SHA256 and records exact values/counts. A metric-only recomputation reproduces the existing pooled RMSE.

A future matched paper comparison would require exact epochs, admission/correction and reference-point conventions, plus an appropriate GNSS-only estimator. These requirements remain unmet. The completed compatibility audit is preserved in the [paused protocol](../../paused/development_validation/README.md); no further replication work is the current priority. Classical model names do not establish identical formulas or resolve our calibration gates.

[Current status](../../../docs/status.md#planned-steps-for-the-next-conversation) and [D22](../../../docs/decisions.md#d22--oct-20--diagnose-fusion-contribution-before-expansion) record the accepted change of direction: explain fusion's contribution using existing evidence before expanding coverage.
