# Current execution state

## At a glance

*Plain-language summary; keep it under 150 words and update it with every status change.*

- **Goal:** test whether adapting each satellite's measurement uncertainty improves tightly coupled GNSS/IMU positioning and gives trustworthy uncertainty, for low-cost hardware.
- **Where we are:** Stage B has passed and the baseline is frozen ([D32](decisions.md#d32--oct-21--stage-b-gono-go-after-three-prs)). Stage C has started ([sprint 02](sprints/02-weighting-comparison.md)): the literature check found the research gap open but narrow and contested; the uncertainty-credibility metric and thresholds are proposed ([D35](decisions.md#d35--oct-22--check-3-credibility-metric-and-thresholds)) and await the user's decision. No weighting run yet.
- **Reference check (criterion 2): met.** Our RTKLIB reproduces the published GNSS-only result (17.4 vs 16.7 m horizontal RMSE).
- **Frozen baseline (criterion 3, amended): met.** GPS+Galileo+BeiDou code and Doppler, dataset lever arm and IMU noise. 13.5 m horizontal RMSE at GNSS epochs vs 17.4 m for RTKLIB (paired interval excludes zero); 18.0 m over the full drive because the 2-minute IMU-only gap is 32 m.
- **Known weak points:** height bias (+38 m, also in plain WLS); the IMU-only gap is fragile; no GLONASS.

Updated 22 October 2026. The repository was cleaned of windowed-era experiments ([D29](decisions.md#d29--oct-21--legacy-cleanup-for-full-sequence-work), [plan](legacy-cleanup-plan.md)). The complete pre-cleanup state is commit `5be4a71` on main, also kept as branch `claude/legacy-windowed-v1`.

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

**Done (21 Oct):** D32 accepted (option B); Galileo/BeiDou Doppler and the dataset lever arm added; baseline frozen; see [results log](../notes/results.md).

**Done (22 Oct):** Stage C check 5, the bounded literature check: gap open but narrow and contested, see [results log](../notes/results.md#2026-10-22--stage-c-check-5-bounded-literature-check-gap-open-but-narrow-and-contested).

**Done (22 Oct):** same-sequence comparison with Cioacă et al. 2026: no duplication of our question; their 4.7 m is scored on SPP-valid epochs only, where our baseline gives 4.6–9.2 m; their lower 3D error is a lead on our height bias ([experiment](../experiments/cioaca_comparison/README.md)).

**Waiting for the user:** accept or amend the check 3 credibility metric and thresholds ([D35](decisions.md#d35--oct-22--check-3-credibility-metric-and-thresholds), [sprint 02](sprints/02-weighting-comparison.md#credibility-metric-and-thresholds-check-3-proposed-22-oct-2026-d35)). The frozen baseline's covariances stay unscored until then.

**Next task (after D35 is decided):** implement the credibility scorer with synthetic tests and score the frozen baseline once; then check 1, classical goGPS-style weighting on the frozen baseline ([order of work](sprints/02-weighting-comparison.md#order-of-work)).

**Running full-sequence jobs in a cloud session.** Connect `~/Programmering/gnss-imu-fgo-project` (raw data, results) and `~/Programmering/RTKLIB-py` (pinned component) to the conversation; stage the four raw inputs and pass `--raw`/`--component`. One frozen-baseline run takes about 45 minutes on the 2-core cloud machine; run cases one at a time (background jobs stop after 2 hours). Write outputs back to `results/full_sequence/` in the user's checkout. The all-constellation RTKLIB reference is `results/full_sequence/rtklib_reference/no_chi2/f9p_all.pos`.
