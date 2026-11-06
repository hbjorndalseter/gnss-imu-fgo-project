# Decision brief: the repaired VCE stops at the iteration cap (6 Nov 2026)

Follows the [non-convergence brief](2026-11-06-vce-nonconvergence.md) and [D51](../decisions.md#d51--nov-6--repair-the-vce-scoring-step-one-attempt). Root: `results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-b866a42/`, solver check `solver_check/result.json`. Format: [decision briefs](README.md). **No accuracy has been read**: no A cell has been run in this root.

## What happened (measured, truth-free)

| Estimate (same saved linearization `70165975…` as 6 Nov) | converged | where it stopped | last step | step ratio per iteration |
| --- | --- | --- | ---: | ---: |
| primary, repaired (D51) | no | 100-iteration cap of the final pass (75 components) | 0.0053 | 0.960 |
| primary, frozen | no | cap; **same map hash as 6 Nov** (reproduced) | 0.593 (oscillating) | — |
| primary, Förstner only | no | cap | 0.0061 | 0.961 |
| r10, repaired | no | cap (118 components) | 0.00016 | 0.979 |
| r10, frozen | no | cap; same map hash as 6 Nov | — | — |
| r10, Förstner only | no | cap | 0.0033 | 0.975 |

- **The repair worked as designed.** The safeguard fired once per spec, at iteration 19 (primary) and 51 (r10). After that the steps shrink steadily with no oscillation.
- **The check failed on convergence only.** Both repaired estimates are estimable (nonsingular). The repaired and Förstner-only maps agree at their last iterates: primary median 1e-4, max 0.019 (within the bounds); r10 median 3e-4, max 0.134 (above the 0.1 bound, but neither run had converged).
- **The rule that applies:** D51 says that if the repaired solver does not converge within the frozen caps, the A cells are reported failed, with no second repair. The non-convergence brief added: *no change to the caps or tolerance without a new decision*. This brief is that possible new decision.

**How far from the answer the iterations stopped** (agent arithmetic, from the measured step ratio ρ):

- Remaining distance ≈ step · ρ/(1−ρ): about **0.13 in log θ** for the worst primary component, and about **0.007** for r10. For comparison, the components' statistical relative SD is 0.10–0.38.
- So the primary map is not yet at its fixed point in every component, and the stopped iterate cannot simply be treated as the estimate.
- Iterations still needed to reach 10⁻⁶ at these rates: about 210 (primary repaired), 240 (r10 repaired), 320 (r10 Förstner-only).

## Decision: what to do with the A cells

### (a) Report the A cells as failed (as D51 pre-declared)

- **The result:** VCE with the safeguarded solver did not converge within the frozen caps on full Medium. The comparison is U/G × L2/Cauchy, and VCE is a documented negative result for this implementation.
- **For:** keeps the one-attempt pre-commitment exactly. Nothing is adjusted after a failure.
- **Against:**
  - The failure is now an iteration budget, set from a 120-epoch smoke (97–114 iterations), not a property of the estimator. The measured iteration converges, steadily.
  - The report would state "VCE failed" where the evidence says "VCE was stopped too early".
  - The D42 residual-scale fallback would be a new specification round (days).
- **Cost:** none beyond what is running now (U-L2, U-C, G-C reruns).

### (b) A new owner decision: raise the iteration cap, keep everything else (recommended, with the caveat below)

- **The change:**
  - Per-pass cap 100 → **1,000**, with tolerance 10⁻⁶ unchanged. That is about 3× the largest measured need (320) and is fixed now, from the rates above, before any further run.
  - Pooling passes (50), all spec numbers except `max_iterations`, the solver and the check criteria stay as they are.
  - The spec files get a new `max_iterations` and new hashes (a documented amendment of D49 C).
- **Runs:** stage 1 is **not** re-solved. A new runner step re-estimates both specs on the saved linearization (fingerprint-checked) and becomes the stage-1 map source. The solver check (frozen and Förstner-only) is rerun with the same cap. Then normalize and the six A cells. D49 F needs its own VCE re-estimates too: its first step uses the same cap, so it may also have stopped early (to be checked when it finishes).
- **For:**
  - Truth-free; no accuracy has been seen.
  - The cap is a numerical budget, not a statistical choice. D49 C itself argued the tolerance is about 10⁵ times below the estimate precision, and the cap only has to let the iteration get there.
  - The value is derived from measured convergence rates, not chosen to make a result look good.
  - A converged estimate can be checked independently: repaired vs Förstner-only.
- **Against, the caveat:** this is a second numerical change after a failure, despite D51's "one attempt" (a repair of the solver, then of its budget). The report must state it plainly. A strict reader can call it one more researcher degree of freedom; it is defended by being truth-free, rate-derived and pre-declared here.
- **Cost:**
  - Agent: about 1–2 h (re-estimation step, spec amendment, tests, smoke).
  - Owner: about 30–35 min per VCE run at about 5–6 s per iteration. Both specs and both check variants can run in parallel (about 35 min wall), then the A cells (about 40 min wall in parallel), then D49 F's re-estimates. About 2–2.5 h wall in total, beside nothing else.
- **Real-time aspect:** none. This is offline budget only.

### (c) Use the stopped iterates, or loosen the tolerance after the fact

Not acceptable. The primary iterate may still be about 0.13 in log θ from the fixed point in some component. Choosing a looser tolerance now, after seeing where the iteration stopped, would be a stopping rule fitted to a result.

**Recommendation: (b).** The iteration now demonstrably converges, so declaring VCE failed because of a budget set on a short smoke would misstate the finding. Raising the cap is also the smallest change that lets the frozen estimator finish. If the owner gives more weight to the one-attempt pre-commitment, (a) is the consistent choice and remains fully defensible as an honest negative result.

## Explained further (owner asked, 6 Nov): is VCE the wrong estimator, and what fits the time left?

The owner asked whether hundreds of iterations means VCE was the wrong choice, given that the time is running short and the outputs are growing.

### Are hundreds of iterations normal?

For this kind of iteration, yes.

- **Förstner steps are EM-type steps.** The Förstner step θ ← θ·Σz²/Σr is the REML analogue of the EM-type variance-component iteration.
  - The variance-component literature describes that family as stable but slow. It is often primed with a few EM steps and then switched to a Newton-type method, which is exactly what the frozen solver did (Förstner, then scoring).
  - The same literature reports that the fast methods can be unstable near the solution when the variance structure is complex. That is what happened on 6 Nov.
  - Sources: Zhou et al. (MM algorithms for variance components, [arXiv 1509.07426](https://arxiv.org/abs/1509.07426)); the Adelaide thesis on REML algorithms ([pdf](https://digital.library.adelaide.edu.au/dspace/bitstream/2440/49425/9/01front.pdf)); Kusche 2003 for VCE.
- **Mature software hits the same thing.** The metafor package documents Fisher scoring failing at 100 iterations, then converging after about 250 with a higher cap or with a shorter step ([metafor notes](https://metafor-project.org/doku.php/tips:convergence_problems_rma)).
- **Iterations are cheap here.** Each one is a linear re-solve on the fixed linearization (about 5–6 s), not a new graph solve. Three hundred iterations is about 30 min, which is the same order as one final solve.

### What the slow rate does tell us

This is agent reasoning, consistent with the derivation's own caveats.

- **A rate of 0.96–0.98 means some components are weakly determined.** For EM-type iterations, the rate is governed by how little the data inform the slowest direction.
- **This fits earlier findings.** The derivation already found that time-correlated errors make the per-satellite precision unreliable (§4), and some per-track components here are close to the redundancy threshold.
- **So the issue is grouping, not the estimator.** Per-track VCE with 75–118 components is at the edge of what this drive supports. That is a reportable finding about the *grouping*.
- **A coarser grouping is not an option now.** Per constellation or elevation band would be fast and stable, but it is a redesign: new spec, new decisions, a "search for a winner" risk. There is no time for it.

### Was VCE the wrong choice?

Agent assessment:

- **The estimator family is right for the question.** Estimating observation variances from the data is the standard geodetic approach, and the derivation, synthetic checks and smokes behaved as the theory says.
- **The grouping was ambitious.** One variance per satellite track is what makes it "adaptive", and also what makes it slow and fragile on correlated urban errors.
- **The numerics followed common practice and failed in a documented way.** The run fits the pattern the literature describes.
- **Choosing VCE because it is published** is a legitimate reason, and the study's rule that a failed adaptive candidate is not a failed project (AGENTS.md) covers either outcome.

### What each path costs in the time left

Due date 16 Dec. The sprint plan has the experiment cutoff on 15 Nov and substantial drafting from about 11 Nov. What remains in either path:

- the Deep adapter (status step 3; agent, about 1 day);
- the Gate 2 evaluation freeze (agent, about half a day);
- the Deep runs (owner).

| | (a) stop VCE now | (b) one more VCE run, hard stop |
| --- | --- | --- |
| Medium, extra | none | agent 1–2 h; owner about 2.5 h wall (parallel) |
| Deep | 4 cells (U/G × L2/C) | 6 cells + stage-1 VCE (about 2–3 h more owner time, and it can fail there too) |
| What the report can say | classical weighting vs robust loss on two drives, plus a documented VCE attempt (oscillation, slow convergence, weak identifiability) | the full planned comparison if VCE converges; otherwise the same as (a), one day later |
| Risk | low | a second failure (then (a), about 4–5 h of compute spent) |

### Keeping the project under control (either path)

- **One live root per dataset.**
  - The void Medium roots stay as labelled evidence; nobody needs to read them.
  - Status names the one active root.
  - The agent reads the results and reports the few numbers that matter, so the owner does not have to track the outputs.
- **No new diagnostics or estimator variants.** VCE work ends after this decision, whatever the outcome.
- **Optional time saver** (only if the owner wants it; it would need its own decision): run the normalized and r = 10 diagnostics on Medium only, not on Deep.

### Recommendation (revised for the owner's time constraint)

**(b), with a hard stop declared now:**

- one run of the re-estimation with cap 1,000, rerunning the solver check;
- if a spec passes, its A cells run; if it fails, its A cells are reported failed, as in (a);
- **no further VCE changes of any kind**, on Medium or Deep;
- Deep preparation (step 3) starts immediately in parallel, so VCE no longer blocks the schedule.

**Why:** about 4 hours stands between the study and its central comparison. The evidence (steady convergence, every check except convergence passed) makes success likely but not certain, and the hard stop caps the downside at about one day.

**If the owner values a guaranteed finish above the adaptive comparison, (a) is the right call.** It produces a complete, honest study with a documented negative VCE result.

*Superseded:* the earlier recommendation of (b) without the hard stop and the parallel Deep start.
## Owner proposal reviewed (6 Nov): estimate variances from a short-interval history instead of whole tracks

**The owner's reasoning.**

1. One variance per whole satellite track is a weak description of per-satellite uncertainty, because quality changes within a pass.
2. A replaces goGPS's elevation/C/N0 structure, which is known to be informative, with a per-track (or per-system) constant. That alone is a point of critique when A is compared with G.
3. A short-interval history could capture time-varying effects that a whole-track estimate averages away.

The whole-track results would be kept and reported as failed.

**Agent review.**

- **Point 1 is correct and supported by our own evidence.** A constant per track cannot follow within-track changes. In the synthetic time-varying case (derivation §4) the whole-track estimate had an RMS log error of 1.99, against 0.13 for blocks aligned with the change, under white errors.
- **Point 2 is correct, with a nuance.**
  - The A map is per track, not per system. But 28% of code rows (primary; 18% at r = 10) end up in constellation pools, and for those it *is* a per-system constant.
  - Within a track the A variance is flat while elevation and C/N0 change, so A discards that structure.
  - This is a fair critique, and **the existing design already tests it**: A-normalized vs G compares VCE's shape with goGPS's shape at the same level (D50). If goGPS's elevation/C/N0 structure carries information that A loses, A-norm will be worse than G.
- **Point 3 is where our evidence points the other way.**
  - **Short windows are poorly determined on these errors.** A variance from a short window has few effective samples. Medium's code errors are correlated over about a minute (D40, diagnostic F), which removes most of the information inside a window. In the synthetic correlated case (ρ = 0.95) 60- and 150-epoch blocks were still poor (RMS log error 1.6–1.8), and the shortest blocks could not be run in time (derivation §4).
  - **It brings back a window length.** Any short-window choice is a time-scale parameter that would naturally be chosen near Medium's correlation time. That is exactly what the owner ruled out (no settings fitted to Medium-specific properties such as its about-60 s correlation, D45).
  - **It makes the numerics worse.** More, shorter components means more weakly determined components: slower and less stable than the 75–118 tracks that already needed hundreds of iterations.
  - **It is close to work already done.** A residual-history reliability factor is what D39 did (goGPS × m × f, kept as negative historical evidence). A new variant would re-enter that territory after seeing results.
  - **It costs time.** It is a new specification round (brief, spec, freeze, smoke, full runs), about 2–3 days, on top of Deep.
- **A middle ground exists, but not now.** A VCE that keeps the goGPS shape within a group and estimates only its level per group (θ_k × goGPS σ²) addresses point 2 without short windows. It is a standard formulation for weighting between systems, but it moves the A cells towards "goGPS plus estimated system weights". It is a new design too.

**Recommendation.** Do not switch now. Run (b) with the hard stop as recommended above. Record the owner's critique as a pre-registered discussion point for the report, before the A results are seen:

- whole-track grouping cannot follow within-track quality changes;
- A discards goGPS's elevation/C/N0 structure, tested by A-norm vs G;
- short-interval or goGPS-shaped VCE are the natural next steps, not done here because of the time and the correlation constraint.

*If the owner prefers the short-interval design anyway:* it needs its own brief with a window rule that is not fitted to Medium, a smoke, and a schedule that still leaves Deep. The agent advises against it within this project's deadline.

## Where it comes from

- **Measured:**
  - `G-L2/summary.json` (repaired VCE reports, step histories);
  - `solver_check/*.report.json` and `result.json`;
  - the 6 Nov root's map hashes for the reproduction.
- **Cap origin:** the 120-epoch smoke iteration counts (frozen-spec brief, item C).
- **Agent arithmetic:**
  - step ratios, iterations needed and remaining distance (geometric tail of a linearly converging iteration);
  - per-iteration time (10.2 min / 112 iterations).
- **Agent reasoning:** the judgement that a cap is a budget rather than a method choice.

## Status

Decided 6 Nov: (b) with the hard stop ([D52](../decisions.md#d52--nov-6--iteration-cap-1000-with-a-hard-stop-whole-track-critique-pre-registered)); the owner's critique is recorded there in coarse form. The short-interval proposal is not adopted.
