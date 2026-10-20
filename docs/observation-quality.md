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

The [policy](../config/observation_quality.json) was written before new fitting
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
`records.observation-quality-baselines` in [evidence](../notes/evidence.json).
