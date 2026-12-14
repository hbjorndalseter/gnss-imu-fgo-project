# Stage C probes after step 4: sandwich covariance (A) and residual-blindness diagnostic (F)

> **Historical (4–5 Nov 2026), exploratory (D40).** Kept as separate evidence. Current work: [status](../../docs/status.md).

**Goal:** after the negative step 4 result (D39), test two things before deciding how Stage C continues. **Probe A:** does a per-satellite, correlation-aware sandwich covariance on the *unchanged* goGPS + Cauchy estimate make the uncertainty more credible (D35)? **Diagnostic F:** can post-fit residuals see the slow errors that make every model overconfident? **Step:** 4 (adaptive reliability), follow-up; D33 check 3. **Label: exploratory.** Both were designed after seeing step 4 and cannot carry a headline claim before HK-Deep (Stage D).

**Status:** direction chosen by the user in conversation on 4 Nov 2026 (A first, then F, as probes); specification accepted by the user on 5 Nov 2026 ("everything else looks good"), with a request for complete documentation of the theory. **Amended on 5 Nov 2026 before any scoring** ([section 6](#6-amendments-before-any-run-5-nov-2026)): amendments 1–4 (lag rule, sensitivity case, expectations) user-accepted before the run; amendment 5 (identity check) user-accepted after the first run stopped at that check, before anything was scored. **Probe A and diagnostic F run 5 Nov 2026: [results](../../notes/results.md)** (more credible than goGPS + Cauchy, not than scaled uniform + Cauchy; `sandwich_epoch` uninformative by design). **Theory, assumptions and sources for every claim: [method](method.md).** Design rationale, options considered and the decision tree: decision note "Stage C probes after step 4: sandwich covariance and residual-blindness diagnostic" (user's Google Drive, Documentation).

## 1. Why

goGPS + Cauchy predicts a median horizontal sigma of 1.28 m against 6.5 m RMSE (95% coverage 0.27, mean NEES 24); residual scaling barely helps (`k2_code` 1.13, scaled coverage 0.31). The graph assumes independent errors across satellites and epochs while the errors persist for about a minute. Step 4 tried to fix this by changing the weights, which also changed the estimate and switched off the Cauchy rejection. Probe A separates the two: the estimate keeps the best weights; only its covariance changes.

## 2. Probe A: sandwich covariance (proposed)

**Computation** (derivation and sources: [method](method.md), claims C1–C10). At the converged goGPS + Cauchy solution, linearize the graph as for the current GTSAM marginals (whitened rows including the Cauchy weights): bread `H = AᵀA`, covariance `H⁻¹ M H⁻¹`. In the meat `M`, IMU, bias-walk and prior factors keep their model information `A_fᵀA_f`; code and Doppler factors contribute score cross-products `g_i g_jᵀ` (`g_i = A_iᵀ b_i`) over pairs on the same track within `L` epochs, Bartlett weight `1 − |lag|/(L+1)` (keeps `M` positive semidefinite). A track is a maximal run of consecutive graph epochs at which the satellite is admitted (as in step 4); any missing epoch ends it. Output: the IMU-position block rotated to ENU, as now.

**Cases.**

| Case | Code meat | Doppler meat | L |
| --- | --- | --- | --- |
| `sandwich_track` (primary) | per-track HAC | per-track HAC | rule |
| `sandwich_track_L30` (amended from L = 60) | per-track HAC | per-track HAC | 30 |
| `sandwich_epoch` | epoch-aggregated HAC (Driscoll–Kraay: scores summed per epoch, then lagged) | same | rule |
| `sandwich_code_only` | per-track HAC | model | rule |

**Lag rule (truth-free; amended 5 Nov).** `L` = the smallest lag at which the pooled, **pair-normalized** autocorrelation of the code scores **`ψ = w·z`** over all contiguous tracks (not mean-removed) is at most e⁻² (0.135); stop with an error if not reached by lag 120. Measured on the saved goGPS + Cauchy residuals (5 Nov 2026): 0.92, 0.71, 0.56, 0.35, 0.26, 0.16 at lags 1, 5, 10, 20, 30, 60; **L = 63**; the runner computes and records the value. Exact recipe and why the 4 Nov value (0.14 at lag 30) was wrong: [method, section 3](method.md#3-the-lag-rule-and-how-the-autocorrelation-values-are-computed).

**Base run and checks** (each must pass before anything is scored):

1. **Null re-solve:** goGPS + Cauchy (k = 2.3849) re-solved with the frozen configuration and the sandwich output enabled reproduces `results/full_sequence/stage_c_robust/gogps_cauchy/` exactly (all 786 positions, final cost, GTSAM covariances).
2. **Identity meat:** with model meat for every factor, the sandwich equals the GTSAM marginals: relative difference at most 1e-6 per block at the 656 scored GNSS epochs; at the 130 IMU-only gap epochs (not scored, D38) reported, with a 1e-4 sanity bound (amendment 5).
3. **Synthetic:** linear model with AR(1) noise of known correlation; the per-track sandwich matches the Monte Carlo covariance of the estimate within sampling error where the model covariance does not.

**Scoring.** One scorer-compatible output folder per case (copied `summary.json`, `graph.json` with `imu_position_covariance_enu_m2` replaced), scored with `evaluation.credibility` unchanged. D35 as declared: T1; T2 against goGPS + Cauchy (raw) and uniform + Cauchy (residual-scaled); 656 GNSS epochs, gap excluded (D38); IMU point primary, antenna point and 0.6 m allowance as sensitivities; 30 s and 60 s blocks. **T3 holds by construction** (identical positions) and is reported as such, not as evidence. **No D37 scaling of sandwich cases** (it would count the residuals twice). A pass is reported as "promising, to be confirmed on HK-Deep".

**Expectations (declared before any run; amended 5 Nov).** Truth-free proxy on the saved residuals: code meat about 3.9× its model information at L = 63 (2.9× at 30), Doppler about 4.5×; IMU and priors unchanged, so the effective inflation of the position covariance is taken as 2–4×. The coverage/NLL forecast also uses the comparator's already-scored NEES (mean 24, median 13.6), disclosed here. Derivation: [method, section 4](method.md#4-how-the-expectations-were-derived-before-any-run).

- Median predicted horizontal sigma 1.8–2.6 m (from 1.28 m).
- 95% coverage 0.45–0.65; 68% coverage 0.20–0.42; mean NLL 6.5–11 (from 14.2).
- T1 not expected. T2 against goGPS + Cauchy raw expected; T2 against uniform + Cauchy scaled (NLL 7.9, coverage 0.65) **not expected** (amended from "not predicted").
- Relative inflation larger in the open stretches than in the canyons if residual blindness holds.

**What would make it wrong.** 95% coverage below 0.45 in the primary case (the residuals do not carry the missing uncertainty; supports F and points to calibration on Medium judged on HK-Deep); check 1 or 2 fails (implementation fault); `sandwich_epoch` far from `sandwich_track` (common-mode error matters; a per-satellite description is incomplete).

## 3. Diagnostic F: residual blindness (accepted with D40; truth-labelled, diagnostic only)

Nothing from F enters any weighting or covariance on Medium.

- **True code error** per admitted code: pseudorange minus modelled range at the truth antenna position (truth position plus the dataset lever arm rotated by the estimated attitude), minus a per-epoch, per-system clock = median over that epoch's satellites of the system. The median clock absorbs common-mode error, so this understates the true error; a variant with the estimated clock and offsets is reported beside it.
- **Compared with** the goGPS + Cauchy post-fit residuals; both divided by the goGPS sigma.
- **Metrics:** RMS ratio post-fit/true; pooled per-track autocorrelation at lags 1–60 and each 1/e time; split into canyon (0–100 s, 400–520 s) and open (D34); with A's output, predicted sigma against error per stretch.
- **Reading declared in advance:** blindness supported if RMS ratio ≤ 0.7 **or** post-fit 1/e time ≤ 0.5 × true, with the effect larger in the canyons. If neither holds, the blindness argument fails.

**Implementation choices, declared 5 Nov 2026 before any truth-labelled run** (the specification above left them open):

- **Measurement model:** the run's own code model (`evaluate_mixed`, records from the same provider at the given antenna position). Check before anything uses truth: re-evaluating at the estimated antenna, clock and offsets must reproduce the saved post-fit residuals to 1e-6 m, otherwise the run stops. Measured truth-free on 5 Nov in the cloud: 1.5e-8 m.
- **Truth point:** the truth position is treated as the IMU point, so the truth antenna is truth + R·lever (estimated attitude); the unconfirmed truth point (about 0.6 m) is small against code errors of metres. Codes at epochs without truth within 1.5 s are skipped and counted; so are codes not usable at the truth position.
- **Median clock (primary):** median over the epoch's admitted satellites of the same system, all admitted satellites, whatever their number; codes in system groups of fewer than 3 satellites are counted and reported (their error is largely absorbed).
- **Quantity:** `z = residual / goGPS sigma` for both, not the Cauchy score `ψ`: F compares error sizes and memory, not what enters the sandwich.
- **Autocorrelation:** the probe A estimator (pooled, pair-normalized, no mean removal) on tracks of consecutive admitted epochs, lags 1–60. 1/e time = first lag at or below e⁻¹; if not reached by lag 60 it is reported as "> 60". If only the true time exceeds 60, the ratio is reported as an upper bound (post-fit time / 60); if the post-fit time exceeds 60, the 1/e criterion cannot show blindness.
- **Stretches:** D34 canyon (0–100 s, 400–520 s) and open; tracks are re-split at stretch boundaries. "Larger in the canyons" = canyon RMS ratio below the open one, or canyon 1/e ratio below the open one.
- **Position view (descriptive, not part of the reading):** per stretch, horizontal RMSE per axis divided by the median predicted horizontal sigma, for the model covariance and `sandwich_track` ("needed inflation").
- **Expectation:** blindness supported overall, with the RMS ratio between 0.4 and 0.8; based on probe A (residuals carried part of the canyon error but canyon coverage stayed at 0.52) and on `k2_code` = 1.13 for goGPS + Cauchy. Not a threshold.

**Run** (user, locally, clean checkout; the script and `evaluation/blindness.py` were retired from main under D60 and are at the tag [`evaluation-frozen`](https://github.com/hbjorndalseter/gnss-imu-fgo-project/tree/evaluation-frozen/experiments/stage_c_sandwich)): `experiments/stage_c_sandwich/run_blindness.sh`, about a minute. Output: `results/full_sequence/stage_c_sandwich/blindness/` (`blindness.json`, `report_<time>.txt`). Code: `src/gnss_imu_fgo/evaluation/blindness.py`, tests `tests/test_blindness.py`.

## 4. Implementation and run guide (probe A implemented 5 Nov 2026)

- `src/gnss_imu_fgo/estimation/sandwich.py`: linearizes the converged graph (sparse `A`, `b`), factorizes `H = AᵀA` (sparse LU), and returns the IMU-position covariance per case plus the identity case `model`, the lag rule and row counts. Truth-free.
- `solve_batch(..., sandwich_specs=...)`: output-only; tags each factor (code, Doppler, model) as it is added and writes `graph.json["sandwich"]` with ENU covariances per case and the identity check against the GTSAM marginals. Estimate, marginals and residuals unchanged (`test_doppler_fusion.py`).
- `full_sequence --sandwich experiments/stage_c_sandwich/specs.json`: passes the declared cases.
- `make_cases.py`: check 1 (null re-solve against the saved goGPS + Cauchy run: final cost, positions, covariances, admission identical) and check 2 (identity ≤ 1e-6); then one folder per case with the covariance replaced, plus `uniform_cauchy_scaled` (uniform + Cauchy covariance × its own truth-free `k2_code`) so the declared pairing is scored by `evaluation.credibility` unchanged.
- `report.py`: table, T1, T2/T3 against both comparators at both points with the 0.6 m allowance, and the declared expectations with every miss flagged.
- Check 3 (synthetic) and the identity: `tests/test_sandwich.py` (8 tests).

**Run** (user, locally, from the repository root on a clean checkout): `experiments/stage_c_sandwich/run.sh`. One re-solve of goGPS + Cauchy (about 15 minutes on the MacBook) plus about a minute for the sandwich (measured on a synthetic graph of the same size: 55 s, 0.36 GB) and the scoring. Diagnostic F is implemented after probe A has run.

## 5. Outputs

`results/full_sequence/stage_c_sandwich/`: `base/` (the re-solve with `graph.json["sandwich"]`), `checks.json`, one folder per case with `credibility_vs_gogps_cauchy.json` and `credibility_vs_uniform_cauchy_scaled.json`, `uniform_cauchy_scaled/`, `report_<time>.txt`; later `blindness/` (F). All in the user's checkout.

## 6. Amendments before any run (5 Nov 2026)

Items 1–4 were found while documenting the theory, before any code ran on the real data, and were accepted by the user before the run ("I trust you for now", 5 Nov 2026). Item 5 followed the first run, which stopped at check 2 before anything was scored; the user chose option "scored epochs only" (5 Nov 2026). Truth-free except where stated.

| # | Item | 4 Nov declaration | Amended | Why |
| --- | --- | --- | --- | --- |
| 1 | Lag-rule statistic | autocorrelation of `√w·z`, denominator over all samples | pair-normalized autocorrelation of `ψ = w·z` | `ψ` is the score that enters the meat (method C2); the all-sample denominator is pulled towards zero by the many short tracks (method section 3). Value changes from about 30 to 63. |
| 2 | Sensitivity case | `sandwich_track_L60` | `sandwich_track_L30` | With the rule at 63, L = 60 would duplicate the primary case; L = 30 tests a window half as long. |
| 3 | Meat/model proxy | 5.2× (L 30), 7.1× (L 60) | 2.9× (L 30), 3.9× (L 63) | Same two errors as item 1 (wrong score; model information of a robust code is `w`, not 1). |
| 4 | Expectations | sigma 2.0–3.2 m; cov95 0.45–0.75; cov68 0.30–0.55; NLL 5–10; T2 vs uniform scaled not predicted | sigma 1.8–2.6 m; cov95 0.45–0.65; cov68 0.20–0.42; NLL 6.5–11; T2 vs uniform scaled not expected | Follow from item 3 (method section 4). "What would make it wrong" (cov95 < 0.45) unchanged. |
| 5 | Identity check (check 2) | relative 1e-6 at every epoch | 1e-6 at the 656 scored GNSS epochs; gap epochs reported, 1e-4 sanity bound | First run (base at `ecb9bea`): GNSS epochs agree to 8.1e-8 (median 2e-9); the 130 gap epochs to 4.6e-6 (median 1.8e-6; at most 0.15 mm on sigmas of 80–115 m). The gap is badly conditioned (IMU-only drift, weak accelerometer bias), so two correct solvers (GTSAM elimination, sparse LU) agree there only to about 1e-6; an implementation fault would show at all epochs. The positions and cost reproduced exactly. The re-solve is reused; only checks and scoring are redone. |
