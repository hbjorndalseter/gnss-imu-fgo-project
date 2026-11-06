# Decision brief: Gate 2 evaluation freeze, D49 F follow-up and the D51 notes (6 Nov 2026)

Root: `results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-a73e53a/` (main `a73e53a`). Format: [decision briefs](README.md). Gate: [sprint 03, Gate 2](../sprints/03-uncertainty-model-comparison.md#gate-2-medium-development-and-freeze). **No accuracy or credibility value has been read.** The agent read run status, iteration counts, VCE and normalization reports, the solver check, the D49 F statistics and the two VCE maps (truth-free). The accuracy blocks of `summary.json` and the `errors.png` files were not opened.

## Why it comes up: what the review found (measured, truth-free)

**1. Run health: all clean.**

- All 12 solves (ten cells plus the two D49 F solves) are `optimized`, with 786 epochs, 656 of them with GNSS. They needed 11–46 Gauss-Newton iterations against a cap of 60, so none hit the cap.
- Every solve ran on a clean tree with raw files unchanged, and has 786/787 truth-matched epochs. The GNSS-epoch support (656) and the common-epoch support with RTKLIB (656) are identical in every cell.
- The six A cells point at the converged maps:
  - `stage1_vce/…primary.json` `058d6416…` (A-L2, A-C);
  - `…r10.json` `d2a4e97c…` (A-L2-r10, A-C-r10);
  - `maps/primary_normalized.json` `e180a739…` (the norm cells).
- `G-L2/vce_code_variances_*.json` are the carried, non-converged b866a42 maps. No cell uses them, and they are kept as history.
- Carry: nine items carried with their hashes and no failures. The only solve-path change is the runner.

**2. VCE estimates (`stage1_vce/*.report.json`).**

| | primary (r = 20) | r10 |
| --- | ---: | ---: |
| iterations / converged | 312 / yes | 348 / yes |
| steps: Förstner / scoring / rejected scoring | 307 / 4 / 1 | 328 / 19 / 1 |
| components (incl. 3 system pools) | 75 | 118 |
| initial track groups pooled | 395 of 467 | 352 of 467 |
| code rows in pools | 2,867 of 10,197 (28%) | 1,847 (18%) |
| floor / ceiling occupancy | 0 / 0 | 0 / 0 |
| θ 5/50/95% (m²) | 0.69 / 27 / 4,002 | 0.84 / 29 / 4,172 |
| GPS / Galileo / BeiDou pool θ (m²) | 2,247 / 512 / 138 | 3,156 / 96 / 263 |
| min eigenvalue / condition number | 2.58 / 256 | 1.35 / 324 |
| component relative SD 5/50/95% | 0.10 / 0.20 / 0.41 | 0.10 / 0.25 / 0.42 |
| Doppler variance factor (diagnostic) | 2.03 | 2.03 |

- The primary step history rises from 0.012 to 0.025 between iterations 20 and 57 and then decays steadily. That is a slow mode, not oscillation, and convergence was reached at 1e-6.
- The pooled short tracks get large variances (σ ≈ 47 m for the GPS pool). In practice they are strongly down-weighted, which belongs in the report next to the D52 whole-track critique.
- The Doppler factor of 2.0 says the fixed Doppler σ (D44) is optimistic by about √2 relative to the code. That matters for reading credibility later; it is not a decision here.
- Each VCE estimate took about 41–46 min of offline computation (real-time aspect: offline only, D46).

**3. Solver check (`solver_check/result.json`): both specs pass.**

- The repaired maps agree with the Förstner-only maps (315 and 483 iterations) to a maximum |Δ log θ| of 3.9e-7 and 7.8e-7.
- The frozen solver again fails to converge (112 and 119 iterations), and the linearization equals the recorded one.
- The normal matrix is nonsingular.
- Reading: the "repaired" solver is in practice almost Förstner-only (scoring was used for 4 and 19 steps). Its correctness rests on agreeing with an independent route to the same fixed point.

**4. D49 F: `dependence_disclosed`, and what drives it.**

- Declared: start-independent if the median |log(θ_uniform-relin / θ_goGPS)| < 0.1 and its 95th percentile < 0.32 over all 10,197 code rows.
- Measured: median **0.117** (a factor of 1.12), p95 **1.77** (a factor of 5.9), max 5.98; 14.9% of rows differ by more than 1.5×.
- Both uniform-start VCE runs converged: stage 1 in 80 iterations, so its old cap of 100 did not bind; the relinearized run in 263. The reading is therefore valid.

Agent decomposition of the same two maps (truth-free; script in the PR description; it reproduces the 0.1171 / 1.773 exactly):

| Rows, by pool membership in the two maps | share | median |Δlog θ| | p95 | > 1.5× |
| --- | ---: | ---: | ---: | ---: |
| individual track in both | 68.0% | 0.086 | 1.55 | 12.9% |
| pooled in both | 25.9% | 0.192 | 0.25 | 0% |
| pooled only from the uniform start | 3.8% | 3.23 | 5.15 | 100% |
| pooled only from the goGPS start | 2.2% | 5.45 | 5.98 | 100% |

- **The p95 miss is a pooling-partition effect.** 6% of rows change pool membership (a factor of 25–400 each), which by itself fills the top 5% of rows. The same mechanism was seen on 60 epochs (status, VCE checkpoint).
- **It is not only pooling.** One whole track, C27 (epochs 0–556, 5.5% of rows), drops from 0.33 to 0.07 m², a factor of 4.7. Its formal relative SD is 0.25, so the move is about 6 SD. E13@363–470 rises by 4.4×.
- *Agent reasoning, unverified:* precise tracks can be self-reinforcing. High weight pulls the solution toward them, which shrinks their residuals and raises their weight further. That makes the low-variance end start-sensitive beyond its formal precision.
- **The median miss is broad.** The pool values themselves differ by 6–27% between starts.

## Decision G2-1: primary accuracy metric, reference point, mask and scorer

**Carried unchanged from accepted decisions (not re-decided):**

- horizontal accuracy as the primary objective (D34, sprint 03);
- the 656 GNSS epochs as the evaluation mask, with the 130 s receiver gap excluded and reported as an outage diagnostic (D38);
- the antenna point for accuracy, as in Stage B (D35 text: "Accuracy metrics stay at the antenna");
- no truth-based fitting.

*Measured:* the mask is method-independent. It is defined by receiver epochs, and every cell has the same 656 epochs.

**What is open: which scorer produces the frozen numbers.** Two code paths score accuracy today:

- `summary.json` uses the RTKLIB-reference scorer: the nearest truth epoch within 0.5 s, no intervals. It is the scorer of D32/D34 and of the RTKLIB and published comparisons.
- `evaluation/credibility.py` interpolates the truth and has the gap-aware paired moving-block bootstrap. It is the D35 scorer.

The two can differ slightly in the same cell.

- **(a) One frozen scorer: `credibility.py` for every accuracy and credibility number and every paired interval. The `summary.json` RMSE is reported as a cross-check column.** If the two differ by more than 0.1 m in any cell, that is investigated before any reading.
  - For: one set of epochs and one interpolation for point values, intervals and credibility. Paired differences need the bootstrap anyway.
  - Against: the headline numbers are not byte-identical to the D34 baseline numbers, so the cross-check column is needed for continuity.
- **(b) Point values from `summary.json`, intervals from `credibility.py`.**
  - For: direct continuity with D34 and RTKLIB.
  - Against: a table whose point estimate and interval come from two scorers invites the question of which one is right.

**Recommendation: (a).** Agent reasoning: one scorer removes a degree of freedom, and the 0.1 m cross-check exposes any scorer artefact. The 0.1 m tolerance is an agent choice, about 1% of the expected RMSE level (D34) and below the 0.6 m truth-point allowance (D35).

**Secondary accuracy (reported, not claimed):**

- horizontal mean, median and p95;
- vertical and 3D (the +38 m height bias exists in plain WLS and is not a weighting effect, D35);
- the canyon/open split (0–100 s and 400–520 s, D34);
- the full drive including the gap (D38);
- the IMU-point error as a point sensitivity.

## Decision G2-2: primary contrasts and the claim rule

Sprint 03 names the contrasts. What is open is which ones are primary and how a claim is made.

- **Primary contrasts (proposed):**
  - P1: A-L2 − G-L2;
  - P2: A-C − G-C (adaptive vs conventional, the research question's first half);
  - P3–P5: X-C − X-L2 for X = U, G, A (robust loss, the second half).
  - Everything else is exploratory: U contrasts, norm, r10, the start sensitivity (G2-5) and the RTKLIB comparison.
- **Interval:** paired moving-block bootstrap of the horizontal-RMSE difference, with 30 s and 60 s blocks, 4000 draws, seed 0, never crossing the gap. These are the existing D32/D35 settings.
- **Claim rule (proposed):** "better" or "worse" only if the 95% interval of the difference lies entirely below or above zero **at both block lengths**. Otherwise "not resolved", reported with the interval. This is the existing T3 logic (D35) applied in both directions.
- **Multiplicity:** five primary contrasts on one drive. No formal correction is proposed. The report states the number of contrasts and that one drive is not a population study (sprint 03). The alternative, a Holm correction across P1–P5, is defensible but makes "not resolved" more likely on a single drive.

**Non-inferiority margin:**

- **(i) No margin.** A non-significant contrast is reported as "not resolved, interval [a, b]" and never as "equivalent". **Recommended.**
  - For: the project has no sourced margin (none is declared in D33–D35, and no literature search for one was done). A margin chosen now would be an unsupported number.
  - Against: if A does not improve, the report cannot formally say "A is no worse than G".
- **(ii) A declared practical margin, e.g. 0.5 m horizontal RMSE.** It would allow a non-inferiority statement on Deep. The 0.5 m is agent reasoning (about 4% of the D34 baseline level), not sourced.

**Recommendation: the primary contrasts and claim rule as proposed, with (i).** It matches the sprint ("no significant detected accuracy loss is not a proof of equivalence") and adds no new number.

## Decision G2-3: credibility, secondary objective

**Carried unchanged:**

- D35 (EN covariance at the 656 epochs, IMU point primary, antenna point as sensitivity, truth SD plus the 0.6 m allowance variants, coverage 68/95/99, mean NLL as the comparison score, energy score and axis diagnostics);
- D37 (the truth-free `k2_code` scaled variant reported beside the raw one).

**Proposed relabelling (from sprint 03 "Scoring and claims"):**

- The T1 bands are reported as legacy diagnostics, not as a pass/fail for the project.
- T2 becomes "more credible than": the NLL-difference interval lies below zero at both block lengths and the coverage gap is no worse. It is applied to the same contrasts P1–P5.
- The D37 iterated-VCE trigger is retired. VCE is now the method itself, and a second VCE layer in the scorer would change the method after the fact.

**Disclosures fixed now:**

- The covariance is the GTSAM marginal at the fixed variance map. It conditions on the estimated weights and ignores their uncertainty.
- In the Cauchy cells it is the local curvature at the robust solution, which is not a calibrated covariance.
- The native A variances are not calibrated by construction; the normalized cell is a relative-weight diagnostic (D50).

Recommendation: accept as proposed. This is a carry-over and relabelling, not new design.

## Decision G2-4: cell roles and selection rule

- **Proposed:**
  - **No selection.** "A" means the primary native map, fixed by D48/D50 before any accuracy was seen. r10 and norm are reported as pre-declared sensitivity and diagnostic cells and can never replace A after scoring.
  - All ten Medium cells, failures included, are reported. All six primary cells plus the declared sensitivity and diagnostic cells go to Deep unchanged (sprint 03 Gate 3).
  - The Medium result does not change what runs on Deep.
- **Failure and rerun policy:** a genuine defect allows a documented repair and a rerun of every affected cell, with any result seen before the repair logged. D52 is the last VCE change of any kind.
- **Alternative:** let the Medium ranking choose between primary, r10 and norm for Deep. **Not recommended.** It would be selection on Medium truth, which D48/D50 and sprint 03 rule out.

## Decision G2-5: what follows from D49 F

D49 F leaves the follow-up to the owner, with no change to the primary method. The primary A cells keep the goGPS start in every option.

- **(a) Disclose only.**
  - The report states that the VCE map depends on the start: 15% of rows differ by more than 1.5×, the effect is driven by the pooling partition and a few precise tracks, and the A cells are "VCE refinement of the goGPS start".
  - Cost: none.
  - Against: it leaves open whether the *accuracy* conclusion depends on the start. A reviewer can say the A-vs-G result might be a property of the start.
- **(b) Disclose and add two pre-declared start-sensitivity cells on Medium: A-L2-ustart and A-C-ustart, with the converged uniform-relinearized map (`start_validation/uniform_relin/vce_code_variances_primary.json`).** **Recommended.**
  - Reading rule, fixed now: if P1/P2 fall in the same class under the claim rule (better / worse / not resolved) with the ustart map, the report says the conclusion is robust to the start. If not, the primary result stands as declared and the report says the conclusion depends on the start. There is no switching either way.
  - Cost:
    - agent: about 1–2 h (two protocol cells taking a map source from the start validation, refusing a non-converged map, tests and a smoke);
    - owner: one L2 solve (about 15 min) and one Cauchy solve (about 35–50 min), in parallel, at the same root (a protocol amendment);
    - Deep: nothing. D49 F was declared for Medium only, so Deep runs no ustart cells.
  - Real-time aspect: none (offline map).
  - For: it tests the conclusion, not only the map, and it is the kind of resistance the owner asked for. It is declared before any accuracy is seen.
  - Against: two more cells, and one more degree of freedom to report.
- **(c) Read the existing `start_validation/uniform_relin` solve as the sensitivity.**
  - Cost: none.
  - Against: that solve is weighted by the *single-pass* uniform map, which the 120 s smoke showed is not the converged answer from that start. It answers a weaker question than (b).

**Recommendation: (b).** The finding is large on the map level (p95 a factor of 5.9), so the report needs to show whether it propagates to accuracy. Two solves are the smallest test that answers that.

## Decision G2-6: the two D51 implementation notes

1. **"Previous step" means the previous scoring step.**
   - Measured consequence: the repaired primary used 4 scoring steps and rejected 1. Förstner-only, which is what the other reading would effectively have given, converged to the same map within 3.9e-7.
   - On full Medium the reading therefore did not change the result. It only affects iteration count.
2. **Estimability as a check criterion.**
   - Measured: the criterion did not bind (minimum eigenvalue 2.58 and 1.35).
   - It protects against a case shown synthetically.

**Recommendation: confirm both.** Neither changed the Medium outcome; both are disclosed in D51.

## Not decided here

- The Deep reference treatment and the timestamp phase are settled in the Deep adapter work (status step 3) without Deep accuracy.
- The exposure audit comes before Deep scoring.
- The Deep freeze then commits configs, hashes and this evaluation definition (Gate 2, last paragraph).

## Where each argument comes from

- **Measured:** the root files named above, read by the agent on 6 Nov.
- **Accepted decisions:** D32, D34, D35, D37, D38, D44, D46–D52 in [decisions](../decisions.md).
- **Sprint text:** [sprint 03](../sprints/03-uncertainty-model-comparison.md).
- **Agent reasoning, labelled:** the 0.1 m cross-check tolerance, the self-reinforcement explanation (unverified), the 0.5 m example margin, the cost estimates (from the measured runtimes in `runs.jsonl`), and the statement that the project has no sourced margin (checked against the D33–D35 text only, not a literature search).

## Status

Open. The owner decides G2-1 to G2-6. No accuracy is read before that.
