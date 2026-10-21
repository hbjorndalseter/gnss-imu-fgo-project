# Sprint 01 — trustworthy baseline

[Status](../status.md) records progress; this file defines acceptance. Engineering checks are implemented, but the real-data baseline gate remains open. No adaptive tuning in this sprint.

## Exit criterion (user-agreed 21 Oct 2026, D28)

Recorded as [D28](../decisions.md#d28--oct-21--numeric-baseline-exit-criterion-on-the-full-sequence). Stage B passes when all three hold:

1. **Continuous evaluation.** Score one continuous stretch of UrbanNav HK-Medium-Urban-1, preferably the full sequence, and report availability. Scattered short windows are no longer an acceptance basis.
2. **Independent GNSS-only sanity check.** An RTKLIB single-point (WLS) solution on our own data, using every constellation the receiver tracks, lands near the published 16.67 m RMSE. This checks our data handling before the factor graph is judged.
3. **Pass threshold.** Our tightly coupled GNSS/IMU solution reaches horizontal RMSE ≤ 10 m and beats our own RTKLIB solution on the same epochs. Vertical error is always reported alongside.

### Published reference values

Source: L.-T. Hsu et al., "Hong Kong UrbanNav: An Open-Source Multisensory Dataset for Benchmarking Urban Navigation Algorithms", *NAVIGATION* 70(4), 2023, [navi.602](https://navi.ion.org/content/70/4/navi.602) ([full PDF](https://navi.ion.org/content/navi/70/4/navi.602.full.pdf)). Scenario "Middle-Class Urban", receiver u-blox F9P:

| Table | Method | Availability | RMSE | Mean | STD | Max |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 4 | WLS (RTKLIB), GNSS-only | 83.61% | 16.67 m | 10.86 m | 12.65 m | 75.59 m |
| 6 | FGO pseudorange/Doppler (GraphGNSSLib), GNSS-only | 99.74% | 7.997 m | 6.34 m | 4.86 m | 35.21 m |

Caveats: the paper does not state whether errors are 2D or 3D, uses all constellations the receiver tracks, and may use a different F9P unit from our splitter/geodetic-antenna receiver ([issue 11](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/11)). Criterion 2 is therefore our own like-for-like comparison, not reliance on the paper alone.

| Gate | Required acceptance | Current evidence / remaining work |
| --- | --- | --- |
| Foundation | Traceable comparison of adapting a full system, assembling components and building the pipeline; explicit choice/authority and per-satellite variance/loss/marginal access | Assessment and user-authorized component implementation recorded in [decisions](../decisions.md) / [evidence](../../notes/evidence.md#implementation-choice). No wholesale dependency/stack adoption implied |
| Reproducibility | Locked setup; solver/marginal smoke check; input hashes, counts, cadence, coverage and time scales; explicit missing/unrun checks | [Testing](../testing.md) reproduces engineering checks. Raw files/external sources are not bundled. Navigation-header coverage alone is insufficient |
| Calibration and segment | Confirm receiver/antenna, signed transforms, truth point/datum/quality, axes/units, gravity/noise and timing/latency. Freeze exact GPS interval, exclusions, matching, initialization, uncertainty/sensitivity and held-out policy in versioned inputs | [Contract](../calibration-contract.md) retains unresolved physical/noise/reference gates. Slicing and supplied-seed policy do not resolve them. Material uncertainty must be resolved or impact bounded before trusting real fusion |
| GNSS path | Compare satellite states/clocks, corrections, residuals and epoch solutions to a declared independent reference with predeclared tolerances and explicit rejection/convergence | Two-segment C agreement and full-recording provider diagnostics recorded. Shared RTKLIB ancestry limits physical-independence claims |
| Short fused baseline | Explicit state/factor/prior/clock/bias/preintegration models; synthetic and stationary checks followed by frozen real segment | Synthetic graph/preparation pass. Frozen real diagnostic runner and raw-reference interpolation/metrics are implemented; calibration/physical point correction and scientific suitability acceptance remain open |
| Real acceptance | Repeatable finite trajectory, residuals, position covariance/frame, convergence, aligned error plots, common-epoch errors, full-run coverage/failures and runtime; qualified uncertainty interpretation | Not scientifically accepted. Repeatable real diagnostic output exists under disclosed assumptions; extend to full Medium only after short segment acceptance; compare like reference points and account for reference uncertainty |

Keep raw/reference files immutable. Store full outputs outside Git in the agreed artifact location, with commands, code/config/input revisions, limitations and artifact checksums in [compact evidence](../../notes/README.md). Existing baseline/comparison repeats are complete; do not rerun historical batches merely for handoff. [D21](../decisions.md#d21--oct-20--repository-informed-engineering-baselines) explicitly authorized the completed bounded classical engineering comparison without scientific acceptance. The broader plan is frozen but execution is paused under [D22](../decisions.md#d22--oct-20--diagnose-fusion-contribution-before-expansion). The [active task](../status.md#planned-steps-for-the-next-conversation) diagnoses fusion contribution from saved evidence before additional computation. Adaptive/learned weighting and scientific acceptance remain gated; changing acceptance requires an explicit decision rather than silently weakening criteria.
