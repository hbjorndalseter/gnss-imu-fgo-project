# Current execution state

## At a glance

*Plain-language summary; keep it under 150 words and update it with every status change.*

- **Goal:** test whether adapting each satellite's measurement uncertainty improves tightly coupled GNSS/IMU positioning and gives trustworthy uncertainty, for low-cost hardware.
- **Where we are:** step 1 of 5 in the [comparison sequence](project-overview.md#comparison-sequence), the baseline (Stage B). No adaptive-weighting work has started.
- **Reference check (criterion 2): met.** Our own all-constellation RTKLIB run reproduces the published GNSS-only result (17.4 m vs 16.7 m horizontal RMSE, same availability). Data handling is sound.
- **Main finding:** GNSS-only accuracy roughly halves when going from GPS (36.9 m) to all constellations (17.4 m), and the large positive height bias seen in our fused baseline is already present in plain WLS.
- **Exit criterion (D28):** full-sequence tightly coupled horizontal RMSE ≤ 10 m, better than our RTKLIB on the same epochs. See the [sprint](sprints/01-baseline-readiness.md#exit-criterion-user-agreed-21-oct-2026-d28).
- **Next:** first full-sequence run of our own fused graph, then add BeiDou. Primary receiver: ordinary F9P ([D30](decisions.md#d30--oct-21--receiver-and-next-steps-for-the-full-sequence-baseline)).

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

**Done (21 Oct):** exit criterion 2, see [results log](../notes/results.md) and [experiment](../experiments/rtklib_reference/README.md).

**Next tasks (D30), on the ordinary F9P (`ublox.f9p.obs`):**

1. Adapt `baseline.py` into a full-sequence runner and score our tightly coupled graph (GPS+Galileo, Doppler, IMU) on the whole drive, including bridging its 2-minute GNSS gap with the IMU,, against RTKLIB on the same epochs.
2. Add BeiDou code factors with their own receiver-clock offset, following the Galileo pattern, and rerun. GLONASS after that if still needed.

The user's local results move is pending: run the command in the cleanup PR to move existing result folders into `results/legacy_windowed/`.
