# Probe A: the sandwich covariance, its assumptions and sources

Companion to the [specification](README.md). Every statement the method relies on is listed below with its status: **source** (published result, cited), **derived** (follows from the sources or from algebra, derivation given), **verified** (checked numerically in this repository, test named), or **assumption** (our modelling choice, with what would make it wrong). Implementation: `src/gnss_imu_fgo/estimation/sandwich.py`.

## 1. What is being estimated

The goGPS + Cauchy solution `x̂` minimizes

`F(x) = Σ_code ρ(z_i(x)) + ½ Σ_Doppler z_i(x)² + ½ Σ_IMU,bias,prior ‖z_f(x)‖²`,

where `z_i = (h_i(x) − y_i)/σ_i` is the whitened residual (goGPS sigma for code, 1 m/s for Doppler), and `ρ` is the Cauchy loss with `k = 2.3849`, influence `ψ(z) = ρ'(z) = z / (1 + (z/k)²)` and IRLS weight `w(z) = ψ(z)/z = k²/(k² + z²)`. The estimate is an M-estimator. The question is the sampling covariance of the IMU position in `x̂`, not a new estimate.

## 2. Claims

**C1 (source). Under a misspecified model, the covariance of an M-estimator is a sandwich.** An M-estimator solving `Σ ψ_i(x) = 0` is asymptotically normal around its pseudo-true value with covariance `A⁻¹ B A⁻¹`, where `A` is the expected derivative of the estimating equations (bread) and `B` the variance of their sum (meat); when the model is correct, `B = A` and the covariance reduces to the usual `A⁻¹`. Huber (1967) proved this without assuming the model is correct; White (1982) gave the misspecified-likelihood form and the robust tests. For regression M-estimators the bread is `Σ ψ'(r_i) x_i x_iᵀ` and the meat `Σ ψ(r_i)² x_i x_iᵀ` (Huber 1973; Huber 1981, p. 173, reproduced as estimator H3 in the SAS ROBUSTREG documentation).

**C2 (verified; GTSAM). GTSAM's robust rows give exactly the M-estimator score.** GTSAM linearizes a robust factor by multiplying the whitened Jacobian row and right-hand side by `√w(z)` (the `sqrtWeight` reweighting in `noiseModel::mEstimator::Base`). So for a code row `A_i = √w a_iᵀ` and `b_i = −√w z_i`, hence `A_iᵀ b_i = −w z_i a_i = −ψ(z_i) a_i`: the score of C1, up to sign. Checked numerically against GTSAM 4.3 (`tests/test_sandwich.py::test_robust_rows_carry_sqrt_weight_and_score_is_psi`, and a direct check on 5 Nov 2026 with residuals −3.0, −0.67, −0.03: `A_iᵀ b_i` equals `−ψ(z) a` to machine precision).

**C3 (assumption; deviation from C1). The bread is the IRLS information `H = AᵀA = Σ w a aᵀ`, not `Σ ψ' a aᵀ`.** Reasons: (i) it is the information matrix the existing GTSAM marginals use, so the identity check (C8) compares like with like and every difference comes from the meat; (ii) Cauchy is redescending: `ψ'(z) = w(z)(1 − (z/k)²)/(1 + (z/k)²)` is negative for `|z| > k`, so the exact bread can be indefinite. Consequence, derived: `ψ'(z) ≤ w(z)` for every `z`, so our bread overstates the information and the sandwich is, if anything, too small. The difference matters only for codes the loss down-weights strongly: `w < 0.5` exactly when `|z| > k`, which is 4.3% of codes in goGPS + Cauchy ([results](../../notes/results.md), step 4 diagnostics). What would make it wrong: a large share of codes near or beyond `k`; reported, not corrected.

**C4 (source). With correlated errors the meat must include cross-products, and Bartlett weights keep it positive semidefinite.** `B = Var(Σ_i g_i) = Σ_i Σ_j Cov(g_i, g_j)`. Newey and West (1987) estimate it by summing `g_i g_jᵀ` up to a lag `L` with weights `1 − |lag|/(L + 1)` and show the estimate is positive semidefinite by construction and consistent when `L` grows suitably with the sample; Andrews (1991) compares kernels and derives data-dependent bandwidths. The Bartlett kernel used here is the Newey–West estimator.

**C5 (assumption, with a source for the form). Correlation is counted within each satellite track and ignored between tracks.** The meat sums Bartlett-weighted products of scores of the same satellite on consecutive epochs; products between different satellites, and across a track break, are taken as zero. This is the cluster-robust form (Liang & Zeger 1986; reviewed by Cameron & Miller 2015) with a Newey–West window inside each cluster. Physical motivation: multipath and NLOS errors belong to one satellite's signal path and persist while the geometry changes slowly. What would make it wrong: errors shared across satellites at an epoch (common-mode, e.g. a receiver effect not absorbed by the clock). This is tested by the `sandwich_epoch` case (C6). The synthetic test shows that per-track HAC can err in either direction under common-mode error, depending on geometry (`test_epoch_aggregation_needed_for_common_mode_errors`: per-track 1.59 times the Monte Carlo variance, epoch-aggregated 0.78).

**C6 (source). Epoch aggregation handles cross-satellite dependence.** Driscoll and Kraay (1998) sum the scores of all units within each time period, then apply Newey–West across periods; this is robust to very general spatial (here: cross-satellite) and temporal dependence when the time dimension is large. `sandwich_epoch` does this for code and Doppler scores together. **Limit found in the run (5 Nov 2026):** Driscoll–Kraay assumes parameters shared across periods; in this graph every epoch has its own clock and position, so at the optimum the scores of each epoch's measurements sum to nearly zero (clock stationarity: the weighted code-score sum per epoch is at most 1.6e-4 of its absolute sum on the real run). The epoch-aggregated meat therefore cancels by construction and the case cannot measure common-mode error here; its small covariance is not evidence against common-mode error. This should have been seen before the run.

**C7 (assumption). IMU, bias-walk and prior factors keep their model information.** Their meat is `A_fᵀA_f` (as if their noise model were correct): IMU noise uses the dataset values (D31), and priors act only at the first epoch. A residual-based meat for them would inherit the post-fit blindness of C9 without evidence of misspecification. Doppler, in contrast, is treated like code: its post-fit factor `k2_doppler = 1.83` (D37) says its 1 m/s sigma is too small. What would make it wrong: a misspecified IMU noise model; then the sandwich inherits that error, and `sandwich_code_only` against `sandwich_track` shows how much rests on Doppler.

**C8 (derived; verified). With model meat everywhere, the sandwich equals the current covariance.** If `M = AᵀA = H`, then `H⁻¹ M H⁻¹ = H⁻¹`. Verified against `gtsam.Marginals` on small graphs with and without Cauchy (relative difference below 1e-8, `test_identity_meat_reproduces_gtsam_marginals`), on the real factor types (code, Doppler, IMU, priors; `tests/test_doppler_fusion.py::test_sandwich_output_leaves_estimate_unchanged_and_identity_matches_marginals`, below 1e-6), and at full size (786 poses, 20,436 GNSS rows: 2e-14). On the real data (first run, 5 Nov 2026) the 656 GNSS epochs agree to 8.1e-8 and the 130 IMU-only gap epochs only to 4.6e-6: the gap is badly conditioned, and the identity holds there only to the solvers' rounding. The check therefore uses 1e-6 at the scored GNSS epochs and a 1e-4 sanity bound in the gap (amendment 5, user-accepted).

**C9 (source and derived). Residual-based meats tend to be too small.** Post-fit residuals are smaller than the errors because the fit absorbs part of them; the resulting sandwich is biased low in finite samples (MacKinnon & White 1985; Cameron & Miller 2015 for clustered data and few clusters). Derived: at the optimum the normal equations force the scores to sum to zero, `Σ_i g_i = 0`, and in a smoother each epoch's state absorbs the slowly varying part of its own measurements' errors, so long-lived errors leave little trace in the residuals. In the synthetic tests the sandwich reaches 0.72 (per-satellite AR(1), ρ = 0.8) and 0.78 (common mode) of the Monte Carlo variance, against 0.11 for the model covariance. On the real data the effect may be stronger, which is what diagnostic F measures. This is the main reason probe A can fall short, and it is reported as such, not corrected.

**C10 (derived). Frame.** GTSAM's Pose3 covariance is in the tangent space, translation part in the body frame; the sandwich block is rotated to ENU as `R C Rᵀ`, exactly as for the existing marginals (`fusion.solve_batch`).

## 3. The lag rule and how the autocorrelation values are computed

**Input** (truth-free): the code factors of the converged graph. In the runner this is computed inside the solve; the numbers below were reproduced from the saved `results/full_sequence/stage_c_robust/gogps_cauchy/graph.json`.

1. For each admitted code at epoch `t` of satellite `s`: `z = r / √v`, with `r` the post-fit residual (`code_residuals_m`) and `v` the goGPS variance (`code_variances_m2`); Cauchy weight `w = k²/(k² + z²)`; **score `ψ = w z`** (the scalar that multiplies `a_i` in the meat, C2).
2. **Tracks:** for each satellite, the maximal runs of consecutive graph epochs at which it is admitted; any missing epoch ends the track. Result: 467 code tracks with 10,197 codes; median track length 5 epochs; 80 tracks of at least 31 epochs hold 7,889 codes.
3. **Pooled, pair-normalized autocorrelation at lag `l`:** `ρ(l) = Σ ψ_t ψ_{t+l} / √(Σ ψ_t² · Σ ψ_{t+l}²)`, every sum taken over the pairs `(t, t+l)` that exist inside any track at that lag. No mean is removed, because scores are not a stationary signal around a track mean; removing it would subtract exactly the slow component the probe is about.
4. **Rule:** `L` = the smallest lag with `ρ(l) ≤ e⁻² (0.135)`, searched up to lag 120 (error if not reached).

**Values on goGPS + Cauchy (5 Nov 2026):** ρ = 0.92, 0.71, 0.56, 0.35, 0.26, 0.24, 0.16 at lags 1, 5, 10, 20, 30, 40, 60 (3,528 pairs at lag 60); first lag at or below 0.135 is **63**.

**Correction of the 4 Nov numbers.** The decision note and the first version of the specification quoted 0.14 at lag 30 and "about L = 30". That came from a different estimator: the score `√w z` instead of `w z`, and the denominator `Σ ψ²` over *all* samples instead of over the pairs that exist at that lag. Half the tracks are 5 epochs or shorter; they add to the denominator at every lag but have no partner beyond their length, which pulls the value towards zero at long lags (0.14 against 0.39 at lag 30 for the same `√w z` series). The pair-normalized form measures how fast the error of one satellite decorrelates, which is what the window should cover. `test_pair_normalized_autocorrelation_ignores_short_tracks_without_partners` shows that adding 500 two-sample tracks leaves it unchanged. The step 4 rule (`L_e = 6`) differs again: it removed each track's mean and used only tracks of at least 60 epochs.

**Why e⁻² (assumption).** No published bandwidth rule fits this data: Newey–West (1994) and Andrews (1991) automatic bandwidths assume one long stationary series, not 467 short tracks. e⁻² is the lag by which an AR(1) process has lost all but 13.5% of its correlation (two correlation times); Bartlett weights already down-weight lags near `L`. The fixed `L = 30` case (`sandwich_track_L30`) shows how much the verdict depends on this choice.

## 4. How the expectations were derived (before any run)

1. **Meat against model information, scalar proxy** (truth-free, ignores geometry): per-track Bartlett sum of `ψ_t ψ_{t+l}` divided by `Σ w` (the model information of the same rows in whitened units). Code: 0.23 at lag 0 (post-fit scores carry only a quarter of the modelled information), 2.9 at `L = 30`, 3.9 at `L = 63`. Doppler (L2, `ψ = z`): 4.5–4.8. The 4 Nov note used `√w z` and a denominator of 1 and quoted 5.2 and 7.1; corrected here.
2. **From information to position variance:** if all GNSS information were inflated by `c²`, the position variance would grow by `c²`; the IMU and priors are unchanged, so the effective `c²` lies below the GNSS ratios: assumed 2 to 4.
3. **Coverage and NLL from the comparator's scored NEES** (disclosed: uses goGPS + Cauchy's existing truth-scored distribution, mean NEES 23.9, median 13.6). For a uniform inflation `Σ → c²Σ` in 2D, `NEES → NEES/c²` and mean NLL changes by `ln c² − ½ (1 − 1/c²) · mean NEES`: −5.3 for `c² = 2` and −7.6 for `c² = 4`, so 14.2 → 6.7–9.0; coverage95 becomes the share of NEES at or below `5.99 c²` (12 to 24), between 0.45 and 0.65 given the comparator's 0.41 at 9.21 and 0.50 at 13.6; coverage68 the share at or below 4.6 to 9.2, about 0.20 to 0.41. A non-uniform inflation (more where residuals are correlated) can do better or worse, so the NLL range is widened upward.

## 5. Verification summary

| Check | Where | Status |
| --- | --- | --- |
| Robust row = `√w`, score = `−ψ a` | `test_sandwich.py` | passes |
| Identity, small graphs (L2 and Cauchy) | `test_sandwich.py` | passes, < 1e-8 |
| Identity, real factor types; estimate unchanged by the hook | `test_doppler_fusion.py` | passes, < 1e-6 |
| Identity at full size (786 poses) | timing run, 5 Nov 2026 | 2e-14, 55 s, 0.36 GB |
| Per-satellite AR(1): sandwich vs Monte Carlo | `test_sandwich.py` | 0.72 (model 0.11) |
| Common mode: epoch aggregation vs Monte Carlo | `test_sandwich.py` | 0.78 (per-track 1.59) |
| Track splitting, pair-normalized autocorrelation, lag rule on AR(1) | `test_sandwich.py` | passes |
| Null re-solve on the real data | `make_cases.py`, check 1 | identical (final cost 12398.76, 786 positions and covariances) |
| Identity on the real data | `make_cases.py`, check 2 | GNSS epochs 8.1e-8; gap 4.6e-6 (amendment 5) |

## 6. References

- Huber, P. J. (1967). The behavior of maximum likelihood estimates under nonstandard conditions. *Proc. Fifth Berkeley Symposium on Mathematical Statistics and Probability* 1, 221–233.
- Huber, P. J. (1973). Robust regression: asymptotics, conjectures and Monte Carlo. *Annals of Statistics* 1(5), 799–821. [doi:10.1214/aos/1176342503](https://doi.org/10.1214/aos/1176342503)
- Huber, P. J. (1981). *Robust Statistics*. Wiley (p. 173: covariance estimators of regression M-estimates; reproduced in the [SAS ROBUSTREG documentation](https://support.sas.com/documentation/cdl/en/statug/66103/HTML/default/statug_rreg_details01.htm)). Not opened.
- White, H. (1982). Maximum likelihood estimation of misspecified models. *Econometrica* 50(1), 1–25. [jstor 1912526](https://www.jstor.org/stable/1912526)
- Newey, W. K., & West, K. D. (1987). A simple, positive semi-definite, heteroskedasticity and autocorrelation consistent covariance matrix. *Econometrica* 55(3), 703–708. [jstor 1913610](https://www.jstor.org/stable/1913610)
- Andrews, D. W. K. (1991). Heteroskedasticity and autocorrelation consistent covariance matrix estimation. *Econometrica* 59(3), 817–858. [jstor 2938229](https://www.jstor.org/stable/2938229)
- Newey, W. K., & West, K. D. (1994). Automatic lag selection in covariance matrix estimation. *Review of Economic Studies* 61(4), 631–653. Not opened.
- Driscoll, J. C., & Kraay, A. C. (1998). Consistent covariance matrix estimation with spatially dependent panel data. *Review of Economics and Statistics* 80(4), 549–560. [doi:10.1162/003465398557825](https://doi.org/10.1162/003465398557825)
- Liang, K.-Y., & Zeger, S. L. (1986). Longitudinal data analysis using generalized linear models. *Biometrika* 73(1), 13–22. [doi:10.1093/biomet/73.1.13](https://doi.org/10.1093/biomet/73.1.13)
- Cameron, A. C., & Miller, D. L. (2015). A practitioner's guide to cluster-robust inference. *Journal of Human Resources* 50(2), 317–372. [doi:10.3368/jhr.50.2.317](https://doi.org/10.3368/jhr.50.2.317)
- MacKinnon, J. G., & White, H. (1985). Some heteroskedasticity-consistent covariance matrix estimators with improved finite sample properties. *Journal of Econometrics* 29(3), 305–325. [doi:10.1016/0304-4076(85)90158-7](https://doi.org/10.1016/0304-4076(85)90158-7)
- GTSAM `noiseModel::mEstimator::Base` (reweighting with `sqrtWeight`): [doxygen](https://gtsam-jlblanco-docs.readthedocs.io/en/latest/_static/doxygen/html/classgtsam_1_1noiseModel_1_1mEstimator_1_1Base.html); behaviour checked numerically against GTSAM 4.3 (C2).
- Petovello et al. (2009), J. Geodesy 83:51–56 (already in the project sources): ignoring time-correlated GNSS errors gives optimistic covariances; the physical motivation for C4–C5.
