# Stage C probes after step 4: sandwich covariance (A) and residual-blindness diagnostic (F)

**Goal:** after the negative step 4 result (D39), test two things before deciding how Stage C continues. **Probe A:** does a per-satellite, correlation-aware sandwich covariance on the *unchanged* goGPS + Cauchy estimate make the uncertainty more credible (D35)? **Diagnostic F:** can post-fit residuals see the slow errors that make every model overconfident? **Step:** 4 (adaptive reliability), follow-up; D33 check 3. **Label: exploratory.** Both were designed after seeing step 4 and cannot carry a headline claim before HK-Deep (Stage D).

**Status:** direction chosen by the user in conversation on 4 Nov 2026 (A first, then F, as probes). **Sections 2–4 are proposed (D40) and become binding only when the user accepts them; no code exists and nothing has been run.** Design rationale, options considered and the decision tree: decision note "Stage C probes after step 4: sandwich covariance and residual-blindness diagnostic" (user's Google Drive, Documentation).

## 1. Why

goGPS + Cauchy predicts a median horizontal sigma of 1.28 m against 6.5 m RMSE (95% coverage 0.27, mean NEES 24); residual scaling barely helps (`k2_code` 1.13, scaled coverage 0.31). The graph assumes independent errors across satellites and epochs while the errors persist for about a minute. Step 4 tried to fix this by changing the weights, which also changed the estimate and switched off the Cauchy rejection. Probe A separates the two: the estimate keeps the best weights; only its covariance changes.

## 2. Probe A: sandwich covariance (proposed)

**Computation.** At the converged goGPS + Cauchy solution, linearize the graph as for the current GTSAM marginals (whitened rows including the Cauchy weights): bread `H = AᵀA`, covariance `H⁻¹ M H⁻¹`. In the meat `M`, IMU, bias-walk and prior factors keep their model information `A_fᵀA_f`; code and Doppler factors contribute score cross-products `g_i g_jᵀ` (`g_i = A_iᵀ b_i`) over pairs on the same track within `L` epochs, Bartlett weight `1 − |lag|/(L+1)` (keeps `M` positive semidefinite). A track is a maximal run of consecutive graph epochs at which the satellite is admitted (as in step 4); any missing epoch ends it. Output: the IMU-position block rotated to ENU, as now.

**Cases.**

| Case | Code meat | Doppler meat | L |
| --- | --- | --- | --- |
| `sandwich_track` (primary) | per-track HAC | per-track HAC | rule |
| `sandwich_track_L60` | per-track HAC | per-track HAC | 60 |
| `sandwich_epoch` | epoch-aggregated HAC (Driscoll–Kraay: scores summed per epoch, then lagged) | same | rule |
| `sandwich_code_only` | per-track HAC | model | rule |

**Lag rule (truth-free).** `L` = the smallest lag at which the pooled autocorrelation of the whitened code scores `sqrt(w)·z` over all contiguous tracks (not mean-removed, because scores are not mean-zero per track) is at most e⁻² (0.135); stop with an error if not reached by lag 120. Measured on the saved goGPS + Cauchy residuals (4 Nov 2026): 0.85, 0.54, 0.37, 0.21, 0.14, 0.03 at lags 1, 5, 10, 20, 30, 60, so about `L = 30`; the runner records the exact value. (Step 4's `L_e = 6` used mean-removed tracks of at least 60 epochs, which removes the slow part this probe is about.)

**Base run and checks** (each must pass before anything is scored):

1. **Null re-solve:** goGPS + Cauchy (k = 2.3849) re-solved with the frozen configuration and the sandwich output enabled reproduces `results/full_sequence/stage_c_robust/gogps_cauchy/` exactly (all 786 positions, final cost, GTSAM covariances).
2. **Identity meat:** with model meat for every factor, the sandwich equals the GTSAM marginals (relative difference at most 1e-6 per block).
3. **Synthetic:** linear model with AR(1) noise of known correlation; the per-track sandwich matches the Monte Carlo covariance of the estimate within sampling error where the model covariance does not.

**Scoring.** One scorer-compatible output folder per case (copied `summary.json`, `graph.json` with `imu_position_covariance_enu_m2` replaced), scored with `evaluation.credibility` unchanged. D35 as declared: T1; T2 against goGPS + Cauchy (raw) and uniform + Cauchy (residual-scaled); 656 GNSS epochs, gap excluded (D38); IMU point primary, antenna point and 0.6 m allowance as sensitivities; 30 s and 60 s blocks. **T3 holds by construction** (identical positions) and is reported as such, not as evidence. **No D37 scaling of sandwich cases** (it would count the residuals twice). A pass is reported as "promising, to be confirmed on HK-Deep".

**Expectations (declared before any run).** Truth-free proxy on the saved residuals: code meat about 5.2× its model information at L = 30 (7.1× at 60), Doppler about 4.5×; IMU and priors unchanged. The coverage/NLL forecast also uses the comparator's already-scored NEES (mean 24, median 13.6), disclosed here.

- Median predicted horizontal sigma 2.0–3.2 m (from 1.28 m).
- 95% coverage 0.45–0.75; 68% coverage 0.30–0.55; mean NLL 5–10 (from 14.2).
- T1 not expected. T2 against goGPS + Cauchy raw expected; against uniform + Cauchy scaled (NLL 7.9, coverage 0.65) not predicted.
- Relative inflation larger in the open stretches than in the canyons if residual blindness holds.

**What would make it wrong.** 95% coverage below 0.45 in the primary case (the residuals do not carry the missing uncertainty; supports F and points to calibration on Medium judged on HK-Deep); check 1 or 2 fails (implementation fault); `sandwich_epoch` far from `sandwich_track` (common-mode error matters; a per-satellite description is incomplete).

## 3. Diagnostic F: residual blindness (proposed; truth-labelled, diagnostic only)

Nothing from F enters any weighting or covariance on Medium.

- **True code error** per admitted code: pseudorange minus modelled range at the truth antenna position (truth position plus the dataset lever arm rotated by the estimated attitude), minus a per-epoch, per-system clock = median over that epoch's satellites of the system. The median clock absorbs common-mode error, so this understates the true error; a variant with the estimated clock and offsets is reported beside it.
- **Compared with** the goGPS + Cauchy post-fit residuals; both divided by the goGPS sigma.
- **Metrics:** RMS ratio post-fit/true; pooled per-track autocorrelation at lags 1–60 and each 1/e time; split into canyon (0–100 s, 400–520 s) and open (D34); with A's output, predicted sigma against error per stretch.
- **Reading declared in advance:** blindness supported if RMS ratio ≤ 0.7 **or** post-fit 1/e time ≤ 0.5 × true, with the effect larger in the canyons. If neither holds, the blindness argument fails.

## 4. Implementation plan (after acceptance)

- `src/gnss_imu_fgo/estimation/sandwich.py`: pure functions from a linearized graph plus per-factor metadata (kind, satellite, epoch) to IMU-position covariances; sparse factorization of `H`, no dense inverse.
- `solve_batch`: an optional, output-only hook that records factor metadata and returns the sandwich covariances; estimation unchanged (check 1 proves it).
- `experiments/stage_c_sandwich/run.sh` (re-solve, write case folders, score) and `blindness.py` (F; reads saved outputs, raw observations and truth).
- Tests for checks 2 and 3. Run by the user locally: one re-solve, about 14 minutes on the MacBook.

## 5. Outputs

`results/full_sequence/stage_c_sandwich/<case>/` and `results/full_sequence/stage_c_sandwich/blindness/` in the user's checkout.
