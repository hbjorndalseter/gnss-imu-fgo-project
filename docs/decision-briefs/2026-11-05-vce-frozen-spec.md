# Decision brief: the remaining numbers of the frozen VCE spec (5 Nov 2026)

Follows the [VCE design brief](2026-11-05-vce-design.md), whose four decisions are made (D44, D46–D48). This brief proposes the numbers still open, so the spec can be committed **before any Medium accuracy is seen**. Draft spec files (status PROPOSED): [`vce_primary.json`](../../experiments/uncertainty_model_comparison/configs/vce_primary.json) and [`vce_sensitivity_r10.json`](../../experiments/uncertainty_model_comparison/configs/vce_sensitivity_r10.json). Format: [decision briefs](README.md).

Already fixed, not re-asked:
- goGPS start, single pass, no relinearization (D47, D48);
- whole tracks ending at any dropout (D47);
- `min_redundancy` 20, with 10 as sensitivity (D48);
- Doppler 1 m/s (D44);
- offline estimator (D46);
- quadratic-loss preliminary, shared map for final L2 and Cauchy (D42).

Summary of proposals:

| Item | Proposal | Stakes |
| --- | --- | --- |
| A. Variance floor | 0.04 m² (σ = 0.2 m) | low; occupancy reported |
| B. Variance ceiling | 10⁶ m² (σ = 1 km), a non-binding numerical guard | low, if it never binds |
| C. Stopping rule | max \|Δ log θ\| < 10⁻⁶, at most 100 iterations per pass, 50 pooling passes; non-convergence is a reported failure, no fallback | none on results |
| D. Native vs normalized scale | native primary; normalized map (same geometric mean as U/G, 100 m²) as a pre-declared diagnostic | medium: affects interpretation |
| E. Cauchy constant | k = 2.3849 on whitened residuals in every Cauchy cell, as now | medium: affects what A-C means |
| F. One-off uniform-start validation | run once on full Medium; pre-declared reading | low; evidence only |

---

## A. Variance floor

**What is decided.** The smallest code variance VCE may assign a component.

**Why it comes up.** VCE can push a component toward zero when it carries a nuisance parameter alone; the C07 case is the example. Two mechanisms guard against this:
- the **redundancy rule** (D48), which is the real protection, because it pools such components before they collapse;
- the **floor**, a last bound on what the model may claim about a measurement.

So the floor only needs to be physically plausible, not tuned.

**Options.**
- **(i) A physical lower bound from published receiver noise.** Sieradzki et al. (FIG 2022) measured F9P code noise (receiver noise plus multipath, elevation above 45°). With the u-blox ANN-MB patch antenna: 0.23 m for GPS C1C, 0.26 m for Galileo C1C, 0.24 m for BeiDou C2I. With a geodetic antenna: 0.12–0.14 m. No pseudorange in a moving car in Hong Kong should be claimed better than best-case static receiver noise.
- **(ii) The smoke placeholder,** 0.09 m² (0.3 m), which has no source.
- **(iii) A value from the data** (e.g. the smallest goGPS variance). That would tie the bound to goGPS or to Medium.

**Recommendation: (i), floor 0.04 m² (σ = 0.2 m),** just below the patch-antenna values. The UrbanNav F9P antenna model is not stated in our sources, so the floor is not set higher. The geodetic-antenna figures would allow even less; 0.2 m is the conservative reading of the low-cost case. Floor occupancy is reported, and any component at the floor flags a collapse that the redundancy rule missed.

**Where it comes from.**
- Measured noise: [Sieradzki et al. 2022, FIG Working Week, Table 3](https://fig.net/resources/proceedings/fig_proceedings/fig2022/papers/ts04g/TS04G_sieradzki_paziewski_et_al_11439.pdf).
- Roles of floor and redundancy rule: smoke and synthetic results ([derivation §3](../../experiments/vce_feasibility/derivation.md)).
- Choosing the value from these figures is agent reasoning.
- The BeiDou value is for C2I, which is the signal this receiver uses (B1I, RINEX code C2I).

**Status.** Open.

## B. Variance ceiling

**What is decided.** The largest variance VCE may assign.

**Why it comes up.** The smoke ceiling of 10⁴ m² (100 m) was binding for 1–2 components. A binding ceiling clips an estimate the data asked for: the result becomes "VCE, but capped", a hidden extra rule.

**Options.**
- **(i) A non-binding numerical guard, 10⁶ m² (1 km).** Keeps the arithmetic finite, never meant to bind, occupancy reported. Above about 100 m a measurement already contributes almost nothing to the position, so the exact value hardly matters.
- **(ii) A physical cap of about 100 m.** It is binding, and its value would be a choice without a source.

**Recommendation: (i), 10⁶ m²,** with occupancy reported. If it ever binds, report it as a defect, not as a result.

**Where it comes from.** Smoke occupancy (derivation §8); the weight argument is standard least squares (agent reasoning).

**Status.** Open.

## C. Stopping rule

**What is decided.** When the VCE iteration counts as converged, and what happens if it does not.

**Proposal.**
- Converged when max |Δ log θ| < 10⁻⁶ between iterations.
- At most 100 iterations per pooling pass and 50 pooling passes (a code constant). The solver switches from Förstner steps to Fisher scoring below 0.1; the fixed point is the same.
- If it does not converge, the A case is reported as **failed**: no goGPS or uniform substitute.

The tolerance is about 10⁵ times smaller than the statistical precision of any estimate (relative SD of log θ ≥ 0.1), so it cannot change a result.

**Where it comes from.**
- Precision: Teunissen & Amiri-Simkooei 2008.
- Convergence behaviour: smoke (97–114 iterations) and synthetic tests (13–22).
- The no-fallback rule follows D43 ("do not automatically use goGPS fallback").

**Status.** Open (low stakes).

## D. Native versus normalized scale

**What is decided.** Whether the A cells use VCE's estimated variances as they are (native), and whether a rescaled version is also run.

**Why it comes up.** The cells differ in absolute scale:
- **Uniform:** 100 m².
- **goGPS:** rescaled so that its geometric-mean variance is 100 m² (`match_baseline_geometric_mean`), so G differs from U only in the *relative* weights.
- **VCE (native):** estimates the absolute level as well. On the smoke the median sigma was 15–21 m, so A has both a different shape and a different overall level, which shifts the GNSS–IMU balance.

A-native vs G therefore mixes two effects: which satellites get more weight, and how much GNSS is trusted overall.

**Options.**
- **(i) Native only.** Simplest; the answer is "VCE as a whole", with the two effects mixed.
- **(ii) Native primary, normalized diagnostic.** The same VCE map rescaled to geometric mean 100 m² (the U/G level) is also run.
  - A-normalized vs G isolates the relative-weighting effect.
  - A-native vs A-normalized shows the scale effect.
  - Cost: two extra final solves per dataset (A-L2, A-C with the rescaled map); no extra VCE.
- **(iii) Normalized primary.** Removes VCE's scale information, which is part of what VCE claims to estimate. The handoff already recommended against it.

**Recommendation: (ii).** This was already recommended in the handoff and fits the AGENTS rule "separate relative weighting from absolute scale". Normalization is a relative-weight diagnostic and is not presented as calibrated variance. The normalized diagnostic is run only for the primary threshold (20), not for the sensitivity.

**Where it comes from.**
- goGPS scaling: existing config and runner (`match_baseline_geometric_mean`).
- Native-primary recommendation: [handoff](../vce-handoff.md) and [sprint 03](../sprints/03-uncertainty-model-comparison.md).
- Scale effect: smoke sigmas (derivation §8).

**Status.** Open.

## E. Cauchy constant

**What is decided.** The Cauchy constant k in the A-C cell, and whether it stays the same as in U-C and G-C.

**Why it comes up.** k acts on the whitened residual z = r/σ, so the cut-off in metres is k·σ and grows with each measurement's sigma. With native VCE sigmas (often larger than 10 m) the Cauchy kernel cuts in later, so it down-weights fewer measurements: 3–4% on the smoke against 10–15% with U/G. Part of the outlier handling has moved into the variances.

**Options.**
- **(i) The same standardized k = 2.3849 in every Cauchy cell,** as now. A-C then means "VCE map plus the standard Cauchy", matched with U-C and G-C. The normalized diagnostic (D) shows how much of the difference comes from scale.
- **(ii) Re-tune k for A-C,** or fix a cut-off in metres. That introduces a tuned constant and breaks the matched definition; tuning it on Medium accuracy would be truth fitting.

**Recommendation: (i).**

**Where it comes from.**
- Constant: Zhang 1997, as stated in the existing Cauchy configs (95% efficiency under Gaussian errors); the GTSAM Cauchy estimator.
- Down-weighting shares: smoke `compare.json`.

**Status.** Open.

## F. One-off uniform-start validation

**What is decided.** Whether to run once, on the full Medium drive, the uniform start plus one relinearization, and how to read the result. This was proposed in the design brief as evidence for D47, not as a method step.

**Proposal.**
- The owner runs it after the primary stage 1.
- It compares the uniform-start map with the goGPS map over all code rows.
- Cost: about 2 nonlinear solves and 2 VCE runs, roughly 1–1.5 h on the Mac (extrapolated).

**Pre-declared reading** (truth-free; thresholds tied to the estimator's own precision; the nominal relative SD of log θ at r = 20 is 0.32):
- **Start-independent:** median |Δ log θ| < 0.1 and 95th percentile < 0.32. The differences are well inside estimation noise.
- **Otherwise:** the report discloses that the map depends on the start. The owner is told and decides what follows. The primary method is not changed after seeing the result.

**Where it comes from.** D47 and design brief decision 1; smoke relinearization (median 0.018, p95 0.117 on 120 s). Tying the bounds to the nominal precision is agent reasoning.

**Status.** Open.

---

## Run list this spec implies (Medium, owner-run)

| Cell | Map | Runs needed |
| --- | --- | --- |
| U-L2, U-C | uniform 100 m² | reuse existing Stage C outputs after a compatibility check (hashes, configs, code path with the new options off), or rerun |
| G-L2 | goGPS | rerun as stage 1 with `--vce`: it produces the A map and reproduces G-L2, an identity check against the old run |
| G-C | goGPS | reuse after the compatibility check, or rerun |
| A-L2, A-C | VCE native, r = 20 | 2 final solves |
| A-L2, A-C normalized | VCE rescaled to 100 m² | 2 final solves (diagnostic, D) |
| A-L2, A-C r = 10 | VCE native, r = 10 | 1 extra VCE run on the stage-1 graph + 2 final solves (sensitivity, D48) |
| Uniform-start validation | — | 2 nonlinear solves + 2 VCE runs (F) |

Implementing this — loading these specs, rescaling a map, running the r = 10 VCE from the same stage-1 graph without re-solving it, and a manifest for the cells — is the next task after approval (status step 2). No comparative run happens before that.
