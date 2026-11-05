# Accepted direction and bounded VCE handoff

Consolidated 5 Nov 2026 after PR #75 was merged. Authority: [D42](decisions.md#d42--nov-5--accuracy-first-vce-with-bounded-fallback). Read [status](status.md) for the work queue and [sprint 03](sprints/03-uncertainty-model-comparison.md) for the experiment protocol. This replaces the need to reconstruct the long planning conversation.

## Accepted decisions

1. **Position accuracy is primary; uncertainty credibility is secondary.** The operational question compares conventional and adaptive satellite weighting and their interaction with robust loss. Failure to improve covariance calibration does not veto an accuracy contribution. Accuracy still needs common support, availability and failure reporting.
2. **Medium development → frozen Deep evaluation.** Harsh and cross-receiver validation are not required. Keep Notion's broader owner-owned research question unchanged; limit report claims to actual evidence.
3. **Six-cell matrix:** uniform / goGPS / VCE-based adaptive pseudorange variances, each with quadratic L2 / Cauchy loss. Retain historical goGPS × m × f hybrids separately. Keep goGPS + Cauchy as the strong comparator.
4. **VCE is the selected method family**, subject to one bounded mathematical/implementation feasibility checkpoint. No unrestricted new estimator search. Fallback family: a published robust residual-scale weighting method, selected and justified only if VCE is unsuitable; no exact fallback formula has been approved.
5. **Two-stage offline architecture:** preliminary goGPS + quadratic-loss weighted least squares (WLS) (start weights amended by [D43](decisions.md#d43--nov-5--preliminary-start-weights-assessed-not-fixed): uniform versus goGPS assessed, not fixed), estimate a variance map, then use the same fixed map in final L2 and Cauchy solves. No repeated state/variance re-solving loop in the initial design. Calling goGPS-weighted estimation OLS is incorrect. Any internal numerical solution of the VCE equations must be distinguished from repeated graph solves.
6. **No ground-truth fitting.** Do not select windows, bounds, scale, fallback or model variants to optimize Medium truth errors. Truth is for evaluation and explicitly labelled diagnostics. Observation-based VCE estimation is intended and is not prohibited fitting. If evaluation suggests redesign, declare it exploratory; do not represent it as untouched validation.
7. **Preserve history and write in parallel.** No deletion of old code/configs/results, no retrospective rewriting of original thresholds. Start report preparation now, substantial drafting around 11 Nov and no later than 15 Nov; submission 16 Dec 2026. Later writing dates remain planning targets.

## Changes, drift and unresolved details

| Earlier wording or proposal | Reconciled meaning |
| --- | --- |
| Credibility as a co-primary success gate | Intentionally changed by owner: accuracy primary, credibility secondary. D35 remains historical. |
| Adaptive method must be independent of goGPS | Too strong. It is a separately specified variance model, not the D39 multiplier. goGPS initialization and a disclosed goGPS fallback are allowed dependencies. |
| Preliminary goGPS + Cauchy | Superseded after choosing VCE: goGPS + quadratic WLS gives the starting least-squares formulation. Cauchy stays in final comparisons. |
| Pooled squared-residual proxy | Withdrawn; it was an agent proposal without a specific validated source. Do not implement it as accepted. |
| Always normalize all variances | Not settled. VCE's absolute scale is meaningful to the hypothesis. Recommended native-scale primary plus normalized diagnostic; freeze the exact comparison before runs. |
| Switch on after 30 seconds | Owner's interesting idea, not an accepted numeric threshold. Define per-satellite estimability/history fallback; 30 seconds alone is not proof of usable information. No live/online claim for a batch smoother. |
| Two design revisions, centered 31/61-second windows, numerical floors | Prior planning suggestions, not approved scientific constants. Derive and document from theory/synthetic evidence; do not optimize against Medium truth. |
| VCE chosen implies feasibility established | False. Exact estimator, components, linearization, rank and computational cost remain to be checked. |

The core project has not changed to supervised learning, output covariance calibration, online filtering, mixture-model estimation or a different sensor stack. No new physical graph factors are authorized by this handoff.

## Next implementation task: one focused feasibility checkpoint

**Done 5 Nov 2026 on `claude/vce-feasibility`; proposed verdict and open questions: [derivation](../experiments/vce_feasibility/derivation.md).** The task text below is kept as the specification it was checked against.

Use [Teunissen & Amiri-Simkooei, LS-VCE, §§2–3](https://gnss.curtin.edu.au/wp-content/uploads/sites/21/2016/04/Teunissen2008Least-squares.pdf) as the first primary source. Verify the exact equations and assumptions; this reference does not by itself validate a nonlinear urban GNSS/IMU implementation.

Deliver in one focused PR:

- A short derivation mapping the graph's linearization, residuals and fixed IMU/Doppler/prior covariance to the chosen variance-component estimator. Account for fitted-state effects; do not substitute residual mean squares and call it VCE. State zero-mean, dependence and linearization assumptions.
- A satellite/time grouping proposal with enough redundancy; assess rank/conditioning and nonnegative variance handling. One variance for every individual measurement is not assumed identifiable. Jointly coupled components must not be treated as independent without justification.
- A synthetic check with known unequal satellite variances, plus bias/correlation/short-track cases exposing limits; an identity-map check; no truth-dependent features or parameter selection.
- A sparse cost/memory estimate and a short smoke check of preliminary solve → variance map → final solve. Avoid dense full-observation covariance construction. Use synthetic or bounded truth-free Medium inputs; do not score Deep candidates.
- A precise verdict: feasible within the accepted two-stage scalar-weight scope; feasible only with a material scope change; or not suitable. State the remaining numerical choices and source rationale before comparative batches.

Stop expanding VCE at this checkpoint if it requires a new solver architecture, only supports a single global GNSS scale, or cannot identify usable satellite components. Give one bounded fallback recommendation from published residual-scale methods; do not silently relabel a heuristic as VCE or launch a broad literature project. Failure to beat goGPS is a research result, not itself a reason to replace VCE after seeing scores.

Routine derivation, coding and synthetic checks are within the selected direction. Bring material scientific scope changes back to the owner. The user runs substantial real-data batches unless separately authorized. Earlier permission for a bounded optimizer audit was not blanket authorization for future batches.

## Evaluation details to freeze before real comparisons

Recommended accuracy headline: horizontal RMSE, accompanied by p95, mean/median, vertical diagnostics, full support availability and failures. Final metric hierarchy, reference point, covariance estimator, native-scale/normalized contrasts, component grouping, window policy, fallback rules and practical runtime limits must be written into the implementation specification. They are not fully determined by choosing VCE.

No truth-based calibration of VCE scales. Retain native-scale results; if normalized weighting is compared, label it as a relative-weight diagnostic and run matched comparators. Do not treat lack of a significant accuracy difference as proof of equivalence. Preserve prior D35/D37 tests under their original labels.

Deep input audit: [readiness report](deep-input-readiness.md), [machine-readable manifest](../data/UrbanNav-HK-Deep-Urban-1.manifest.json). Download completeness is not pipeline readiness. Reading raw truth timestamps/quality is not candidate evaluation; prior Deep exposure outside this check still needs confirmation.
