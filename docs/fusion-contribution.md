# What the saved fusion adds

## Finding and scope

The existing diagnostic reports already contain a usable **system-level contrast** between per-epoch GPS C1C position/clock solutions and the uniform/L2 GPS/IMU graph. No new GPS-only fit is needed to describe that contrast. On the same 50 matched epochs out of 60 selected, fusion reduces pooled horizontal/vertical raw-reference RMSE from **71.45/166.14 m to 25.70/73.37 m**. Most of that reduction comes from window 0540. The system does not show a consistent vertical improvement across the other windows.

This is not a causal estimate of IMU benefit: fusion also adds first-state priors, AHRS-based attitude initialization, a GNSS-difference velocity prior, bias dynamics and cross-epoch constraints. The code-only comparator is the saved numerical initializer, not a native-quality-accepted RTKLIB solution or the staged code/Doppler/motion bootstrap. [D22](decisions.md#d22--oct-20--diagnose-fusion-contribution-before-expansion) keeps paper replication and broader execution paused.

## Paired saved results

All rows use the same per-window ENU frame, timestamps, interpolated raw-reference point and Q policy within the original report. Each executable window has ten paired epochs; all five original fused graphs are below the 30-iteration budget and have identical saved repeats. Both systems fail to supply an executable result for 0210; it stays in the selected denominator.

| Window | GPS-only H RMSE m | Fused H RMSE m | GPS-only V RMSE m | Fused V RMSE m |
| --- | ---: | ---: | ---: | ---: |
| 0100 | 14.47 | 14.61 | 37.05 | 38.43 |
| 0210 | failed | failed | failed | failed |
| 0540 | 150.14 | 23.43 | 349.74 | 105.63 |
| 0080 | 18.25 | 16.03 | 24.14 | 22.51 |
| 0300 | 3.50 | 4.46 | 35.55 | 39.86 |
| 0480 | 49.32 | 47.58 | 111.65 | 110.41 |
| All 50 paired epochs | 71.45 | 25.70 | 166.14 | 73.37 |
| 40 paired epochs excluding 0540 | 27.33 | 26.24 | 62.62 | 62.77 |

The last row is an influence diagnostic, not a replacement benchmark. The machine report retains every leave-one-window-out result as well as the full cohort. Horizontal mean/median/P95 for the full paired cohort are 33.05/18.40/71.42 m (code-only) versus 19.59/15.47/58.72 m (fused). Saved-row aggregation also reports vertical/3D statistics, signed vertical bias, quality counts, full-computed coverage and convergence-qualified support. No Q category or hard window is removed from the main result.

## Specific unresolved behavior: vertical motion

Saved trajectories show substantial changing height error, beyond a single constant position offset:

| Window | Original fused vertical error endpoint rate m/s | Recentered-prior rate m/s | Saved reference endpoint average Up m/s |
| --- | ---: | ---: | ---: |
| 0100 | -4.98 | -4.56 | 0.004 |
| 0540 | 6.45 | 1.80 | 0.009 |
| 0080 | -3.31 | -2.93 | -0.034 |
| 0300 | -3.41 | -2.59 | 0.003 |
| 0480 | -23.96 | -21.68 | -0.018 |

Rates are endpoint displacement divided by the nine-second span, not instantaneous reference velocities. Recentered values reuse the completed motion-sigma-1 prior experiment for interpretation; no scale or arm is newly chosen as a replacement. The other scales and their historical outcomes remain in the original evidence.

In 0480 the original fused Up velocity is -23.98 to -24.24 m/s, while its vertical error changes by approximately -215.64 m across the window. Its GNSS-difference seed Up velocity was -29.76 m/s. In the nearly stationary reference window 0300, fused Up velocity stays near -3.4 m/s. These are saved-state consistency clues, not a diagnosis of a particular sensor fault. Recentering the first priors reduces but does not eliminate these trends; the completed seed-only stopping rule still applies.

A fixed reference translation cannot explain a changing discrepancy on its own. Point assignment, time alignment, attitude/noise and local-model errors remain open, and no signed transform or reference correction is inferred from these rates. The next useful question is which terms in the declared objective support the persistent vertical motion.

## Compatibility and provenance

The audit checks the original plan and batch hashes against the completed control-comparison record, then checks bound summary/preparation/graph hashes. It requires the report's graph to equal that bound graph, its compact evaluation to equal the bound summary, its epoch rows to match the original selection, and recomputed RMSE to reproduce the stored values. It reads only the six selected diagnostic jobs, never reserved epoch artifacts, raw sensors or raw truth. Legacy reports retain their historical status; this audit does not retrospectively grant modern residual-replay certification.

The saved code initializer and graph share GPS C1C, the provider/correction family, uniform 100 m² variance and reference matching. Initialization refreshes elevation/admission during its iterations; the graph freezes admission at its starting states. Saved counts agree at all 50 executable epochs, but exact final initializer satellite IDs were not retained. Therefore equal counts do not prove identical final support. The numerical initializer uses its own 15-iteration/1 mm update rule; fusion uses LM with 30 iterations and 1e-8 error tolerances. Neither is native GNSS quality acceptance. Related C-model agreement and selector checks are already complete and need no repetition.

The staged bootstrap is separate: it uses Doppler and motion factors, so its better velocity estimates cannot be labelled a code-only baseline. The controlled warm-start study already shows that changing starts alone reproduces the original fused solution. These facts limit attribution without preventing the descriptive paired comparison above. Physical/reference/noise acceptance remains open under the [calibration contract](calibration-contract.md).

## Reproduce the metric audit only

From the repo root with the existing environment and original result trees available:

```sh
.venv/bin/python experiments/fusion_contribution/audit.py \
  --workflow /absolute/path/to/results/medium_workflow_01 \
  --control results/fusion_seed_comparison/final \
  --output results/fusion_contribution/new-audit.json
```

The output must be fresh and outside the input trees. This command aggregates saved rows; it does not run optimization or load raw truth. The completed command wrote `results/fusion_contribution/final-audit.json`. `audit.json` preserves the initial metric audit, and `supplement.json` plus `supplement-command.py` bind the saved prior-arm/reference endpoint diagnostics. Validation logs and exact command/source/artifact hashes are retained locally and in `records.fusion-contribution-audit` in [evidence JSON](../notes/evidence.json).

Five focused tests cover paired/full coverage, empty support, duplicate/nonfinite epochs, unmatched reference errors, failed-window retention, bound-graph tampering and report/epoch mismatch. They pass, and Ruff passes. The real saved-artifact CLI ran successfully. No new fit, raw-data processing, reference scoring, reserved evaluation or historical workflow ran.

## Next bounded task

Inspect the **objective's vertical constraint balance** on existing 0300 (near-stationary reference) and 0480 (largest persistent vertical drift), retaining both windows. First use saved original and already-recentered graphs/preparations; if residual terms are absent, implement a read-only factor replay at those saved states. Report whitened residual/cost contributions and vertical sensitivities for code, first pose/velocity/bias priors, preintegration and bias walk, with input/model/admission bindings and finite-difference checks. Reproduce saved total costs before interpreting a decomposition; stop on replay mismatch rather than refitting.

This is a declared diagnostic replay, not a new seed or noise sensitivity search. It should determine whether persistent vertical motion is explained by the current model's information balance or exposes an implementation/convention mismatch. Any new ablation fit requires a separate bounded protocol after that result. No new GPS-only estimator or 46-window execution is needed for the present finding.
