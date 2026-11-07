# Decision brief: investigating the Medium A-cell gain before believing it (7 Nov 2026)

Root: `results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-23deeff/` (main `23deeff`), scored by the frozen D53 step (`scores/score.json`, `scores/tables.md`). Format: [decision briefs](README.md). Results: [results log](../../notes/results.md).

## What is decided

What, if anything, to check before the Medium A-cell result is treated as believed and the work moves on to Deep. Nothing about the method, the cells or the D53 rules is open: those are frozen, and no check below can change them (D53 G2-4).

## Why it comes up

**The rule.** [D34](../decisions.md#d34--oct-22--expected-stage-c-results-declared-in-advance) declared the expected horizontal RMSE at the GNSS epochs:

- 9.5–10.5 m for classical weighting;
- 8–10 m for adaptive weighting;
- "below 8 m is possible but not predicted";
- "results outside a range are investigated before being believed, in either direction".

[D32](../decisions.md#d32--oct-21--stage-b-gono-go-after-three-prs) adds: "a gain only a bug would explain" reopens Stage B.

**The results, measured.** All are frozen D53 numbers on 655 epochs; differences are paired, with the 30 s and 60 s intervals.

| | U-L2 | G-L2 | A-L2 | U-C | G-C | A-C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| horizontal RMSE (m) | 13.50 | 8.67 | **5.04** | 7.55 | 6.48 | **4.83** |
| mean Up error (m) | +43.3 | +24.6 | **+2.6** | +14.9 | +11.9 | **+0.3** |
| 95% coverage (IMU point, plus truth SD) | 0.16 | 0.23 | 0.14 | 0.22 | 0.27 | 0.17 |
| receiver-gap RMSE, outage diagnostic (m) | 32 | 32 | **125** | 81 | 52 | **90** |

- **P1** A-L2 − G-L2 −3.63 m, [−5.94, −1.86] / [−6.26, −1.88]: better. **P2** A-C − G-C −1.66 m: better.
- **P3, P4** (Cauchy helps U and G): better. **P5** A-C − A-L2 −0.22 m, [−0.95, +0.38] / [−0.74, +0.46]: not resolved.
- **Start reading:** `robust_to_start`. S3 and S4 (ustart − A) are −0.03 and −0.04 m.
- **Credibility:** no A cell is more credible than its G cell.
- No cross-check flag. U-L2 (13.50 m) and G-L2 − U-L2 (−4.83 m) reproduce the logged Stage B/C numbers, so the pipeline and scorer are consistent with history.

So the A cells at about 5 m are below the D34 adaptive range and below the published GNSS-only FGO reference of about 8 m ([D33](../decisions.md#d33--oct-21--stage-c-falsification-checks)). By D34 that has to be investigated.

**What the agent has already found (truth-free, from the maps and graphs of this root).**

1. **No truth path into the method.** The VCE is computed and written before `full_sequence` loads truth ("truth is read only here, after optimization"), and the 60-epoch smokes ran the whole chain without truth.
2. **VCE concentrates the code weight on very few satellites.**
   - The most-weighted satellite's share of per-epoch code weight: median **0.73** (VCE) vs 0.17 (goGPS).
   - C27 carries 54% of all code weight over the drive and G21 19%. Galileo's share falls from 22% to 1.6%.
   - goGPS itself already rated C27 among the best rows: σ 5.2 m, 6th percentile. VCE moves it to 0.58 m.
3. **The fit follows those satellites.**
   - C27's code-residual RMS is 3.51 m in G-L2 (the stage-1 linearization) and 0.92 m in A-L2. G21: 4.16 → 1.39 m.
   - Agent arithmetic: with C27's VCE redundancy (107 over 557 rows, about 0.19 per row), the expected residual RMS at σ 0.58 m is about 0.25 m. The observed 0.92 m is about 3.7× larger. So the C27 variance looks too small for the final solve, which fits the overconfident covariance (median predicted σ 0.86 m against 5 m RMSE).
4. **The outage bridge is worse.** At the receiver-gap entry, the A cells hold a lateral accelerometer bias of about −0.12 to −0.21 m/s², against −0.04 in G-L2 (prior σ 0.2 m/s²).
   - Agent arithmetic: a 0.15 m/s² bias difference over a 130 s bridge is of the order of the 30 → 125 m gap-error change.
   - The gap is excluded from evaluation (D38), but it is the outage diagnostic and will be read.
   - The gyro z bias of about −700 deg/h is the same in every cell, including U-L2, so it is not a weighting effect.

**Simplest explanation (agent reasoning, unverified).**

- Whole-drive, offline VCE identifies the satellites whose residuals stay consistent over a long track, which in a canyon means line of sight, and gives them most of the weight.
- That removes most of the NLOS bias, and with it the height bias.
- It also makes the solution lean on one or two tracks. That costs credibility (overconfidence) and IMU consistency (the bias shift, the bridge).
- This is the declared method working in an extreme form, not a bug. But **the Medium gain may hinge on C27 being a clean, long, overhead track on this drive**, which Deep may not have.

## Options

### (a) No further checks; report as is, with the findings above as caveats

- **For:** no cost. The Deep replication rule (D53 G2-2) is already the real test of whether the gain transfers.
- **Against:** D34 asks for an investigation, and a reader will ask exactly "is this two satellites?" without an answer on Medium.

### (b) Truth-free diagnostics only (agent, about 2–3 h, no new runs)

- The effective number of satellites per epoch (1/Σw²) and the top-track share over time, split canyon/open. How many epochs are dominated by C27/G21?
- Per-constellation mean residuals in the A and G solves. This is the D32 bug check: a nonzero per-system mean would point at a model error that the weighting hides.
- The accelerometer bias history through the drive in A vs G, plus the gap error growth as a labelled truth diagnostic.
- **For:** answers the mechanism questions without a new run or a new degree of freedom.
- **Against:** it does not measure how much of the accuracy gain the dominant tracks carry.

### (c) (b) plus a pre-declared dominant-track ablation (agent about 1 h more; owner about 15–20 min, one L2 solve) — **recommended**

- **One diagnostic cell, A-L2-ablate:** the A primary map with the two most-weighted tracks (C27 and G21, picked by the truth-free weight share above, before any ablation accuracy is seen) set to their own goGPS variances. Everything else is unchanged.
- **Reading rule, fixed now:**
  - if A-L2-ablate − G-L2 stays "better", the gain is not carried by those two tracks alone;
  - if it becomes "not resolved" or "worse", the report says the Medium gain rests on the dominant tracks.
  - Either way it is a diagnostic: it never replaces A and never runs on Deep.
- **For:**
  - it measures the fragility directly, before Deep;
  - it is the falsification check the owner asked for ("met with resistance");
  - the cell is declared before any of its accuracy exists.
- **Against:**
  - one more cell and degree of freedom (disclosed);
  - the choice "goGPS variance for the removed tracks" is an agent choice. Alternative: the constellation-pool variance, which would down-weight them more.
- **Real-time aspect:** none (offline diagnostic).

**Recommendation: (c).**

- The size and the mechanism of the gain (a 42% RMSE reduction, carried mostly by two tracks) are exactly what a critic will attack.
- One 15-minute solve settles whether it is a property of VCE or of C27.
- The time is affordable: the Deep adapter remains the critical path for the 15 Nov experiment cutoff, and this runs beside it.

## Where each argument comes from

- **Measured:** the root's `scores/`, the `stage1_vce` map, and `G-L2` and `A-*` `graph.json`; read by the agent on 7 Nov.
- **Accepted decisions:** D32, D33, D34, D38, D53.
- **Agent reasoning, labelled:** the simplest explanation, the residual-RMS and bias arithmetic, the choice of C27/G21 and of goGPS variances for the ablation, and the time estimates.

## Status

**Owner-decided 7 Nov:** option (c), including (b), recorded as [D54](../decisions.md#d54--nov-7--d34-investigation-of-the-medium-a-cell-gain-diagnostics-and-one-ablation-cell).

**Outcome (7 Nov):** (c) ran in root `vce-medium-v1-939b71a`. D1 is "better" (−3.29 m), so the reading is `gain_not_only_dominant_tracks`; the two tracks carry about 0.3 m of the gain (D2). See the [results log](../../notes/results.md).
