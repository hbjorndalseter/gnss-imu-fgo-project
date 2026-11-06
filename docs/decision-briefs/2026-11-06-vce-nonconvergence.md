# Decision brief: VCE did not converge on full Medium (6 Nov 2026)

Follows the [frozen-spec brief](2026-11-05-vce-frozen-spec.md). The owner ran the full Medium chain of PR #79 (root `results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-305a560/`). Format: [decision briefs](README.md).

**No A-cell accuracy has been looked at.** The agent read only the run status, the VCE reports and the reuse check (all truth-free). The A-cell `summary.json` files contain scored metrics; keep them unopened until this decision is made, so that the choice below cannot be driven by accuracy.

## What happened (measured)

| VCE estimate | converged | iterations | components (from 467 tracks) | last steps, max \|Δ log θ\| |
| --- | --- | ---: | ---: | --- |
| goGPS start, primary r = 20 (feeds A-L2, A-C, both norm cells) | **no** | 112 | 75 | settles at 0.593, alternating up/down |
| goGPS start, r = 10 (feeds the r10 cells) | **no** | 119 | 118 | fell to 0.085, then rose to 0.113 at the cap |
| uniform start, single pass (D49 F, step 1) | yes | 74 | 58 | 0.0 |
| uniform start, relinearized (D49 F, step 2) | **no** | 114 | 75 | settles at 0.606, alternating |

- **How it stops.** In every failed case the iteration first switches from Förstner steps to Fisher scoring (below 0.1, as declared) and gets close to the fixed point. In the goGPS primary run the step fell to 0.02. Then scoring moves away again. Two runs settle into a stable alternation with a step of about 0.6 in log θ (a factor of about 1.8) until the 100-iteration cap of the final pooling pass. The r = 10 run is still drifting at the cap.
- **The pooling did finish.** The last pass merged nothing. Floor and ceiling were never reached. Code variance factors are 1.00, Doppler 2.03, IMU/prior 1.5–1.6.
- **The 60- and 120-epoch smokes converged.** The full drive has 4–6 times as many components (75–118, against at most 19) and stronger coupling between them (condition numbers 256–466, maximum correlation 0.46–0.65).
- **Everything else ran correctly.** All nine full-sequence solves optimized at `305a560` on a clean tree, with no iteration limit and no covariance failure. The G-L2 identity against the old Stage C run is exact (0.0 m).

Consequences under the frozen rules:

- **D49 C:** non-convergence is a reported failure with no goGPS or uniform substitute. The six A cells computed from these maps are therefore not valid A-cell results. The maps are snapshots of an oscillation, not VCE estimates.
- **D49 F:** the comparison script reported `dependence_disclosed` (median 0.117, p95 1.77). Its precondition, two converged maps, does not hold, so that reading is **void**, not a finding about start dependence.
- **Runner defect (agent):** the runner wrote these maps and allowed the final solves without checking `converged`. It must refuse non-converged maps in `normalize`, `final` and `validate-start`. This is a fix regardless of the decision below.
- **Reuse:** the U-L2 identity failed the declared tolerance (positions 0.24 mm, cost 1.6e-9 relative), so the declared rule rejects all three reuses (U-L2, U-C, G-C must be rerun). The likely cause is round-off from a different numerical environment: the old U-L2 run recorded Python 3.12.3, the others 3.12.2. That is agent reasoning, not tested. The tolerance stays as declared. Rerunning puts all cells on one commit.

## Why it probably happens (agent reasoning, not yet tested)

Fisher scoring takes the step Δ log θ = Ñ⁻¹ ½(Σz² − Σr), using the *expected* information Ñ (derivation §2). It converges near the fixed point only if Ñ is a good enough approximation of the actual curvature of the estimating equations. If the actual curvature in some direction is more than about twice Ñ, the step overshoots. Starting close to the solution, it then grows into an alternation, which is what the logs show.

That can happen when the residuals do not follow the model: heavy-tailed or time-correlated errors, both documented for Medium (derivation §4; diagnostic F). It can also happen when many components are strongly coupled. The Förstner step, θ_k ← θ_k Σz²/Σr, has the same fixed point and does not use Ñ. It is usually stable but converges slowly (Kusche 2003). Neither claim has been tested on this linearization.

What can be tested cheaply: whether a safeguarded or Förstner-only iteration converges on **the same stage-1 linearization**, and whether different solvers reach the same map. A unique REML fixed point would be confirmed if they agree.

## Decision: what to do with the VCE (A) cells

### (a) Accept the failure as declared

Report that VCE did not converge on full Medium with the frozen solver. The A cells are failed; the matrix is U/G × L2/Cauchy plus a documented negative VCE result. D42's bounded published residual-scale fallback could then be considered, but that needs its own spec and decision.

- **For:** follows D49 C to the letter; nothing changes after seeing results.
- **Against:** the failure is almost certainly in the iteration scheme, not in the estimator or its fixed point. Reporting "VCE infeasible" would claim more than the evidence shows. The fallback costs more days than (b), with the deadline at 16 Dec.
- **Cost:** the reruns of U-L2, U-C and G-C only (about 1.5 h owner time).

### (b) Repair the iteration as an implementation defect, keeping the estimator and every frozen number (recommended)

Same estimator (iterated minimum-variance LS-VCE / REML), same fixed point, same floor, ceiling, tolerance 10⁻⁶, caps (100 iterations per pass, 50 passes), thresholds, grouping and start.

- **The change:** the solver no longer accepts a scoring step that makes the iteration worse. If a scoring step is larger than the previous step, it is replaced by a Förstner step, and the iteration stays on Förstner steps for the rest of that pass.
  - This is the standard safeguard for Fisher scoring. The Förstner step is the derivation's own primary iteration, so no new method is introduced.
  - The scoring switch value 0.1 stays as declared, and the spec files are unchanged.
- **Before any new solve:**
  1. Stage 1 also saves the linearized system (about 20 MB, outside Git), with its fingerprint.
  2. A truth-free solver check runs on the saved system:
     - the repaired solver;
     - the frozen solver, which must reproduce today's non-convergence;
     - a Förstner-only run as an independent route to the fixed point.

     Declared before it runs: the repair counts as working if it converges within the frozen caps **and** agrees with the Förstner-only map (median |Δ log θ| < 0.01, maximum < 0.1). If Förstner-only does not converge within the caps, agreement is checked at the last iterate and reported as such.
  3. If the repaired solver does not converge within the frozen caps, the A cells are reported as failed, as in (a). There is no second repair and no change to the caps or tolerance without a new decision.
- **Then the owner reruns at the repair commit, in a new root:**
  - stage 1, with both specs on one linearization;
  - normalize and the six A cells;
  - D49 F (stage 1, relin, compare);
  - U-L2, U-C and G-C.
- **For:** fixes a numerical defect before any A-cell accuracy is seen, so this is a correctness repair, not a performance-driven redesign. Sprint 03 allows repairs that are explicitly documented and rerun for every affected case. The method stays as decided (D42–D50). The solver check gives evidence about whether the fixed point is unique, which also matters for D49 F.
- **Against:** the method is no longer "exactly the code that was frozen", so the report must state the repair, when it was made and why. The safeguard can also slow convergence, so the frozen caps might bind; the stop rule in step 3 covers that.
- **Cost:**
  - Agent: about half a day (code, tests, solver check on the saved system; the check runs in short steps here or on the Mac).
  - Owner: stage 1 (about 40 min, plus up to about 30 min if the repaired VCE is slower), six A cells (about 10–40 min each), D49 F (about 1.2 h), U/G reruns (about 1.5 h). Deep step 3 continues in parallel.
- **Real-time aspect:** none. This is an offline solver detail. Recursive VCE variants (decision brief of 5 Nov) use their own update schemes.

### (c) Use the existing maps anyway

Not acceptable. They are not converged estimates (D49 C), and their content depends on where in the oscillation the iteration stopped. This option is listed only to rule it out.

**Recommendation: (b).** It is driven by the evidence that every run reached the neighbourhood of the fixed point before the scoring step became unstable, and by the owner's goal of a waterproof study: a solver defect should be repaired and disclosed, not reported as a property of VCE. The declared stop rule keeps it bounded to one attempt.

## Where it comes from

- **Measured:** VCE reports in `G-L2/summary.json` and `start_validation/*/summary.json`; `reuse_check_2026-11-06T105815Z.json`; `start_validation/result.json`; `runs.jsonl` (root above).
- **Estimator and iterations:** Teunissen & Amiri-Simkooei 2008 (LS-VCE/REML, Fisher information); Kusche 2003 (Förstner iteration, its stability and slower convergence). Both are as cited in the [derivation](../../experiments/vce_feasibility/derivation.md) §2.
- **Repairs allowed when documented and rerun for every affected case:** [sprint 03](../sprints/03-uncertainty-model-comparison.md), Gates 1–3.
- **Agent reasoning:** why scoring overshoots, the step-acceptance rule, the agreement bounds, and the environment explanation for the 0.24 mm difference. None of these is tested yet.

## Status

Open. Owner decision needed: (a), (b) or something else. The agent will not change code or rerun anything until then.
