# Decision brief: reading the frozen Deep result, and the explanatory diagnostics (8 Nov 2026)

The frozen Deep evaluation (D57) ran in root `deep/vce-deep-v1-d19e05d` and was scored by the frozen D53 scorer ([results log](../../notes/results.md)). This brief covers two decisions: how the result is read under the frozen claim rule (R, open), and what the explanatory diagnostics compute and how they are read (M, owner-chosen option (b) on 8 Nov). Format: [decision briefs](README.md). M is written and committed **before any diagnostic is computed**, so its reading rule cannot follow its numbers.

## R: the reading under the D53 claim rule

**What is decided:** which statements the report may make as headline claims, as development results, as Deep-only results and as exploratory remarks.

**The rule (frozen 6 Nov, D53 G2-2):** a contrast is "better" or "worse" only if its paired 95% interval excludes zero at both 30 s and 60 s blocks, and "not resolved" otherwise. A headline claim needs the same class on Medium and on frozen Deep; a Medium-only class is a development result.

| Contrast | Question | Medium | Deep | Reading |
| --- | --- | --- | --- | --- |
| P1: A-L2 − G-L2 | Does VCE weighting beat goGPS (L2)? | better, −3.63 m | not resolved, +1.13 m [−0.20, +2.48] | development result only |
| P2: A-C − G-C | The same, with Cauchy | better, −1.66 m | not resolved, +0.76 m [−0.54, +2.03] | development result only |
| P3: U-C − U-L2 | Does Cauchy help uniform weighting? | better, −5.95 m | better, −4.70 m | **headline claim** |
| P4: G-C − G-L2 | Does Cauchy help goGPS? | better, −2.19 m | better, −0.45 m | **headline claim** |
| P5: A-C − A-L2 | Does Cauchy help VCE weighting? | not resolved, −0.22 m | better, −0.83 m | Deep-only result |

**What the reading says, plainly (agent; accepted by the owner, D59):**

1. **Robust loss is the transferable finding.** Replacing the quadratic loss with Cauchy improves horizontal accuracy for both conventional weightings, on both drives, and the Cauchy cells are also more credible by the frozen T2 rule (paired NLL better, coverage gap no larger) on both. Magnitudes differ: on Deep the goGPS gain is 0.45 m, much smaller than the 4.70 m for uniform weighting, which suggests goGPS already captures part of what Cauchy fixes. The report can state P3 and P4 as its headline accuracy claims, with their intervals.
2. **The VCE-adaptive gain on Medium does not transfer.** On Medium, A beat goGPS by 3.6 m (L2) and 1.7 m (Cauchy), and the D54 checks showed this was not carried by two tracks alone. On Deep the sign reverses (+1.13 and +0.76 m, A worse), though the intervals include zero. The correct statement is that the method has **no demonstrated accuracy advantage over goGPS**, not that it is worse: "not resolved" is not "worse", and no non-inferiority margin was declared, so equivalence cannot be claimed either. The Medium result is reported as a development result that did not replicate. This is what the held-out design exists to catch: Medium had been examined extensively, and the frozen protocol makes the non-replication a clean finding rather than a judgement call.
3. **P5 is not a headline.** Cauchy helping VCE weighting is "better" on Deep only; it is reported as a Deep result. On Medium it was not resolved.
4. **Uncertainty is not credible for any cell.** T1 (a legacy diagnostic, not pass/fail) fails everywhere: 95% coverage at the IMU point is 0.07–0.28 on Deep and 0.05–0.65 (all 13 cells, raw and residual-scaled; first given as 0.14–0.39 from five cells, corrected 10 Nov) on Medium, so every graph covariance is several times too small. T2 compares cells, not calibration; "more credible" means "less wrong". The report must not describe any cell as calibrated.
5. **Exploratory (no claim):** the A cells have smaller median errors than goGPS but larger 95th percentiles on Deep, and they do worse at the reference's quality 3–5 epochs. Diagnostic M below tests one explanation of this.

**Consistency with the owner's expectation:** the owner noted that a residual-history method falling slightly behind a proven conventional estimator was expected. The reading agrees with that, with the precision the claim rule requires: "behind" is a point estimate here, not a resolved difference.

**Sources:** D53 G2-2 (claim rule), D57 (freeze), the scores in `deep/vce-deep-v1-d19e05d/scores/` and `medium/vce-medium-v1-939b71a/scores/` (measured), D54 (Medium investigation).

**Status:** owner-accepted 8 Nov ([D59](../decisions.md#d59--nov-8--reading-of-the-frozen-deep-result)).

## M: explanatory diagnostics (option (b), owner-chosen 8 Nov)

**What is decided:** what is computed and how it is read. Options (a) truth-free only, (b) truth-free plus one labelled truth diagnostic, (c) (b) plus an ablation solve were laid out in conversation. The owner chose (b) on the agent's recommendation: it tests the explanation the exploratory numbers suggest, at no solve cost. Explanatory only: **no claim class can change, and nothing feeds back into any method or protocol.**

**Computed on the Deep root, and on the Medium root `vce-medium-v1-939b71a` as context:**

- **M1, truth-free concentration (as D54 (b)):** per cell, from the code-variance map its final solve used:
  - effective satellites per epoch (1/Σw² of normalized weights): median and 10th percentile;
  - top-satellite weight share: median and 90th percentile, and the fraction of epochs with share > 0.5;
  - the two satellites with the largest mean weight share in the A primary map, chosen by that truth-free rule, and their mean share.
- **M1b, truth-free model checks (as D54 (b)):** per-system code-residual means (a systematic offset would point at a model error) and the accelerometer-bias difference to G-L2.
- **M2, labelled truth diagnostic:** for the pairs (A-L2, G-L2) and (A-C, G-C):
  - the per-epoch error difference d = |e_A| − |e_G| (horizontal, antenna point, the frozen scorer's epochs);
  - Spearman ρ between d and the A top-satellite share s, with a moving-block bootstrap 95% interval (30 s and 60 s blocks, 4,000 draws, seed 0, gap-aware: the D53 settings);
  - the mean d in the bottom, middle and top tertiles of s;
  - the fraction of the 5% epochs with the largest |e_A| that fall in the top tertile of s.
- **M3, simplest explanation first (AGENTS.md):** the same Spearman ρ and interval between d and the number of admitted satellites (weak geometry as the mundane alternative).

**Reading rule, declared now:**

- **Supported**, on Deep: ρ(d, s) > 0 with both intervals excluding zero for both pairs, **and** mean d in the top tertile of s larger than in the bottom tertile for both pairs. Report: "on Deep, A's larger errors coincide with epochs where its weight is most concentrated".
- **Not supported:** both intervals include zero, or ρ < 0, for both pairs. Report: "weight concentration does not explain the Deep result".
- **Mixed:** anything else; reported as such.
- **M3 qualifier:** if |ρ(d, satellites)| ≥ |ρ(d, s)| for a pair, the report adds that the number of admitted satellites (geometry) relates to the error difference at least as strongly as concentration does, so concentration is not singled out.
- Medium is reported beside Deep with the same statistics and no verdict (development context).

**Cost:** agent implementation and tests, then minutes of compute on the owner's VM; no solve.

**Status:** M owner-decided 8 Nov (option (b), [D58](../decisions.md#d58--nov-8--explanatory-diagnostics-of-the-deep-result-option-b)). Computed afterwards: **not supported** under the declared rule ([results log](../../notes/results.md)).
