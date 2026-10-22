# Current execution state

## At a glance

*Plain-language summary; keep it under 150 words and update it with every status change.*

- **Goal:** test whether adapting each satellite's measurement uncertainty improves tightly coupled GNSS/IMU positioning and gives trustworthy uncertainty, for low-cost hardware.
- **Where we are:** Stage B has passed and the baseline is frozen ([D32](decisions.md#d32--oct-21--stage-b-gono-go-after-three-prs)). Stage C has started ([sprint 02](sprints/02-weighting-comparison.md)): the literature check found the research gap open but narrow and contested; the uncertainty-credibility metric and thresholds are proposed ([D35](decisions.md#d35--oct-22--check-3-credibility-metric-and-thresholds)) and await the user's decision. No weighting run yet.
- **Reference check (criterion 2): met.** Our RTKLIB reproduces the published GNSS-only result (17.4 vs 16.7 m horizontal RMSE).
- **Frozen baseline (criterion 3, amended): met.** GPS+Galileo+BeiDou code and Doppler, dataset lever arm and IMU noise. 13.5 m horizontal RMSE at GNSS epochs vs 17.4 m for RTKLIB (paired interval excludes zero); 18.0 m over the full drive because the 2-minute IMU-only gap is 32 m.
- **Known weak points:** height bias (+38 m, also in plain WLS); the IMU-only gap is fragile; no GLONASS.

Updated 22 October 2026. Windowed-era code and experiments are at commit `5be4a71` (branch `claude/legacy-windowed-v1`, D29); the repo is kept slim (D36).

## Resume here

Read `AGENTS.md`, this file, [sprint 02](sprints/02-weighting-comparison.md) and the [architecture](architecture.md). Physical, noise and reference conventions and their open items are in the [calibration contract](calibration-contract.md).

Raw data and all saved results live in the user's checkout, `~/Programmering/gnss-imu-fgo-project`: raw inputs under `data/UrbanNav/HK-Medium-Urban-1/raw`, new runs under `results/full_sequence/`, windowed-era runs under `results/legacy_windowed/`. Results are not in Git. Cloud sessions need the user to connect that folder and `~/Programmering/RTKLIB-py` (pinned component).

## What carries over from the windowed era

Established; need not be repeated ([evidence log at 1f25d85](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/notes/evidence.md)).

- The GPS code model agrees with an independent pinned C RTKLIB implementation to within 1.17e-8 m on residuals.
- The factor graph and IMU preintegration pass synthetic correctness checks; convergence is not physical accuracy.
- Elevation/C/N0 weighting with L2 or Huber gave mixed results on the short windows; Stage C repeats this on the full sequence.
- GLONASS is not implemented.

## Planned steps for the next conversation

**Done (21 Oct):** Stage B: RTKLIB reference (criterion 2), full-sequence runner, BeiDou, D32 freeze. Details in the [results log](../notes/results.md).

**Done (22 Oct):** Stage C check 5 (literature: gap open but narrow, [results](../notes/results.md#2026-10-22--stage-c-check-5-bounded-literature-check-gap-open-but-narrow-and-contested)); same-sequence comparison with Cioacă et al. 2026 ([experiment](../experiments/cioaca_comparison/README.md)); first repo-slimming pass (D36).

**Waiting for the user:** accept or amend the check 3 credibility metric and thresholds ([D35](decisions.md#d35--oct-22--check-3-credibility-metric-and-thresholds), [sprint 02](sprints/02-weighting-comparison.md#credibility-metric-and-thresholds-check-3-proposed-22-oct-2026-d35); decision note in the user's Google Drive). The frozen baseline's covariances stay unscored until then.

**Done (22 Oct):** two details from another agent's code check: bootstrap blocks no longer cross the receiver gap (D32 test unchanged within 0.1 m) and velocity seeding is documented ([results](../notes/results.md)). The rest of that code check is still to be shared.

**Next task (after D35):** implement the credibility scorer with synthetic tests and score the frozen baseline once; then check 1, classical goGPS-style weighting ([order of work](sprints/02-weighting-comparison.md#order-of-work)).

**Running full-sequence jobs in a cloud session.** Stage the four raw inputs and pass `--raw`/`--component`. One frozen-baseline run takes about 45 minutes on the 2-core cloud machine; run cases one at a time (background jobs stop after 2 hours). Write outputs back to `results/full_sequence/` in the user's checkout. The all-constellation RTKLIB reference is `results/full_sequence/rtklib_reference/no_chi2/f9p_all.pos`.
