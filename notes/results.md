# Results log (full sequence)

One short entry per meaningful result: date, tested commit, command, inputs, outcome, limits, and output location under `results/full_sequence/`. Newest first.

## 2026-11-08 · D58 explanatory diagnostics of the Deep result: concentration does not explain it (declared rule)

- **Tested:** `experiments/uncertainty_model_comparison/deep_diagnostics.py` at `c4fff19`, declared in the [Deep results brief](../docs/decision-briefs/2026-11-08-deep-results.md) (committed `917ccd7` before the script existed), run by the agent on the owner's VM: Deep root `vce-deep-v1-d19e05d` with `--verdict`, and Medium `vce-medium-v1-939b71a` as context. Output: `diagnostics/d58.json` in each root.
- **M2 verdict (Deep, declared rule): not supported.** Spearman ρ between d = |e_A| − |e_G| and the A top-satellite share is 0.11 for both pairs, with intervals including zero (A-L2 vs G-L2 [−0.22, +0.40] at 60 s; A-C vs G-C [−0.24, +0.42]). M3: |ρ(d, admitted satellites)| = 0.14 ≥ 0.11 for the L2 pair, so geometry relates at least as strongly as concentration there (also not resolved).
- **M1 (truth-free):** A weights are highly concentrated on both drives. Deep A: effective satellites median 2.0 (p10 1.1), top share median 0.68, above 0.5 in 67% of epochs, led by C07 (mean share 0.47) and C08 (0.15). Deep goGPS: 11.4 effective satellites, top share 0.13. Medium A was similar (1.8; 0.73; 61%; C27 0.54, G21 0.19), and there A won.
- **Reported, not in the rule:** mean d rises across share tertiles for A-L2 (−0.98, +0.69, +0.97 m) but not monotonically for A-C (−1.55, +1.27, +0.51). All 77 of the worst 5% A-C epochs, and 95% of A-L2's, fall in the top tertile (share > 0.92, essentially one satellite). On Medium the corresponding fractions are 0.39–0.45 and ρ is negative (−0.17, −0.21).
- **M1b:** per-system residual means show the same pattern in goGPS and A cells (GPS mean +4.1 m in G-L2, +2.6 m in A-L2 on Deep; +5.6 / +11.0 m on Medium), so no A-specific model error is indicated. The mean/SE values ignore autocorrelation and are not tests.
- **Reading (agent, by the declared rule):** concentration does not explain why A falls behind goGPS on Deep. VCE concentrates its weight on one or two tracks on both drives, with opposite outcomes. The descriptive tail coincidence on Deep (A's worst epochs are its single-satellite epochs) is reported, not claimed: the declared statistic was an all-epoch rank correlation, and the tail pattern was not pre-declared as a test. Explanatory only; no class changes (D58).

## 2026-11-08 · Deep frozen evaluation (D57, owner-run): Cauchy claims replicate, the VCE gain does not

- **Tested:** root `results/full_sequence/uncertainty_model_comparison/deep/vce-deep-v1-d19e05d` at main `d19e05d` (frozen protocol, D57), one chain via `run_frozen_chain.sh`, 7–8 Nov, about 19 h (stage 1 194 min; re-estimates 70 and 84 min; solver-check runs 71–119 min; finals 34–74 min). Scored by the frozen D53 scorer: 1,534 GNSS epochs, none dropped, no failed cells, all cross-checks agree.
- **Gates:** both VCE specs converged (primary 207 iterations, 144 components; r10 308, 221) and passed the Deep solver check: repaired and Förstner-only maps agree to max |Δ log θ| 8.7e-7 (primary) and 7.6e-5 (r10). The 60-epoch smoke disagreement did not recur on the full drive. Floor occupancy 3 and 4 rows, ceiling 0.
- **Horizontal RMSE (antenna point):** U-L2 14.14 m, U-C 9.45, G-L2 7.79, G-C 7.33, A-L2 8.92, A-C 8.09; A-L2-norm 8.51, A-C-norm 8.21, A-L2-r10 8.49, A-C-r10 8.51.
- **Primary contrasts (Deep / Medium class):**
  - P1 A-L2 − G-L2 +1.13 m [−0.20, +2.48] (30 s): not resolved (Medium better);
  - P2 A-C − G-C +0.76 m [−0.54, +2.03]: not resolved (Medium better);
  - P3 U-C − U-L2 −4.70 m: better (Medium better);
  - P4 G-C − G-L2 −0.45 m [−0.77, −0.20]: better (Medium better);
  - P5 A-C − A-L2 −0.83 m: better (Medium not resolved).
- **Claim rule (D53 G2-2), reading accepted by the owner 8 Nov (D59):**
  - **headline claims: P3 and P4.** Cauchy improves accuracy for the uniform and goGPS models on both drives, and is more credible (T2) on both;
  - **P1, P2:** the Medium VCE gain does not replicate on Deep; on Deep the A cells are, if anything, less accurate than goGPS (point estimates +1.13 and +0.76 m, intervals include zero). The Medium A result stays a development result;
  - **P5:** a Deep-only "better", no headline.
- **Credibility:** T2 more credible for P3–P5, not for P1/P2. T1 fails for every cell on both drives (legacy diagnostic): 95% coverage at the IMU point 0.07–0.28 on Deep (Medium 0.05–0.65 (all 13 cells, raw and residual-scaled; first given as 0.14–0.39 from five cells, corrected 10 Nov)), so the graph covariances are strongly overconfident throughout.
- **Exploratory, not claims:** the A cells have smaller median errors than goGPS (A-L2 4.97 vs G-L2 6.10 m; A-C 4.30 vs G-C 5.26) but larger p95 (17.97 vs 13.85; 15.95 vs 14.31). In the Q strata, A-L2 beats G-L2 at Q 1 epochs (5.81 vs 6.16 m; the r10 cells 3.05–3.34 m), while A-C (5.40) trails G-C (4.87) there; at Q 3–5 every A cell is worse than its goGPS counterpart (Q 5, 35 epochs: A-C 15.17 vs G-C 10.72 m). Q is a reference-quality label, not an environment label; the pattern fits, but does not establish, the Medium caveat of concentrated weights failing in harder stretches.
- **Limits:** one drive per environment; no multiplicity correction (five primary contrasts, disclosed); no reference SDs on Deep (R2).

## 2026-11-07 · Deep protocol (D56): truth-free 60-epoch smoke of the whole runner chain

- **Tested:** branch `claude/deep-protocol` at `0d9d113`, agent-run on the owner's VM from a scratch Git copy (commit `2ac05f2`); Deep raw files read in place, reference file never opened.
- **Outcome:**
  - a non-smoke `plan` was refused (protocol not frozen, G1);
  - `plan --max-epochs 60`, `stage1` (41 s; both specs converged), `reestimate`, four `solver-check run`, `evaluate`, `normalize`, and `final U-L2 U-C G-C` all ran (optimized, `truth_read` false);
  - `solver-check evaluate` **failed both specs on this segment**: repaired and Förstner-only runs both converged on the same 17 (primary) and 20 (r10) components, but their maps differ beyond the D51 bound (max |Δ log θ| 0.130 primary, 0.427 r10; bound 0.1; medians 0.004 and 0.009). The frozen solver converged too (reported, not required, E3);
  - `final A-L2` was therefore refused (D51 gating) and `score` refused the smoke root.
- **Reading (agent):** the chain is wired end to end and the gates act as declared. The disagreement on a 60-epoch segment is the case the check exists for: two routes stopping at different points of a flat or multimodal likelihood on few data. It is not a defect and changes no rule. It does mean the full-Deep verdict is open: if the A specs fail there, the A cells are reported failed under D51.
- **Output:** `results/full_sequence/uncertainty_model_comparison/deep/vce-deep-v1-2ac05f2-smoke60/`.

## 2026-11-07 · Deep adapter (D56): Medium solve inputs identical; Deep truth-blind readiness

- **Tested:** branch `claude/deep-adapter`.
- **Medium identity, solve inputs (agent-run, cloud workspace, gtsam/numpy of `uv.lock`):** `tools/solve_input_fingerprint.py` on all 15 solves of `vce-medium-v1-939b71a` (13 cells, both uniform-start solves), at main `11167b6` (same solve code as `939b71a`) and at `4c2ece5`. **All 15 identical** (epoch times and records at the seeds, IMU intervals, seeds, frame, settings, Doppler controls, code-variance maps, loss, VCE specs; floats by exact value). G-L2 and the uniform stage 1 were replayed with their `b866a42` VCE spec files. The hashes discriminate: A-L2 vs A-L2-r10 differ only in the map, A-L2 vs A-C only in the loss. Output: `results/full_sequence/uncertainty_model_comparison/medium/identity-4c2ece5/`.
- **Medium identity, end to end (owner-run, Mac, branch `867c5b1`, clean tree, Python 3.12.2, gtsam 4.3.0, numpy 2.5.3, same environment as the reference):** G-L2 with both VCE specs and `--save-linearization` (3,193 s) against `vce-medium-v1-939b71a/G-L2` by `tools/medium_identity_check.py`: **bit-identical**. 12 = 12 iterations, final cost 14669.027466785356 in both, position difference 0.0 m. SHA-256 equal for `graph.json` and `vce_linearization.npz`, and both maps equal the root's `stage1_vce/` maps. No phase changes reported. A-C was not rerun; its inputs are covered by the fingerprints. Output: `…/medium/identity-4c2ece5/G-L2_identity.json`.
- **ROS IMU reader (Medium, truth-free):** Medium's CSV converted by `io/ros_imu.py` reproduces `xsense_imu_medium_urban1_update.txt`: 314,194 rows each; max differences 1.2e-7 s (GPS SOW), 2.4e-7 s (UTC, float resolution), 5.0e-11 (values, the export's 10-decimal rounding). Passed.
- **Deep readiness (agent-run on the owner's VM, truth never opened):** 1,534 epochs, all inside IMU support, none missing; one phase change at epoch 640 (+1.000166 ms), states at the recorded times; IMU 614,782 samples, max interval 9.376 ms. Records per epoch (min/median/max) GPS 3/6/9, Galileo 2/4/7, BeiDou 4/8/10; records without satellite state: GPS 270/8,911, Galileo 284/5,985, BeiDou 753/11,533. Output: `results/full_sequence/uncertainty_model_comparison/deep/readiness-4c2ece5/`.
- **Deep smokes (truth-free, G-L2 config):** 40 epochs optimized (10 s). 150 epochs with both VCE specs first **failed when writing `summary.json`**: a confounded-partner merge (`C24@0-47+pool:all`) had no start value and the report wrote NaN. Repaired as report-only (`vce.start_value`, null; commit `4c2ece5`); rerun: optimized, 5 iterations, both specs converged, 0 epochs without a GPS anchor. The estimate never used the value and no Medium run hit the path, so no Medium output changes. A 660-epoch smoke across the phase change exceeded the agent's 3-minute shell limit; the owner's full-length truth-free run covers it.
- **Limits:** the fingerprints prove identical solver inputs, not identical solver outputs (the solver code is unchanged; the owner's end-to-end check closes this). No Deep accuracy, coverage or ranking exists.

## 2026-11-07 · D54 ablation (owner-run): the A-L2 gain survives without the two dominant tracks; D53 scores reproduce exactly

- **Tested:** `main` at `939b71a`, owner-run, root `results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-939b71a/`. Steps:
  - carry from `…-23deeff` (18 items, no failures);
  - `ablate`: C27 655 and G21 653 rows set to their goGPS variances; their weight share went from 0.72 to 0.12; map `c5870458…`;
  - `final A-L2-ablate`: 20 iterations, clean tree, raw unchanged;
  - `score`: no failed cell, no cross-check flag;
  - mechanism diagnostics.
- **Reproducibility:** all 9,549 values of the D53 cells, contrasts and start reading in `scores/score.json` are identical to root `…-23deeff`.
- **D54 reading (pre-declared): `gain_not_only_dominant_tracks`.**
  - A-L2-ablate has a horizontal RMSE of 5.38 m.
  - **D1** A-L2-ablate − G-L2: −3.29 m, [−5.57, −1.60] / [−5.82, −1.60], better.
  - **D2** A-L2-ablate − A-L2: +0.34 m, [+0.10, +0.60] / [+0.07, +0.65], worse. The two tracks carry about 0.3 m of the 3.6 m P1 gain.
- **Secondary:**
  - mean Up error +5.8 m (A-L2 +2.6, G-L2 +24.6);
  - receiver-gap RMSE 102 m (A-L2 125, G-L2 32);
  - 95% coverage 0.20, median predicted σ 1.00 m.
- **Truth-free:** with the two tracks ablated, the weight still concentrates on the next tracks (G07 0.16, C07 0.15, C37 0.15 mean share; effective satellites median 4.5 vs goGPS 9.8). The fixed cell list of `mechanism_diagnostics.py` does not include the ablated cell; these numbers were computed by the agent from `maps/primary_ablate.json`.
- **Proposed reading (agent, by D54 and D34):** the investigation is complete. The gain is a property of VCE's whole-constellation reweighting, not of C27 and G21 alone, and the D32 check found no per-system offset (D54 b). The Medium A result stands as a **development result**; a headline claim still needs the same class on frozen Deep (D53 G2-2). The caveats stay attached: concentrated weights, overconfident covariance, a worse receiver-gap bridge.

## 2026-11-07 · D54 (b) truth-free mechanism diagnostics of the scored Medium root

- **Tested:** `experiments/uncertainty_model_comparison/mechanism_diagnostics.py` (branch `claude/ablation-and-diagnostics`), run by the agent on the owner's VM against root `vce-medium-v1-23deeff`. It reads only `graph.json` files; no truth. Output was kept in VM scratch; the owner's D54 flow writes it to the new root.
- **Weight concentration** (median per epoch; map weights, so robust reweighting in the Cauchy cells is not included):

  | | effective satellites (p10) | top-satellite share | C27 + G21 share, canyon / open | epochs with C27 + G21 > 50% |
  | --- | --- | ---: | --- | ---: |
  | U-L2 | 16.0 (12.0) | 0.06 | 0.14 / 0.12 | 0% |
  | G-L2 | 9.8 (6.8) | 0.17 | 0.30 / 0.25 | 0% |
  | A-L2 | 1.8 (1.4) | 0.73 | 0.95 / 0.53 | 75% |
  | A-L2-ustart | 1.3 (1.1) | 0.86 | 0.97 / 0.81 | 91% |

  The uniform-start map is even more concentrated, yet the two have the same accuracy (S3).
- **Per-constellation code residuals (D32 check):** the weighted mean is 0 for every system in every L2 cell, so no systematic per-system offset exists. The unweighted mean is positive and grows with down-weighting: GPS +5.6 m (G-L2), +11.0 m (A-L2), with BeiDou and Galileo +0.6 to +2.2 m. *Agent reading, unverified:* positive excess delays on satellites the solution no longer follows, as NLOS reception predicts, not a model defect.
- **IMU bias states vs G-L2:**
  - the A cells' accelerometer biases differ by about 0.12 (x) and 0.17 (y) m/s², nearly constant over the drive; U-L2 also differs by 0.20 m/s² in x;
  - the forward (y) bias at about −0.04 to −0.21 m/s² ranks with the receiver-gap RMSE across cells: G-L2 −0.04 / 32 m, U-L2 −0.09 / 32 m, G-C −0.09 / 52 m, ustart −0.12 / 78 m, U-C −0.15 / 81 m, A-C −0.19 / 90 m, A-L2 −0.21 / 125 m;
  - the gap values come from the D53 scores (agent observation, not a test).
- **Limits:** the canyon split is relative to the first GNSS epoch (an approximation of the scorer's split). This is diagnostic evidence for D34; it changes no cell or rule.

## 2026-11-07 · Frozen D53 scores, full Medium (owner-run): A cells about 5 m, gain carried mostly by two tracks; investigation pending (D34)

- **Tested:** `main` at `23deeff`, owner-run, root `results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-23deeff/`. Steps: plan; carry from `…-a73e53a` (16 items, no failures); `final` A-L2-ustart and A-C-ustart (12 and 14 iterations, map `cfb0ed96…`); `score`. No failed cell; no cross-check flag. Output: `scores/score.json`, `scores/tables.md`.
- **Accuracy (horizontal RMSE, antenna point, 655 epochs):**
  - U-L2 13.50, U-C 7.55, G-L2 8.67, G-C 6.48, A-L2 5.04, A-C 4.83;
  - norm 5.91 / 5.98; r10 5.07 / 4.85; ustart 5.01 / 4.79.
  - U-L2 and G-L2 − U-L2 reproduce the logged Stage B/C values (13.49 m, −4.83 m).
- **Primary contrasts (D53 rule):** P1 −3.63 m and P2 −1.66 m better; P3 −5.95 m and P4 −2.19 m better; P5 −0.22 m, [−0.95, +0.38] / [−0.74, +0.46], not resolved.
- **Start reading:** `robust_to_start` (S3 −0.03 m, S4 −0.04 m).
- **Exploratory:**
  - norm vs G: E1 better, E2 not resolved (the native scale matters);
  - r10 ≈ primary;
  - G-C − U-C not resolved at 60 s.
- **Credibility:** every cell is overconfident (95% coverage 0.11–0.27). No A cell is more credible than its G cell. The median predicted σ of A-L2 is 0.86 m against 5 m RMSE.
- **Secondary:** mean Up error +43 m (U-L2) → +2.6 m (A-L2), +0.3 m (A-C). The receiver-gap outage diagnostic is worse for A: 125 m A-L2 vs 32 m G-L2 (full drive 51 vs 15 m).
- **Truth-free mechanism findings (agent):**
  - VCE gives the most-weighted satellite a median 0.73 share of per-epoch code weight (goGPS 0.17); C27 carries 54% and G21 19% of all code weight, and Galileo 1.6%;
  - C27's residual RMS falls from 3.5 m (G-L2) to 0.9 m (A-L2);
  - at the gap entry the A cells hold a lateral accelerometer bias of about −0.2 m/s² (G-L2 −0.04).
- **Limits:**
  - the A results lie below the D34 range (8–10 m), so they are not yet treated as believed. Investigation options: [brief](../docs/decision-briefs/2026-11-07-medium-results-investigation.md);
  - Medium-only results are development results until replicated on frozen Deep (D53).

## 2026-11-06 · Carry fix for data directories, dry run on the real roots

- **Failure (owner-run):** `carry` from `vce-medium-v1-a73e53a` into `vce-medium-v1-6819abe` crashed before copying anything. It assumed every carried directory holds a solve `summary.json` (`maps/` holds none, and `stage1_vce/summary.json` is not a solve summary). The test fixture had given every directory one. Root `…-6819abe` holds only its plan.
- **Fix:** branch `claude/carry-data-dirs`. Solve directories (with `graph.json`) get the solve checks; data directories are carried by hash; `stage1_vce` must hold converged maps. The fixture now matches the real layout. 245 tests pass; Ruff clean.
- **Dry run (agent, on the owner's VM in a scratch directory; no file in the owner's folders changed):**
  - plan, then carry from the real `…-a73e53a` with the fixed module: 16 items carried, no failures, 5 runs recorded at `b866a42`;
  - all ten cells pass the score step's validity check, and the ustart map and solver-check gate resolve;
  - `score` on the real truth files completed (655 epochs, 10 cells, 17 contrasts, the 2 ustart cells reported missing, 94 s);
  - only these counts were printed; no accuracy or credibility value was displayed, and the scratch output was deleted.
- **Limits:** the owner's run at the fix's merge commit is authoritative.

## 2026-11-06 · D53 implementation: ustart cells, chained carry and the frozen `score` step (tests only)

- **Tested:** branch `claude/ustart-and-score` (cloud workspace). `uv run pytest`: 245 passed; Ruff check and format clean; link checker clean.
- **What is checked by tests:**
  - the protocol declares the D53 cells, contrasts, claim rule and scorer settings;
  - the ustart map is refused without the D49 F result, when not converged or when changed, and its cells are gated by the primary solver check;
  - carry accepts a run made at an earlier commit only when the source root recorded that carry, and refuses an unrecorded or non-ancestor commit;
  - `score` refuses smoke roots and undeclared truth files, and accepts only cells from this root or its recorded carry on their verified map;
  - on synthetic correlated errors, the claim classes need both block lengths, the cross-check flags a 0.5 m scorer disagreement, the start reading detects a lost gain, and failed cells stay reported.
- **Dry check against the real roots (git only):** the solve-path files that differ from `a73e53a` and `b866a42` to this branch are the runner and the new scoring module, both declared as allowed to change.
- **Limits:** no real-data run. Truth was not read; the scorer on real files is exercised only when the owner runs `score`.

## 2026-11-06 · D52 chain on full Medium (owner-run): VCE converged, solver check passes, D49 F `dependence_disclosed`; accuracy not read

- **Tested:** `main` at `a73e53a`, owner-run, root `results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-a73e53a/`. Chain: plan, carry from `…-b866a42` (9 items, hashes equal), reestimate ×2, Förstner-only check ×2, evaluate, validate-start relin and compare, normalize, six A cells. Reviewed by the agent on 6 Nov: run status, VCE/normalization reports, solver check and D49 F maps only; **no accuracy or credibility read**.
- **Run health:** all ten cells and both D49 F solves optimized (786 epochs, 656 with GNSS, 11–46 of 60 iterations), clean tree, raw unchanged, identical 656-epoch GNSS support. A cells use the converged `stage1_vce` maps (`058d6416…`, `d2a4e97c…`) and the normalized map (`e180a739…`, constant 2.53).
- **VCE:** primary 312 iterations (307 Förstner steps), 75 components, 395/467 groups and 28% of code rows pooled; r10 348 iterations, 118 components. Floor/ceiling occupancy 0. Minimum eigenvalue 2.58 / 1.35. Doppler variance factor 2.03. About 41–46 min per estimate.
- **Solver check:** both specs pass; repaired vs Förstner-only max |Δ log θ| 3.9e-7 / 7.8e-7; the frozen solver again does not converge.
- **D49 F:** median |Δ log θ| 0.117 (limit 0.1), p95 1.77 (limit 0.32) → `dependence_disclosed`. Both uniform-start VCE runs converged (80, 263 iterations). Agent decomposition: 6% of rows switch pool membership (all > 1.5×) and alone fill the top 5%; among individual tracks, C27 (5.5% of rows) moves 4.7× despite relative SD 0.25.
- **Limits:** the follow-up and the Gate 2 evaluation definition are owner decisions ([brief](../docs/decision-briefs/2026-11-06-gate2-evaluation-freeze.md)).

## 2026-11-06 · D52 flow, truth-free smoke (60 epochs): carry, re-estimate, check, A cells

- **Tested:** branch `claude/vce-cap-1000` at `1ff1168` on the owner's Linux VM. The source smoke root `vce-medium-v1-a6956a3-smoke60` was completed with U-L2/U-C/G-C at its own commit. The new root `vce-medium-v1-1ff1168-smoke60` then ran: carry (9 items, hashes equal, no solve-path change except the runner), reestimate (primary 54 iterations, r10 140, both converged), Förstner-only checks, evaluate (both pass; repaired vs Förstner max 5e-6 / 4e-6), normalize, three A cells, validate-start relin and compare. Agent-run; no truth read.
- **Limits:** 60 epochs; nothing scored.

## 2026-11-06 · D51 solver check on full Medium (owner-run): repaired VCE stops at the iteration cap; check failed

- **Tested:** `main` at `b866a42`, owner-run, root `results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-b866a42/`. Stage 1 (G-L2 plus the saved linearization), then the four solver-check runs and `evaluate`. No A cell was run; no accuracy read.
- **Outcome:**
  - The linearization is identical to 6 Nov (`70165975…`), and the frozen solver reproduced the 6 Nov maps exactly (same hashes).
  - The repaired solver fired its safeguard once per spec, then converged steadily but slowly (step ratio 0.960 primary, 0.979 r10) and hit the 100-iteration cap of the final pass: last step 0.0053 / 0.00016. Förstner-only also hit the cap (0.0061 / 0.0033).
  - Both repaired estimates are estimable.
  - Agreement with Förstner-only at the last iterates: primary max 0.019, r10 max 0.134.
  - Verdict: both specs **fail** (not converged), so by D51 the A cells are failed unless a new decision is taken ([brief](../docs/decision-briefs/2026-11-06-vce-iteration-cap.md)).
- **Limits:** the remaining distance to the fixed point (about 0.13 in log θ for the primary worst component) is a geometric-tail estimate, not measured.

## 2026-11-06 · D51 repaired chain, truth-free smoke (Medium first 60 epochs): mechanics and solver check pass

- **Tested:** branch `claude/vce-solver-repair` at `a6956a3`, clean clone on the owner's Linux VM. The whole chain was run on 60 epochs: plan, stage1 (saving the linearization), solver-check (4 runs + evaluate), normalize, six A cells, validate-start, check-reuse. Run by the agent; no truth read. Root: `results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-a6956a3-smoke60/`.
- **Outcome:**
  - The linearization fingerprint is identical to the 5 Nov smoke (`4c9ac2ed…`).
  - Primary: the safeguard never triggered, and the result is the same 54-iteration estimate as before.
  - r10: the safeguard rejected a scoring step and the estimate converged in 140 iterations (125 before).
  - Repaired vs Förstner-only maps: max |Δ log θ| 5e-6 (primary) and 4e-6 (r10). Both specs are estimable (minimum eigenvalue 4.6 / 3.4) and pass. On this segment the frozen solver also converges, so that criterion is not applicable here.
  - All six A cells optimized behind the gate. The D49 F numbers equal the 5 Nov smoke (pooling-partition effect on 60 epochs).
- **Synthetic findings (tests):**
  - With an overshooting scoring step the frozen solver stalls; the repaired solver reaches the Förstner-only fixed point to 1e-6.
  - First wording of the rule: comparing the first scoring step with the last Förstner step rejected scoring even on well-behaved problems. The rule is therefore read as scoring-to-scoring (D51 notes).
  - A pair of satellites sharing a per-epoch offset alone identifies only the sum of their variances. The Förstner route then stops at an arbitrary split that the precision report flags as singular, so estimability was added to the check (D51 notes).
- **Limits:** 60 epochs; nothing was scored. Whether the repaired solver converges on full Medium is what the owner's run tests.

## 2026-11-06 · Full Medium chain (owner-run): VCE did not converge; A cells invalid, D49 F void, reuse rejected

- **Tested:** `main` at `305a560`, owner-run on the Mac, root `results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-305a560/`. Steps run: `plan`, `stage1`, `normalize`, six A-cell `final` solves, `validate-start stage1|relin|compare`, `check-reuse`. Clean tree; gtsam 4.3.0, numpy 2.5.3, Python 3.12.2. The agent read status, VCE and reuse reports only; **no accuracy was read**.
- **Runs:** all nine full-sequence solves optimized, 786 epochs, no iteration limit, GTSAM covariances recovered, raw files unchanged. Solve times 10–40 min.
- **VCE:**
  - goGPS-start primary (r = 20): **not converged** (112 iterations, 75 components, max step settling at 0.593 alternating).
  - goGPS-start r = 10: **not converged** (119 iterations, 118 components, 0.085 → 0.113 at the cap).
  - uniform single pass: converged (74 iterations, 58 components).
  - uniform relinearized: **not converged** (114 iterations, 75 components, 0.606 alternating).
  - In every failure the Fisher-scoring phase came close to the fixed point (goGPS primary down to 0.02) and then became unstable.
  - No floor or ceiling occupancy. Code variance factor 1.00, Doppler 2.03, IMU/prior 1.5–1.6. Both specs share linearization `70165975…`.
- **Reuse check:**
  - G-L2 identity exact (0.0 m, 12 iterations both).
  - U-L2 identity (uniform stage 1 vs `d32_baseline`) failed the declared tolerance: 0.24 mm, final cost 1.6e-9 relative, 19 iterations both.
  - By the declared rule U-L2, U-C and G-C are to be rerun. Metadata and commit review passed for all three.
- **Reading:**
  - By D49 C the A cells computed from these maps are not valid results.
  - The D49 F output (`dependence_disclosed`, median 0.117, p95 1.77) is void, because its maps are not converged.
  - The runner accepted non-converged maps; this is a defect to fix.
  - Options: [non-convergence brief](../docs/decision-briefs/2026-11-06-vce-nonconvergence.md).
- **Limits:** the cause (scoring overshoot) is agent reasoning, not yet tested. The 0.24 mm explanation (numerical environment) is not tested.

## 2026-11-05 · Comparison runner smoke (truth-free, Medium first 60 epochs): whole chain runs; checks of the mechanics only

- **Tested:** branch `claude/vce-runner` at `f6bc7e2` (clean clone on the Linux VM of the owner's machine, gtsam 4.3.0, numpy 2.5.3), `python -m gnss_imu_fgo.uncertainty_comparison plan --max-epochs 60`, then `stage1`, `normalize`, `final` (six A cells), `check-reuse`, `validate-start stage1|relin|compare`; run by the agent (short truth-free smoke, as agreed for this step). Frozen specs `vce_primary.json` / `vce_sensitivity_r10.json`. All summaries `truth_read: false`. Root: `results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-f6bc7e2-smoke60/`.
- **Mechanics verified:**
  - Stage 1 (= G-L2) estimated both specs on one linearization: both reports share `linearization_sha256` `4c9ac2ed…`; both converged (primary 54 iterations, 12 components; r10 125, 11); no floor or ceiling occupancy.
  - Normalized map: constant 0.182 (native geometric mean 548 m²), after 100.0 m², no row below the floor.
  - All six A-cell final solves optimized with the verified maps; 14–48 s each on 60 epochs.
  - `check-reuse` against the real Stage C summaries of U-L2, U-C, G-C: no metadata failure (hashes, pin, versions, options); all 12 / 5 / 5 solve-path commits since those runs are on the reviewed list. The decision is `smoke_only` because the full-drive identity needs the full stage 1.
- **Observations (60 epochs; not the D49 F reading, not a method result):**
  - Uniform start + one relinearization vs goGPS map: median |Δ log θ| 0.22, p95 1.90, 21% of rows beyond 1.5× (`dependence_disclosed` by the declared rule, but on a smoke segment). Simplest explanation, checked: with tracks of ≤ 60 epochs many components sit near `min_redundancy` 20, so the pooling partition is set by the start weights (goGPS 12 components, uniform 8). The relinearization keeps the uniform partition (8 → 8), so the differing rows are exactly those pooled differently, e.g. G21 alone at 137 m² vs pooled at 919 m². The 120-epoch smoke at r = 10 had found agreement after relinearization; whether the full drive agrees is what D49 F measures.
  - r = 10 pooled more rows than r = 20 (591 vs 496 of 873): fewer components are pooled at the start (28 vs 33), but more lose redundancy during the iteration and are pooled after convergence (12 vs 6, mainly BeiDou sharing the per-epoch offset). This is the weight-dependent redundancy of derivation §3.
- **Limits:** 60 epochs; trajectories not scored; runtimes not representative of the full drive.

## 2026-11-05 · VCE feasibility smoke (truth-free, Medium first 120 epochs): start weights act through the linearization point

- **Tested:** branch `claude/vce-feasibility` (working tree on `7673bb4`; runtime sources unchanged in the commit), `experiments/vce_feasibility/smoke.sh` with `N=120`, spec `configs/vce_smoke.json` (SMOKE ONLY, SHA-256 `444baa97…`), plus one relinearization per start; run by the agent with the owner's authorization. `--max-epochs`: truth never loaded (`truth_read: false` in all 10 summaries). Outputs: `results/full_sequence/vce_feasibility/smoke_N120/` (`compare.json`), `smoke_N120_relinearized/`.
- **Outcome:** both starts converge (uniform 114 VCE iterations, 18 components; goGPS 97, 19; 40% of the 1,824 code rows in constellation pools on 120 s). Single-pass maps differ: median |log ratio| 0.15, 18% of rows beyond 1.5×; preliminary L2 solutions 12.0 m apart (mean horizontal), A-L2 trajectories 6.0 m, A-C 4.6 m. After one relinearization the uniform-start map equals the goGPS single-pass map (median |log ratio| < 0.001) and the goGPS map moves 1.8%. Variance factors: code 1.00, Doppler 2.45, IMU/prior ≈ 2.0 (≈ 45 redundancy). Row sigma median 15–21 m; Cauchy down-weights 3–4% of codes with the VCE map against 10–15% with goGPS/uniform; L2 vs Cauchy difference 1.8–2.6 m with the map against 4.2/12.0 m.
- **Reading (proposed):** the start matters through the nonlinear linearization point only; uniform single pass is not at the fixed point. Trajectory numbers are differences, not errors.
- **Limits:** one 120 s segment; unfrozen spec; full-sequence cost and pooling not measured; nothing scored against truth.

## 2026-11-05 · VCE feasibility, synthetic checks: unbiased and calibrated under white errors; temporal correlation breaks precision

- **Tested:** same branch, `experiments/vce_feasibility/synthetic_checks.py` (one case per call, merged in `results/full_sequence/vce_feasibility/synthetic/synthetic.json`); linear position/clock model, 300 epochs, 10 satellites 1–2500 m²; synthetic truth only.
- **Outcome:** white errors: mean θ̂/θ 0.975–1.023, empirical/predicted SD 0.86–1.16, 2-SD coverage 0.90–1.00; identity case equivalent; converged maps independent of the start (5e-12). A 10 m bias on 25 m² becomes 109 m². AR(1) ρ = 0.9: SD 1.8–5× predicted, coverage 0–0.48; ρ = 0.98: 2–17×, one component collapsed to 0.05×. Time-varying variance: blocks follow it under white errors (RMS log error 0.13–0.90 vs 1.99 whole track), all poor under ρ = 0.95 (1.6–2.3). Cost 0.7 → 15 s from 100 to 800 epochs (~E^1.5).
- **Limits:** linear model; reduced repetitions for the correlated cases (25/12/3) because of a 3-minute shell limit; 30-epoch blocks under correlation not run.

## 2026-11-05 · Diagnostic F (D40, truth-labelled): residuals are not blind to per-satellite error; the shortfall is a near-uniform 1.8× in sigma

- **Tested:** `main` at `e329d03`, `experiments/stage_c_sandwich/run_blindness.sh`, run by the user; implementation choices and expectation declared before the run (experiment README section 3). Inputs: saved goGPS + Cauchy run, probe A base, raw F9P observations, truth. Report: `results/full_sequence/stage_c_sandwich/blindness/report_*.txt`, `blindness.json`.
- **Checks:** post-fit residuals reproduced by the code model to 0.0 m (cloud, truth-free: 1.5e-8 m); 10,185 codes (12 without truth skipped, none unusable at the truth position); 112 codes (1.1%) in system groups of fewer than 3 satellites.
- **Outcome, primary (true error with per-epoch, per-system median clock; normalized by the goGPS sigma):**

  | Stretch | codes | RMS post-fit | RMS true | ratio | 1/e post-fit (s) | 1/e true (s) | blind (≤ 0.7 or ≤ 0.5) |
  | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
  | all | 10,185 | 1.06 | 1.28 | 0.83 | 49 | 34 | no |
  | canyon | 3,147 | 1.46 | 1.90 | 0.77 | 38 | 26 | no |
  | open | 7,038 | 0.82 | 0.87 | 0.95 | 56 | 54 | no |

  **Declared reading: blindness not supported** (not blind overall; the effect is larger in the canyons). Expectation (supported, RMS ratio 0.4–0.8) missed, on the "not blind" side.
- **Variant (true error with the estimated clock and offsets):** RMS ratio 0.50 (canyon 0.43, open 0.66), true-error autocorrelation still 0.81 at 60 s; "blind" by the rule. But this variant equals the post-fit residual plus the line-of-sight projection of the position error (`u·(x̂ − x_true)/σ`), so it mainly measures the position error, which is large and slow by construction; it is not an independent test.
- **Position view (descriptive):** horizontal RMSE per axis over the median predicted sigma, the inflation still needed: model 3.6 (canyon 5.0, open 2.5); `sandwich_track` 1.8 (canyon 1.9, open 1.8).
- **Reading (proposed, not user-accepted; post-hoc, exploratory):** (1) The per-satellite residuals keep most of the true per-satellite error (83% of its RMS) and its memory, so the D40 blindness argument, in its per-satellite form, fails, as the declared rule says. (2) What the residuals cannot show is the part of the error the estimator turned into position and clock error; at the optimum it is absent from the residuals by construction (normal equations), and the median-clock true error removes most of its common-mode part. (3) The sandwich fixed the *shape* of the uncertainty (needed inflation 5.0 vs 2.5 between canyon and open becomes 1.9 vs 1.8) but not the *level*: a near-uniform 1.8× in sigma remains, consistent with a residual-based meat biased low (method C9). Two stretches of one drive only.
- **Limits:** one drive; truth point about 0.6 m; median clock absorbs common-mode error (conservative against blindness); the position view uses truth and is descriptive only.

## 2026-11-05 · Probe A (D40, exploratory): sandwich covariance more credible than goGPS + Cauchy, not than scaled uniform + Cauchy

- **Tested:** re-solve of goGPS + Cauchy with `--sandwich` at `ecb9bea` (run by the user, 635 s); checks, case folders and scoring at `b13a5fd` (`experiments/stage_c_sandwich/run.sh`, re-solve reused after amendment 5). Specification as amended before scoring (README section 6; amendments 1–5 user-accepted). Report: `results/full_sequence/stage_c_sandwich/report_20261105T100313.txt`.
- **Checks:** null re-solve identical (final cost 12398.76; all 786 positions, covariances and admissions); identity 8.1e-8 at the 656 GNSS epochs, 4.6e-6 in the gap (bound 1e-4); lag rule L = 63; uniform + Cauchy `k2_code` 4.51.
- **Outcome (IMU point + truth SD, raw, 656 GNSS epochs; accuracy unchanged at 6.48 m by construction):**

  | Case | median sigma (m) | cov68 | cov95 | cov99 | mean NLL (canyon / open) | T1 | T2 vs goGPS + Cauchy raw | T2 vs uniform + Cauchy scaled |
  | --- | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
  | goGPS + Cauchy (comparator) | 1.28 | 0.14 | 0.27 | 0.41 | 14.2 (25.4 / 8.6) | fail | – | – |
  | uniform + Cauchy scaled (comparator) | – | – | 0.65 | – | 7.9 | fail | – | – |
  | `sandwich_track` (primary) | 2.61 | 0.24 | 0.61 | 0.78 | 6.40 (7.90 / 5.65) | fail | **yes**: dNLL −7.8 [−13.3, −4.0] / [−14.3, −3.4] | no: dNLL −1.5 [−3.4, −0.2] / [−3.6, +0.05]; coverage gap 0.34 > 0.30 |
  | `sandwich_track_L30` | 2.54 | 0.21 | 0.56 | 0.75 | 6.60 | fail | yes | no |
  | `sandwich_code_only` | 1.69 | 0.14 | 0.44 | 0.56 | 8.18 | fail | yes | no (dNLL +0.3) |
  | `sandwich_epoch` | 1.29 | 0.05 | 0.16 | 0.26 | 38.5 | fail | no | no |

  Verdicts agree at both points and with the 0.6 m allowance. Intervals: 30 s / 60 s blocks. T3 holds by construction and is not evidence.
- **Against the declarations:** cov95 0.61 and cov68 0.24 inside their ranges; T2 as declared against both comparators; "wrong if cov95 < 0.45" not met. Median sigma 2.61 (declared 1.8–2.6) and NLL 6.40 (declared 6.5–11) just outside, on the good side; investigated: checks passed; median sigma ratio to the model covariance 1.93 (variance about 3.7, inside the assumed 2–4); the inflation is uneven (canyon 2.51, open 1.43; 5th–95th percentile 0.91–3.24), which the uniform-inflation forecast did not capture. No fault found.
- **Findings beyond the gates:** (1) L = 63 and L = 30 give the same verdicts (NLL 6.40 against 6.60): the lag choice is not critical. (2) Doppler carries much of the effect (code-only: sigma 1.69, NLL 8.18). (3) **`sandwich_epoch` is uninformative in this graph** (design error, not a finding about common-mode errors): every epoch has its own clock and position, so at the optimum the per-epoch score sums vanish (clock stationarity checked: weighted code-score sum per epoch at most 1.6e-4 of its absolute sum); Driscoll–Kraay assumes parameters shared across periods. (4) The declared side expectation "inflation larger in the open stretches if residual blindness holds" is reversed (canyon 2.5×, open 1.4×), yet canyon coverage stays lower (0.52 against 0.65): the residuals see part of the canyon error, not all of it. Diagnostic F tests this.
- **Reading (proposed, not yet user-accepted):** decision-tree branch "A helps but falls short": correlation-aware uncertainty makes the most accurate estimate (6.48 m) as credible as the best residual-scaled model, which is less accurate (7.55 m), but not more credible and not calibrated (T1). Exploratory; HK-Deep would be the test.
- **Limits:** one drive; designed after step 4; meat from post-fit residuals (method C9); IRLS bread (C3).

## 2026-11-04 · Step 4 adaptive reliability: negative result (accuracy worse, credibility not improved)

- **Tested:** `main` at `a7ef4f5` (PR #67), clean tree, run by the user: `experiments/stage_c_adaptive/run.sh` (four cases, two re-solves each from the goGPS + Cauchy run, D39 as amended before the run). Raw inputs unchanged; all eight solves converged (11 iterations, as pass 0).
- **Outcome (pass 2, 656 GNSS epochs; IMU point + truth SD for credibility):** H RMSE `adaptive_m` 9.53 m, `adaptive_f` 12.78, `adaptive_mf` 22.63, `adaptive_mf_w61` 23.81 against 6.48 m for goGPS + Cauchy; raw 95% coverage 0.27–0.29 (comparator 0.27); raw NLL 17.4–24.8 (14.3). T1 fails raw and scaled; T2 and T3 fail against goGPS + Cauchy in every case (against uniform + Cauchy T3 holds only for `adaptive_m`). Every case is outside its declared expectations, on the bad side. D37 trigger not fired (T2 fails raw and scaled); the 31 s and 61 s windows agree on every verdict; both `mf` cases exceed the pass-change limit (0.49 > log 1.5). Report: `results/full_sequence/stage_c_adaptive/report_20261104T121707.txt`.
- **Pipeline verified:** the pass-0 variances fed through `--code-variances` (null map, `results/full_sequence/stage_c_adaptive_null/`) reproduce pass 0 exactly (final cost 12398.76, 6.48 m, zero difference in all 786 positions, variances and covariances). Graph variances equal the maps in every pass; admission equals pass 0.
- **Diagnostics** (`experiments/stage_c_adaptive/diagnostics.py`, saved outputs only): the Cauchy loss strongly down-weights 4.3% of codes in pass 0 and 0.0–0.2% in the adaptive runs; code information is 1.26× (`m`), 0.15× (`f`), 0.23× (`mf`) that of pass 0. Accuracy already falls in pass 1 (7.8 / 12.3 / 15.4 / 15.7 m) and further in pass 2. The loss is concentrated in the canyons and the 60 s before the gap; in 140–400 s `adaptive_m` is slightly better than the comparator (4.15 → 3.85 m, coverage 0.33 → 0.41), and after the gap `f`/`mf` reach coverage 0.86–0.90 (time windows chosen after seeing the plots: exploratory).
- **Reading (proposed, not yet user-accepted):** the method as declared fails; likely mechanisms are inflation of sigma switching off the Cauchy outlier rejection, weaker code against Doppler and IMU (slow drift), and residual feedback between passes. Open questions and the review: [outcome and open questions](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/939b71ab1d8c4b7c9f862f8700398ab19bb7d55f/experiments/stage_c_adaptive/outcome-and-open-questions.md).
- **Limits:** one drive; pass 1 not scored for credibility; seed sensitivity not tested; mechanisms partly inferred.

## 2026-11-04 · Step 4 pass-0 residual diagnostic (truth-free): declared `m` sits on its floor; short tracks carry the large residuals

- **Tested:** branch `claude/step4-adaptive-tests` (module `estimation/adaptive_reliability.py`), on the existing pass-0 run `results/full_sequence/stage_c_robust/gogps_cauchy/graph.json` (main `61c97e9`); only residuals and prior variances read, no truth, no solve. Cross-checked against an independent script for the declared rules (identical shares and percentiles).
- **Outcome:** window rule reproduced (51 tracks of ≥ 60 epochs, `L_e = 6`, `W = 31`). Declared `m`: 73% of the 10,197 codes on the 0.5 floor (raw median 0.12), because post-fit residuals understate the overall error level. Tracks: half are ≤ 5 epochs; the 10.5% of codes on tracks shorter than 10 carry 26% of the squared residuals (median `|z|` 0.51 vs 0.24). AR(1) simulation (N = 31, rho = 0.8): Marriott–Pope corrected mean 0.768 vs uncorrected 0.652.
- **Consequence:** user-accepted amendments to D39 before any run (normalized `m`, pooled short-track factors, re-declared `adaptive_m` expectation); final pass-1 factor percentiles and the D37 interaction (`k2_code` 0.18 / 0.09 / 0.02) are in the [experiment README, section 8](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/evaluation-frozen/experiments/stage_c_adaptive/README.md#8-amendments-before-any-run-4-nov-2026).
- **Limits:** pass-1 factors from pass-0 residuals only; pass 2 differs. Code-information ratios ignore the IMU and Doppler, so they are proxies for the predicted uncertainty, not predictions.

## 2026-10-22 · The 130 s gap is a receiver malfunction, not blockage (D38)

- **Data checked (raw files, no estimation):** epoch counts and satellites per epoch for every receiver in `raw/gnss/`, and the F9P NMEA. The ordinary F9P has no epochs from GPST 02:42:30 to 02:44:41 (131 s), with a median of 26 satellites in the minute before and 30 after. In the same 131 s the splitter F9P has 131 epochs (21–31 satellites, median 27), the M8T 131 (9–13), the Xiaomi Mi 8 131 (5–10). The F9P NMEA has 1 GGA message in the gap against about 1 Hz otherwise.
- **Maintainers ([issue #11](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/11)):** "malfunction on the receiver, could be a connection lost"; advise avoiding the period or using the splitter.
- **Outcome:** equipment failure, not urban signal blockage. User decision D38: keep the continuous graph, exclude the gap from all comparison metrics, report gap and full drive as a labelled outage diagnostic.

## 2026-10-22 · Step 3 robust losses: best GNSS-epoch accuracy so far (6.5 m), but the IMU-only gap gets much worse

- **Code:** `main` at `61c97e9` (clean), `experiments/stage_c_robust/run.sh`, four cases declared with expectations before the run ([experiment](../experiments/stage_c_robust/README.md)); run by the user on their MacBook Air (four in parallel). Extra comparisons against goGPS by Claude in the cloud on staged copies.

  | Case | H RMSE, 656 GNSS epochs | canyon / open | full drive (786) | IMU-only gap | mean Up | 95% cov. raw / scaled | NLL raw / scaled |
  | --- | ---: | --- | ---: | ---: | ---: | --- | --- |
  | Frozen baseline | 13.49 | 21.4 / 6.6 | 18.02 | 32.3 | +38.2 | 0.16 / 0.39 | 57.9 / 21.2 |
  | gogps (L2) | 8.67 | 13.2 / 5.3 | **15.12** | 31.7 | +21.2 | 0.23 / 0.23 | 21.9 / 22.1 |
  | uniform_huber | 8.55 | 13.0 / 5.5 | 27.20 | 64.1 | +19.4 | 0.26 / 0.58 | 24.4 / 9.2 |
  | uniform_cauchy | 7.55 | 11.0 / 5.4 | 33.72 | 81.2 | +14.8 | 0.22 / **0.65** | 20.3 / **7.9** |
  | gogps_huber | 6.63 | 9.7 / 4.5 | 20.65 | 48.5 | +12.2 | 0.24 / 0.26 | 14.8 / 13.8 |
  | **gogps_cauchy** | **6.48** | 9.4 / 4.4 | 21.94 | 51.9 | +10.8 | 0.27 / 0.31 | **14.3** / 13.0 |

- **Declared expectations missed, all on the good side** (uniform + Huber 8.55 against 12.5–14.5 m; uniform + Cauchy 7.55 against 10–11.5; goGPS + Huber 6.63 against 8.0–9.0; goGPS + Cauchy 6.48 against 7.5–8.7), so investigated before being believed: same inputs, clean revision, all 10,197 codes, converged (11–23 iterations), covariance recovered; the losses strongly down-weight 4–7% of codes (weight < 0.5), at least 8 effective satellites at every epoch, no degenerate epochs; the gain sits in the canyons (21.4 → 9.4 m) and the height bias drops (+38 → +11 m), as NLOS mitigation predicts. Why stronger than Ahmadi et al.: our 10 m sigma is about 1.8× too small (D37), so the standard constants act at about 13 m and 24 m, catching the large NLOS residuals; with IMU and three-system Doppler, the graph does not need them. **No implementation fault found; the expectations were conservative.**
- **Side effect: the IMU-only gap.** Gap RMSE rises from 32 m to 48–81 m and the full-drive RMSE from 15.1 (gogps) to 20.7–33.7 m. Entry and exit errors stay at 1–6 m; the mid-gap bulge follows the accelerometer bias estimated at gap entry, which changes from (−0.25, −0.09) m/s² (baseline) to between (−0.01, −0.15) and (+0.05, −0.09) depending on the model, with the vehicle nearly stopped at gap entry and exit (estimated 0.2–0.7 m/s). Within the gap it drove about 630 m (truth speed median 6 m/s, stationary about 30% of the time; diagnostic only). Simplest explanation: in a 130 s IMU-only bridge the bias is weakly observable, and any change to the GNSS constraints moves it (the D32 note on gap fragility). It is one fragile sample, but it reverses the full-drive ranking. Later the same day the gap was shown to be a receiver malfunction (D38) and is excluded from comparison metrics; gap and full drive stay reported as a labelled outage diagnostic.
- **Robust loss vs classical (paired, 30 s blocks):** goGPS + Cauchy against goGPS: RMSE −2.24 m [−3.39, −1.35], NLL better raw [−13.1, −4.1] and scaled [−15.0, −5.0] → T2 and T3 met both ways. uniform + Cauchy against goGPS: NLL not significantly better raw ([−5.2, +1.6]), clearly better scaled ([−22.8, −8.2]).
- **Credibility:** nothing reaches T1. The best scaled coverage is 0.65 (uniform + Cauchy), still below 0.85. **Comparators for the adaptive method (D35/D37):** goGPS + Cauchy (best raw NLL, 14.3) and uniform + Cauchy (best residual-scaled NLL, 7.9).
- **Accuracy context:** goGPS + Cauchy 6.48 m at the GNSS epochs is below the published 8.0 m (GraphGNSSLib, GNSS-only) and 8.13 m (adaptive Barron, tightly coupled, deep urban); the metrics differ (our GNSS epochs exclude the 130 s gap; the full drive is 21.9 m). Accuracy is not a headline claim (D33 check 2).
- **Outputs:** `results/full_sequence/stage_c_robust/<case>/` in the user's checkout.

## 2026-10-22 · Residual scaling (D37): the classical NLL gain is mostly a scale effect; overconfidence is structural

- **Code:** branch `claude/residual-scaling` at `59c3f34` (D37 declared and pushed before this run); `evaluation.credibility` on the four existing runs (scaled baseline as T2 comparator); run by Claude in the cloud on staged copies.
- **Factors:** `k2_code` = 3.15 (baseline, uniform 10 m: residuals say about 17.8 m), 0.99 (gogps), 1.53 (elevation), 1.25 (cn0); `k2_doppler` 1.85–1.89 everywhere (ratio code/Doppler at most 1.9).

  | Model | raw 95% cov. / NLL | residual-scaled 95% cov. / NLL | T1 scaled | T2 scaled vs scaled baseline |
  | --- | --- | --- | --- | --- |
  | Baseline | 0.160 / 57.9 | 0.391 / 21.2 | fail | – |
  | gogps | 0.231 / 21.9 | 0.229 / 22.1 | fail | no, NLL difference [−3.1, +4.8] |
  | elevation | 0.202 / 28.2 | 0.296 / 19.8 | fail | no, [−6.1, +3.2] |
  | cn0 | 0.276 / 28.9 | 0.347 / 23.8 | fail | no, [−4.3, +11.5] |

- **Reading.** (1) The baseline's 10 m code sigma is too small by about 1.8×, and the goGPS scale happened to be about right (`k2` ≈ 1). Once each model's overall scale is set from its own residuals, classical weighting no longer improves NLL significantly over the baseline: the earlier halving of NLL was mostly a scale effect. The accuracy gain (8.2–8.7 m against 13.5 m) is unaffected. (2) No model reaches T1 even after scaling (95% coverage at most 0.39, predicted sigma still about 1.3–1.6 m against 8–13 m errors): the overconfidence is structural (errors persist for about a minute), as D37 expected.
- **D37 triggers:** 1 (scaled coverage 0.75–0.85) no; 3 (code/Doppler ratio > 4) no; **2 (NLL rank reversal) yes**: raw order gogps < elevation < cn0, scaled elevation < gogps < cn0. At the same time every model's scaled 95% coverage is below 0.5, the condition under which D37 says the iterated version is not run. The declaration did not say which clause wins; the user decided on 22 Oct 2026 (D37 amendment): the iterated version is not run for the classical models, and its trigger now depends only on the adaptive method's T2 result.
- **Outputs:** `credibility_d37.json` in each `stage_c_classical/<case>/` and `results/full_sequence/credibility/d32_baseline_d37.json` in the user's checkout.

## 2026-10-22 · Check 1 and step 2: classical weighting cuts error by a third and halves NLL; still overconfident

- **Code:** `main` at `84cc542` (clean), `experiments/stage_c_classical/run.sh`, three cases declared before the run ([experiment](../experiments/stage_c_classical/README.md)); run by the user on their MacBook Air, about 14 minutes per case in parallel. Credibility against the frozen baseline with `evaluation.credibility --compare`.
- **Inputs:** identical SHA-256 to the frozen baseline; same 10,197 code and 10,197 Doppler factors; all cases converged (10–12 iterations), covariance recovered.

  | Case | H RMSE (656 GNSS epochs) | mean / median | canyon / open RMSE | gap RMSE | mean Up | 95% coverage | mean NLL | T1 | T2 vs baseline | T3 |
  | --- | ---: | --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- |
  | Frozen baseline | 13.49 | 10.43 / 6.52 | 21.4 / 6.6 | 32.3 | +38.2 | 0.160 | 57.9 | fail | – | – |
  | **gogps** (check 1) | **8.67** | 6.94 / 5.09 | 13.2 / 5.3 | 31.7 | +21.2 | 0.231 | **21.9** | fail | yes | yes |
  | elevation | 10.41 | 8.01 / 5.54 | 16.2 / 6.0 | 27.3 | +30.8 | 0.202 | 28.2 | fail | yes | yes |
  | cn0 | **8.16** | 6.59 / 4.87 | 11.6 / 5.9 | 30.9 | +19.1 | 0.276 | 28.9 | fail | yes | yes |

  Paired differences against the baseline (antenna point, 30 s blocks): gogps −4.83 m [−7.16, −2.51], elevation −3.09 [−5.70, −0.29], cn0 −5.34 [−7.77, −2.93]. NLL difference gogps −36.0 [−62.9, −15.6].
- **D34 deviation investigated.** gogps (8.67 m) lies below its declared 9.5–10.5 m range. Checks: no truth enters the weights (elevation at the seed, recorded C/N0); inputs, factor counts and convergence match; weighted code residual means are 0.00 m for every system, while the unweighted GPS mean is +5.6 m because goGPS gives the large positive (NLOS-like) residuals about 2.4× larger sigma (24 m against 10 m median); Doppler residuals stay centred. The gain sits where D34 put it, in the canyons (21.4 → 13.2 m), but is larger there than assumed (38% instead of 30%) and also reaches the open stretches (6.6 → 5.3 m), and the height bias drops from +38 to +21 m, as NLOS mitigation predicts. The result is consistent with the published comparisons: goGPS weighting on the same drive, GNSS-only, 7.73 m mean (Qian et al. 2026; ours 6.94 m mean), GraphGNSSLib 8.0 m RMSE (Hsu et al. 2023). **Conclusion: the D34 range was conservative; no implementation fault found.**
- **Check 1 (D33): not failed.** The classical model brings the tightly coupled graph to 8.7 m, inside the expected 8–10 m, so the pipeline is credible and Stage B does not reopen.
- **Credibility:** every case improves NLL significantly over the baseline (T2) without losing accuracy (T3), but all remain far from calibrated (T1 fail at both points and with the 0.6 m allowance: 95% coverage at most 0.35). The predicted sigma barely changes (median 1.1–1.3 m) because scale matching keeps the overall variance; the gain comes from smaller errors, not from more honest ellipses. **gogps has the best NLL and becomes the classical comparator for T2** (until robust losses are added).
- **Limits:** one drive; IMU-only gap unchanged (no GNSS there); elevation's RMSE gain is not significant with 60 s blocks ([−6.02, +0.15] m).
- **Outputs:** `results/full_sequence/stage_c_classical/{gogps,elevation,cn0}/` (summary, trajectory, graph, credibility) in the user's checkout.

## 2026-10-22 · Check 3 on the frozen baseline: uncertainty about 10× too small (T1 fail)

- **Code:** branch `claude/credibility-scorer`, D35 recorded and scorer committed at `98aed7e` before this run; `python -m gnss_imu_fgo.evaluation.credibility results/full_sequence/fused_baseline/d32_baseline data/.../UrbanNav_TST_GT_raw.txt .../UrbanNav_TST_GT_raw_with_std.txt`.
- **Epochs:** 655 GNSS epochs (the last one, 96379.005 s, lies after the truth's last row).
- **Primary (IMU point + truth SD):** 68% / 95% / 99% coverage 0.05 / 0.16 / 0.23 (nominal 0.68 / 0.95 / 0.99); 95% coverage interval [0.07, 0.24] (30 s blocks); mean NLL 57.9 [30.3, 94.6]; energy score 9.7 m; mean NEES 111 (nominal 2), median 31. Median predicted horizontal sigma 1.26 m against 13.8 m RMSE. Axis-wise: 23% / 11% within 1σ (East / North), 48% / 61% beyond 3σ. **T1 fails** at both points and with the 0.6 m allowance (95% coverage at most 0.21): the verdict is robust. Direction: overconfident.
- **Where:** canyon stretches 95% coverage 0.01 (RMSE 21.8 m), open stretches 0.23 (6.8 m).
- **Diagnostics, not gated:** vertical sigma 1.7 m against a +43.6 m mean Up error (0% within 2σ); IMU-only gap 95% coverage 0.98 with median sigma 80 m against 32 m RMSE (underconfident there).
- **Simplest explanation:** the graph assumes independent 10 m code errors. With about 16 satellites per epoch, Doppler and IMU linking epochs, that shrinks the formal sigma to about 1.3 m. The real errors are larger (post-fit code residual RMS 17.8 m) and correlated over about a minute, so the averaging the formal sigma assumes does not happen. This is the noise-model failure Stage C targets, not an implementation fault. It matches the literature: CredibleDFGO's uncalibrated learned FGO left 45–54% of errors beyond 3σ per axis on its harsh scene.
- **Limits:** one drive; IMU-position marginal, horizontal only; Gaussian metrics on heavy-tailed errors. Run by Claude in the cloud session on staged copies.
- **Outputs:** `results/full_sequence/credibility/d32_baseline.json` in the user's checkout.

## 2026-10-22 · Code-check details: gap-aware bootstrap blocks; antenna-gradient velocity seeds

- **Code:** branch `claude/code-check-details`: `evaluation/block_bootstrap.py` takes sample times and no longer lets a block span a jump in recording time; the CLI passes `gps_s`. One new test (5 bootstrap tests pass).
- **Why:** an external agent's code check (via the user) noted that the paired samples skip the 130 s receiver gap, so index-contiguous blocks could join the two sides of it (29 of 627 start positions with 30 s blocks, 59 of 597 with 60 s). It also noted that velocity seeds are gradients of antenna positions, now stated in the [factor graph model](../docs/runtime-fusion.md#preparation).
- **Recheck of the D32 paired test** on `d32_baseline/trajectory.csv` (4,000 draws, seed 0): difference fused − RTKLIB [−6.77, −1.04] m with 30 s blocks (was [−6.79, −1.06]) and [−7.35, −0.32] m with 60 s (was [−7.31, −0.40]); fused better in 99.6% / 98.6% of resamples. Criterion 3(a) still met; the logged D32 numbers stand within 0.1 m.
- **Limits:** velocity-seed effect not measured by a rerun; it enters only through starting values and the first-epoch velocity prior. Run by Claude in the cloud session on a staged copy.

## 2026-10-22 · Same-sequence comparison with Cioacă et al. 2026: no duplication; their 4.7 m is a subset score

- **Code:** branch `claude/stage-c-checks-5-3`, `experiments/cioaca_comparison/compare.py` (reads saved outputs only).
- **Command and inputs:** see the [experiment README](../experiments/cioaca_comparison/README.md); frozen `d32_baseline/trajectory.csv`, strict and no-chi2 RTKLIB `f9p_{gps,all}.pos`, raw truth.
- **Outcome:** [Cioacă et al. (arXiv 2603.03556)](https://arxiv.org/html/2603.03556v1) run real-time and batch tightly coupled GTSAM FGO on HK-Medium-Urban-1 with one fixed noise model, no per-satellite weighting and no uncertainty evaluation, so they do not duplicate our question. Their batch TC 2D RMSE (4.79 / 4.72 m per loop) is scored only where their SPP is valid (~40% of epochs) minus a dense-canyon segment; on comparable subsets our frozen baseline scores 4.6–9.2 m, against 12.5–14.3 m on all GNSS epochs of each loop. Their loop 2 3D RMSE (9.7 m) is well below ours on comparable epochs (21–29 m): a lead on the height bias, not a finding.
- **Limits:** their receiver, constellations, masks and excluded segment are not stated; subsets are approximations. Run by Claude in the cloud session on staged copies.
- **Outputs:** `results/full_sequence/cioaca_comparison/d32_baseline.json` in the user's checkout.

## 2026-10-22 · Stage C check 5 (bounded literature check): gap open, but narrow and contested

- **Question (D33 check 5):** is tightly coupled GNSS/INS with per-satellite adaptive weighting **and** an uncertainty-credibility evaluation already published?
- **Method:** 9 queries plus follow-ups with Claude's web search tool (general index; not Scopus/Web of Science) on 22 Oct 2026; inclusion test = all three of TC GNSS/INS, satellite-level adaptive/learned weighting, credibility evaluated against truth. Query strings and the full comparison table: [Notion agent notes](https://app.notion.com/p/401f72fee973817c9bafc28ef9bbe2db).
- **Outcome:** **open**: no paper found meets all three. **Narrow**: every pair exists (CredibleDFGO: weighting + credibility, GNSS-only; Liu, Wang & Abel 2023: TC + protection levels; Wang 2025 and Tanimura & Tsujii 2026: TC + adaptive weighting). **Contested**: CredibleDFGO names the TC extension as its next step. The user clarified on 22 Oct 2026 that novelty is not required, only that published work is not repeated; on that test Stage C duplicates nothing found, and CredibleDFGO's metrics are adopted and cited.
- **Limits:** one engine, English only; two papers only partly visible. Absence of evidence is not proof of absence.
- **Outputs:** this entry; detail in Notion. No runs.

## 2026-10-21 · Frozen Stage B baseline (D32): criterion 3 met as amended

- **Code:** branch `claude/stage-b-freeze` at `0bc707c`: Galileo/BeiDou Doppler (`collect_multi_rates`), lever-arm antenna velocity in the Doppler factor, dataset front-antenna lever arm, `evaluation/block_bootstrap.py`. 121 tests pass.
- **Command:** `experiments/full_sequence_baseline/run.sh` with the frozen `config/medium_full_sequence.yaml`; attribution cases `configs/d32_zero_lever.yaml` and `configs/d32_gps_doppler.yaml` (declared before the run); `python -m gnss_imu_fgo.evaluation.block_bootstrap trajectory.csv`.
- **Inputs:** as the previous entries; lever arm from UrbanNav `extrinsic.yaml` at revision `e53717a4`.
- **Outcome:** horizontal RMSE at the 656 GNSS epochs 13.49 m (mean 10.4, median 6.5) vs 17.38 m for all-constellation RTKLIB; paired difference −3.89 m, 95% interval [−6.8, −1.1] (30 s blocks) / [−7.3, −0.4] m (60 s); comparable to 13.8 m for published least-squares tightly coupled FGO. Criterion 3 (a) and (b) met. Gap (IMU only) 32.3 m and full sequence 18.0 m, both worse than before (23.4 / 16.4 m); attribution: the Galileo/BeiDou Doppler factors, not the lever arm. Doppler residuals centred for all systems.
- **Limits:** the IMU-only gap is one fragile sample; its error tracks an accelerometer-bias estimate (about −0.3 m/s²) that likely absorbs attitude/mounting error. Vertical RMSE 48.6 m (mean Up +38 m) unchanged. No GLONASS. Runs in the cloud session.
- **Outputs:** `results/full_sequence/fused_baseline/d32_{baseline,zero_lever,gps_doppler}/` in the user's checkout.

## 2026-10-21 · BeiDou added to the full-sequence baseline: beats RTKLIB, 10 m not met

- **Code:** branch `claude/beidou-factors`: `gnss/beidou.py` (in-repo BeiDou B1I, verified against C RTKLIB 2.4.3 b34), BeiDou clock offset in `solve_batch`, `constellations` config option. 114 tests pass.
- **Command:** `experiments/full_sequence_baseline/run.sh` with the default config (GPS+Galileo+BeiDou, dataset IMU noise, D31) and `configs/noise_manufacturer_beidou.yaml`.
- **Inputs:** as the previous entry.
- **Outcome:** horizontal RMSE at the 656 GNSS epochs 14.55 m (was 17.96 m without BeiDou), all-constellation RTKLIB on the same epochs 17.38 m; full sequence 16.36 m (gap 23.4 m). Manufacturer noise sensitivity: 13.86 / 13.65 m. Mean Up error still about +38 m.
- **Limits:** as before; BeiDou Doppler not used; no GLONASS; the F9P tracks no BeiDou GEO satellites.
- **Outputs:** `results/full_sequence/fused_baseline/beidou_default/` and `.../beidou_manufacturer/`.

## 2026-10-21 · Full-sequence tightly coupled baseline (exit criterion 3): not met yet

- **Code:** branch `claude/full-sequence-runner`: `gnss_imu_fgo.full_sequence`, exact provider cache, optional marginals in `solve_batch`. 107 tests pass.
- **Command:** `experiments/full_sequence_baseline/run.sh` (and `configs/noise_*.yaml`), ordinary F9P, GPS+Galileo code, GPS Doppler, IMU, 786 epochs at 1 Hz. Details: [experiment README](../experiments/full_sequence_baseline/README.md).
- **Inputs (SHA-256):** `ublox.f9p.obs` `49712e51…31eb`, nav `5bb4e5ee…e915`, IMU `5c329bca…802d`, truth `9d48bb49…92bf`; RTKLIB comparison `no_chi2/f9p_all.pos`.
- **Outcome:** full-sequence horizontal RMSE 62.4 m with placeholder IMU noise, 18.5 m with the UrbanNav dataset values, 16.6 m with manufacturer white noise. In the 130 s GNSS gap: 148 → 21 → 13 m. At the 656 GNSS epochs: 18.3 / 18.0 / 17.2 m, versus 26.7 m for GPS+Galileo RTKLIB and 17.4 m for all-constellation RTKLIB. Fused height still carries the GNSS bias (mean Up about +46 m).
- **Limits:** zero lever arm; IMU noise semantics unverified; manufacturer case covariance recovery failed (positions kept); noise cases compared with truth on development data, so the default is a user decision (D31).
- **Outputs:** `results/full_sequence/fused_baseline/{placeholder,noise_dataset,noise_manufacturer}/` in the user's checkout.

## 2026-10-21 · RTKLIB single-point reference (exit criterion 2): met

- **Code:** branch `claude/rtklib-all-constellation` (scorer extended with RMSE/mean/STD, vertical and availability; 5 new tests).
- **Command:** `experiments/rtklib_reference/run.sh` with C RTKLIB 2.4.3 b34 (`180043ee`), strict and chi-square-disabled builds. Details and full table: [experiment README](../experiments/rtklib_reference/README.md).
- **Inputs (SHA-256):** nav `5bb4e5ee…e915`, truth `9d48bb49…92bf`, `ublox.f9p.obs` `49712e51…31eb`, `ublox.f9p.splitter.obs` `919e7bbf…a40f`. Binaries: strict `6caae827…233c`, no-chi2 `c935db1a…bb224`.
- **Outcome:** all-constellation WLS on the ordinary F9P, without chi-square rejection, gives availability 83.5%, horizontal RMSE 17.39 m, mean 13.01 m, max 76.4 m. The paper reports 83.61%, 16.67 m, 10.86 m, 75.59 m. GPS-only gives 36.9 m. Mean Up error is +39.6 m even in plain WLS. By constellation (F9P, horizontal RMSE): GPS 36.9, +Galileo 26.7, +BeiDou 19.6, all five 17.4 m.
- **Limits:** no reference-point correction; one elevation mask; run by Claude in the cloud session on files staged from the user's checkout.
- **Outputs:** `results/full_sequence/rtklib_reference/strict/` and `.../no_chi2/` in the user's checkout.
