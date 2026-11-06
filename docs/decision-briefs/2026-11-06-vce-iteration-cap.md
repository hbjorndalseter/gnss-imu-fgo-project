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

Open. Owner decision needed: (a), (b) or something else. The agent will not change code until then. The U-L2, U-C and G-C reruns already running are needed in either case.
