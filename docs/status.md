# Current execution state

## At a glance

*Plain-language summary; keep it under 150 words and update it with every status change.*

- **Goal:** test whether adapting each satellite's measurement uncertainty improves tightly coupled GNSS/IMU positioning and gives trustworthy uncertainty, for low-cost hardware.
- **Where we are:** step 1 of 5 in the [comparison sequence](project-overview.md#comparison-sequence), the baseline (Stage B). No adaptive-weighting work has started.
- **Baseline quality:** on six 10-epoch windows (legacy evaluation) the GPS+Galileo fused result was about 17 m horizontal and 62 m vertical RMSE. The official UrbanNav paper reports 16.7 m RMSE for GNSS-only WLS and 8.0 m for GNSS-only FGO on the same receiver and scene, using all constellations.
- **Exit criterion (D28):** full-sequence evaluation; all-constellation RTKLIB sanity check near 16.7 m; tightly coupled horizontal RMSE ≤ 10 m. See the [sprint](sprints/01-baseline-readiness.md#exit-criterion-user-agreed-21-oct-2026-d28).
- **Next:** test whether using all constellations explains most of the gap.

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
- The GNSS provider supports GPS C1C and Galileo E1 only. GLONASS and BeiDou are not implemented.

## Planned steps for the next conversation

**One next task (D28):** run an all-constellation RTKLIB single-point solution on the full Medium sequence and score it with `evaluation/rtklib_reference.py` (exit criterion 2). Expect a result near the published 16.67 m RMSE; a large difference points to a data-handling problem to fix first. Then estimate how much of the fused-baseline gap all constellations explain, which requires GLONASS/BeiDou support in our graph. Script-first; record commands and results in [results log](../notes/results.md).

The user's local results move is pending: run the command in the cleanup PR to move existing result folders into `results/legacy_windowed/`.
