# Revised Stage C/D: uncertainty models on Medium, evaluation on Deep

Prepared 5 November 2026; consolidated after the VCE decision. **State (8 Nov): complete.** VCE spec frozen (Gate 0, D44–D52); Deep adapter and protocol (Gate 1, D56); evaluation frozen (Gate 2, D53) and Deep frozen (D57); frozen Deep evaluation scored and read (Gate 3, D59: P3 and P4 headline claims, the Medium VCE gain not replicated). See [accepted decisions and drift reconciliation](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/939b71ab1d8c4b7c9f862f8700398ab19bb7d55f/docs/vce-handoff.md) (retired by D55). The user requested the revised plan and repository preparation, confirmed Medium development followed by Deep evaluation, and excluded Harsh as a requirement. The later [D42](../decisions.md#d42--nov-5--accuracy-first-vce-with-bounded-fallback) selects VCE with a bounded published residual-scale fallback. Recommendations not explicitly accepted remain marked as such. [D41](../decisions.md#d41--nov-5--prepare-revised-medium-to-deep-comparison) records that boundary. [Status](../status.md) assigns current work.

## Question and scope

**Accepted comparison (summary, not a replacement for the owner-owned research question):** the six-cell matrix below compares uniform, goGPS and VCE-based adaptive pseudorange variance models under matched L2 and Cauchy losses, with Medium development and frozen Deep evaluation. Accuracy is primary and uncertainty credibility secondary; decisions D42–D53 fix the method and evaluation.

**Earlier proposed wording (historical; retained verbatim):**

> Operational question, proposed beneath the unchanged owner-owned Notion question: with position accuracy primary and uncertainty credibility secondary, how does residual-history-based satellite uncertainty modelling compare with conventional elevation/C/N0 weighting in tightly coupled low-cost GNSS/IMU FGO, and how does robust loss affect accuracy and position-uncertainty credibility?

The residual-history wording above predates the accepted VCE comparison. Use the accepted matrix and decisions when describing the completed study.

Medium is development data already examined extensively. Deep is held-out evaluation only after an exposure audit; if earlier Deep truth-based tuning is found, disclose it and narrow the independence claim. Harsh, cross-receiver transfer, learned models, new sensors and new graph architectures are outside this iteration. No claim of generality across receivers follows from these two drives.

## Accepted primary matrix

| Pseudorange variance model | L2 | Cauchy |
| --- | --- | --- |
| Uniform | U-L2 | U-C |
| goGPS elevation/C/N0 | G-L2 | G-C |
| VCE-based adaptive (preliminary start weights per D43; any goGPS dependency disclosed) | A-L2 | A-C |

Six cells per dataset, twelve final configurations. Iterative adaptation can require multiple solves per cell. Retain G-C as the strong comparator. Existing elevation-only, C/N0-only and Huber results are context; the D39 goGPS × m × f cases remain historical hybrid evidence, not a standalone adaptive model. Reuse old outputs only after verifying input hashes, code/config semantics, support, solver checks and scorer compatibility; do not rerun unchanged baselines by default.

**Historical execution plan:** Gates 0–3 below are complete. Their imperative instructions and original recommendations are preserved as the pre-execution record, not a current work queue or permission to rerun. Later accepted decisions govern where the original plan was amended.

## Gate 0: specify before implementing

**Closed for the variance model on 5 Nov 2026:** VCE specification frozen by D44 and D46–D50 ([design brief](../decision-briefs/2026-11-05-vce-design.md), [frozen-spec brief](../decision-briefs/2026-11-05-vce-frozen-spec.md), configs in `experiments/uncertainty_model_comparison/configs/`). The items below are kept as the checklist the specification answers. Evaluation details are frozen at Gate 2.

Execute the bounded VCE feasibility task in [the handoff](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/939b71ab1d8c4b7c9f862f8700398ab19bb7d55f/docs/vce-handoff.md) (retired by D55). The owner has selected the family and two-stage architecture; do not ask them to repeat those decisions. Derive and record remaining numerical choices before comparative runs. Resolve:

- Inputs and residual definition: residuals in metres versus normalized residuals; quadratic-loss WLS preliminary estimator (not Cauchy, not OLS), start weights uniform versus goGPS assessed per [D43](../decisions.md#d43--nov-5--preliminary-start-weights-assessed-not-fixed); post-fit leverage and dependence; whether windows are causal or centered. An offline smoother must not be described as online adaptation.
- Absolute variance in m², relative weighting, positive floor/ceiling, short-track shrinkage or fallback, initialization, update schedule, termination and failure behaviour. Removing the goGPS multiplier from D39 is not a valid standalone definition.
- Separate scale from shape. Recommended for VCE: retain native estimated variances as the main candidate, with a normalized relative-weight diagnostic if justified. The earlier normalized-primary proposal is superseded as a recommendation; exact variants remain to be frozen. No scale fitting to Medium truth. Normalization does not establish calibrated variance.
- Cauchy acts on whitened residuals. Declare its constant and how variance-scale changes alter its effective threshold. Fix other factors, physical conventions, initialization and convergence criteria across matched comparisons.
- Do not include D39's AR(1) variance inflation automatically. Temporal dependence requires a justified approximation; diagonal inflation is not an explicit temporal covariance model. Keep it as historical evidence unless a new hypothesis and budget are declared.
- Development budget: one VCE family and one bounded feasibility checkpoint, then a published residual-scale fallback only if VCE is unsuitable. The earlier two-revision allowance was a planning suggestion, not permission to tune against Medium truth. Retain all variants and avoid open-ended searches for a winner.

## Gate 1: implementation and Deep readiness

Implement the simplest specified model and one dataset-parameterized runner in [the new experiment folder](../../experiments/uncertainty_model_comparison/README.md). Keep existing runners/configs reproducible. Test variance units, response to known scale changes, fallback/track gaps, exact satellite-map support, absence of truth inputs, deterministic runs and identity cases. Add a controlled synthetic heteroscedastic/outlier case to distinguish model weighting from robust loss; do not equate it with field accuracy.

Inventory Deep files and published calibration; record hashes, receiver, observation channels, time systems, IMU coverage, lever arm, truth point and quality. Do not copy Medium hashes, gap boundaries, epoch counts, ENU origin or an unverified calibration into Deep. Check memory/solver operation on a short truth-blind segment, then measure one full baseline runtime. Deep downloads are now checked and missing provider navigation/calibration acquired; see [readiness](../deep-input-readiness.md) for verified counts, hashes, the time-grid failure and outstanding adapter/reference work.

Audit previous Deep exposure before calling it held out. Input validation may inspect timestamps/reference metadata, but no Deep accuracy, coverage or candidate ranking is used for model selection. If a physical or implementation defect is found, fix it explicitly and rerun all affected matched cases. Log any Deep result seen before that repair.

## Gate 2: Medium development and freeze

**Evaluation definition frozen on 6 Nov 2026 by [D53](../decisions.md#d53--nov-6--gate-2-evaluation-freeze-and-d49-f-follow-up)** (scorer, mask, primary contrasts P1–P5, claim rule with Deep replication, credibility carry-over, no selection, two Medium start-sensitivity cells), before any accuracy was read. The text below is the gate as planned.

Run the declared matrix with new, non-overwriting output paths. Diagnose nonfinite solutions, covariance failures, iteration limits and nonstationarity before ranking methods. Any alternative starts use the same declared policy across affected cases. Compare A-L2 against G-L2 and A-C against G-C; compare Cauchy versus L2 within each variance family. These are distinct contrasts, not a single winner table.

Inspect variance distributions, floor/ceiling occupancy, fallback rates, satellite/epoch contributions and GNSS-versus-IMU balance. Report error versus uncertainty separately, including cases where a method fails one objective. Score all variants, retain failed runs and label revised designs exploratory on Medium. Evaluation is not permission to optimize model parameters against reference errors.

Before Deep scoring, commit the selected algorithm, all matrix configs, scale sensitivity, source hashes, exposure record, reference treatment, metric definitions, output schema, selection rule and failure/rerun policy. Selection must not depend on Deep truth. The owner decides whether the specification matches the intended scientific question; code completion or PR merging does not substitute for this decision.

## Gate 3: frozen Deep evaluation

Run all six frozen cells, not only the Medium winner. Evaluate the frozen scale sensitivity as declared. No parameter selection on Deep. A genuine defect permits a documented repair and rerun of every affected case; a performance-driven redesign makes Deep development data and ends the independent-test claim for that revision.

Report coverage/availability over the declared valid input and reference support, common-epoch paired metrics, failures and convergence-qualified support. Use a method-independent validity mask; never let failed or excluded epochs silently improve a method. Medium D38's receiver gap stays a labelled outage diagnostic; Deep exclusions must be independently justified.

## Scoring and claims

- Accuracy: horizontal RMSE/mean/median/p95; vertical/3D diagnostics; outage/full-drive performance and availability separately.
- Position uncertainty: 68/95/99% coverage, Gaussian NLL, energy score and ellipse size/axis diagnostics with explicit covariance estimator, coordinate/reference point and reference-error treatment. Robust local curvature is not automatically calibrated covariance. Frozen-weight covariance also conditions on estimated adaptive weights; disclose that limitation.
- Preserve D35/D37 outcomes for historical runs. Propose retaining their coverage bands as legacy diagnostics, not proof of statistical calibration or a project pass/fail. No significant detected accuracy loss is not a proof of equivalence; report paired effect sizes and intervals. A formal non-inferiority claim needs a practical margin declared before Deep.
- Use paired moving-block uncertainty estimates (30 s and 60 s, gap-aware, fixed seed/draw count as existing scorer) and state that one drive per environment is not a population-level generalization study. Predeclare primary contrasts; remaining comparisons are exploratory.
- Ground truth is for evaluation and labelled diagnostics, not online features, adaptive parameter fitting or scale fitting in this truth-free study. If supervised calibration is later chosen, treat it as a different explicitly authorized experiment.

## Deliverables and stop rule

Deliver a reproducible twelve-cell manifest/report, compact matched accuracy/credibility tables, model and loss contrasts, diagnostics, runtime/memory evidence and a limitations statement. A negative adaptive result remains a completed investigation if these comparisons are valid.

Proposed schedule: 5–6 Nov specification and writing skeleton; 6–8 Nov implementation, Medium checks and Deep input readiness; 8–10 Nov freeze and Deep evaluation if gates pass; 11 Nov substantial drafting; 15 Nov experiment cutoff except correctness repairs. Dates are planning targets, not authority to waive a gate. If Deep cannot be made valid within the budget, disclose the missing evaluation and narrow the report rather than invent a successful transfer result.

The detailed writing plan, resource estimate and source register are in the [dated planning record](https://docs.google.com/document/d/1nmiDqrcS3NbdG3-6rtjzY8E-QG2-4bwA0BWhLv3U7oI/edit). The previous [sprint 02](02-weighting-comparison.md) remains the record governing its original experiments.
