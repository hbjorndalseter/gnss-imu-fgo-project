# Sprint 01 — trustworthy baseline

[Status](../status.md) records progress; this file defines acceptance. Engineering checks are implemented, but the real-data baseline gate remains open. No adaptive tuning in this sprint.

## Exit criterion (user-agreed 21 Oct 2026, D28)

Recorded as [D28](../decisions.md#d28--oct-21--numeric-baseline-exit-criterion-on-the-full-sequence). Stage B passes when all three hold:

1. **Continuous evaluation.** Score one continuous stretch of UrbanNav HK-Medium-Urban-1, preferably the full sequence, and report availability. Scattered short windows are no longer an acceptance basis.
2. **Independent GNSS-only sanity check.** An RTKLIB single-point (WLS) solution on our own data, using every constellation the receiver tracks, lands near the published 16.67 m RMSE. This checks our data handling before the factor graph is judged.
3. **Pass threshold (amended by [D32](../decisions.md#d32--oct-21--stage-b-gono-go-after-three-prs), 21 Oct 2026).** Our tightly coupled GNSS/IMU solution (a) beats our own RTKLIB solution on the same epochs in a paired moving-block bootstrap, and (b) is comparable to the published least-squares tightly coupled FGO on UrbanNav (13.8 m RMSE on the deep-urban scene, [Ahmadi et al. 2025](https://arxiv.org/html/2511.23017v1), Table I). Vertical error is always reported alongside. The original ≤ 10 m horizontal RMSE threshold is kept as a reported reference and a Stage C target, not a gate on the constant-variance baseline: it came from a GNSS-only factor graph that already includes weighting and multi-system Doppler, and it lies inside our 95% interval. Before freezing, the baseline adds Galileo/BeiDou Doppler and the dataset's front-antenna lever arm.

### Published reference values

Source: L.-T. Hsu et al., "Hong Kong UrbanNav: An Open-Source Multisensory Dataset for Benchmarking Urban Navigation Algorithms", *NAVIGATION* 70(4), 2023, [navi.602](https://navi.ion.org/content/70/4/navi.602) ([full PDF](https://navi.ion.org/content/navi/70/4/navi.602.full.pdf)). Scenario "Middle-Class Urban", receiver u-blox F9P:

| Table | Method | Availability | RMSE | Mean | STD | Max |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 4 | WLS (RTKLIB), GNSS-only | 83.61% | 16.67 m | 10.86 m | 12.65 m | 75.59 m |
| 6 | FGO pseudorange/Doppler (GraphGNSSLib), GNSS-only | 99.74% | 7.997 m | 6.34 m | 4.86 m | 35.21 m |

**Criterion 3 status: met as amended (21 Oct 2026, frozen baseline).** 13.49 m horizontal RMSE at the 656 GNSS epochs against 17.38 m for our RTKLIB; paired 95% interval for the difference [−6.8, −1.1] m (30 s blocks) and [−7.3, −0.4] m (60 s); comparable to the published 13.8 m. Full sequence 18.0 m, of which the 130 s IMU-only gap is 32.3 m. See [the experiment](../../experiments/full_sequence_baseline/README.md#frozen-stage-b-baseline-d32-21-oct-2026). **Stage B passes; the baseline is frozen.**

**Criterion 2 status: met (21 Oct 2026).** All-constellation RTKLIB on the ordinary F9P file, with the chi-square rejection disabled to match the paper's availability, gives 83.5% availability and 17.39 m horizontal RMSE; our 3D RMSE is 65.6 m, so the paper's errors are horizontal. See [the experiment](../../experiments/rtklib_reference/README.md).

Original caveats: the paper does not state whether errors are 2D or 3D, uses all constellations the receiver tracks, and may use a different F9P unit from our splitter/geodetic-antenna receiver ([issue 11](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/11)). Criterion 2 is therefore our own like-for-like comparison, not reliance on the paper alone.

| Gate | Required acceptance | Current evidence / remaining work |
| --- | --- | --- |
| Foundation | Traceable comparison of adapting a full system, assembling components and building the pipeline; explicit choice/authority and per-satellite variance/loss/marginal access | Assessment and user-authorized component implementation recorded in [decisions](../decisions.md) / [evidence](../../notes/evidence.md#implementation-choice). No wholesale dependency/stack adoption implied |
| Reproducibility | Locked setup; solver/marginal smoke check; input hashes, counts, cadence, coverage and time scales; explicit missing/unrun checks | [Testing](../testing.md) reproduces engineering checks. Raw files/external sources are not bundled. Navigation-header coverage alone is insufficient |
| Calibration and segment | Confirm receiver/antenna, signed transforms, truth point/datum/quality, axes/units, gravity/noise and timing/latency. Freeze exact GPS interval, exclusions, matching, initialization, uncertainty/sensitivity and held-out policy in versioned inputs | [Contract](../calibration-contract.md) retains unresolved physical/noise/reference gates. Slicing and supplied-seed policy do not resolve them. Material uncertainty must be resolved or impact bounded before trusting real fusion |
| GNSS path | Compare satellite states/clocks, corrections, residuals and epoch solutions to a declared independent reference with predeclared tolerances and explicit rejection/convergence | Two-segment C agreement and full-recording provider diagnostics recorded. Shared RTKLIB ancestry limits physical-independence claims |
| Short fused baseline | Explicit state/factor/prior/clock/bias/preintegration models; synthetic and stationary checks followed by frozen real segment | Synthetic graph/preparation pass. Frozen real diagnostic runner and raw-reference interpolation/metrics are implemented; calibration/physical point correction and scientific suitability acceptance remain open |
| Real acceptance | Repeatable finite trajectory, residuals, position covariance/frame, convergence, aligned error plots, common-epoch errors, full-run coverage/failures and runtime; qualified uncertainty interpretation | Not scientifically accepted. Repeatable real diagnostic output exists under disclosed assumptions; extend to full Medium only after short segment acceptance; compare like reference points and account for reference uncertainty |

Keep raw/reference files immutable. Store full outputs outside Git under `results/full_sequence/`, and log commands, tested commit, inputs, limitations and output locations in [notes/results.md](../../notes/results.md). Windowed-era runs (D21–D27) are historical evidence, not acceptance. Changing the exit criterion requires an explicit user decision rather than silently weakening it.
