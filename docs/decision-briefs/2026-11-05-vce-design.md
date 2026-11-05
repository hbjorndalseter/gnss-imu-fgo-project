# Decision brief: VCE design choices after the feasibility checkpoint (5 Nov 2026)

Context: [VCE feasibility derivation](../../experiments/vce_feasibility/derivation.md), PR #77. The four questions were first listed in derivation section 9; this brief explains them and records the owner's follow-up questions. Format: [decision briefs](README.md).

Owner constraints stated in this discussion (5 Nov): the method should remain computationally feasible for a real-time system in principle, so added computation needs careful justification; nothing should be fitted to Medium-specific properties (such as its ~60 s error correlation) that may not transfer to other environments.

The current implementation is an offline batch method: one graph over the whole drive, and components that use a satellite's whole track, including epochs after the one being weighted. It is not causal as implemented. D42 already excludes any live/online claim for the batch smoother. Published real-time relatives exist (recursive LS-VCE, [Zangeneh-Nejad et al. 2017](https://doi.org/10.5194/isprs-archives-XLII-4-W4-531-2017); recursive VCE with a Kalman filter, [Zhang & Lu 2021](https://doi.org/10.1007/s10291-020-01060-4)). So "real-time feasible in principle" can be argued by reference to them, not demonstrated by this code.

---

## Decision 1: which start defines the adaptive cells (A-L2, A-C)

**What is decided.** The weights used for the preliminary solve from which VCE estimates the map. Affects only the A cells, and what the A-versus-G contrast can claim.

**Why it comes up.** On the 120 s smoke, single-pass maps from the uniform and goGPS starts differ (18% of code rows by more than 1.5×). After one relinearization they coincide (median difference < 0.1%). Evidence: [results log, VCE smoke](../../notes/results.md), derivation section 5.

**Why the uniform start reaches the goGPS result (owner question).** Agent reasoning, consistent with the smoke and synthetic results:

1. **The answer is set by the data.** For a given grouping, VCE estimates the variances that make each component's weighted residuals match its redundancy (Σz² = Σr). That point is defined by the measurements and the model, not by the starting weights. Within one linearization this is confirmed synthetically: different starts converge to the same map to 5e-12.
2. **The start only decides where the graph is linearized.** VCE works on a linear approximation of the graph around the preliminary trajectory. The goGPS weights are already a reasonable guess of satellite quality: low-elevation and low-C/N0 signals, which are often the reflected ones, are down-weighted. So the goGPS trajectory is already close to where the VCE-weighted solution ends up, and the approximation holds there.
3. **Uniform weights trust bad satellites as much as good ones.** The uniform preliminary trajectory is 12 m away. Inside VCE's linear re-solves the states then move about 12 m, too far for the linear approximation to be accurate (attitude and IMU terms are nonlinear). One more nonlinear solve with the new map fixes that, and the result lands where goGPS started.

So **goGPS acts as a starting point, not as part of the model.** The converged map carries no goGPS weighting. It is the observations' estimate, and the uniform-start run is evidence of that.

**Options:**

- **(b) goGPS start, single pass.** Cheapest, and closest to real-time cost: one nonlinear solve, one VCE run and the final solves. D42 unchanged. The goGPS dependency is limited to the starting point, which can be shown once.
- **(a) Uniform start plus relinearization.** Removes even the starting-point dependency, but costs one extra VCE and one extra nonlinear solve per dataset, adding iteration the real-time aspect argues against.
- **(c) Both declared, one primary.** Most informative, most expensive.

**Recommendation (revised 5 Nov after the owner's real-time constraint):**

- **(b) goGPS start, single pass, as the method.**
- Add a **one-off, offline, truth-free validation** on the full Medium drive: run the uniform start plus one relinearization once, and report how far its map is from the goGPS single-pass map. This is evidence that the map doesn't depend on goGPS, not part of the method. If they disagree on the full drive, revisit before freezing.

*Superseded recommendation:* uniform start plus one relinearization as primary. It was driven by the owner's goal of a goGPS-independent comparison, before the real-time constraint was stated. The evidence above shows that independence can be demonstrated once instead of paid for in every run.

**Where it comes from.** Measured: smoke and relinearization runs, synthetic start case. Theory: the LS-VCE/REML fixed point (derivation section 2). Agent reasoning: the explanation of *why* goGPS is close (point 2) is plausible but not separately tested.

**Status.** Open; owner still asking about it.

---

## Decision 2: relinearization in the method (amendment to D42)

**What is decided.** Whether the method repeats "nonlinear solve with the map → re-estimate VCE" one or more times, which D42's initial design excludes.

**Why I recommended it.** Only as the price of making the uniform start converge (decision 1, option a). With the goGPS start, relinearization changes the map by about 2% (median) on the smoke. That's a small refinement whose accuracy effect is unknown, and it doubles stage-1 cost.

**Options:**

- **(i) No relinearization in the method.** D42 unchanged, cheapest. The one-off validation from decision 1 remains as an offline check.
- **(ii) One fixed extra pass.** Converged a little better; doubled cost.
- **(iii) Repeat until the map stops changing, with a cap.** Strongest convergence claim; most cost.

**Recommendation (revised):** (i) if decision 1 is (b). Relinearization then appears only in the one-off validation.

**Where it comes from.** Measured: goGPS single pass vs relinearized, median |Δ log θ| 0.018 and p95 0.117 (derivation section 5). No published source found yet for alternating VCE and nonlinear factor-graph solves; that's one more reason not to rely on it.

**Status.** Open; depends on decision 1.

---

## Decision 3: how the adaptive model groups measurements into variance components

**Scope (owner question).** Yes: this concerns only the adaptive model (the A cells). Uniform and goGPS cells have no components.

**What is decided.** Which measurements share one estimated variance (a "component"), and how much information a component needs before it's estimated on its own rather than pooled with others of the same constellation.

**On the 60 s correlation (owner concern).** Agreed: no block length or threshold should be chosen from Medium's measured correlation; that would be fitting to Medium. The 60 s figure was only the reason why short blocks would be noisy, not a proposed setting. The correlation-corrected threshold option is withdrawn for that reason.

What transfers is a statistical precision target: under independent errors a component's relative precision is about √(2/r), which holds in any environment. Correlation makes the real precision worse; that's reported as a limitation, not tuned away.

**Options, with the real-time aspect:**

- **(a) Whole track** (current).
  - Best precision; separates persistent per-satellite quality (VCE) from short outliers (Cauchy).
  - Non-causal: a satellite's variance uses its whole pass, including the future. Offline only.
- **(b) Causal running estimate.**
  - Each epoch's variance comes only from that satellite's track up to that epoch (the satellite stays pooled until it has enough redundancy, a statistically defined version of your "switch on after enough data" idea).
  - Closest to real-time and published recursive VCE.
  - Needs implementation, and early estimates are imprecise.
- **(c) Fixed blocks** (non-causal unless trailing).
  - Their length would itself be a tuned constant; not recommended.

**Threshold.** A precision target, not a Medium property. For example r ≥ 10 means about ±45% nominal precision; r ≥ 20 about ±32%.

**Recommendation.** Not yet. (a) is ready and is the stronger offline estimator; (b) fits the real-time aspect better but is new work. Questions to settle first:

1. Must the study's adaptive cell itself be causal, or is an offline estimator plus a cited real-time relative enough?
2. Which precision target do you consider meaningful?

**Where it comes from.** Measured: synthetic block and correlation cases, smoke pooling rates (derivation sections 4 and 8). Sources: Teunissen & Amiri-Simkooei 2008 (precision formula); the recursive VCE papers above (real-time relatives).

**Status.** Open; owner not ready to decide.

---

## Decision 4: Doppler weighting

**Owner decision (5 Nov):** keep 1 m/s for all six cells, because it is a fair matched comparison and estimating another unknown adds too much work. Recorded as [D44](../decisions.md#d44--nov-5--doppler-sigma-fixed-for-all-cells). Report the Doppler variance factor from the full Medium run as a diagnostic.

**Owner question: are there published runtime methods for estimating Doppler (measurement) noise?** Yes. Examples:

- **Adaptive Kalman filtering for INS/GPS.** Innovation-based adaptive estimation tunes the measurement-noise covariance R (and/or process noise Q) online from the filter's innovations ([Mohamed & Schwarz 1999](https://doi.org/10.1007/s001900050236)).
- **Recursive VCE** (Zangeneh-Nejad et al. 2017; Zhang & Lu 2021, above).
- **Incremental covariance estimation in factor graphs** ([Watson et al.](https://arxiv.org/abs/1906.04055) and their incremental extension).

A known weakness: innovation-based estimates are noisy and sensitive to coloured (correlated) noise and to changes in the tracked satellites ([Ding et al. 2007](https://doi.org/10.1017/S0373463307004316)), the same limitation found for VCE here. They exist, but adding one would be another adaptive component and outside the accepted scope, which is consistent with D44.

**Fairness caveat.** The fixed Doppler weight is identical in every cell, so the matrix stays matched. VCE's absolute code scale is still estimated relative to it, so native-scale statements about the A cells carry that condition.

**Status.** Decided (D44).
