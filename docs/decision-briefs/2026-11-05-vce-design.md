# Decision brief: VCE design choices after the feasibility checkpoint (5 Nov 2026)

Context: [VCE feasibility derivation](../../experiments/vce_feasibility/derivation.md), PR #77. The four questions were first listed in derivation section 9; this brief explains them and records the owner's follow-up questions. Format: [decision briefs](README.md).

Owner constraints stated in this discussion (5 Nov): real-time feasibility is *desired, not required*. Offline processing is accepted where it serves the research goal, and the study does not claim this pipeline runs in real time ([D46](../decisions.md#d46--nov-5--offline-estimator-accepted-real-time-desired)). Added computation still needs a reason; nothing should be fitted to Medium-specific properties (such as its ~60 s error correlation) that may not transfer to other environments.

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

**Status.** Decided 5 Nov: goGPS start ([D47](../decisions.md#d47--nov-5--gogps-start-and-track-definition)). Earlier note: since offline processing is accepted (D46), the cost argument against (a) is weaker than first stated. The recommendation stands because (b) and (a) give the same map and the one-off validation still shows independence, but (a) or (c) is now a legitimate choice if a goGPS-free method matters more than the cost.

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

**Status.** Decided 5 Nov: (i), no relinearization in the method ([D48](../decisions.md#d48--nov-5--no-relinearization-precision-threshold-20-with-sensitivity-10)). The one-off uniform-start validation remains a proposed offline check, not a method step.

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

**Owner decision on causality (5 Nov, D46):** an offline estimator plus a cited real-time relative is enough, so the non-causal whole-track option (a) is admissible. Remaining open: the precision threshold, explained below.

### The precision threshold in detail

**What it does.** Each code measurement contributes a *redundancy number* rᵢ between 0 and 1: the share of it not used up fitting the states (on the smoke the average is 0.80). A component's redundancy r is the sum over its measurements, roughly "how many independent residuals it has". If r is below the threshold `min_redundancy`, the component gets no variance of its own. Its measurements join a constellation pool (one shared variance for, say, all short GPS tracks), then an all-GNSS pool, then their most confounded partner. The check is repeated during iteration, because a component can lose redundancy as weights change.

**What a threshold value means.** Under independent errors the relative SD of an estimated variance is about √(2/r) (Teunissen & Amiri-Simkooei 2008, Eq. 73). The sigma (square root), which sets the weight, is about half as uncertain:

| `min_redundancy` | relative SD of variance | relative SD of sigma | ≈ track length needed at 1 Hz (r ≈ 0.8 per epoch) |
| ---: | ---: | ---: | ---: |
| 5 | 63% | 32% | 6 epochs |
| 10 | 45% | 22% | 13 epochs |
| 20 | 32% | 16% | 25 epochs |
| 30 | 26% | 13% | 38 epochs |
| 50 | 20% | 10% | 63 epochs |
| 100 | 14% | 7% | 125 epochs |

These are nominal: with correlated errors the real scatter was 2–17× larger in the synthetic checks. The table is a statistical property, the same in any environment, so choosing from it is not fitting to Medium.

**What it costs in adaptivity on Medium** (truth-free count from the saved full-drive goGPS run, `results/full_sequence/stage_c_classical/gogps/graph.json`: admitted satellites per epoch only; approximation r ≈ 0.8 per row):

- The drive has 10,197 code rows in 467 tracks. Tracks are mostly short: median 5 epochs, 90th percentile 62, maximum 557. Satellites drop out briefly in canyons, and each dropout starts a new track.
- Rows that would be pooled: 6.6% at 5, 12.4% at 10, 19.0% at 20, 25.3% at 30, 37.8% at 50, 64.3% at 100.
- Most tracks (72–90%) are pooled at any reasonable threshold, but they are short and hold few rows.
- Precise satellites can lose redundancy during iteration, so the real pooled share is somewhat higher than these counts.

**What goes wrong at each end.**

- **Too low:**
  - Weights come from few residuals and are noisy.
  - A badly underestimated variance gives one satellite a large weight, the "collapse" seen on the smoke (C07) and in the correlated synthetic cases. This is the real danger: weighted least squares stays unbiased with imperfect weights (standard least-squares property), so moderate weight noise costs mainly some efficiency, but an extreme weight lets one bad satellite dominate.
- **Too high:**
  - More measurements share a constellation-level variance, so the adaptive model moves toward "one variance per constellation", which sits between uniform and fully adaptive.
  - This weakens the A-versus-G contrast but does not invalidate it.

**Options.**

| Option | Sigma precision | Rows pooled | Character |
| --- | --- | --- | --- |
| (i) `min_redundancy` 10 | ±22% | ~12% | most adaptive; relies on the floor against collapse |
| (ii) `min_redundancy` 20 | ±16% | ~19% | middle |
| (iii) `min_redundancy` 50 | ±10% | ~38% | conservative; mostly long tracks adaptive |
| (iv) declare 20 primary and 10 as a pre-declared sensitivity | | | answers "does the threshold matter?"; doubles the A cells |

**Recommendation: (ii) 20.**

- *Wording corrected 5 Nov: the earlier text called ±16% "a round, defensible target". "Round" referred to the threshold 20, not to 16%. "Defensible" only means the value follows from a stated formula rather than from tuning; no source says 16% is the right precision.* What ±16% means: a variance estimated from r = 20 effective residuals has relative SD √(2/20) ≈ 0.32, so its square root, the sigma, has about 1/√(2·20) ≈ 0.16. The weight (1/σ²) then has about ±32%.
- Correlated errors make real precision worse, so a stricter nominal target than 10 is prudent.
- Rows on tracks of about 25 s or longer stay adaptive. That echoes your earlier 30 s idea, but is derived from precision, not chosen from Medium.

Choose (iv) if you want the sensitivity in the report.

**A less arbitrary way to read the table (agent reasoning).** The threshold only has to make estimation error small compared with the differences between satellites the adaptive model is meant to find.

- On the 120 s smoke the VCE row sigmas span 2.5 m to 50 m between the 5th and 95th percentiles, a factor of about 20.
- A two-SD band on the sigma lets the model separate satellites whose sigmas differ by about:
  - ×1.6 at a threshold of 10;
  - ×1.4 at 20;
  - ×1.2 at 50.
- All of these resolve the large differences, so within 10–50 the choice is mainly about collapse risk and the share of rows pooled, not about whether real differences can be seen.

The decision is therefore lower-stakes than a free guess suggests. Correlated errors widen the bands (synthetic 2–17×), which argues for the stricter end.

**Cost of a sensitivity check (option iv).** A different threshold changes only the VCE map, not the preliminary solve. Per dataset it adds one VCE run and two final solves (A-L2, A-C), not a whole matrix.

**Related sub-choice: what counts as a track.**

- **Currently:** a one-epoch dropout ends a track. That is why tracks are so short.
- **Alternative 1:** bridge short gaps. This needs a gap-tolerance constant, i.e. another tuned number.
- **Alternative 2:** one component per satellite for the whole drive. No constant and more precise, but no adaptation over time at all.
- **Recommendation:** keep the current definition. It has no tuned constant, and a dropout often marks a real change in signal conditions (agent reasoning, not tested).
- **Decided 5 Nov ([D47](../decisions.md#d47--nov-5--gogps-start-and-track-definition)):** a track ends at any epoch dropout.

**Where it comes from.**

- Precision formula: Teunissen & Amiri-Simkooei 2008.
- Pooled fractions: truth-free count above.
- Collapse behaviour: smoke and synthetic results.
- Weight-error behaviour: standard least-squares theory.
- No published threshold value for this setting was found; the choice of a sigma-precision target is agent reasoning.

**Where it comes from.** Measured: synthetic block and correlation cases, smoke pooling rates (derivation sections 4 and 8). Sources: Teunissen & Amiri-Simkooei 2008 (precision formula); the recursive VCE papers above (real-time relatives).

**Status.** Decided: causality (D46), track definition (D47), precision threshold `min_redundancy` 20 as primary with 10 as a pre-declared sensitivity ([D48](../decisions.md#d48--nov-5--no-relinearization-precision-threshold-20-with-sensitivity-10); option iv).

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
