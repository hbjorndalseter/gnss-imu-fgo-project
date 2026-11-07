# VCE feasibility checkpoint: derivation, estimability, checks and verdict

Bounded checkpoint required by the [handoff](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/939b71ab1d8c4b7c9f862f8700398ab19bb7d55f/docs/vce-handoff.md) (retired by D55) and [D42](../../docs/decisions.md#d42--nov-5--accuracy-first-vce-with-bounded-fallback), with the start-weight amendment [D43](../../docs/decisions.md#d43--nov-5--preliminary-start-weights-assessed-not-fixed). Prepared 5 Nov 2026 on branch `claude/vce-feasibility`. Code: [`estimation/vce.py`](../../src/gnss_imu_fgo/estimation/vce.py); tests: [`tests/test_vce.py`](../../tests/test_vce.py); how to run: [README](README.md). Truth was not read by any check here; synthetic "truth" exists only inside the generator.

## 1. Verdict

**Feasible within the accepted two-stage scalar-weight scope**, with three findings the owner must weigh before a comparative batch:

1. **Start weights matter only through the linearization point, and one relinearization removes the dependence.** On the 120 s Medium smoke, single-pass maps from the uniform and goGPS starts differ by more than 1.5× on 18% of code rows. The uniform-start map after one relinearization equals the single-pass goGPS-start map to <0.1% (median), and the goGPS-start map moves only 1.8% (median) when relinearized. Both starts lead to the same joint state/variance fixed point; goGPS starts close to it, uniform does not. A uniform-start candidate that is defensible therefore needs **one bounded relinearization pass**, which changes D42's "no repeated re-solve loop in the initial design". Owner decision (section 9).
2. **Temporal correlation breaks the precision claims and, at minute scales, the estimates.** VCE assumes independent code errors. With AR(1) errors of ~10 s the estimates scatter 2–5× more than predicted; at ~50 s (the order of the D40 lag on Medium) some components collapse (one 100 m² satellite estimated at 5 m²). The map is still an observation-based weighting, but its per-satellite precision and native scale are not trustworthy. This is a limitation to report, not a stop condition in the handoff.
3. **The fixed Doppler covariance looks too small relative to the code VCE.** Redundancy-normalized variance factors on the smoke: Doppler 2.45 (1 m/s → about 1.6 m/s), IMU/prior rows about 2.0 (only ~45 redundancy, imprecise). VCE estimates code variances relative to these fixed covariances, so their scale enters the native code scale. Kept fixed as accepted; disclosed.

None of the handoff's stop conditions holds: no new solver architecture (linear algebra on the existing GTSAM linearization, same runner), not only a global scale (18–19 satellite/pool components on 120 s, more on longer tracks), usable satellite components under white errors. The published residual-scale fallback is **not triggered**.

## 2. Model mapping

The preliminary solve is the frozen D32 graph with quadratic loss (no robust kernel; enforced in code). At its optimum x̂ GTSAM linearizes every factor into whitened rows, giving

  min ‖Ā δ − b̄‖²,  Ā = L A, b̄ = L b,

where L stacks each factor's square-root information. Rows are of three kinds: **code** (scalar, one per admitted pseudorange; whitening 1/σ₀,ᵢ), **Doppler** (scalar, fixed 1 m/s) and **model** (IMU preintegration, bias random walk, priors; fixed full covariances). The stochastic model is the linear (co)variance component model of [Teunissen & Amiri-Simkooei (2008)](https://link.springer.com/article/10.1007/s00190-007-0157-x), Eqs. (1)–(2):

  Q_y = Q₀ + Σ_k θ_k Q_k,

with Q₀ the fixed Doppler/model covariance and Q_k = diag(1 on the code rows of component k, 0 elsewhere). Components are disjoint and each has a constant variance θ_k (m²) over its rows. Code rows are rescaled when θ changes (Āᵢ = Aᵢ σ₀,ᵢ/√θ_k); fixed rows keep their whitening.

**Estimator.** The LS-VCE normal equations in residual form (paper Eqs. 42–43, normal case) are

  N_kl = ½ tr(Q_k W P⊥ Q_l W P⊥),  l_k = ½ êᵀ W Q_k W ê − ½ tr(Q_k W P⊥ Q₀ W P⊥),

with W = Q_y⁻¹ and P⊥ = I − A(AᵀWA)⁻¹AᵀW. With W evaluated at the current θ this is the minimum-variance LS-VCE, equal to BIQUE and REML under normality (paper §7). In whitened coordinates, W P⊥ = L R L with the orthogonal projector R = I − Ā(ĀᵀĀ)⁻¹Āᵀ, and for disjoint diagonal components

  N_kl = Σ_{i∈k, j∈l} R_ij² / (2 θ_k θ_l),  tr(P Q_k) = Σ_{i∈k} rᵢ / θ_k,  yᵀ P Q_k P y = Σ_{i∈k} zᵢ² / θ_k,

with zᵢ the whitened residual and rᵢ = R_ii the redundancy number. The REML score equation tr(P Q_k) = yᵀ P Q_k P y is therefore

  Σ_{i∈k} zᵢ² = Σ_{i∈k} rᵢ  for every component k,

which is the fixed point of Förstner's iteration θ_k ← θ_k Σz²/Σr ([Kusche 2003](https://doi.org/10.1007/s00190-002-0302-5), Eqs. 22–24, attributing it to Förstner 1979 and noting equality with iterated MINQUE). The implementation uses Förstner steps and then Fisher scoring, Δ log θ = Ñ⁻¹ ½(Σz² − Σr) with Ñ_kl = ½ Σ R_ij² (the Fisher information in log θ). Both have the same fixed point (checked: agreement to ~1e-8; scoring cut iterations from 135 to 30 on the synthetic sanity case). Each iteration is a **linear** weighted re-solve inside the fixed linearization, not a graph re-solve. *Amended 6 Nov (D51):* on full Medium the scoring phase became unstable near the fixed point and did not converge. The solver therefore replaces a scoring step that is larger than the previous scoring step by Förstner steps for the rest of the pass. The fixed point is unchanged, and a solver check on the saved linearization gates its use.

**Fitted-state effect.** The rᵢ come from the full graph projector (IMU, Doppler, priors, clocks, system offsets all included), so leverage of the fitted states is accounted for; nothing is a residual mean square. At convergence Σz² = Σr per component (the code variance factor is 1 to 1e-6 in tests and 1.003–1.010 on the smoke after the final linear solve).

**Precision.** Cov(log θ̂) ≈ Ñ⁻¹ under normality and independence (delta method on N⁻¹, paper §5.3). For one component it reduces to 2/(redundancy) as in the paper's Eq. (73) for a single variance factor (checked in a test).

**Assumptions.** Zero-mean code errors; errors independent across rows and of the fixed rows; normality for the precision statement (LS-VCE itself is distribution-free); constant variance within a component; Q₀ correct up to the stated caveat; linearization valid around x̂ (section 5 shows this is the binding one for start weights).

## 3. Components, estimability, nonnegativity

- **Grouping (implemented):** one component per satellite track (maximal run of consecutive epochs), optionally split into blocks of at most `block_epochs` (a tail shorter than half a block joins the previous block). Every code row is in exactly one component; nothing per measurement.
- **Estimability rule:** a component needs redundancy Σrᵢ ≥ `min_redundancy`. Rationale: relative SD ≈ √(2/r) (checked on synthetic short tracks: r = 6.7 → 0.58, 19.6 → 0.32, 46.6 → 0.21), so the threshold sets component precision directly. The rule is checked at the start weights and at **every iterate**, because redundancy depends on the weights: on Medium, a precise satellite that carries the clock or a sole BeiDou satellite sharing the per-epoch BeiDou offset loses redundancy as others are down-weighted (30-epoch smoke: C07 at r = 0.16, collapsing to the floor and preventing convergence before this rule).
- **Pooling hierarchy (deterministic, truth-free):** weak satellite component → its constellation pool; a weak constellation pool → one all-GNSS pool; if that is still weak it merges with the component it is most coupled with in Ñ (normalized Ñ_kl/√(Ñ_kk Ñ_ll)), which is the variance combination the data actually identify (test: two Galileo satellites sharing an offset). Passes are bounded and each pass merges at least one component.
- **Coupled components:** Ñ is computed exactly (sparse factorization, chunked solves, no dense observation covariance). The smoke reports condition numbers 345–375 and maximum |correlation| 0.45–0.66 between log θ̂ of different components, so components are not independent; the precision table carries this.
- **Nonnegativity:** the multiplicative update keeps θ > 0 whenever Σr > 0 (Kusche 2003 reports nonnegative estimates; this is the reason, not a proof from the source). Bounds `floor_m2`/`ceiling_m2` remain declared choices; occupancy is reported (smoke: 0 at the floor, 1–2 components at the 100 m ceiling). LS-VCE's linear solve could go negative (paper §3.6 suggests an exp reparametrization); the log-space scoring step is that reparametrization.

## 4. Synthetic checks (`results/full_sequence/vce_feasibility/synthetic/`)

Linear position/clock model, 300 epochs, 10 satellites with variances 1…2500 m², random-walk "inertial" links with fixed covariance. Truth only inside the generator.

| Case | Result |
| --- | --- |
| Recovery, white errors (50 reps) | mean θ̂/θ 0.975–1.023; empirical/predicted SD 0.86–1.16; 2-SD coverage 0.90–1.00 |
| Identity (all 100 m² = start) | mean ratio 0.980–1.015; SD ratio 0.86–1.15 |
| Start weights (20 reps) | converged maps from uniform and random goGPS-like starts agree to 5e-12 (log); a single non-iterated step differs by 0.07 (median) |
| Constant 10 m bias on a 25 m² satellite | estimated 109 m² (≈ 25 + bias²): bias becomes variance; other satellites unaffected (0.99–1.05) |
| AR(1) ρ = 0.9 (~9 epochs), 25 reps | means 0.47–1.57; SD 1.8–5× predicted; coverage 0–0.48; the two most precise satellites usually pooled |
| AR(1) ρ = 0.98 (~49 epochs), 12 reps | means 0.05–2.1; SD 2–17× predicted; coverage 0–0.33 |
| Time-varying variance (4 → 400 m² mid-drive), white | RMS log error: whole track 1.99, 150-epoch blocks 0.13, 60 → 0.90, 30 → 0.31 (150 and 30 align with the switch) |
| Same, AR(1) ρ = 0.95, 3 reps | whole track 2.32, 150 → 1.61, 60 → 1.79; 30-epoch blocks not run (over the 3-min shell limit) |
| Short tracks (3–20 epochs) | pooled per rule; pooled estimates have the predicted √(2/r) precision |
| Cost (15 satellites) | 100 → 800 epochs: 0.7 → 15 s per estimate (~E^1.5), 13–16 iterations |

Reading: correct and well-calibrated under its assumptions; bias is absorbed as variance; temporal correlation is the main failure mode, and block length trades adaptivity against noise, with correlation making both worse.

## 5. Start weights (owner question, D43)

**Theory.** Within one fixed linearization the converged estimate does not depend on the start (unique REML fixed point assumed; synthetic agreement 5e-12). In the two-stage design the start enters through (a) the preliminary nonlinear solution that is linearized, (b) the first iterate and pooling at the start weights, and (c) the matched comparator relationship (a goGPS-start VCE is not independent of goGPS; a uniform-start VCE is).

**Medium smoke (first 120 epochs, truth-free).** The two preliminary L2 solutions are 12.0 m apart horizontally (mean). The resulting single-pass maps: median |log ratio| 0.15, 95th percentile 1.16 (factor 3.2), 18% of rows beyond 1.5×; final A-L2 trajectories differ by 6.0 m (mean), A-C by 4.6 m. Relinearizing once at each start's A-L2 solution and re-estimating:

| Comparison | median abs log ratio | p95 | rows > 1.5× |
| --- | ---: | ---: | ---: |
| uniform vs goGPS start, single pass | 0.152 | 1.155 | 18.3% |
| uniform vs goGPS start, after one relinearization | 0.018 | 0.117 | 1.4% |
| goGPS start: single pass vs relinearized | 0.018 | 0.117 | 1.4% |
| uniform start relinearized vs goGPS single pass | <0.001 | 0.001 | 0% |

**Candidates on truth-free evidence (no truth was used):**

| Candidate | At the joint fixed point? | Independent of goGPS? | Cost |
| --- | --- | --- | --- |
| goGPS start, single pass (D42 as accepted) | approximately (moves 1.8% on relinearization) | no (disclosed dependency) | 1 LM + 1 VCE |
| uniform start, single pass | **no** (moves 18% of rows > 1.5×) | yes | 1 LM + 1 VCE |
| uniform start + one relinearization | approximately (lands on the goGPS result) | yes | 2 LM + 2 VCE |
| goGPS start + one relinearization | yes, best converged | no | 2 LM + 2 VCE |

The uniform single pass is not a converged estimate and should not be the main candidate. Uniform + one relinearization and goGPS single pass give essentially the same map, so choosing between them by Medium accuracy would compare near-identical maps; the choice is about independence and cost, not performance. *Revised 5 Nov after the owner stated the real-time constraint: the current recommendation is goGPS start, single pass, with a one-off uniform-start validation; see the [decision brief](../../docs/decision-briefs/2026-11-05-vce-design.md). Original text kept below.* Recommendation (proposed, not decided, superseded): **uniform start with one relinearization as the main candidate, with goGPS-start single pass as the disclosed equivalent; declare a truth-free relinearization check (e.g. stop when the median |Δ log θ| between passes is below a frozen bound, at most two extra passes).** Evidence is one 120 s segment.

## 6. Sparse cost and memory

No dense observation covariance is formed. Per iteration: one sparse factorization of ĀᵀĀ (scipy SuperLU, MMD ordering, as the sandwich code), redundancy numbers from per-epoch blocks of H⁻¹ (unit solves for the columns touched by code rows, chunks of 512), and for scoring/precision Ñ from chunked solves Ā_c H⁻¹ Ā_cᵀ (memory: n_code × 512 doubles per chunk, ~42 MB at 10k code rows).

Measured on this Linux VM: 120 Medium epochs (≈2.3k states, 1,824 code rows) took 25–31 s for VCE (97–114 iterations including pooling passes), against 44–86 s per run for input loading and the nonlinear solve. Extrapolated to the full Medium graph (786 epochs, ≈15k states, ≈10k code rows), using the synthetic scaling ~E^1.5 to E^2 per iteration: about 5–12 s per iteration, 10–30 minutes for stage-1 VCE, beside the ~13–19 min nonlinear solve measured on the owner's Mac. Relinearization doubles this. Not measured on the full sequence. A stochastic trace estimator (Kusche 2003) would lower the per-iteration cost if needed; not required at this size.

## 7. Accepted decisions versus unresolved numerical choices

| Item | Status |
| --- | --- |
| Accuracy primary; six-cell matrix; two-stage offline; fixed map shared by final L2 and Cauchy; no truth fitting | accepted (D42) |
| Quadratic-loss preliminary (not Cauchy, not OLS) | accepted (D42); enforced in code |
| Preliminary start weights | **decided: goGPS start (D47)**; assessed under D43, evidence in section 5 |
| Estimator: iterated minimum-variance LS-VCE / REML via Förstner + scoring on one linearization | implemented; frozen with the spec (D49 C stopping rule, D50) |
| Relinearization passes | **decided: none in the method (D48)**; one owner-run uniform-start validation with a pre-declared reading (D49 F) |
| Component definition | **decided: whole track, ending at any epoch dropout (D46, D47)** |
| `min_redundancy` | **decided: 20 primary, 10 pre-declared sensitivity (D48)**; the smoke used 10 |
| `floor_m2`, `ceiling_m2` | **decided: 0.04 m² floor, 10⁶ m² non-binding ceiling (D49 A, B)**; the smoke used 0.09 and 10,000 m² as placeholders |
| Native scale primary, normalized diagnostic | **decided: native primary, map rescaled to geometric mean 100 m² as a diagnostic for the primary threshold (D50)** |
| Cauchy constant with native VCE variances (k = 2.3849 on whitened residuals; threshold in metres scales with √θ) | **decided: same k in every Cauchy cell (D49 E)** |
| Doppler/IMU covariances fixed despite variance factors ≈ 2 | **decided: Doppler 1 m/s in all cells (D44)**; disclose |
| Temporal correlation | unmodelled (as accepted); report as limitation |
| Pooling hierarchy and confounded-partner rule | implemented; proposed |

## 8. Medium smoke details

`experiments/vce_feasibility/smoke.sh` on the first 120 epochs (all with GNSS), `--max-epochs` mode (truth never loaded; `truth_read: false` in every summary), spec `configs/vce_smoke.json` (SHA-256 `444baa97…`). Code: this branch's working tree on top of `7673bb4`; all runtime sources and configs predate the runs and are unchanged in the commit. Outputs: `results/full_sequence/vce_feasibility/smoke_N120/` (+ `compare.json`) and `smoke_N120_relinearized/`.

| | uniform start | goGPS start |
| --- | --- | --- |
| VCE iterations / pooling passes / converged | 114 / 11 / yes | 97 / 11 / yes |
| components (from 98 track groups) | 18 (3 pools) | 19 (3 pools) |
| code rows in pools | 731 of 1,824 | 728 of 1,824 |
| row sigma 5/50/95% (m) | 2.5 / 21.2 / 50.1 | 2.4 / 15.0 / 57.4 |
| relative SD of components 5/50/95% | 0.12 / 0.21 / 0.52 | 0.12 / 0.22 / 0.52 |
| variance factor Doppler / model | 2.45 / 1.96 | 2.45 / 2.02 |
| final whitened code RMS, A-L2 / A-C | 0.89 / 0.93 | 0.90 / 0.93 |
| codes with Cauchy weight < 0.5 (A-C) | 3.8% | 3.2% |

Reference solves on the same segment: U-C 14.9% of codes with weight < 0.5, G-C 10.4%; horizontal trajectory difference A-C (uniform start) vs G-C 3.0 m mean, U-C vs G-C 4.4 m. These are differences, not errors. The VCE variances absorb most large residuals that the Cauchy kernel otherwise handles: L2 and Cauchy solutions differ by 2.6 m (uniform start) and 1.8 m (goGPS start) with the VCE map, against 12.0 m for uniform and 4.2 m for goGPS weighting. Pools hold 40% of rows on 120 s; full-sequence tracks are longer, so fewer rows should pool (not measured).

## 9. Questions for the owner before a comparative batch

Explained, with options and sources, in the [decision brief](../../docs/decision-briefs/2026-11-05-vce-design.md). All four were decided on 5 Nov (D44, D46–D48); the questions below are kept as asked.

1. Main adaptive candidate: uniform start + one relinearization (recommended), goGPS-start single pass, or both declared with one primary?
2. Is one (or a bounded few) relinearization pass acceptable as an amendment to D42's "no repeated re-solve loop"?
3. Component definition and threshold: whole tracks with `min_redundancy` 10 (current), or blocks, given that correlation degrades short components most?
4. Keep Doppler at 1 m/s (disclosing the variance factor), or treat its scale as a separate scope question?

Routine numbers (floor, ceiling, stopping bound) can then be frozen from these answers and sources, before any Medium accuracy is looked at.
