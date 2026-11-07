# Stage C step 4: adaptive per-satellite reliability (implementation spec, D39)

> **Historical (4 Nov 2026), negative result (D39).** Kept as separate historical evidence; not the adaptive model of sprint 03. Current work: [status](../../docs/status.md).

**Goal:** set each satellite's pseudorange variance from its own recent residual history, truth-free, in two parts: a reliability factor `m` (how large its errors currently are) and a correlation factor `f` (how long they persist), and test whether this makes the uncertainty credible (D35) without losing accuracy. **Step:** 4, adaptive reliability; D33 checks 2 and 3.

**Status:** specified and user-accepted on 4 Nov 2026 (D39), amended before any run ([section 8](#8-amendments-before-any-run-4-nov-2026)), implemented and **run on 4 Nov 2026: negative result** ([results](../../notes/results.md); [outcome and open questions](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/939b71ab1d8c4b7c9f862f8700398ab19bb7d55f/experiments/stage_c_adaptive/outcome-and-open-questions.md) (retired by D55; its open task was settled by D40–D42)). This file is the complete specification for the implementing agent: follow it exactly; any deviation needs the user's decision first. Design rationale and the user's review: decision note "Stage C step 4: adaptive per-satellite reliability design" (user's Google Drive).

## 1. Starting point and inputs

- **Pass 0 = the existing comparator run** `results/full_sequence/stage_c_robust/gogps_cauchy/` (goGPS model scaled to the 10 m baseline, Cauchy loss k = 2.3849; `main` at `61c97e9`). Do not rerun it. Its `graph.json` holds per epoch `code_residuals_m` (satellite → post-fit residual, m) and top-level `code_variances_m2` (one map satellite → variance per epoch, the goGPS prior actually used).
- **Prior variance** `v0[s,t]` = the pass-0 `code_variances_m2[t][s]`, used unchanged in every pass.
- Everything else is the frozen D32 graph (`config/medium_full_sequence.yaml`): receiver, constellations, Doppler (L2, 1 m/s), lever arm, IMU noise, seeds, epochs. Admission is deterministic and independent of the variances, so every pass admits exactly the same satellites at the same epochs as pass 0; **assert this** (sets of satellites per epoch must be identical) and fail otherwise.
- Truth is never read by any step below. It is read only by the scorer afterwards.

## 2. The factors (computed from the latest pass's residuals, always relative to the prior)

For each satellite `s` and epoch `t` where `s` is admitted:

1. **Normalized residual** `z[s,t] = r[s,t] / sqrt(v0[s,t])`, with `r` from the most recent pass (pass 0 for pass 1, pass 1 for pass 2). Always divide by the prior `v0`, never by the inflated variance of the previous pass, so factors do not compound.
2. **Tracks.** A track is a maximal run of consecutive graph epochs (index steps of exactly 1) at which `s` is admitted. Any missing epoch ends the track; the 130 s receiver gap therefore ends every track (D38).
3. **Window.** For each `(s,t)` take `W` samples of `z` from the same track centred on `t`; near track ends shift the window so it still holds `W` samples inside the track. If the track has `10 <= len < W` samples, use the whole track. If it has fewer than 10, the code gets the pooled short-track factors of item 4 and 5 below (amendment 9; declared originally as `m = f = 1`) and is counted.
4. **Reliability.** Raw `m_raw = (median(|z_window|) / 0.6745)^2`. **Normalized per pass** (amendment 8): `m = m_raw / G`, with `G` the geometric mean of `m_raw` over all long-track codes of that pass, then clipped to `[0.5, 100]`. So `m` ranks satellites against each other and the overall level stays the prior's. Short-track codes (fewer than 10 samples) get the pooled `m = (median(|z|) over all short-track codes of the pass / 0.6745)^2 / G`, clipped the same way.
5. **Correlation.** Let `x = z_window - mean(z_window)` and `N = len(x)`. Lag-1 estimate `rho_hat = sum(x[k] * x[k+1]) / sum(x[k]^2)`. Small-sample bias correction (Marriott & Pope 1954, unknown mean): `rho = rho_hat + (1 + 4 * rho_hat) / N`. Clip `rho` to `[0, 0.99]`. Then `f = (1 + rho) / (1 - rho)`, clipped to `[1, 30]`. If `sum(x^2) == 0`, use `f = 1` and count it. Short-track codes get the median `f` of the long-track codes of the pass (amendment 9).
6. **Non-finite** computed factors: use `m = f = 1` for that `(s,t)` and count it. A non-finite residual or a non-positive prior variance in the input is rejected as a corrupt run (amendment 7).

**Window length W (truth-free rule, computed once from pass 0):** for every track of at least 60 epochs, compute the autocorrelation of the mean-removed `z` at lags 0–40; take the median over tracks per lag; `L_e` = the smallest lag where that median drops below `1/e`. `W = max(31, 2 * L_e rounded up to the next odd number)`. Measured on pass 0 (4 Nov 2026, 51 tracks): `L_e = 6`, so `W = 31`. The sensitivity case fixes `W = 61`. Record `L_e` and `W` in the output. If the median never drops below `1/e` up to lag 40, or no track has 60 epochs, the computation stops with an error (amendment, section 8).

## 3. Cases (declared before any run)

| Case | Variance per admitted code | W |
| --- | --- | --- |
| `adaptive_m` | `v0 * m` | rule (31) |
| `adaptive_f` | `v0 * f` | rule (31) |
| `adaptive_mf` (the proposed method) | `v0 * m * f` | rule (31) |
| `adaptive_mf_w61` (sensitivity) | `v0 * m * f` | 61 |

All cases: Cauchy loss k = 2.3849 on the whitened code residual, everything else frozen. **Two re-solves per case** (pass 1 from pass-0 residuals, pass 2 from pass-1 residuals); pass 2 is the scored result. No further iterations.

## 4. Implementation

- **New module** `src/gnss_imu_fgo/estimation/adaptive_reliability.py`: a pure function `variance_maps(graph, prior_maps, *, mode, window) -> (maps, report)` implementing section 2 (`mode` in `m`, `f`, `mf`), plus `window_from_residuals(graph, prior_maps) -> (W, L_e)`. `report` holds counts of fallbacks (short track, zero variance, non-finite), percentiles (5/25/50/75/95) of `m`, `f` and the final sigma, the share of `m` and `f` at each bound, `W` and `L_e`. No file I/O inside these functions.
- **Runner:** `full_sequence.py` gains `--code-variances PATH` (JSON: list with one map satellite → variance per graph epoch) and `--case NAME` (both or neither). When given, those maps go to `solve_batch(code_variances_m2=...)` instead of the `code_weighting` block; the file's path, SHA-256 and the case name are recorded in `summary.json` under `code_variances_file`. Before optimization the runner checks that every epoch's map names exactly the admitted satellites (none missing, none extra) and fails otherwise. The config for these runs is `experiments/stage_c_adaptive/configs/adaptive.yaml`: a copy of `experiments/stage_c_robust/configs/gogps_cauchy.yaml` **without** the `code_weighting` block (variances come from the file) and with the Cauchy `code_loss` block. Fail if both `--code-variances` and `code_weighting` are present.
- **Pass driver** `experiments/stage_c_adaptive/compute_maps.py PREVIOUS_RUN_DIR PRIOR_RUN_DIR --mode m|f|mf --window rule|61 --output maps.json`: reads the previous run's `graph.json` and the prior (pass-0) `graph.json`, computes the maps, writes `maps.json` and `maps_report.json` (never overwrites).
- **Run script** `experiments/stage_c_adaptive/run.sh` (same defaults, safety checks and `CASES` / `PARALLEL` options as `experiments/stage_c_classical/run.sh`; requires `results/full_sequence/stage_c_robust/{gogps_cauchy,uniform_cauchy}/` to exist). Per case: `pass1_maps.json` (and `pass1_maps_report.json`) from pass 0 → full-sequence run into `pass1/` → `pass2_maps.json` from `pass1/` → run into `pass2/`. The maps sit beside the run folders because the runner refuses an existing output folder (amendment, section 8). Then score `pass2/` with `evaluation.credibility` twice: `--compare results/full_sequence/stage_c_robust/gogps_cauchy` → `pass2/credibility_vs_gogps_cauchy.json`, and `--compare results/full_sequence/stage_c_robust/uniform_cauchy` → `pass2/credibility_vs_uniform_cauchy.json`. Outputs under `results/full_sequence/stage_c_adaptive/<case>/`.
- **Report:** extend or copy `experiments/stage_c_classical/report.py` to print, per case: horizontal RMSE at the GNSS epochs (and canyon/open), the gap and full drive labelled as outage diagnostics (D38), raw and residual-scaled 95% coverage and mean NLL, T1 raw and scaled, T2 and T3 against both comparators raw and scaled, and the change between passes (median `|log(var_pass2 / var_pass1)|`).
- **Pass stability:** if the median `|log(var_pass2 / var_pass1)|` exceeds `log(1.5)`, flag it in the report; investigate before believing the result. Do not add passes.

## Run (user's machine)

```sh
experiments/stage_c_adaptive/run.sh
```

Same options and safety checks as the [classical cases](../stage_c_classical/README.md) (`CASES`, `PARALLEL=0`, paths via `MEDIUM_RAW`, `COMPONENT`, `RTKLIB_POS`, `TRUTH_SD`; here also `PASS0` and `UNIFORM`). It refuses a dirty working tree and an unknown case, and skips a case whose folder exists (move it aside to rerun). Per case, under `results/full_sequence/stage_c_adaptive/<case>/`: `pass1_maps.json` and `pass1_maps_report.json`, `pass1/`, `pass2_maps.json` and `pass2_maps_report.json`, `pass2/` with `credibility_vs_gogps_cauchy.json` and `credibility_vs_uniform_cauchy.json`, and `run.log`. The report is printed and saved as `report_<timestamp>.txt`. Each pass is one full solve (about 45 minutes on the 2-core cloud machine), so a case takes two solves; four cases in parallel, or `PARALLEL=0` if the Mac struggles.

After a run, `uv run python experiments/stage_c_adaptive/diagnostics.py results/full_sequence/stage_c_adaptive results/full_sequence/stage_c_robust/gogps_cauchy "$MEDIUM_RAW/ground_truth/UrbanNav_TST_GT_raw.txt" "$TRUTH_SD"` reproduces the review diagnostics from the saved outputs (Cauchy down-weighting, code information, accuracy and credibility per stretch; no solve).

**Smoke check (4 Nov 2026, commit `37e915d`, cloud):** `adaptive_mf` pass-1 maps from the pass-0 run (W 31, L_e 6, 10,197 codes, 1,069 short-track), then `full_sequence` with `--code-variances` on the staged raw inputs: input hashes matched, the map matched the admitted satellites at every epoch, and the run reached "Optimizing 786 epochs (656 with GNSS)" within a minute; stopped there as specified. The report script was exercised on real scorer output files (pass-0 files standing in for a pass 2), not on an adaptive result.

## 5. Tests (before any real run)

Synthetic, in `tests/test_adaptive_reliability.py`:

- the robust scale of N(0, 1) samples gives raw `m` ≈ 1; doubling the residuals gives exactly 4×; normalized `m` has geometric mean 1 per pass, does not change when all residuals are scaled together, and clips at the bounds after normalization;
- on simulated AR(1) series (rho = 0.8, N = 31, many draws) the corrected estimate has mean within 0.04 of 0.8 and less than a quarter of the uncorrected bias, while the uncorrected one is biased low; `f` matches `(1 + rho)/(1 - rho)` (tolerance amended, section 8);
- tracks split at missing epochs; windows shift at track ends; codes on tracks shorter than 10 get the pooled short-track `m` and the median long-track `f`; a pass with no long track fails;
- the maps cover exactly the admitted satellites of every epoch; `mode="m"` leaves `f = 1` and vice versa;
- `window_from_residuals` returns `W = 31` for a series whose median autocorrelation crosses 1/e at lag 6, `W = 41` for lag 20, fails without a crossing, and the 61 override works;
- `full_sequence` refuses `--code-variances` together with a `code_weighting` block, and a map that misses an admitted satellite.

Then a cloud smoke run of one case up to "Optimizing" on staged real data (as for steps 2–3), and `pytest`, `ruff check .` and the link checker.

## 6. Expectations (declared 4 Nov 2026, before any run; not thresholds; a result outside is investigated before it is believed)

| Case | H RMSE, 656 GNSS epochs | Raw 95% coverage | Raw mean NLL |
| --- | --- | --- | --- |
| Comparator goGPS + Cauchy (measured) | 6.48 m | 0.27 | 14.3 |
| `adaptive_m` (re-declared 4 Nov, amendment 10; was 0.25–0.45 and 11–15) | 6.0–7.0 m | 0.20–0.40 | 11–17 |
| `adaptive_f` | 6.0–7.5 m | 0.40–0.75 | 7–13 |
| `adaptive_mf` | 6.0–7.5 m | 0.45–0.80 | 6–12 |
| `adaptive_mf_w61` | 6.0–7.5 m | 0.45–0.80 | 6–12 |

Basis: measured pass-0 residual correlation (track lag-1 rho 0.83, f ≈ 11, sigma about ×3.3) against errors of about 6.5 m. `adaptive_m` (re-declared): normalized `m` keeps the overall level; on pass 0 the code information per epoch rises by a median of 22% (sigma about ×0.9) while large-residual satellites are down-weighted, so coverage and NLL stay near the comparator. **T1 is not expected to pass:** residuals decorrelate in about 6 s while position errors persist for about 60 s, so residual-based factors are biased low (as D37 found for the global scale).

## 7. How it is judged (no new thresholds)

- **T1** (D35 option B bands), raw and residual-scaled, IMU point with truth SD, robust to the antenna point and the 0.6 m allowance.
- **T2** against both comparators: raw vs goGPS + Cauchy (best raw NLL, 14.3) and residual-scaled vs uniform + Cauchy (best scaled NLL, 7.9); paired NLL interval below zero at 30 s and 60 s blocks. Report all four combinations.
- **T3:** no significant accuracy loss against either comparator.
- **D37 trigger:** if T2 holds raw but not scaled, or the reverse, run the iterated variance-component version of the comparator before drawing conclusions.
- **Window sensitivity:** if `adaptive_mf` and `adaptive_mf_w61` disagree on T1, T2 or T3, the report states that the conclusion depends on the window.
- Comparisons use the 656 GNSS epochs; the gap is a labelled diagnostic (D38).

## 8. Amendments before any run (4 Nov 2026)

Made after the implementation review, before any step 4 run, without truth: every number below comes from the pass-0 residuals (`stage_c_robust/gogps_cauchy/graph.json`) or from simulation. **All accepted by the user in conversation on 4 Nov 2026**; the agent proposed them because the user asked for a recommendation. The cases, the bounds `[0.5, 100]` and `[1, 30]`, the window rule, the two re-solves, the comparators and the judging rules (section 7) are unchanged. The full reasoning is in the decision record of the design note (user's Google Drive, "Stage C step 4: adaptive per-satellite reliability design").

**Implementation and test fixes**

1. **Output layout.** Maps are written beside the run folders (`<case>/pass1_maps.json`, `<case>/pass2_maps.json`), because `full_sequence` refuses an existing output folder (evidence guard, kept).
2. **Bias-correction test tolerance.** 20,000 simulated AR(1) series (rho = 0.8, N = 31) give mean 0.652 uncorrected and 0.768 with the declared Marriott–Pope correction, 0.032 from 0.8, outside the declared 0.03 (higher-order bias at this N). The declared formula is kept; the test checks within 0.04 and less than a quarter of the uncorrected bias.
3. **Window rule without a crossing** (or with no track of 60 epochs) stops with an error instead of choosing a value.
4. **Runner checks.** `--case` is required with `--code-variances`; the map must name exactly the admitted satellites at every epoch, checked before optimization.
5. **Invalid input.** A non-finite residual or non-positive prior variance in the input graph stops the run with an error instead of being replaced by `m = f = 1`; the fallback is kept for non-finite computed factors. Why: valid runs cannot contain such values, so one means a corrupt or wrong file, and patching it would let a broken run produce a plausible result.

**Method changes** (pass-0 diagnostic that motivated them, then the decisions)

6. **Diagnostic: the declared `m` mostly measured the post-fit shrinkage, not the satellites.** Raw `m` has median 0.12 and geometric mean 0.13 (robust scale of `z` 0.14, mean square 1.13: heavy tails); with the declared clipping 73% of codes sit on the 0.5 floor and 81% below 1, so `adaptive_m` would mostly halve variances and make the solution more overconfident. Cause: post-fit residuals come from a solution that already used each satellite, so they understate its errors (D37; "circularity" in the design note). They understate the overall level strongly and the ranking between satellites much less.
7. **Diagnostic: short-track codes are the worst ones.** Half of all tracks are 5 epochs or shorter. The 1,069 codes on tracks shorter than 10 (10.5%) carry 26% of the squared residuals; their median `|z|` is 0.51 against 0.24, and 11.4% exceed the Cauchy constant against 3.5%. The declared fallback (`m = f = 1`) would have made them the most trusted codes in `adaptive_mf` (median `m·f` of the others about 5).
8. **Decision: `m` is normalized per pass** to geometric mean 1 over the long-track codes, then clipped. Why: residuals can rank satellites but cannot set the overall level (item 6); it is the same rule the goGPS model already uses (scaled to the baseline's geometric mean, D34), so only relative weighting changes; an `adaptive_m` gain can then not be a global rescaling, which D37 found explained most of the classical gain; it matches the design intent ("a clean one can earn at most twice the weight"). Rejected: keeping the declared rule (predictably more overconfident); flooring `m` at 1 (mixes a global inflation back in); a redundancy correction of each residual (needs the full sensitivity of the coupled smoother; noted as a limitation). Consequence: away from the bounds `v0·m` is the satellite's residual scale divided by a shared factor, so in `adaptive_m` the goGPS per-satellite shape enters only through the bounds and the pass-0 solution.
9. **Decision: short-track codes get pooled factors:** `m` from the robust scale of all short-track residuals of the pass (normalized, clipped; 4.31 on pass 0) and the median long-track `f` (11.87 on pass 0). Why: item 7; pooling across similar items is the standard response when each has too few samples, and the typical `f` is the safe assumption where correlation cannot be estimated. **Possible downsides, accepted knowingly:** (a) all short-track satellites are treated alike, so a clean one that is briefly tracked is penalized with the group (the pooled `m` is about 4× typical); (b) the pooled value is dominated by whatever mix of satellites drops in and out in that pass, so it can differ between passes and between datasets (HK-Deep); (c) fewer weak satellites keep influence, which slightly reduces geometry in the canyons and could cost accuracy there (T3 guards this); (d) the median `f` is assumed, not measured, for these codes. The share of codes on the rule and the pooled values are reported in every `maps_report.json`. Rejected alternative: typical values (`m = 1`, median `f`), which removes the "most trusted" problem but ignores the evidence of item 7.
10. **Decision: the `adaptive_m` expectation is re-declared** (section 6) because the original assumed an `m` that inflates; normalized `m` keeps the level (pass-0 code information per epoch +22% median, sigma about ×0.9). Other expectations unchanged.
11. **Decision: the `f` cap of 30 is kept.** 28% of codes reach it (rho about 0.94 or more). Why: a correlation estimated from 31 samples is very uncertain near 1, and an uncapped `f` would reach 100–200 from noise alone; changing a declared bound now would be tuning without a physical reason. The share at the cap is reported, and the 61 s case shows the sensitivity to the estimate.
12. **D37 interaction, stated before any run.** With the final rules, the residual-scaling factor `k2_code` on pass-0 residuals with pass-1 variances is about 0.18 (`m`), 0.09 (`f`) and 0.02 (`mf`). D37 rescales to the post-fit residual level, which is exactly the level that normalization (item 8) and `f` deliberately do not trust, so scaled scoring largely undoes both. Read accordingly: raw scoring tests "prior level + adaptive factors"; scaled scoring tests "post-fit residual level + relative factors". "T2 holds raw but not scaled" is therefore expected for structural reasons; the D37 trigger still applies as declared.

Pass-1 factors on pass 0 with the final rules (W = 31, L_e = 6, truth-free): `m` percentiles 5/25/50/75/95 = 0.5/0.5/1.13/4.18/17.5 (33.7% at 0.5, 2.7% at 100); `f` = 2.07/5.48/11.87/30/30 (28.2% at 30); median code sigma factor 1.06 (`m`), 3.45 (`f`), 3.87 (`mf`); per-epoch code information against the prior, median 1.22 (`m`), 0.14 (`f`), 0.14 (`mf`, sigma about ×2.7). With W = 61: `f` median 13.9, 23.1% at 30.
