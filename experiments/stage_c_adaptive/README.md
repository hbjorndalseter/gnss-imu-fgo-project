# Stage C step 4: adaptive per-satellite reliability (implementation spec, D39)

**Goal:** set each satellite's pseudorange variance from its own recent residual history, truth-free, in two parts: a reliability factor `m` (how large its errors currently are) and a correlation factor `f` (how long they persist), and test whether this makes the uncertainty credible (D35) without losing accuracy. **Step:** 4, adaptive reliability; D33 checks 2 and 3.

**Status:** specified and user-accepted on 4 Nov 2026 (D39); amended before any run, see [section 8](#8-amendments-before-any-run-4-nov-2026). Module, runner option and tests implemented (branch `claude/step4-adaptive-tests`); pass driver, run script and report not yet. This file is the complete specification for the implementing agent: follow it exactly; any deviation needs the user's decision first. Design rationale and the user's review: decision note "Stage C step 4: adaptive per-satellite reliability design" (user's Google Drive).

## 1. Starting point and inputs

- **Pass 0 = the existing comparator run** `results/full_sequence/stage_c_robust/gogps_cauchy/` (goGPS model scaled to the 10 m baseline, Cauchy loss k = 2.3849; `main` at `61c97e9`). Do not rerun it. Its `graph.json` holds per epoch `code_residuals_m` (satellite → post-fit residual, m) and top-level `code_variances_m2` (one map satellite → variance per epoch, the goGPS prior actually used).
- **Prior variance** `v0[s,t]` = the pass-0 `code_variances_m2[t][s]`, used unchanged in every pass.
- Everything else is the frozen D32 graph (`config/medium_full_sequence.yaml`): receiver, constellations, Doppler (L2, 1 m/s), lever arm, IMU noise, seeds, epochs. Admission is deterministic and independent of the variances, so every pass admits exactly the same satellites at the same epochs as pass 0; **assert this** (sets of satellites per epoch must be identical) and fail otherwise.
- Truth is never read by any step below. It is read only by the scorer afterwards.

## 2. The factors (computed from the latest pass's residuals, always relative to the prior)

For each satellite `s` and epoch `t` where `s` is admitted:

1. **Normalized residual** `z[s,t] = r[s,t] / sqrt(v0[s,t])`, with `r` from the most recent pass (pass 0 for pass 1, pass 1 for pass 2). Always divide by the prior `v0`, never by the inflated variance of the previous pass, so factors do not compound.
2. **Tracks.** A track is a maximal run of consecutive graph epochs (index steps of exactly 1) at which `s` is admitted. Any missing epoch ends the track; the 130 s receiver gap therefore ends every track (D38).
3. **Window.** For each `(s,t)` take `W` samples of `z` from the same track centred on `t`; near track ends shift the window so it still holds `W` samples inside the track. If the track has `10 <= len < W` samples, use the whole track. If it has fewer than 10, use the fallback `m = f = 1` and count it.
4. **Reliability** `m = (median(|z_window|) / 0.6745)^2`, clipped to `[0.5, 100]`.
5. **Correlation.** Let `x = z_window - mean(z_window)` and `N = len(x)`. Lag-1 estimate `rho_hat = sum(x[k] * x[k+1]) / sum(x[k]^2)`. Small-sample bias correction (Marriott & Pope 1954, unknown mean): `rho = rho_hat + (1 + 4 * rho_hat) / N`. Clip `rho` to `[0, 0.99]`. Then `f = (1 + rho) / (1 - rho)`, clipped to `[1, 30]`. If `sum(x^2) == 0`, use `f = 1` and count it.
6. **Non-finite** values anywhere: use `m = f = 1` for that `(s,t)` and count it. *Amended (proposed, section 8):* a non-finite residual or a non-positive prior variance in the input is rejected as a corrupt run instead; the fallback applies to non-finite computed factors.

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

## 5. Tests (before any real run)

Synthetic, in `tests/test_adaptive_reliability.py`:

- the robust scale of N(0, 1) samples gives `m` ≈ 1; doubling the residuals gives `m` ≈ 4; bounds clip;
- on simulated AR(1) series (rho = 0.8, N = 31, many draws) the corrected estimate has mean within 0.04 of 0.8 and less than a quarter of the uncorrected bias, while the uncorrected one is biased low; `f` matches `(1 + rho)/(1 - rho)` (tolerance amended, section 8);
- tracks split at missing epochs; windows shift at track ends; tracks shorter than 10 fall back to `m = f = 1`;
- the maps cover exactly the admitted satellites of every epoch; `mode="m"` leaves `f = 1` and vice versa;
- `window_from_residuals` returns `W = 31` for a series whose median autocorrelation crosses 1/e at lag 6, `W = 41` for lag 20, fails without a crossing, and the 61 override works;
- `full_sequence` refuses `--code-variances` together with a `code_weighting` block, and a map that misses an admitted satellite.

Then a cloud smoke run of one case up to "Optimizing" on staged real data (as for steps 2–3), and `pytest`, `ruff check .` and the link checker.

## 6. Expectations (declared 4 Nov 2026, before any run; not thresholds; a result outside is investigated before it is believed)

| Case | H RMSE, 656 GNSS epochs | Raw 95% coverage | Raw mean NLL |
| --- | --- | --- | --- |
| Comparator goGPS + Cauchy (measured) | 6.48 m | 0.27 | 14.3 |
| `adaptive_m` | 6.0–7.0 m | 0.25–0.45 | 11–15 |
| `adaptive_f` | 6.0–7.5 m | 0.40–0.75 | 7–13 |
| `adaptive_mf` | 6.0–7.5 m | 0.45–0.80 | 6–12 |
| `adaptive_mf_w61` | 6.0–7.5 m | 0.45–0.80 | 6–12 |

Basis: measured pass-0 residual correlation (track lag-1 rho 0.83, f ≈ 11, sigma about ×3.3) against errors of about 6.5 m. **T1 is not expected to pass:** residuals decorrelate in about 6 s while position errors persist for about 60 s, so residual-based factors are biased low (as D37 found for the global scale).

## 7. How it is judged (no new thresholds)

- **T1** (D35 option B bands), raw and residual-scaled, IMU point with truth SD, robust to the antenna point and the 0.6 m allowance.
- **T2** against both comparators: raw vs goGPS + Cauchy (best raw NLL, 14.3) and residual-scaled vs uniform + Cauchy (best scaled NLL, 7.9); paired NLL interval below zero at 30 s and 60 s blocks. Report all four combinations.
- **T3:** no significant accuracy loss against either comparator.
- **D37 trigger:** if T2 holds raw but not scaled, or the reverse, run the iterated variance-component version of the comparator before drawing conclusions.
- **Window sensitivity:** if `adaptive_mf` and `adaptive_mf_w61` disagree on T1, T2 or T3, the report states that the conclusion depends on the window.
- Comparisons use the 656 GNSS epochs; the gap is a labelled diagnostic (D38).

## 8. Amendments before any run (4 Nov 2026)

Made after the implementation review and before any step 4 run. Items 1–6 accepted by the user in conversation (4 Nov 2026); item 7 proposed, awaiting the user's decision. None changes a declared parameter, case or judging rule.

1. **Output layout.** Maps are written beside the run folders (`<case>/pass1_maps.json`, `<case>/pass2_maps.json`), because `full_sequence` refuses an existing output folder (evidence guard, kept).
2. **Bias-correction test tolerance.** 20,000 simulated AR(1) series (rho = 0.8, N = 31) give mean 0.652 uncorrected and 0.768 with the declared Marriott–Pope correction, 0.032 from 0.8, outside the declared 0.03 (higher-order bias at this N). The declared formula is kept; the test checks within 0.04 and less than a quarter of the uncorrected bias.
3. **Pass-0 diagnostic, `m` at its lower bound** (truth-free, from the pass-0 residuals with this implementation): `m` is at 0.5 for 73% of the 10,197 codes and below 1 for 81%; the robust scale of `z` is 0.14 against a mean square of 1.13 (heavy tails). Pass 1 of `adaptive_m` therefore mostly halves variances, and the declared `adaptive_m` expectation (coverage 0.25–0.45) is unlikely to hold. Median `m·f` is 4.9 (sigma ×2.2, not the ×3.3 assumed in section 6). The short-track fallback (`m = f = 1`, 10.5% of codes) gives those codes relatively less variance than typical in `adaptive_mf`. Expectations are not changed; a miss is investigated as declared.
4. **D37 interaction, stated before any run.** On the pass-0 residuals with the pass-1 variances, the residual-scaling factor `k2_code` is about 0.63 (`m`), 0.36 (`f`) and 0.33 (`mf`), so scaled scoring shrinks the `f` and `mf` covariances about 3×: by construction `f` inflates beyond what the residuals show. "T2 holds raw but not scaled" is therefore expected for `f` and `mf` for this structural reason; the D37 trigger still applies as declared.
5. **Window rule without a crossing** (or with no track of 60 epochs) stops with an error instead of choosing a value.
6. **Runner checks:** `--case` is required with `--code-variances`; the map must name exactly the admitted satellites at every epoch, checked before optimization.
7. **Invalid input (proposed).** A non-finite residual or non-positive prior variance in the input graph is rejected as a corrupt run rather than replaced by `m = f = 1`; the `nonfinite` fallback is kept for non-finite computed factors. Valid runs cannot contain such values (`graph.json` is written without NaN, variances are checked positive), so this only changes behaviour on corrupt input.
