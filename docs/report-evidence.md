# Report evidence index

Where every claim the report can make comes from: the decision that fixed it, the results-log entry that records it, and the file that holds the numbers. Built 10 Nov 2026 from `main` after D59. **Numbers are in the results log and the score tables; this page only points to them.** Paths under `results/` are on the owner's machine (outside Git; back them up); everything else is in this repository.

Root abbreviations: **M** = `results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-939b71a/` (scored Medium, D53/D54), **Dp** = `results/full_sequence/uncertainty_model_comparison/deep/vce-deep-v1-d19e05d/` (frozen Deep, D57). Score tables in Git: [Medium](../notes/scores/medium-vce-medium-v1-939b71a.md), [Deep](../notes/scores/deep-vce-deep-v1-d19e05d.md).

## 1. Claims the report may make (D59)

| # | Claim (wording as accepted) | Decision | Evidence | Numbers |
| --- | --- | --- | --- | --- |
| C1 | **Headline:** Cauchy loss improves horizontal accuracy for uniform weighting on both drives (P3) | [D53](decisions.md#d53--nov-6--gate-2-evaluation-freeze-and-d49-f-follow-up) rule, [D59](decisions.md#d59--nov-8--reading-of-the-frozen-deep-result) | [results log](../notes/results.md#2026-11-08--deep-frozen-evaluation-d57-owner-run-cauchy-claims-replicate-the-vce-gain-does-not), [Medium entry](../notes/results.md#2026-11-07--frozen-d53-scores-full-medium-owner-run-a-cells-about-5-m-gain-carried-mostly-by-two-tracks-investigation-pending-d34) | P3 rows of both score tables; M, Dp `scores/score.json` → `contrasts.P3` |
| C2 | **Headline:** Cauchy loss improves horizontal accuracy for goGPS weighting on both drives (P4) | [D53](decisions.md#d53--nov-6--gate-2-evaluation-freeze-and-d49-f-follow-up), [D59](decisions.md#d59--nov-8--reading-of-the-frozen-deep-result) | as C1 | P4 rows |
| C3 | Cauchy cells are more credible (T2) than their L2 counterparts for P3 and P4 on both drives | [D53](decisions.md#d53--nov-6--gate-2-evaluation-freeze-and-d49-f-follow-up) G2-3, [D59](decisions.md#d59--nov-8--reading-of-the-frozen-deep-result) | as C1 | T2 columns of P3, P4 |
| C4 | VCE-adaptive weighting has **no demonstrated accuracy advantage over goGPS**: the Medium gain (P1, P2 better) did not replicate on Deep (not resolved, point estimates against A). Not "worse", not "equivalent" (no non-inferiority margin) | [D53](decisions.md#d53--nov-6--gate-2-evaluation-freeze-and-d49-f-follow-up) G2-2, [D59](decisions.md#d59--nov-8--reading-of-the-frozen-deep-result) | as C1 | P1, P2 rows of both tables |
| C5 | Medium A results are development results; robust to the VCE start weights (S1–S4) and not carried by the two dominant tracks alone (D1) | [D53](decisions.md#d53--nov-6--gate-2-evaluation-freeze-and-d49-f-follow-up) G2-5, [D54](decisions.md#d54--nov-7--d34-investigation-of-the-medium-a-cell-gain-diagnostics-and-one-ablation-cell) | [results log](../notes/results.md#2026-11-07--d54-ablation-owner-run-the-a-l2-gain-survives-without-the-two-dominant-tracks-d53-scores-reproduce-exactly) | Medium table: S1–S4, D1, D2 rows; "Start reading", "Ablation reading" lines |
| C6 | Cauchy also improves VCE weighting on Deep only (P5): a Deep result, not a headline | [D59](decisions.md#d59--nov-8--reading-of-the-frozen-deep-result) | as C1 | P5 rows |
| C7 | No cell has credible uncertainty: T1 fails everywhere; 95% coverage at the IMU point 0.07–0.28 (Deep, all cells), 0.05–0.65 (Medium, all cells; raw and residual-scaled); no cell is called calibrated | [D35](decisions.md#d35--oct-22--check-3-credibility-metric-and-thresholds), [D53](decisions.md#d53--nov-6--gate-2-evaluation-freeze-and-d49-f-follow-up) G2-3, [D59](decisions.md#d59--nov-8--reading-of-the-frozen-deep-result) | [results log](../notes/results.md#2026-11-08--deep-frozen-evaluation-d57-owner-run-cauchy-claims-replicate-the-vce-gain-does-not), [baseline check 3](../notes/results.md#2026-10-22--check-3-on-the-frozen-baseline-uncertainty-about-10-too-small-t1-fail) | M, Dp `scores/score.json` → `cells.*.credibility` |
| C8 | Weight concentration does **not** explain the Deep A result (declared rule); the tail coincidence is descriptive only | [D58](decisions.md#d58--nov-8--explanatory-diagnostics-of-the-deep-result-option-b) | [results log](../notes/results.md#2026-11-08--d58-explanatory-diagnostics-of-the-deep-result-concentration-does-not-explain-it-declared-rule) | M, Dp `diagnostics/d58.json` |
| C9 | VCE concentrates its weight on one or two tracks on both drives (about 2 effective satellites vs 10–11 for goGPS) | [D54](decisions.md#d54--nov-7--d34-investigation-of-the-medium-a-cell-gain-diagnostics-and-one-ablation-cell) (b), [D58](decisions.md#d58--nov-8--explanatory-diagnostics-of-the-deep-result-option-b) | [results log](../notes/results.md#2026-11-07--d54-b-truth-free-mechanism-diagnostics-of-the-scored-medium-root), [results log](../notes/results.md#2026-11-08--d58-explanatory-diagnostics-of-the-deep-result-concentration-does-not-explain-it-declared-rule) | M `diagnostics/mechanism.json`, M/Dp `diagnostics/d58.json` |
| C10 | Deep was held out: not used for any development choice (two disclosures) | [D56](decisions.md#d56--nov-7--the-deep-adapter-and-the-deep-protocol-gate-1) X1, [D57](decisions.md#d57--nov-7--deep-evaluation-frozen) | [exposure record](deep-exposure-record.md) | — |

Every Medium and Deep cell, contrast and interval: the two score tables. Five primary contrasts, no multiplicity correction (disclosed, D53).

## 2. Methods chapter

| Topic | Where |
| --- | --- |
| Research question and comparison sequence | [project overview](project-overview.md); owner's Notion "Working research question" |
| Accepted study design (six cells, Medium → Deep) | [sprint 03](sprints/03-uncertainty-model-comparison.md), [D41](decisions.md#d41--nov-5--prepare-revised-medium-to-deep-comparison), [D42](decisions.md#d42--nov-5--accuracy-first-vce-with-bounded-fallback) |
| Tightly coupled FGO: factors, IMU preintegration, Doppler, clocks, covariance recovery | [runtime fusion](runtime-fusion.md), [architecture](architecture.md) |
| GNSS measurement model and the pinned RTKLIB-py component | [GNSS adapter](gnss-adapter.md) |
| Sensors, frames, lever arm, IMU noise, reference trajectory, time | [calibration contract](calibration-contract.md) (Medium and HK-Deep sections), [D30](decisions.md#d30--oct-21--receiver-and-next-steps-for-the-full-sequence-baseline), [D31](decisions.md#d31--oct-21--imu-noise-values-for-the-full-sequence-baseline), [D32](decisions.md#d32--oct-21--stage-b-gono-go-after-three-prs) |
| goGPS weighting and robust losses | [D33](decisions.md#d33--oct-21--stage-c-falsification-checks), [D34](decisions.md#d34--oct-22--expected-stage-c-results-declared-in-advance), [stage C classical](../experiments/stage_c_classical/README.md), [stage C robust](../experiments/stage_c_robust/README.md) |
| VCE estimator (derivation, draft methods text, sections 2–4) | [VCE derivation](../experiments/vce_feasibility/derivation.md); spec [D44](decisions.md#d44--nov-5--doppler-sigma-fixed-for-all-cells), [D46](decisions.md#d46--nov-5--offline-estimator-accepted-real-time-desired)–[D50](decisions.md#d50--nov-5--native-scale-primary-normalized-diagnostic); solver repair [D51](decisions.md#d51--nov-6--repair-the-vce-scoring-step-one-attempt); iteration cap [D52](decisions.md#d52--nov-6--iteration-cap-1000-with-a-hard-stop-whole-track-critique-pre-registered); [frozen-spec brief](decision-briefs/2026-11-05-vce-frozen-spec.md) |
| Two-stage offline architecture; real-time aspect | [D42](decisions.md#d42--nov-5--accuracy-first-vce-with-bounded-fallback), [D46](decisions.md#d46--nov-5--offline-estimator-accepted-real-time-desired) |
| Exact cell definitions and settings | [protocol_medium.json](../experiments/uncertainty_model_comparison/protocol_medium.json), [protocol_deep.json](../experiments/uncertainty_model_comparison/protocol_deep.json), [configs](../experiments/uncertainty_model_comparison/configs/) |
| Evaluation: scorer, mask, contrasts, block bootstrap, claim and credibility rules | [D53](decisions.md#d53--nov-6--gate-2-evaluation-freeze-and-d49-f-follow-up), [Gate 2 brief](decision-briefs/2026-11-06-gate2-evaluation-freeze.md), [D35](decisions.md#d35--oct-22--check-3-credibility-metric-and-thresholds), [D37](decisions.md#d37--oct-22--truth-free-residual-scaling-as-a-standard-variant), [D38](decisions.md#d38--oct-22--the-130-s-receiver-gap-is-excluded-from-evaluation) |
| Deep adaptation: recorded epoch times, IMU reader, reference treatment, no SDs, cell list | [D56](decisions.md#d56--nov-7--the-deep-adapter-and-the-deep-protocol-gate-1), [Deep adapter brief](decision-briefs/2026-11-07-deep-adapter.md), [Deep freeze brief](decision-briefs/2026-11-07-deep-freeze.md), [D57](decisions.md#d57--nov-7--deep-evaluation-frozen) |
| Data provenance and hashes | [Medium manifest](../data/UrbanNav-HK-Medium-Urban-1.manifest.yaml), [Deep manifest](../data/UrbanNav-HK-Deep-Urban-1.manifest.json), [Deep readiness](deep-input-readiness.md) |

## 3. Results chapter: the development path (context, before the final comparison)

| Result | Decision | Evidence |
| --- | --- | --- |
| RTKLIB single-point reference reproduces the published WLS numbers (17.39 m vs 16.67 m) | [D28](decisions.md#d28--oct-21--numeric-baseline-exit-criterion-on-the-full-sequence) | [results log](../notes/results.md#2026-10-21--rtklib-single-point-reference-exit-criterion-2-met) |
| Frozen Stage B baseline (13.49 m vs 17.38 m RTKLIB at the GNSS epochs) | [D32](decisions.md#d32--oct-21--stage-b-gono-go-after-three-prs) | [results log](../notes/results.md#2026-10-21--frozen-stage-b-baseline-d32-criterion-3-met-as-amended) |
| Classical weighting and robust losses on Medium | [D33](decisions.md#d33--oct-21--stage-c-falsification-checks), [D34](decisions.md#d34--oct-22--expected-stage-c-results-declared-in-advance) | [results log](../notes/results.md#2026-10-22--check-1-and-step-2-classical-weighting-cuts-error-by-a-third-and-halves-nll-still-overconfident), [results log](../notes/results.md#2026-10-22--step-3-robust-losses-best-gnss-epoch-accuracy-so-far-65-m-but-the-imu-only-gap-gets-much-worse), [results log](../notes/results.md#2026-10-22--residual-scaling-d37-the-classical-nll-gain-is-mostly-a-scale-effect-overconfidence-is-structural) |
| The 130 s receiver gap is a malfunction, excluded from evaluation | [D38](decisions.md#d38--oct-22--the-130-s-receiver-gap-is-excluded-from-evaluation) | [results log](../notes/results.md#2026-10-22--the-130-s-gap-is-a-receiver-malfunction-not-blockage-d38) |
| First adaptive method (residual-history reliability) failed; probes A and F | [D39](decisions.md#d39--nov-4--step-4-adaptive-method-residual-history-reliability-and-correlation-inflation), [D40](decisions.md#d40--nov-4--probes-after-step-4-sandwich-covariance-a-then-residual-blindness-diagnostic-f) | [results log](../notes/results.md#2026-11-04--step-4-adaptive-reliability-negative-result-accuracy-worse-credibility-not-improved), [results log](../notes/results.md#2026-11-05--probe-a-d40-exploratory-sandwich-covariance-more-credible-than-gogps--cauchy-not-than-scaled-uniform--cauchy), [results log](../notes/results.md#2026-11-05--diagnostic-f-d40-truth-labelled-residuals-are-not-blind-to-per-satellite-error-the-shortfall-is-a-near-uniform-18-in-sigma) |
| VCE feasibility: synthetic checks and smokes | [D42](decisions.md#d42--nov-5--accuracy-first-vce-with-bounded-fallback)–[D50](decisions.md#d50--nov-5--native-scale-primary-normalized-diagnostic) | [results log](../notes/results.md#2026-11-05--vce-feasibility-synthetic-checks-unbiased-and-calibrated-under-white-errors-temporal-correlation-breaks-precision), [results log](../notes/results.md#2026-11-05--vce-feasibility-smoke-truth-free-medium-first-120-epochs-start-weights-act-through-the-linearization-point) |
| VCE non-convergence, repair and cap (void roots kept as evidence) | [D51](decisions.md#d51--nov-6--repair-the-vce-scoring-step-one-attempt), [D52](decisions.md#d52--nov-6--iteration-cap-1000-with-a-hard-stop-whole-track-critique-pre-registered) | [results log](../notes/results.md#2026-11-06--full-medium-chain-owner-run-vce-did-not-converge-a-cells-invalid-d49-f-void-reuse-rejected), [results log](../notes/results.md#2026-11-06--d51-solver-check-on-full-medium-owner-run-repaired-vce-stops-at-the-iteration-cap-check-failed), [results log](../notes/results.md#2026-11-06--d52-chain-on-full-medium-owner-run-vce-converged-solver-check-passes-d49-f-dependence_disclosed-accuracy-not-read) |
| Literature position and same-sequence comparison | [D33](decisions.md#d33--oct-21--stage-c-falsification-checks) check 5 | [results log](../notes/results.md#2026-10-22--stage-c-check-5-bounded-literature-check-gap-open-but-narrow-and-contested), [results log](../notes/results.md#2026-10-22--same-sequence-comparison-with-cioacă-et-al-2026-no-duplication-their-47-m-is-a-subset-score) |

## 4. Reproducibility and integrity

| Item | Evidence |
| --- | --- |
| The Deep adapter changed no Medium result (15 solve-input fingerprints identical; G-L2 rerun bit-identical) | [D56](decisions.md#d56--nov-7--the-deep-adapter-and-the-deep-protocol-gate-1) T2, [results log](../notes/results.md#2026-11-07--deep-adapter-d56-medium-solve-inputs-identical-deep-truth-blind-readiness); `results/.../medium/identity-4c2ece5/` |
| Medium D53 scores reproduce exactly in a later root | [results log](../notes/results.md#2026-11-07--d54-ablation-owner-run-the-a-l2-gain-survives-without-the-two-dominant-tracks-d53-scores-reproduce-exactly) |
| Deep chain mechanics and gates before the freeze (truth-free) | [results log](../notes/results.md#2026-11-07--deep-protocol-d56-truth-free-60-epoch-smoke-of-the-whole-runner-chain); `results/.../deep/readiness-*`, `vce-deep-v1-2ac05f2-smoke60/` |
| Run commands | [testing](testing.md), [runner README](../experiments/uncertainty_model_comparison/README.md) |
| Runtime: Deep chain about 19 h; per-step times | [results log](../notes/results.md#2026-11-08--deep-frozen-evaluation-d57-owner-run-cauchy-claims-replicate-the-vce-gain-does-not); Dp `runs.jsonl` |

## 5. Limitations the report must state

- One drive per environment; no population-level generalization ([D41](decisions.md#d41--nov-5--prepare-revised-medium-to-deep-comparison), sprint 03).
- No multiplicity correction; no non-inferiority margin ([D53](decisions.md#d53--nov-6--gate-2-evaluation-freeze-and-d49-f-follow-up) G2-2).
- Covariances condition on estimated weights; Cauchy covariance is local curvature; Doppler variance factor about 2 ([D53](decisions.md#d53--nov-6--gate-2-evaluation-freeze-and-d49-f-follow-up) G2-3).
- Reference export point unconfirmed (0.6 m allowance); no reference SDs on Deep; Q codes uninterpreted ([calibration contract](calibration-contract.md), [D56](decisions.md#d56--nov-7--the-deep-adapter-and-the-deep-protocol-gate-1) R1, R2).
- IMU noise semantics and timestamp latency unverified (calibration contract, open items).
- VCE is offline (two-stage); not an online method ([D46](decisions.md#d46--nov-5--offline-estimator-accepted-real-time-desired)).
- Disclosures on Deep exposure ([exposure record](deep-exposure-record.md)).

## 6. Outside this repository

- **Notion "Prosjektoppgave":** literature, reading notes, the sources list for the report, the working research question.
- **Google Drive (Documents):** the [dated planning record](https://docs.google.com/document/d/1nmiDqrcS3NbdG3-6rtjzY8E-QG2-4bwA0BWhLv3U7oI/edit) with the chapter plan; exported decision notes.
- **Figma "Dataflow & research":** data-flow figures (not yet reviewed by the owner).
- **Report figures:** generated by the figure script (next task) into `results/figures/`.
