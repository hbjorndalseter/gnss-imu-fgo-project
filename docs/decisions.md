# Decision authority

Accepted = explicit user direction; implemented = code merged under that scope, not scientific acceptance; proposed/open = unresolved; superseded = historical. Keep IDs stable and add consequential decisions here. [Status](status.md) owns current tasks and [results](../notes/results.md) the measured support.

| ID / date | Decision and authority | Consequence / status |
| --- | --- | --- |
| D01 / Oct 13 | User agreed repo execution state, Notion literature, Miro roadmap | Accepted workflow; external writes need authorization |
| D02 / Oct 13 | User scope: low-cost GNSS/MEMS, Medium baseline before weighting; accuracy and uncertainty credibility | Accepted; no novelty, gain or transfer demonstrated |
| D03 / Oct 13 | Earlier agent treated preservation of Python/stack as mandatory | Superseded by user's reopening of foundation choices; no automatic preservation/migration rule |
| D04 / Oct 13 | User approved comparison of full-system adaptation, component assembly and custom pipeline | Assessment completed; [findings](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/notes/evidence.md#implementation-choice); substantial replacement still needs agreement |
| D05 / Oct 13 | Splitter F9P + Xsens debugging pair | Proposed physical/receiver policy; continuous data does not prove antenna assignment or low-cost antenna scope |
| D06 / Oct 13 | GPS L1 custom model, short batch then sliding window | Historical proposal: current engineering uses checked GNSS primitives and short batch graph; custom orbit model/window extension not mandated |
| D07 / Oct 13 | Uniform/elevation/C/N0, separately controlled robust loss, then adaptive reliability | Planned under accepted scope; gated by real baseline, formulas/splits still open |
| D08 / Oct 13 | Deep held-out; learned/context and cross-device extensions | Proposed/deferred evaluation detail; no unconditional ML requirement |
| D09 / Oct 13 | User authorized bounded RTKLIB-py + GTSAM feasibility | Implemented engineering direction after further authorization; external component remains opt-in, no locked dependency adoption |
| D10 / Oct 13 | Feasibility conditionally supported components; native Python SPP rejected | Verified engineering evidence; real calibration/accuracy remained open |
| D11 / Oct 13 | User authorized simplest discrepancy diagnosis; explicit correction/rejection boundary and offline C reference recommended | Two-segment model/solution agreement verified; no upstream positioning fork adopted |
| D12 / Oct 13 | User authorized data/calibration audit | Coverage verified; physical/noise/truth gates remain open in [contract](calibration-contract.md) |
| D13 / Oct 13 | User authorized normalized GPS residual/variance/rejection boundary | Implemented and merged #7; no implicit mounting defaults |
| D14 / Oct 13 | User authorized public-source parameter recovery | Partial provenance/inferred mappings; hardware/offset/noise/reference conflicts remain; author questions unsent |
| D15 / Oct 20 | User requested provider/position-clock initialization and synthetic scaling | Implemented and merged #9; convergence separate from accuracy |
| D16 / Oct 20 | User requested continuing with graph/motion/bias checks | Implemented and merged #10; known-state synthetic checks are not real initialization/consistency evidence |
| D17 / Oct 20 | User requested finishing planned slicing/initialization before documentation alignment | Implemented and merged #11; explicit supplied seeds and exact support checks, no calibrated real run |
| D18 / Oct 20 | User authorized relevant-doc alignment, compressed notes and branch `hjalmar/docs-alignment`; user creates PR | Current documentation work; exact summary objects retained, prose recoverable from Git; no runtime/test removal or new scientific acceptance |

| D19 / Oct 20 | User requested completing runnable real-baseline testing | Implemented real-input diagnostic CLI (`baseline.py`) with explicit unverified assumptions; no real-baseline acceptance |
| D20 / Oct 20 | User agreed to repair foundational review findings; required continuous documentation alignment | Fresh-cursor ephemeris selection, immutable inputs, bound graph admission/artifacts; no retrospective acceptance |
| D21 / Oct 20 | User accepted reviewing established observation-quality pipelines; agent-run testing authorized | Windowed classical uniform/elevation/C/N0 × L2/Huber comparison; engineering evidence only, no winner chosen ([full text](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/docs/decisions.md#d21--oct-20--repository-informed-engineering-baselines)) |
| D22 / Oct 20 | User paused paper replication and window expansion | Diagnose what IMU fusion adds on the six windows first; bounded repo/Miro cleanup ([full text](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/docs/decisions.md#d22--oct-20--diagnose-fusion-contribution-before-expansion)) |
| D23 / Oct 20 | User asked for one active baseline diagnosis | Status alone assigns work; saved-state replay identified missing velocity information ([full text](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/docs/decisions.md#d23--oct-20--one-active-baseline-diagnosis)) |
| D24 / Oct 20 | User: "Keep working" after the Doppler proposal | Optional direct Doppler factors (1 m/s, L2) added; not a default change at the time ([full text](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/docs/decisions.md#d24--oct-20--optional-direct-doppler-correction)) |
| D25 / Oct 20 | User requested a correctness audit before interpretation | Audit A1–A4 (measurements/Jacobians, motion, artifact replay) passed; not physical acceptance ([full text](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/docs/decisions.md#d25--oct-20--bounded-correctness-audit-before-interpretation)) |
| D26 / Oct 21 | User continued the Galileo implementation gate | Opt-in Galileo E1 code with per-epoch inter-system offset and GPS anchor; GPS Klobuchar at E1 as declared approximation ([full text](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/docs/decisions.md#d26--oct-21--opt-in-galileo-e1-code-boundary)) |
| D27 / Oct 21 | User continued the frozen comparison task | Frozen GPS+Galileo comparison on the six windows (`config/galileo_fusion.json`, now retired) ([full text](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/docs/decisions.md#d27--oct-21--frozen-gpsgalileo-comparison)) |

D01–D27 belong to the windowed era (13–21 Oct 2026); their full wording is kept at [commit 1f25d85](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/docs/decisions.md). The full-sequence decisions follow.

## D28 / Oct 21 — numeric baseline exit criterion on the full sequence

**User-accepted in conversation, 21 Oct 2026.** Stage B is judged by the [exit criterion](sprints/01-baseline-readiness.md#exit-criterion-user-agreed-21-oct-2026-d28): continuous evaluation on Medium (preferably the full sequence), an all-constellation RTKLIB sanity check near the published 16.67 m RMSE, and tightly coupled horizontal RMSE ≤ 10 m that beats our own RTKLIB on the same epochs. Reference values come from the official UrbanNav paper (NAVIGATION 2023, Tables 4 and 6). This supersedes the six-window development set as the acceptance basis; windowed results remain historical evidence. The first task tests the simplest explanation for the weak baseline (GPS-only or GPS+Galileo geometry versus all constellations) before further detailed diagnosis; the queued L1C phase check is deferred.

## D29 / Oct 21 — legacy cleanup for full-sequence work

**User-accepted in conversation, 21 Oct 2026.** Execute the [keep/retire assessment](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/docs/legacy-cleanup-plan.md): retire the windowed-era experiments, their evaluation modules, tests, configuration and run guides; keep the readers, GNSS models, factor graph, initialization, evaluation metrics, RTKLIB scorer and `baseline.py`. The pre-cleanup state is commit `5be4a71` on main (branch `claude/legacy-windowed-v1`); `notes/evidence.*` is frozen as the legacy record and new results go to `notes/results.md`. Links to removed files in kept documents point to that commit.

## D30 / Oct 21 — receiver and next steps for the full-sequence baseline

**User-accepted in conversation, 21 Oct 2026: the ordinary F9P (`ublox.f9p.obs`) is the primary receiver for the fused baseline; the splitter is a secondary check.** Criterion 2 used C RTKLIB 2.4.3 b34 (`180043ee`). Matching the paper's availability required disabling RTKLIB's chi-square rejection in a diagnostic build; that build is the like-for-like reference ([experiment](../experiments/rtklib_reference/README.md)). Choice considered: the ordinary F9P (patch antenna, 657/787 epochs, about a 2-minute data gap) is the receiver the paper used and the more representative low-cost setup; its gap is a real GNSS outage the IMU should bridge. The splitter F9P (geodetic antenna shared with truth, 786/787 epochs) is what the windowed baseline used. Next steps: full-sequence runner, then BeiDou factors.

## D31 / Oct 21 — IMU noise values for the full-sequence baseline

**User-accepted in conversation, 21 Oct 2026: the UrbanNav dataset calibration values are the Stage B default (`config/medium_full_sequence.yaml`); the manufacturer values remain a sensitivity case and the placeholder values are kept only as `experiments/full_sequence_baseline/configs/placeholder.yaml`.** The placeholder IMU noise copied from the windowed config (accel 0.1, gyro 0.01, bias walk 0.01/0.001) has no source and makes the IMU nearly uninformative (148 m RMSE in the GNSS gap). Two sourced alternatives were run, declared before outcomes ([experiment](../experiments/full_sequence_baseline/README.md)): the UrbanNav dataset's own calibration file (gap 20.8 m, covariances recovered) and the Xsens datasheet white noise (gap 13.2 m, covariance recovery failed). Chosen on provenance rather than score: adopt the dataset values as the Stage B default, because they are the dataset authors' calibration of this unit and keep the graph well conditioned; keep the manufacturer case as a reported sensitivity. Both carry the unresolved semantics noted in the [calibration contract](calibration-contract.md).

## D32 / Oct 21 — Stage B go/no-go after three PRs

**User-accepted in conversation, 21 Oct 2026: option B, accept the baseline with conditions.** The evidence is in the [go/no-go review](https://claude.ai/artifact/RbPeGeE6dALxKXAWT1e4dq) (agent-written). Before the decision, criteria 1 and 2 were met and criterion 3 half met: the tightly coupled GPS+Galileo+BeiDou solution beat our all-constellation RTKLIB on the same epochs (14.6 vs 17.4 m) but not 10 m (16.4 m full sequence). Conditions: (1) add Galileo and BeiDou Doppler and the dataset's front-antenna lever arm (`ANTENNA_T_IMU`, UrbanNav `extrinsic.yaml`), rerun once and freeze that configuration for every Stage C/D comparison, whatever the result; (2) criterion 3 is amended as recorded in the [sprint](sprints/01-baseline-readiness.md#exit-criterion-user-agreed-21-oct-2026-d28): the 10 m threshold stays a reported reference and a Stage C target, not a gate on the baseline; (3) every Stage C result is reported with a block-bootstrap interval and a paired comparison on identical epochs. Reopening trigger: an implementation fault found in Stage C (e.g. nonzero mean residual per system, a time or frame offset, or a gain only a bug would explain) reopens Stage B; poor accuracy alone does not. GLONASS stays optional. User instruction for the lever arm: use the values the dataset files and maintainers report, not values we derive.


## D33 / Oct 21 — Stage C falsification checks

**User-accepted in conversation, 21 Oct 2026: add the falsification checks to the Stage C plan.** Five checks, each with a declared failure consequence, are in [sprint 02](sprints/02-weighting-comparison.md#falsification-checks-user-agreed-21-oct-2026-d33): (1) classical goGPS-style weighting should approach the published ~8 m GNSS-only FGO result, otherwise Stage B reopens; (2) accuracy against published adaptive methods; (3) uncertainty credibility, with metric and thresholds fixed before results; (4) held-out HK-Deep; (5) a bounded literature check that the gap is open. Raised by the user's concern that improving on our own ~16 m baseline is not novel when published methods reach ~8 m. "Weighting improves accuracy over our own baseline" is excluded as a contribution claim. The user noted the work should be re-evaluated after Stage C with this context.

## D34 / Oct 22 — expected Stage C results, declared in advance

**User-accepted in conversation, 22 Oct 2026.** Expected horizontal RMSE at the 656 GNSS epochs is declared in [sprint 02](sprints/02-weighting-comparison.md#expected-results-declared-before-stage-c-user-agreed-22-oct-2026-d34) before any Stage C run: 9.5–10.5 m for classical weighting (check 1) and 8–10 m for adaptive reliability (check 2), from published relative gains applied to the frozen 13.49 m and from the canyon/open split of our own errors (21.4 / 6.6 m). Below 8 m is possible but not predicted. Results outside a range are investigated before being believed, in either direction. The ranges are expectations, not acceptance thresholds. The user also asked for gap-excluded metrics: at the 656 GNSS epochs the frozen baseline is 13.49 m RMSE, 10.43 m mean, 6.52 m median (full drive 18.02 m), the like-for-like comparison with the paper's availability-limited WLS score.

## D35 / Oct 22 — check 3 credibility metric and thresholds

**User-accepted in conversation, 22 Oct 2026**, after the decision note (now in the user's Google Drive; agent-written [original](https://claude.ai/artifact/PLDTtTe8fWh6tXCzUM1eKL)) and an explanation of coverage, NLL, the block bootstrap and the reference-point allowance. Definition in [sprint 02](sprints/02-weighting-comparison.md#credibility-metric-and-thresholds-check-3-accepted-22-oct-2026-d35): horizontal (EN) covariance at the GNSS epochs; χ²₂ coverage at 68/95/99% as the calibration test and mean Gaussian NLL as the comparison score, with energy score and axis-wise coverage as CredibleDFGO-comparable diagnostics; truth SDs added; **IMU-point error as primary** (amended from the antenna point in discussion, because the covariance describes the IMU point), antenna point as sensitivity; 0.6 m per-axis allowance for the unconfirmed truth point; **option B** bands (95% coverage at least 0.85, 68% coverage 0.45–0.88); T2 paired NLL improvement against the frozen baseline and the best classical/robust model; T3 no significant accuracy loss; no truth-fitted covariance scaling on Medium. Accepted before any covariance was scored against truth.

## D36 / Oct 22 — keep the repository slim

**User-accepted in conversation, 22 Oct 2026.** The repository holds what results depend on and what an auditor needs (code, configs, criteria and pre-declared thresholds, a short decision log, a compact results log, model contracts as rules). Literature, source lists and agent literature notes go to Notion; decision notes and reviews to the user's Google Drive Documents folder; the plan to Miro; workflow figures to the user's Figma file. Narrative and superseded material is moved out or replaced by a permalink to the commit that holds it, without losing information ("as long as we don't remove any valuable information"). First pass: the frozen windowed-era evidence log and the executed cleanup plan leave main (kept at `1f25d85`); D21–D27 become table rows; the calibration, GNSS adapter and runtime fusion contracts are condensed to current rules. Where-things-live rule in `AGENTS.md`.

## D37 / Oct 22 — truth-free residual scaling as a standard variant

**User-accepted in conversation, 22 Oct 2026**, after a discussion of its implications. Every model is also scored with its covariance scaled by a truth-free post-fit factor `k2_code` (mean squared normalized code residual), reported beside the raw result; scaled variants count as T2 comparators. The iterated variance-component version runs only if a declared trigger fires (scaled 95% coverage 0.75–0.85, an NLL rank reversal, or a code/Doppler factor ratio above 4); the user asked for this trigger to be documented. Definition: [sprint 02](sprints/02-weighting-comparison.md#truth-free-residual-scaling-user-accepted-22-oct-2026-d37). Declared before any scaled result was computed.

**Amendment (user-accepted in conversation, 22 Oct 2026).** After the first scaled results, one original trigger (NLL rank reversal) fired while the declared below-0.5 exception also held. After discussing the value for the project (small expected corrections of 1–1.4× in sigma, no effect on the structural overconfidence, a reversal within the noise), the user agreed: the iterated version is not run for the classical models, and its trigger is replaced by one condition, run it only if the adaptive method's T2 result differs between raw and residual-scaled scoring ([sprint 02](sprints/02-weighting-comparison.md#truth-free-residual-scaling-user-accepted-22-oct-2026-d37)).

## D38 / Oct 22 — the 130 s receiver gap is excluded from evaluation

**User-accepted in conversation, 22 Oct 2026 (option A).** The ordinary F9P's 130 s gap (GPST 02:42:30–02:44:41) is a malfunction of that receiver or its logging, not GNSS signal blockage: the file has no epochs at all while the receiver tracked 26 and 30 satellites in the minute before and after; the splitter F9P on the same vehicle tracked 21–31 satellites (median 27) throughout the gap, the M8T 9–13 and a phone 5–10; the F9P's NMEA output also stops (1 message in 131 s); the dataset maintainers attribute it to a receiver malfunction or lost connection and advise avoiding the period ([issue #11](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/11)). Consequences: the graph stays continuous (the IMU data in the gap are valid and the IMU-only bridge is kept); the gap is formally excluded from all comparison metrics (accuracy, D35 credibility, D37 scaling), which already used the 656 GNSS epochs; gap and full-drive errors are still reported, labelled as an outage-bridging diagnostic that includes a receiver malfunction. Splitting the drive (option B) and filling the gap with the splitter receiver (option C) were rejected. The non-holonomic-constraint sensitivity experiment loses its main motivation and is not scheduled; it stays an optional later check of the IMU as fallback in the canyons.

## D39 / Nov 4 — step 4 adaptive method: residual-history reliability and correlation inflation

**User-accepted in conversation, 4 Nov 2026**, after reviewing the decision note "Stage C step 4: adaptive per-satellite reliability design" (user's Google Drive; agent-written [original](https://claude.ai/artifact/DByXVKj77KaXHKejhwh2vA)). Option A: each satellite's code variance is the goGPS prior times a reliability factor `m` (robust scale of its recent normalized residuals) and a correlation factor `f` (AR(1) inflation from their lag-1 autocorrelation), truth-free, starting from the goGPS + Cauchy run, two re-solves. Parameters discussed with the user: the standard elements (MAD scale, AR(1) inflation, 1/e correlation time, Cauchy constant) as declared; window W = 31 by the declared rule with the **Marriott–Pope small-sample bias correction** of rho (option (a), chosen after measuring that a 31 s window biases rho from 0.83 to 0.71); a **61 s window sensitivity case**; bounds m in [0.5, 100], f in [1, 30], 10-sample fallback and two re-solves as declared. Four cases (`adaptive_m`, `adaptive_f`, `adaptive_mf`, `adaptive_mf_w61`), expectations and judging rules declared before any run. Full specification: [experiment](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/evaluation-frozen/experiments/stage_c_adaptive/README.md). Options B (reliability only) and C (learned weighting, master-thesis scope) were not chosen. **Amended before any run, user-accepted 4 Nov 2026** (truth-free, from the pass-0 residuals): `m` is normalized per pass to geometric mean 1, because post-fit residuals understate the overall level (73% of codes would otherwise sit on the 0.5 floor); codes on tracks shorter than 10 get a pooled short-track `m` and the median `f` instead of the prior, because they carry 26% of the squared residuals; the `adaptive_m` expectation is re-declared; the `f` cap of 30 is kept; corrupt input stops the run; plus output layout, one test tolerance and runner checks. Cases, bounds, window rule, passes and judging rules unchanged. Reasons, rejected alternatives and accepted downsides: [section 8](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/evaluation-frozen/experiments/stage_c_adaptive/README.md#8-amendments-before-any-run-4-nov-2026) and the design note's decision record. **Outcome (4 Nov 2026, run by the user):** negative: accuracy worse in every case (9.5–23.8 m against 6.48 m), credibility not improved; T1–T3 fail ([results](../notes/results.md)). How to read it and what follows is the user's decision, pending.

## D40 / Nov 4 — probes after step 4: sandwich covariance (A), then residual-blindness diagnostic (F)

**Direction user-chosen in conversation, 4 Nov 2026; specification proposed, awaiting acceptance.** After the step 4 negative result the user reviewed six options (sandwich covariance on the unchanged estimate; correlation modelled in the graph; variance components by group and context; mixture error models; calibration fitted on Medium and judged on HK-Deep; reframing around the negative result) and chose, as exploratory probes before deciding how Stage C continues: **A**, a per-satellite, correlation-aware sandwich covariance on the unchanged goGPS + Cauchy estimate, then **F**, a truth-labelled diagnostic of whether post-fit residuals see the slow errors. Cases, lag rule, checks, judging and expectations: [experiment](../experiments/stage_c_sandwich/README.md); rationale and decision tree: decision note "Stage C probes after step 4: sandwich covariance and residual-blindness diagnostic" (user's Google Drive). Both are labelled exploratory (designed after seeing step 4). Not run; no code yet.

**Update (5 Nov 2026).** Specification accepted by the user in conversation ("everything else looks good"), who asked for complete documentation of the theory: [method](../experiments/stage_c_sandwich/method.md) (claims C1–C10 with sources, assumptions and checks). While documenting, before any run, four amendments were found (lag-rule estimator, so L ≈ 63 instead of about 30; sensitivity case L = 30 instead of 60; corrected meat/model proxy; expectations lowered accordingly), [section 6](../experiments/stage_c_sandwich/README.md#6-amendments-before-any-run-5-nov-2026); proposed, awaiting the user's acceptance. Probe A implemented (`estimation/sandwich.py`, output-only hook in `solve_batch`, runner); not run on the real data.

**Update (5 Nov 2026, later).** Amendments 1–4 user-accepted before the run. First run (base at `ecb9bea`, by the user): the null re-solve reproduced goGPS + Cauchy exactly; the run stopped at the identity check (4.6e-6 in the IMU-only gap against 1e-6; 8.1e-8 at the GNSS epochs), before anything was scored. User decision: amendment 5, the 1e-6 tolerance applies at the 656 scored GNSS epochs, the gap is reported with a 1e-4 sanity bound ([section 6](../experiments/stage_c_sandwich/README.md#6-amendments-before-any-run-5-nov-2026)). The re-solve is reused.

**Probe A outcome (5 Nov 2026, run by the user):** `sandwich_track` meets T2 against goGPS + Cauchy (raw), not against uniform + Cauchy (residual-scaled); T1 fails; `sandwich_epoch` uninformative by design ([results](../notes/results.md)). Reading proposed, not user-accepted: "A helps but falls short"; diagnostic F next.

**Diagnostic F outcome (5 Nov 2026, run by the user):** declared reading "blindness not supported" (RMS ratio 0.83; post-fit 1/e time 49 s against 34 s for the true error); the sandwich's remaining shortfall is a near-uniform 1.8× in sigma ([results](../notes/results.md)). The D40 decision tree did not foresee "A helps, F not blind"; how Stage C continues is the user's decision, pending.


## D41 / Nov 5 — prepare revised Medium-to-Deep comparison

**User-authorized scope:** prepare a revised experimental plan, a report-writing plan and repository cleanup/readiness; align Miro, keep Notion unchanged and use Drive Documentation for the dated planning history. The user explicitly confirmed Medium development → Deep evaluation; Harsh is not required. **Proposed implementation of that direction:** [sprint 03](sprints/03-uncertainty-model-comparison.md), a uniform/goGPS/independent-adaptive × L2/Cauchy matrix, explicit relative-versus-absolute scale treatment and a freeze before Deep scoring. The adaptive formula and detailed protocol still require a scientific decision; this preparation is not their acceptance. D32 physical controls and D39/D40 evidence remain; no old thresholds or results are rewritten. The working research question in Notion is untouched. Source of authorization: owner conversation, 5 Nov 2026; [dated plan](https://docs.google.com/document/d/1nmiDqrcS3NbdG3-6rtjzY8E-QG2-4bwA0BWhLv3U7oI/edit).


## D42 / Nov 5 — accuracy-first VCE with bounded fallback

**User-accepted in conversation after PR #75:** position accuracy primary, uncertainty secondary; keep uniform/goGPS/adaptive × L2/Cauchy and historical hybrid separately; two-stage offline architecture and no fitting to Medium truth. Select VCE with a bounded published residual-scale fallback, avoiding an open-ended estimator search. Preliminary goGPS + quadratic **weighted** least squares was explicitly accepted after explaining why classical VCE cannot simply use Cauchy residuals unchanged. Final L2/Cauchy cases share the estimated variance map. **Not accepted as final numerical rules:** exact VCE variant, windows/grouping, activation threshold (30 s was an idea), floors, scale normalization and fallback formula. The earlier unsourced pooled-residual proxy is withdrawn. goGPS initialization/fallback dependencies must be disclosed; “independent” does not mean absent dependencies. Authority and implementation boundaries: [handoff](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/939b71ab1d8c4b7c9f862f8700398ab19bb7d55f/docs/vce-handoff.md) (retired by D55; superseded by D44–D54). The owner requested drift reconciliation, Deep download checks and a new handoff PR because PR #75 was already merged. No new experiment results are implied.

## D43 / Nov 5 — preliminary start weights assessed, not fixed

**User-stated in conversation (5 Nov), before the VCE feasibility work:** goGPS preliminary weighting is not a settled requirement. The feasibility checkpoint assesses uniform versus goGPS starting weights and explains their effect on the variance estimates; no automatic goGPS fallback; the six-cell matrix and scope are unchanged. The owner first preferred a uniform-start main candidate if defensible, then refined this mid-task: review both and use the better candidate, since there is no reason not to use goGPS if it is best. Motivation stated by the owner: a clean comparison, testing whether weighting strategies other than goGPS work for the preliminary estimator. This amends the preliminary-weighting part of D42; everything else in D42 stands. **Agent proposals from the checkpoint, not accepted:** one bounded relinearization pass, the main candidate, the pooling rules and all numerical choices ([derivation, sections 5, 7 and 9](../experiments/vce_feasibility/derivation.md)). The comparison between start weights uses truth-free evidence; if a Medium accuracy comparison is later used to choose, it is declared beforehand as a development selection between the stated variants.

## D44 / Nov 5 — Doppler sigma fixed for all cells

**User-accepted in conversation (5 Nov), after the VCE feasibility checkpoint:** keep the frozen 1 m/s Doppler sigma (D24) in all six cells; do not add a Doppler variance component or change the baseline, because estimating another unknown adds too much work and the matched 1 m/s keeps the comparison fair. Report the Doppler variance factor from the full Medium run as a diagnostic, and state that VCE's native code scale is relative to it. [Brief, decision 4](decision-briefs/2026-11-05-vce-design.md#decision-4-doppler-weighting).

## D45 / Nov 5 — decision briefs for owner decisions

**User-requested (5 Nov):** for every decision the owner is asked to make, the agent explains the choices, why it recommends one and where each argument comes from, and keeps this in the repository. Implemented as [decision briefs](decision-briefs/README.md) and a rule in `AGENTS.md`. The same discussion recorded two owner constraints for open decisions: computational feasibility for a real-time system in principle, and no settings fitted to Medium-specific properties such as its error correlation ([brief](decision-briefs/2026-11-05-vce-design.md)). VCE decisions 1–3 remain open.

## D46 / Nov 5 — offline estimator accepted; real-time desired

**User-stated in conversation (5 Nov):** the study does not have to pretend this pipeline will run in real time. Offline calculations are accepted where they help reach the research goal, and real-time feasibility is desired, not required. For the adaptive model's grouping, an offline (non-causal) estimator plus a cited real-time relative (e.g. recursive LS-VCE) is enough; establishing that the approach works in theory is a valid result without proposing the real-time solution. The precision threshold and the track definition remain open ([brief, decision 3](decision-briefs/2026-11-05-vce-design.md#decision-3-how-the-adaptive-model-groups-measurements-into-variance-components)).

## D47 / Nov 5 — goGPS start and track definition

**User-stated in conversation (5 Nov), after the decision brief:** the adaptive (VCE) cells start from the goGPS preliminary weights ([brief, decision 1](decision-briefs/2026-11-05-vce-design.md#decision-1-which-start-defines-the-adaptive-cells-a-l2-a-c)); the dependency is on the starting point only and is disclosed. A satellite track (the unit of a VCE component) ends at any epoch in which the satellite is not admitted; no gap bridging. **Still open:** relinearization (recommended: none in the method, only the one-off uniform-start validation) and the precision threshold `min_redundancy` (recommended 20).

## D48 / Nov 5 — no relinearization; precision threshold 20 with sensitivity 10

**User-stated in conversation (5 Nov):** no relinearization in the VCE method; with the goGPS start (D47) the method is a single pass: preliminary goGPS + quadratic WLS, one VCE estimate, shared map for the final L2 and Cauchy solves (D42 unchanged on this point). The VCE precision threshold is `min_redundancy` = 20 as the primary choice (nominal sigma precision about ±16%) with `min_redundancy` = 10 as a pre-declared sensitivity case (one extra VCE run and A-L2/A-C solves per dataset). The owner first wrote "10 as primary and 10 as sensitivity" and confirmed "20 primary, 10 sensitivity" when asked. With D43–D47, all four decisions of the [VCE design brief](decision-briefs/2026-11-05-vce-design.md) are made. **Not decided:** the floor and ceiling of the variance bounds, the VCE stopping tolerance, the native/normalized contrast, the Cauchy constant handling and the proposed one-off uniform-start validation; these are to be proposed in a frozen spec for owner approval before any comparative run.

## D49 / Nov 5 — VCE spec numbers A, B, C, E, F

**User-accepted in conversation (5 Nov), on the [frozen-spec brief](decision-briefs/2026-11-05-vce-frozen-spec.md):**

- **A:** variance floor 0.04 m² (σ = 0.2 m), from published F9P patch-antenna code noise.
- **B:** non-binding ceiling 10⁶ m², with occupancy reported.
- **C:** convergence at max |Δ log θ| < 10⁻⁶, at most 100 iterations per pass and 50 pooling passes; non-convergence is a reported failure with no goGPS or uniform substitute.
- **E:** the same standardized Cauchy k = 2.3849 in every Cauchy cell.
- **F:** one owner-run uniform-start validation on full Medium. It counts as start-independent if the median |Δ log θ| < 0.1 and the 95th percentile < 0.32; otherwise the dependence is disclosed and the owner decides, with no change to the primary method after seeing it.

**Still open:** D (native primary with normalized diagnostic, or an alternative). The specs stay PROPOSED until D is decided.

## D50 / Nov 5 — native scale primary, normalized diagnostic

**User-accepted in conversation (5 Nov), after the [explanation of item D](decision-briefs/2026-11-05-vce-frozen-spec.md#d-explained-further-owner-asked-5-nov):** the adaptive cells A-L2 and A-C use VCE's native estimated variances as the primary case. The same map rescaled by one constant to a geometric mean of 100 m² over all code rows (the U/G level) is run as a pre-declared diagnostic for the primary threshold only. It is labelled a relative-weight diagnostic, not calibrated variance. With D44 and D46–D49 this completes the VCE specification: `experiments/uncertainty_model_comparison/configs/vce_primary.json` (SHA-256 `56e18e22…`) and `vce_sensitivity_r10.json` (`198158f0…`) are FROZEN, closing sprint 03 Gate 0 for the variance model. Evaluation details (metric hierarchy, reference point, masks) are frozen separately before scoring (Gate 2).

## D51 / Nov 6 — repair the VCE scoring step (one attempt)

**User-accepted in conversation (6 Nov), on the [non-convergence brief](decision-briefs/2026-11-06-vce-nonconvergence.md):** option (b). The non-convergence of the frozen VCE solver on full Medium is treated as an implementation defect and repaired once.

- **The repair:** a Fisher-scoring step whose max |Δ log θ| exceeds the previous step's is replaced by a Förstner step, and that pooling pass continues with Förstner steps only.
- **Unchanged:** the estimator, its fixed point, the spec files and every frozen number (D44, D46–D50).
- **Before any A-cell solve:** a truth-free solver check runs on the saved stage-1 linearization, with these criteria:
  - the frozen solver must reproduce the recorded non-convergence;
  - the repaired solver must converge within the frozen caps;
  - its map must agree with a Förstner-only run, median |Δ log θ| < 0.01 and maximum < 0.1. If Förstner-only does not converge, agreement is checked at its last iterate and reported as such.
- **If the repaired solver does not converge or the check fails:** the A cells are reported as failed (option a), with no second repair.
- **Also:** the runner refuses non-converged maps. All cells, including U-L2, U-C and G-C, are rerun in a new root. The A-cell accuracy of root `vce-medium-v1-305a560` stays unread.

**Implementation notes (agent, 6 Nov, before any repaired Medium run; confirmed by the owner in conversation on 6 Nov, [D53](#d53--nov-6--gate-2-evaluation-freeze-and-d49-f-follow-up) G2-6):**

1. *The previous step* is read as the previous **scoring** step of the pass. As first worded, the first scoring step would be compared with the last Förstner step and almost always rejected, because scoring legitimately takes a larger first step: a synthetic test showed this, and so do the owner-run logs (0.116 after a step below 0.1). That would have made the solver Förstner-only after 0.1. On the logs, the chosen reading triggers where the instability begins (0.021 after 0.020 in the goGPS primary).
2. The solver check also requires the repaired estimate to be **estimable** (nonsingular component normal matrix). A synthetic test showed a case the redundancy rule misses: two satellites sharing a per-epoch offset with no third. The Förstner route then converges to an arbitrary split of the identified sum, and the existing precision report flags it as singular. On the failed full-Medium runs the matrix was nonsingular (minimum eigenvalue 1.4–2.6).

## D52 / Nov 6 — iteration cap 1,000 with a hard stop; whole-track critique pre-registered

**User-accepted in conversation (6 Nov), on the [iteration-cap brief](decision-briefs/2026-11-06-vce-iteration-cap.md):** option (b) with the hard stop.

- **The change:**
  - VCE `max_iterations` per pooling pass goes from 100 to 1,000 in both spec files.
  - Unchanged: the tolerance 10⁻⁶, the safeguarded solver (D51), the solver-check criteria (D51), and every other number (D44, D46–D50).
- **What is rerun:** VCE is re-estimated on the saved stage-1 linearization; the graph is not re-solved. Solves whose code is unchanged are carried from root `vce-medium-v1-b866a42` with hashes.
- **Hard stop:** this is the last VCE change of any kind, on Medium and Deep. A spec that still fails the solver check has its A cells reported failed.
- **Owner critique, recorded before any A-cell accuracy is seen, as a discussion point for the report:** whole-track components cannot follow quality changes within a satellite pass, and the VCE map replaces goGPS's elevation/C/N0 structure with a per-track or pooled constant. A-normalized vs G is where this shows. Short-interval or goGPS-shaped variance estimation are named as further work, not done here (time; correlation constraint, D45).

## D53 / Nov 6 — Gate 2 evaluation freeze and D49 F follow-up

**User-accepted in conversation (6 Nov), on the [Gate 2 brief](decision-briefs/2026-11-06-gate2-evaluation-freeze.md) as recommended,** after the review of root `vce-medium-v1-a73e53a` and before any accuracy or credibility was read. The owner accepted on condition that the agent stood by the recommendations; the agent confirmed and added the two clarifications marked below.

- **G2-1, scorer:**
  - All frozen accuracy and credibility numbers and paired intervals come from `evaluation/credibility.py`, on the 655 GNSS epochs with interpolated truth (the 656th lies after the truth record).
  - Accuracy is scored at the antenna point; credibility at the IMU point (D35).
  - The `summary.json` RMSE is a labelled continuity column.
  - Cross-check: each primary contrast must agree between the two scorers within 0.1 m; otherwise it is investigated before reading.
  - Mask: the D38 gap excluded; secondary metrics as listed in the brief.
- **G2-2, contrasts and claims:**
  - Primary contrasts:
    - P1: A-L2 − G-L2;
    - P2: A-C − G-C;
    - P3–P5: X-C − X-L2 for X = U, G, A.
  - Everything else is exploratory.
  - Interval: paired moving-block bootstrap of the horizontal-RMSE difference, with 30 s and 60 s blocks, 4000 draws, seed 0, gap-aware.
  - "Better" or "worse" only if the interval excludes zero at both block lengths; otherwise "not resolved".
  - No multiplicity correction; the count of contrasts is disclosed.
  - No non-inferiority margin.
  - A headline claim needs the same class on frozen Deep. Medium-only results are labelled development results. *Clarification (agent):* if Deep cannot be made valid, the report has no headline claims, only those labelled results.
- **G2-3, credibility:**
  - D35 and D37 are carried over. The T1 bands are reported as a legacy diagnostic, not pass/fail.
  - T2 ("more credible than") is applied to P1–P5.
  - The D37 iterated-VCE trigger is retired.
  - Disclosures: the covariance conditions on the estimated weights; Cauchy covariance is local curvature; the Doppler variance factor is about 2.
- **G2-4, no selection:**
  - A is the primary native map; r10 and norm remain sensitivity and diagnostic cells and never replace A.
  - All cells are reported. The declared cells run on Deep unchanged.
  - Defect repairs rerun every affected cell, and D52 remains the last VCE change.
- **G2-5, D49 F follow-up, option (b):**
  - Two pre-declared Medium-only start-sensitivity cells, A-L2-ustart and A-C-ustart, use the converged uniform-relinearized map (`start_validation/uniform_relin/vce_code_variances_primary.json`).
  - Reading rule: if P1/P2 keep their class, the report says the conclusion is robust to the start; otherwise the primary result stands and the dependence is stated. No switching.
  - The map's one relinearization is disclosed. Deep runs no ustart cells.
  - *Clarification (agent):* the paired contrast A-ustart − A (L2 and Cauchy) is also reported, with its interval, as exploratory.
- **G2-6:** both D51 implementation notes are confirmed (scoring-to-scoring reading; estimability criterion).

**Consequence:** the evaluation definition is frozen for Medium and Deep. Next, the agent adds the two ustart cells and the frozen scoring step (tests, smoke) for the owner to run; accuracy is read only through that scoring step.

## D54 / Nov 7 — D34 investigation of the Medium A-cell gain: diagnostics and one ablation cell

**User-accepted in conversation (7 Nov), on the [investigation brief](decision-briefs/2026-11-07-medium-results-investigation.md):** option (c), which includes (b). Recorded after the frozen D53 scores of root `vce-medium-v1-23deeff` were read, and before any ablation result exists.

- **(b) Truth-free diagnostics (agent).** On the scored root:
  - the effective number of satellites (1/Σw²) and the top-satellite weight share per epoch, canyon/open;
  - per-constellation mean code residuals in the U, G and A solves (the D32 bug check);
  - the accelerometer-bias history in A vs G.
  - The receiver-gap error growth is reported only as a labelled truth diagnostic.
- **(c) One diagnostic cell, A-L2-ablate:**
  - the A primary map with every row of satellites C27 and G21 replaced by that row's goGPS variance from the G-L2 solve;
  - the two satellites were chosen by their truth-free weight share (54% and 19%) before any ablation result existed;
  - final L2, otherwise identical to A-L2.
- **Reading rule:**
  - if A-L2-ablate − G-L2 is "better" under the D53 claim rule, the gain is not carried by those two tracks alone;
  - if it is "not resolved" or "worse", the report says the Medium gain rests on the dominant tracks.
  - A-L2-ablate − A-L2 is reported beside it as exploratory.
  - The cell is a diagnostic: it never replaces A and never runs on Deep. The D53 rules are unchanged.

## D55 / Nov 7 — repository cleanup before Deep

**User-accepted in conversation (7 Nov), on the [cleanup brief](decision-briefs/2026-11-07-repository-cleanup.md), all as recommended:**

- **C1 (a):** the documentation actions in the brief's table.
  - Delete `docs/variables.md` and `.vscode/settings.json`.
  - Retire `docs/vce-handoff.md` and `experiments/stage_c_adaptive/outcome-and-open-questions.md` with permalinks.
  - Rewrite the entry points (README, docs index, experiments index, status).
  - Update the contracts to the code, compress the runner README, and mark historical folders.
  - Keep the decision briefs in the repo.
- **C2 (a):** no code is removed now. The legacy windowed runner (`baseline.py` and its two configs) stays until after Deep, because any `src/` or `config/` change would block Medium carry; it is revisited then.
- **C3 (a):** on the owner's machine, delete `results/agent_sync/` and the plan-only root `vce-medium-v1-6819abe`. The void roots (D51/D52 evidence) and all scored roots are kept.

## D56 / Nov 7 — the Deep adapter and the Deep protocol (Gate 1)

**User-accepted in conversation (7 Nov), on the [Deep adapter brief](decision-briefs/2026-11-07-deep-adapter.md), as recommended; R2 decided later the same day:** before any Deep solve, and with no Deep accuracy, coverage or ranking read.

- **T1 (a):** every GNSS state sits at its own recorded epoch time; slots only for epochs without data (unambiguity bound 0.1 step, otherwise an error); IMU-only slots stay at `t0 + k·step`; phase changes are recorded. No timestamp is rounded.
- **T2 (a), "as long as it is valid work":** input fingerprints of every Medium solve at main `11167b6` and on the branch, then G-L2 with stage-1 VCE and A-C rerun by the owner and compared with `vce-medium-v1-939b71a` under `reuse.identity`. Any difference stops the work. *Executed 7 Nov:* all 15 fingerprints identical; the owner reran G-L2 only (the agent noted A-C adds little beyond its fingerprint), bit-identical to the root.
- **R1 (a):** the D53 treatment unchanged ("same configs as for Medium to provide a fair comparison"): accuracy at the antenna point, credibility at the IMU point with the 0.6 m allowance; all Q codes scored; Q stratification only as a diagnostic.
  - *Clarified 1 Dec 2026:* "with the 0.6 m allowance" means the allowance variants as sensitivity, as in D35/D53 and R2; neither primary credibility variant includes it (`protocol_*.json` `scoring.credibility_variants`, `credibility.py:variants`).
- **R2 (b), owner-decided 7 Nov:** no reference SDs on Deep. The issue #53 thread links only the Medium export; the file the owner supplied (`HK-Deep-Urban-1/raw/ground_truth/UrbanNav_TST_GT_raw_with_std.txt`) is that export (SHA-256 equal to the declared Medium `truth_sd_sha256`; GPS SOW 95593–96379, 17 May). Deep credibility uses the graph covariance alone and the residual-scaled covariance, with the 0.6 m allowance variants as sensitivity; the scorer refuses an SD file that does not span the truth epochs.
- **C1:** Deep IMU noise and lever from the Deep `xsens_imu_param.yaml` and `extrinsic.yaml` (`e53717a4`), equal to the D31/D32 values ("Suppose I agree here").
- **E1 (a):** no canyon/open split on Deep. **E2:** no Deep-specific exclusion. **E3:** on Deep the solver check keeps convergence, estimability and Förstner agreement, and reports (does not require) the frozen solver's outcome.
- **P1 (a):** ten Deep cells: six primary, A-L2-r10, A-C-r10, A-L2-norm, A-C-norm, with Deep's own stage 1, reestimate and solver check; no ustart, no ablate.
- **X1:** the exposure record as proposed. Owner statement: "no one has looked at Deep's truth."
- **G1:** Deep scoring and Deep final runs refuse until a freeze record is committed; only truth-free runs before that.
- **Defect repair found during Gate 1 (agent, 7 Nov; owner-acknowledged 7 Nov):** a truth-free 150-epoch Deep smoke showed that the VCE report wrote NaN as the start value of a component formed by a confounded-partner merge (D51), so the strict `summary.json` writer failed after the solve. Repaired as report-only (null). The estimator, its fixed point and the spec files are unchanged, so this is not a VCE change under D52, and no Medium output changes ([results log](../notes/results.md)).

## D57 / Nov 7 — Deep evaluation frozen

**User-accepted in conversation (7 Nov), on the [freeze brief](decision-briefs/2026-11-07-deep-freeze.md), option F1 (a): "ok freeze".** Before any Deep solve that feeds the evaluation, with no Deep accuracy, coverage or ranking read, and before the Deep solver-check verdict exists (only the 60-epoch smoke, which failed on that segment, was known).

- `protocol_deep.json` carries `freeze: {status: frozen, decision: D57}`; together with its pinned VCE specs, the six Deep configs and their input hashes, the [exposure record](deep-exposure-record.md) and the D53 scorer, this is the frozen Deep evaluation listed in the brief (Gate 2 items).
- From the merge of this record on, `plan` accepts a non-smoke Deep root and `full_sequence` accepts Deep runs that read truth, only under this committed file.
- No parameter, cell, rule or threshold changes after this point. A genuine defect allows a documented repair and a rerun of every affected cell; a performance-driven change makes Deep development data and ends the independence claim (sprint 03 Gate 3).

## D58 / Nov 8 — explanatory diagnostics of the Deep result (option (b))

**User-chosen in conversation (8 Nov), on the agent's recommendation; recorded in the [Deep results brief](decision-briefs/2026-11-08-deep-results.md) (section M) before any diagnostic was computed.** After the frozen Deep scores were read.

- Truth-free concentration and model checks (M1, M1b) and one labelled truth diagnostic (M2: Spearman ρ between the per-epoch error difference |e_A| − |e_G| and the A top-satellite share, with D53 block-bootstrap intervals), plus the geometry alternative (M3). Deep is read under the declared rule; Medium is context only.
- Explanatory only: no claim class changes, and nothing feeds back into any method or protocol. No ablation solve (option (c) not chosen).
- The reading of the frozen result itself (brief section R) remains proposed until the owner accepts it.

## D59 / Nov 8 — reading of the frozen Deep result

**User-accepted in conversation (8 Nov): "accept the reading"**, on the [Deep results brief](decision-briefs/2026-11-08-deep-results.md), section R, under the frozen D53 claim rule. After the D58 diagnostics were read.

- **Headline claims: P3 and P4.** Cauchy loss improves horizontal accuracy for uniform and goGPS weighting on both drives (Deep −4.70 m and −0.45 m; Medium −5.95 m and −2.19 m), and is more credible by T2 on both.
- **P1, P2: development results that did not replicate.** The Medium VCE gain over goGPS (−3.63 m L2, −1.66 m Cauchy) is not resolved on Deep (+1.13 m, +0.76 m). Wording: no demonstrated accuracy advantage over goGPS; neither "worse" nor "equivalent" (no non-inferiority margin was declared).
- **P5:** "better" on Deep only (−0.83 m); reported as a Deep result, not a headline.
- **Credibility:** T1 fails for every cell on both drives (95% coverage at the IMU point 0.07–0.28 on Deep, 0.05–0.65 on Medium, raw and residual-scaled); no cell is described as calibrated; T2 "more credible" means less overconfident. *Corrected 10 Nov (agent): the Medium range was first given as 0.14–0.39 from five cells only; over all 13 Medium cells and both variants it is 0.05–0.65 (highest: U-C residual-scaled), still below the T1 floor of 0.85 everywhere.*
- **Explanation:** under the declared D58 rule, weight concentration does not explain the Deep A result; the tail coincidence is descriptive only.


## D60 / Nov 10 — repository cleanup for the report phase

**User-accepted in conversation (10 Nov), on the [report-phase cleanup brief](decision-briefs/2026-11-10-report-phase-cleanup.md): "I agree … You go ahead and do the rest."** After D59; experiments complete.

- **Tag first:** `evaluation-frozen` at `4b6011a` is the frozen state the report cites. Windowed-era material is at the tag `legacy-windowed-v1` (`5be4a71`); the branch no longer exists.
- **Outside Git, done 10 Nov:**
  - `results/agent_transfer/` deleted (owner);
  - `results/legacy_windowed/` deleted except `medium_provenance/`, which holds the Medium truth-SD export read by the frozen scorer and must stay at that path;
  - caches and `.DS_Store` removed; stale branch references pruned;
  - report figures copied to the report repository (owner).
  - Void, carried and smoke result roots are kept.
- **Documentation (this record's PR):** entry documents and the agent rules are rewritten for the report phase.
- **Code (separate PR, merged only after the 15 Nov cutoff):** the code that produced none of the frozen results leaves `main` with a permalink to the tag; the list is in the brief. This supersedes D55 C2 (a) ("revisit after Deep"). It is not a solve-path change for any frozen result, which the tag preserves; after it, carrying from an existing Medium root is no longer possible.

## D61 / Nov 17 — state frame recorded: fixed local ENU

**Owner request in conversation (17 Nov), after the agent's reasoning: "OK make it a decision entry".** Retrospective: the frame was implemented earlier without a recorded reason. This entry records the reasons for the report; it changes no code, config or result. Brief: [state frame](decision-briefs/2026-11-17-state-frame.md).

- States are expressed in a fixed local ENU tangent frame with its origin at the first converged GPS-only WLS fix (the ordinary F9P RINEX header has no approximate position), non-rotating, with constant gravity 9.81 m/s².
- Reasons (agent reasoning, recorded at the owner's request): constant gravity in a non-rotating frame matches the preintegration setup (`MakeSharedU`); ENU axes separate horizontal and vertical error, as used in scoring and in the reported covariance; a full local-level navigation frame is not needed for a drive of a few kilometres.
- Accepted costs: Earth curvature and Earth rotation are neglected. Their effect over the 130 s receiver gap is not quantified (open examiner question; no new experiment under D59).

## D62 / Nov 23 — Xsens unit recorded as MTi-30

**Owner decision in conversation (23 Nov): "marked mti 30 as resolved"**, after the agent's evidence in the Method-review follow-up. Resolves the model half of [calibration contract](calibration-contract.md#open-items) open item 2; changes no code, config or result.

- The Xsens unit is recorded as an MTi-30 (AHRS), as the UrbanNav paper (Hsu et al. 2023) states. The README's "MTi-10" is kept as a documented discrepancy, and the report names it.
- Evidence (agent check, 23 Nov): the recorded `/imu` stream carries a unit-norm orientation quaternion whose heading covers about 820° (unwrapped) over Medium (`imu/xsense_imu_medium_urban1_update.txt`). The Xsens MTi 10-series leaflet (`xsensMti10` in the report bibliography) lists no orientation output for the MTi-10 and yaw only for the MTi-30. This is an inference from the recording and the manufacturer leaflet, not a maintainer confirmation.
- No effect on the estimator or any frozen result: the IMU noise values come from the dataset calibration file either way (D31), and the attitude seeds already use this AHRS output.
