# Sprint 02: weighting comparison (Stage C)

> **Historical (Stage C, 21 Oct–5 Nov 2026).** Governs the Stage C experiments and the D35/D37 credibility rules that D53 carries forward. Superseded for new work by [sprint 03](03-uncertainty-model-comparison.md). Current work: [status](../status.md).

> Historical protocol for the original Stage C comparisons. For work authorized on 5 Nov 2026, see [sprint 03](03-uncertainty-model-comparison.md) and [status](../status.md). Original thresholds and outcomes below remain unchanged.

Comparison-sequence steps 2–4 in the [overview](../project-overview.md#comparison-sequence): classical variance models, robust losses, then adaptive per-satellite reliability. Every method runs on the frozen Stage B baseline ([D32](../decisions.md#d32--oct-21--stage-b-gono-go-after-three-prs)): same receiver, constellations, factors, lever arm, IMU noise, seeds, epochs and scorer. Only the code-noise model or loss changes. Comparisons use the 656 GNSS epochs; the 130 s receiver gap is a receiver malfunction and is excluded from evaluation ([D38](../decisions.md#d38--oct-22--the-130-s-receiver-gap-is-excluded-from-evaluation)), reported only as a labelled outage diagnostic.

Started 22 Oct 2026. Check 5 done; check 3 accepted (D35); check 1 not failed; steps 2–3 done (best 6.48 m at GNSS epochs, nothing calibrated). Step 4, adaptive reliability, next.

## Falsification checks (user-agreed 21 Oct 2026, D33)

The work should meet resistance before it is believed. These checks are designed so that each one can fail, and each failure has a declared consequence. Thresholds marked *to be fixed* must be written here before the corresponding results are computed.

| # | Question | Test | If it fails |
| --- | --- | --- | --- |
| 1 | Is the pipeline credible? | Add classical elevation/C/N0 weighting close to the goGPS model used by GraphGNSSLib, the GNSS-only FGO behind the published ~8 m RMSE ([Hsu et al. 2023](https://navi.ion.org/content/navi/70/4/navi.602.full.pdf), Table 6; [Wen & Hsu 2021](https://arxiv.org/pdf/2106.01594)). Expect roughly 8–10 m horizontal RMSE on the frozen graph. | Likely implementation fault: the D32 reopening trigger applies and Stage B reopens before any further comparison. |
| 2 | Is our adaptive method competitive on accuracy? | Compare against published adaptive results on UrbanNav, e.g. adaptive Barron loss in tightly coupled FGO, 8.13 m ([Ahmadi et al. 2025](https://arxiv.org/html/2511.23017v1)), and learned GNSS-only weighting, 4.71 m mean ([Qian et al. 2026](https://arxiv.org/html/2605.06100v2)), stating metric and epoch differences. | Accuracy is not a headline claim; report it as comparable or worse. The contribution must rest on checks 3–4. |
| 3 | Is our uncertainty more credible? | Covariance consistency against truth for baseline, classical, robust and adaptive models. Metric(s), reference-uncertainty treatment and pass thresholds: **proposed 22 Oct 2026 (D35), awaiting the user's acceptance**, in [credibility metric and thresholds](#credibility-metric-and-thresholds-check-3-accepted-22-oct-2026-d35). Fixed before any Stage C result. | The core claim fails; report it as a negative result. |
| 4 | Does it hold in an unseen environment? | Tune on Medium only; evaluate on HK-Deep without retuning (Stage D). | Generalisation fails; results are limited to the development scene. |
| 5 | Has it already been done? | Bounded literature check for tightly coupled GNSS/INS with per-satellite adaptive weighting **and** uncertainty-credibility evaluation, before the adaptive method is designed. Record the search strings, databases and closest papers in [notes/results.md](../../notes/results.md). **Done 22 Oct 2026: gap open but narrow, and contested** ([results](../../notes/results.md#2026-10-22--stage-c-check-5-bounded-literature-check-gap-open-but-narrow-and-contested)). | The gap is closed; reframe the question with the user before continuing. |

## Expected results, declared before Stage C (user-agreed 22 Oct 2026, D34)

Written before any Stage C run, so the outcome can surprise in either direction. Metric: horizontal RMSE at the 656 GNSS epochs of the frozen baseline (13.49 m), scored as in Stage B.

| Step | Expected range | Basis |
| --- | --- | --- |
| Check 1: classical elevation/C/N0 (goGPS-style) weighting | **9.5–10.5 m** | 23–29% reductions reported for classical/robust weighting: Cauchy in tightly coupled FGO on UrbanNav, −23% ([Ahmadi et al. 2025](https://arxiv.org/html/2511.23017v1)); elevation → goGPS model on the same drive, −29% mean ([Qian et al. 2026](https://arxiv.org/html/2605.06100v2)). C/N0 weighting alone gave −8% in London ([Groves & Jiang 2013](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/AD1F8EFE7138F75114175AB26193D8FA/S0373463313000350a.pdf/height-aiding-cn0-weighting-and-consistency-checking-for-gnss-nlos-and-multipath-mitigation-in-urban-areas.pdf)). |
| Check 2: adaptive per-satellite reliability | **8–10 m** | Best published adaptive tightly coupled result, −41% (adaptive Barron, Ahmadi et al.); below 8 m needs the gains of learned or credibility-supervised methods (−42 to −56% mean, Qian et al.). |

**Our own data.** Outside the two street-canyon stretches (seconds 0–100 and 400–520) the baseline is already 6.6 m RMSE (436 epochs); inside them it is 21.4 m (220 epochs). Weighting acts mainly on the canyons: cutting their error by 30% gives about 10.2 m overall, by 50% about 8.2 m. Below 8 m requires more than halving it.

**Not expected to change:** the IMU-only gap (no GNSS to weight) and most of the height bias (+40 m; Groves & Jiang needed height aiding for large vertical gains).

**Rule.** A result outside its range is investigated before it is believed, in either direction: a much larger gain can also come from a bug or from leakage of truth into tuning. These ranges are expectations, not acceptance thresholds; the freeze (D32) does not depend on them.

**Excluded framing.** "Per-satellite weighting improves accuracy over our own unweighted baseline" is not reported as a contribution: it is established in the literature. The research gap is the combination stated in the user's Notion working research question: satellite-level reliability in tightly coupled GNSS/IMU with statistically credible uncertainty across environments/receivers.

## Credibility metric and thresholds (check 3, accepted 22 Oct 2026, D35)

**User-accepted in conversation, 22 Oct 2026** (option B band, IMU point as primary, 0.6 m allowance, comparators as below), after reading the decision note in the user's Google Drive. Committed before any covariance of the frozen baseline or of a Stage C method was compared with truth.

**What is judged.** The predicted horizontal (East–North, 2D) position covariance at each of the 656 GNSS epochs, against the error to truth at the same epochs. Horizontal only, matching CredibleDFGO and the accuracy metric; the vertical is reported as a 1D diagnostic but not gated, because the +38 m height bias is present in plain WLS and is not a weighting effect. The 130 s IMU-only gap is reported separately and not gated: there is no GNSS to weight there.

**Covariance and point.** The GTSAM marginal of IMU position, rotated to ENU, paired with the **IMU-point error** (primary): error and covariance then describe the same point. Sensitivity: antenna-point error with the same covariance (the Stage B accuracy scoring point; 0.91 m lever arm). A verdict must agree under both, otherwise it is reported as undetermined. Accuracy metrics stay at the antenna as in Stage B (the two differ by 0.05 m RMSE).

**Reference uncertainty.** Add the truth's reported per-epoch `SDEast`/`SDNorth` (maintainer export, [issue #53](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/53#issuecomment-1873209155), median about 0.1 m, at most 0.36 m) as a diagonal reference covariance, interpolated like the truth. The truth export point is unconfirmed: every documented interpretation places it within about 0.6 m of the IMU horizontally (SPAN centre about 0.14 m below the IMU, or the rear antenna about 0.56 m behind it; [calibration contract](../calibration-contract.md#reference-trajectory)). Every verdict is therefore repeated with an extra isotropic (0.6 m)² per axis; a verdict that flips is reported as undetermined.

**Metrics** (d = 2, error e and covariance Σ per epoch, NEES = eᵀΣ⁻¹e):

1. **Coverage (primary calibration):** fraction of epochs with NEES at or below the χ²₂ quantiles for 68.3%, 95% and 99% (2.30, 5.99, 9.21). Below nominal means overconfident, above means underconfident; the direction is always stated.
2. **Mean NLL (primary comparison):** ½(ln|Σ| + NEES + 2 ln 2π), natural log, as CredibleDFGO Eq. 21. A proper scoring rule, so it rewards both calibration and sharpness.
3. **Secondary, reported but not gated:** energy score (1000 samples per epoch, seed 0); axis-wise P(|e| ≤ 1σ) and P(|e| > 3σ) for comparison with CredibleDFGO; mean and median NEES (nominal 2); all metrics split into the canyon (0–100 s, 400–520 s) and open stretches used in D34.
4. **Intervals:** every metric and paired difference with the moving-block bootstrap (30 s and 60 s blocks, 4000 draws, seed 0), as in D32; blocks never cross a jump in recording time such as the receiver gap (`times=` in `evaluation/block_bootstrap.py`, 22 Oct 2026).

**Thresholds.**

- **T1, calibrated (per method):** 95%-region coverage at least 0.85 **and** 68%-region coverage in [0.45, 0.88], point estimates. Revised the same day from a first draft (95% in [0.90, 0.99], 68% in [0.58, 0.78]) after a [simulation](../../experiments/credibility_thresholds/README.md) showed that, with errors correlated over about a minute, the first draft would reject a perfectly calibrated method in about half of all drives. The revised band passes a calibrated method in 90–98% of simulated drives and always rejects a factor-2 error in either direction. Finer calibration claims are left to HK-Deep (check 4).
- **T2, more credible than (adaptive vs a comparator):** the paired 95% interval of the mean-NLL difference lies entirely below zero at both block lengths, **and** the adaptive method's |coverage₉₅ − 0.95| is no larger than the comparator's. Comparators: the frozen baseline and the best classical or robust model from steps 2–3 (best by mean NLL).
- **T3, no accuracy trade:** the paired interval of the horizontal RMSE difference (adaptive minus comparator) does not lie entirely above zero.

**Verdict for check 3.** *Pass*: the adaptive method meets T1, and T2 and T3 against both comparators. *Partial*: T2 and T3 met but not T1; reported as "more credible, not calibrated", not as the headline. *Fail*: otherwise; reported as a negative result (D33).

**Not allowed.** No covariance scale factor fitted to truth on Medium: that would calibrate by construction. A global inflation is allowed only if it is computed without truth (e.g. from post-fit residual statistics) and declared before the run, or fitted on Medium and judged on HK-Deep under check 4.

**Implementation.** `python -m gnss_imu_fgo.evaluation.credibility RUN_DIR TRUTH TRUTH_WITH_STD [--compare OTHER_RUN_DIR] --output ...` (`evaluation/credibility.py`), with synthetic tests for calibrated, overconfident and underconfident Gaussians. It reads `graph.json` and `summary.json` of a run, recovers the run's ENU frame from the saved antenna and IMU positions, and reports T1 per point and covariance variant, T2/T3 against a comparator, plus vertical and IMU-only-gap diagnostics. The frozen baseline was scored on 22 Oct 2026: 95% coverage 0.16, mean NLL 57.9, T1 fail (overconfident about 10×; [results](../../notes/results.md)). This is the reference for T2.

## Truth-free residual scaling (user-accepted 22 Oct 2026, D37)

Declared before any scaled result was computed. Every model (baseline, classical, robust, adaptive) is also scored with its covariance multiplied by one truth-free factor from its own post-fit residuals:

- **Estimator.** `k2_code` = mean over all admitted codes at GNSS epochs of (post-fit residual / sigma used by the graph)², with the per-observation variance when one was used. No degrees-of-freedom correction (undefined when the IMU couples epochs). Reported scaled variants: covariance × `k2_code`, plus truth SD, with and without the 0.6 m allowance, at both points (`evaluation/credibility.py`, `residual_scaled_*`). `k2_doppler` is computed the same way for the Doppler factors and reported, not applied.
- **Expectation.** Residuals of a smoother understate errors that persist for about a minute, so `k2_code` is expected to be biased low; scaling should help but not reach T1. A truth-fitted factor stays forbidden (D35).
- **Use.** T1 is reported raw and scaled. Scaled variants count as comparators for T2: an adaptive method must beat the best classical or robust model both raw and residual-scaled.
- **Trigger for the iterated version** (variance-component estimation: separate code and Doppler factors, re-solve until both change by less than 5%, each iteration a full run). **Amended by the user on 22 Oct 2026** after the first scaled results: run it only if the adaptive method's credibility advantage over the best classical or robust model depends on scaling, i.e. T2 holds raw but not residual-scaled, or the reverse. Then a re-solved classical comparator decides the headline claim. The original triggers (scaled 95% coverage 0.75–0.85; an NLL rank reversal between models; a code/Doppler factor ratio above 4) were retired: on 22 Oct the rank-reversal trigger fired for goGPS against elevation while every scaled coverage stayed below 0.5, the rule did not say which clause won, and the reversal was within the bootstrap noise (scaled NLL 22.1 against 19.8, intervals about ±15). The iterated version was therefore not run for the classical models.

## Check 1 and step 2 cases (declared 22 Oct 2026, before any run)

goGPS elevation/C/N0 (check 1), elevation-only and C/N0-only (Chen et al. 2023) variance factors on the frozen graph, each scaled to the baseline's geometric-mean variance so only the relative weighting changes. Definitions, sources and the run command: [experiment](../../experiments/stage_c_classical/README.md). Scored for accuracy against D34 (gogps 9.5–10.5 m) and for credibility (D35, T2/T3 against the frozen baseline).

**Outcome (22 Oct 2026):** gogps 8.67 m, elevation 10.41 m, cn0 8.16 m horizontal RMSE; mean NLL 21.9 / 28.2 / 28.9 against 57.9; all T1 fail, all T2 and T3 met against the baseline. gogps fell below its D34 range and was investigated (no fault; the range was conservative). **Check 1 not failed** (8–10 m expected), Stage B stays closed. gogps is the classical comparator for T2. Details: [results](../../notes/results.md).

## Step 3 robust-loss cases (declared 22 Oct 2026, before any run)

Huber (k = 1.345) and Cauchy (k = 2.3849) on the whitened code residual, on the uniform baseline and on the goGPS model; standard constants, not tuned. Expectations: uniform + Huber 12.5–14.5 m, uniform + Cauchy 10–11.5 m, goGPS + Cauchy 7.5–8.7 m, goGPS + Huber 8.0–9.0 m (from Ahmadi et al. 2025); T1 still expected to fail. Definitions and command: [experiment](../../experiments/stage_c_robust/README.md).

**Outcome (22 Oct 2026):** all four better than expected and investigated (no fault): goGPS + Cauchy 6.48 m, goGPS + Huber 6.63, uniform + Cauchy 7.55, uniform + Huber 8.55 m at the GNSS epochs. The IMU-only gap worsens to 48–81 m (full drive 20.7–33.7 m against 15.1 for goGPS), through the weakly observable accelerometer bias. Nothing reaches T1 (best scaled coverage 0.65). **Comparators for step 4 (D35/D37): goGPS + Cauchy (best raw NLL) and uniform + Cauchy (best residual-scaled NLL).** Details: [results](../../notes/results.md).

## Step 4 adaptive cases (declared 4 Nov 2026, before any run, D39)

Residual-history reliability `m` and AR(1) correlation inflation `f` on top of goGPS + Cauchy; cases `adaptive_m`, `adaptive_f`, `adaptive_mf` (proposed) and `adaptive_mf_w61` (window sensitivity). Expectations: 6.0–7.5 m at the GNSS epochs; raw 95% coverage 0.45–0.80 and mean NLL 6–12 for `adaptive_mf`; T1 not expected to pass. Judged by T1, T2 against goGPS + Cauchy (raw) and uniform + Cauchy (scaled), T3, and the D37 trigger. Specification: [experiment](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/evaluation-frozen/experiments/stage_c_adaptive/README.md).

## Order of work

1. Check 5 (literature) and fixing check 3's metric and thresholds; neither needs new runs. Expected accuracy ranges are already declared (D34).
2. Check 1: classical models on the frozen baseline.
3. Robust losses as a separate dimension.
4. Adaptive reliability (design informed by check 5), then checks 2 and 3.
5. Check 4 belongs to Stage D.

Every result is reported with a moving-block bootstrap interval and a paired comparison on identical epochs (D32 condition 3).
