# Current execution state

## At a glance

*Plain-language summary; keep it under 150 words and update it with every status change.*

- **Goal:** test whether adapting each satellite's measurement uncertainty improves tightly coupled GNSS/IMU positioning and gives trustworthy uncertainty, for low-cost hardware.
- **Where we are:** step 1 of 5 in the [comparison sequence](project-overview.md#comparison-sequence), the baseline (Stage B). No adaptive-weighting work has started.
- **Reference check (criterion 2): met.** Our all-constellation RTKLIB run reproduces the published GNSS-only result (17.4 m vs 16.7 m horizontal RMSE).
- **Fused baseline (criterion 3): 16.4 m horizontal RMSE over the full drive, 14.6 m at GNSS epochs; target ≤ 10 m.** With GPS+Galileo+BeiDou it beats our all-constellation RTKLIB on the same epochs (14.6 vs 17.4 m). Remaining error is systematic GNSS error in deep street canyons and a large upward height bias, also present in plain WLS.
- **IMU noise (D31, accepted):** UrbanNav dataset calibration values.
- **Go/no-go (D32, awaiting the user):** three PRs have left the Stage B gate open. Recommendation: accept the baseline with stated limits and start Stage C (robust and adaptive weighting).

Updated 21 October 2026. The repository was cleaned of windowed-era experiments ([D29](decisions.md#d29--oct-21--legacy-cleanup-for-full-sequence-work), [plan](legacy-cleanup-plan.md)). The complete pre-cleanup state is commit `5be4a71` on main, also kept as branch `claude/legacy-windowed-v1`.

## Resume here

Read `AGENTS.md`, this file, the [sprint](sprints/01-baseline-readiness.md) and the [architecture](architecture.md). Physical, noise and reference conventions are in the [calibration contract](calibration-contract.md); its open items are carried as stated limitations.

Raw data and all saved results live in the user's checkout, `~/Programmering/gnss-imu-fgo-project`. Raw inputs are under `data/UrbanNav/HK-Medium-Urban-1/raw`. Results from the windowed era are in `results/legacy_windowed/`; new runs go to `results/full_sequence/`. Results are ignored by Git, so a fresh clone does not contain them. Agents in cloud sessions need the user to connect that folder.

## What carries over from the windowed era

These findings are established and need not be repeated. Exact provenance is in the frozen [evidence log](../notes/evidence.md).

- The GPS code model agrees with an independent pinned C RTKLIB implementation to within 1.17e-8 m on residuals.
- The factor graph and IMU preintegration pass synthetic correctness checks; numerical convergence is not physical accuracy.
- GPS-only geometry in the windows was weak: often four or five satellites per epoch, with formal vertical uncertainty of tens of metres.
- Elevation/C/N0 weighting with L2 or Huber loss gave mixed results on the windows; no default was chosen. Stage C repeats this on the full sequence.
- Adding direct Doppler factors and Galileo E1 codes improved the windowed errors but did not remove the large vertical error.
- The GNSS provider supports GPS C1C and Galileo E1; BeiDou B1I is added in-repo (21 Oct). GLONASS is not implemented.

## Planned steps for the next conversation

**Done (21 Oct):** exit criterion 2, see [results log](../notes/results.md) and [experiment](../experiments/rtklib_reference/README.md).

**Done (21 Oct):** first full-sequence fused run with three IMU noise cases, see [results log](../notes/results.md) and [experiment](../experiments/full_sequence_baseline/README.md).

**Done (21 Oct):** BeiDou B1I added and verified against C RTKLIB; default config now GPS+Galileo+BeiDou with dataset IMU noise (D31).

**Next task:** none started. Waiting for the user's go/no-go decision (D32): continue Stage B (GLONASS, multi-system Doppler, lever arm), accept the baseline and start Stage C, or change approach.

The user's local results move is pending: run the command in the cleanup PR to move existing result folders into `results/legacy_windowed/`.
