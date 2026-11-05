# Current execution state

## At a glance

*Plain-language summary; keep it under 150 words and update it with every status change.*

- **Goal:** test whether adapting each satellite's measurement uncertainty improves tightly coupled GNSS/IMU positioning and gives trustworthy uncertainty, for low-cost hardware.
- **Where we are:** Stage B passed; baseline frozen ([D32](decisions.md#d32--oct-21--stage-b-gono-go-after-three-prs)). Stage C ([sprint 02](sprints/02-weighting-comparison.md)): research gap open but narrow; credibility test accepted ([D35](decisions.md#d35--oct-22--check-3-credibility-metric-and-thresholds)). Baseline uncertainty is about 10× too small; classical and robust weighting reach 6.5–8.7 m but stay overconfident. The adaptive method (step 4) failed: worse accuracy, no credibility gain. Probe A (sandwich covariance): as credible as the best scaled model at the best accuracy, not calibrated; diagnostic F: residuals are not blind per satellite, a near-uniform 1.8× shortfall remains. Next step: user decision.
- **Reference check (criterion 2): met.** Our RTKLIB reproduces the published GNSS-only result (17.4 vs 16.7 m horizontal RMSE).
- **Frozen baseline (criterion 3, amended): met.** GPS+Galileo+BeiDou code and Doppler: 13.5 m at GNSS epochs vs 17.4 m for RTKLIB (paired interval excludes zero); 18.0 m over the full drive, since the 2-minute IMU-only gap is 32 m.
- **Weak points:** height bias (+38 m, also in plain WLS); fragile IMU-only gap; no GLONASS.

Updated 4 November 2026. Windowed-era code and experiments are at commit `5be4a71` (branch `claude/legacy-windowed-v1`, D29); the repo is kept slim (D36).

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

**Done (22 Oct):** D35 accepted (option B, IMU point primary, 0.6 m allowance); credibility scorer implemented with synthetic tests (`evaluation/credibility.py`).

**Done (22 Oct):** frozen baseline scored: overconfident by about 10× (95% coverage 0.16, median predicted sigma 1.3 m against 13.8 m RMSE), T1 fail ([results](../notes/results.md)).

**Done (22 Oct):** check 1 and comparison step 2, run by the user: goGPS 8.67 m, C/N0 8.16 m, elevation 10.41 m against 13.49 m; NLL halved (57.9 → 21.9 for goGPS) but all still overconfident (T1 fail). gogps was below its D34 range and was investigated: no fault ([results](../notes/results.md)). Check 1 not failed.

**Done (22 Oct):** D37 accepted: truth-free residual scaling as a standard variant, with a documented trigger for the iterated version.

**Done (22 Oct):** residual scaling on the four runs: classical NLL gain is mostly a scale effect; nothing reaches T1 ([results](../notes/results.md)). D37 amended by the user: the iterated version is not run for the classical models; it runs only if the adaptive method's T2 result differs between raw and scaled scoring.

**Done (22 Oct):** comparison step 3, run by the user: robust losses reach 6.48 m (goGPS + Cauchy) at the GNSS epochs, better than all declared expectations (investigated, no fault), but the IMU-only gap worsens to 48–81 m, so the full drive is worse than goGPS alone (20.7–33.7 against 15.1 m). Nothing reaches T1. Comparators for step 4: goGPS + Cauchy (raw) and uniform + Cauchy (scaled) ([results](../notes/results.md)).

**Done (22 Oct):** D38: the 130 s gap is a receiver malfunction (other receivers tracked 21–31 satellites through it; the maintainers agree); excluded from comparison metrics, still reported as a labelled outage diagnostic. The non-holonomic-constraint experiment is not scheduled.

**Done (4 Nov):** D39 accepted: the step 4 method (residual-history reliability `m` and bias-corrected AR(1) correlation inflation `f` on top of goGPS + Cauchy), its parameters, four cases and expectations, all declared before any run.

**Done (4 Nov):** step 4 implemented (PR #67, merged) and run by the user: **negative result**. Accuracy worse in every case (9.5–23.8 m against 6.48 m), credibility not improved (coverage 0.27–0.29); T1–T3 fail; the null map proves the pipeline exact ([results](../notes/results.md)). How to read it is the user's decision, pending. Review, the user's critique of the design and the open questions: [outcome and open questions](../experiments/stage_c_adaptive/outcome-and-open-questions.md).

**Done (4 Nov):** options after step 4 reviewed with the user; direction chosen: probe A (sandwich covariance on the unchanged goGPS + Cauchy estimate), then diagnostic F (residual blindness), both exploratory (D40, specification proposed; [experiment](../experiments/stage_c_sandwich/README.md); decision note in the user's Drive).

**Done (5 Nov):** D40 specification accepted by the user; theory documented with sources ([method](../experiments/stage_c_sandwich/method.md)); four amendments before any run (lag rule L = 63, sensitivity L = 30, corrected proxy, lower expectations; [README section 6](../experiments/stage_c_sandwich/README.md#6-amendments-before-any-run-5-nov-2026)), awaiting acceptance. Probe A implemented and tested (8 new tests plus an integration test; identity with the GTSAM marginals at full size 2e-14); not run on the real data.

**Done (5 Nov):** amendments 1–4 accepted; first run by the user stopped at the identity check (gap epochs 4.6e-6 against 1e-6; GNSS epochs 8.1e-8; estimate reproduced exactly); nothing scored. Amendment 5 user-accepted (tolerance at the scored GNSS epochs, gap reported); runner reuses the re-solve.

**Done (5 Nov):** probe A run by the user: `sandwich_track` (L = 63) cov95 0.61, NLL 6.40 against 14.2 for goGPS + Cauchy (T2 met) and 7.9 for scaled uniform + Cauchy (T2 not met); T1 fails; accuracy unchanged (6.48 m). `sandwich_epoch` is uninformative by design (per-epoch states cancel the aggregated scores). Reading proposed: "A helps but falls short" ([results](../notes/results.md)).

**Done (5 Nov):** diagnostic F implemented (`evaluation/blindness.py`, 8 tests; implementation choices and an expectation declared in the [experiment README, section 3](../experiments/stage_c_sandwich/README.md#3-diagnostic-f-residual-blindness-accepted-with-d40-truth-labelled-diagnostic-only)); truth-free reconstruction check on the real data: post-fit residuals reproduced to 1.5e-8 m. Not run with truth.

**Done (5 Nov):** diagnostic F run by the user: per-satellite residual blindness **not supported** (RMS ratio 0.83, post-fit memory 49 s vs true 34 s); the sandwich still needs a near-uniform 1.8× in sigma (canyon 1.9, open 1.8), against 5.0/2.5 for the model covariance ([results](../notes/results.md)). Reading proposed, not user-accepted.

**Next task:** the user decides how Stage C continues, now that both D40 probes are in (options in conversation, 5 Nov). Report writing starts 11 Nov.

**Running full-sequence jobs in a cloud session.** Stage the four raw inputs and pass `--raw`/`--component`. One frozen-baseline run takes about 45 minutes on the 2-core cloud machine; run cases one at a time (background jobs stop after 2 hours). Write outputs back to `results/full_sequence/` in the user's checkout. The all-constellation RTKLIB reference is `results/full_sequence/rtklib_reference/no_chi2/f9p_all.pos`.
