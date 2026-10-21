# Foundational code review

Reviewed revision: `bfe202cdf0d8676f02e4fe4fa778abcff4fdaf1c` (main after
PR #20), 20 October 2026. This is a review, not a validated-baseline certificate.
No runtime, configuration, data selection or archived result is changed by it.

The findings below describe that reviewed revision. F1–F4 are now repaired on the foundation-fix branch; [the repair contract](#repair-contract-and-validation) records the changed behavior and validation. The original defect demonstrations and their output hashes remain recoverable from PR #21/Git.

## Findings, in priority order

### F1 — P1: ephemeris selection depends on evaluation history

Location: [`GpsProvider.records`](../../../src/gnss_imu_fgo/gnss/provider.py), lines
48–55, delegating to pinned `ephemeris.py:seleph`.

The provider passes a shared mutable navigation object to the upstream
selector. That selector starts searching at `nav.eph_index[sat]` and advances
the index. It assumes forward traversal; subtracting one global record from
the saved index does not reliably retain the preceding ephemeris for that
satellite when records for other satellites intervene.

Reproduction with the actual pinned selector, synthetic time-sorted navigation
and synthetic satellite states:

1. G01 has TOE 7200 and 14400; a G02 record lies between them in the array.
2. Evaluate G01 at receive SOW 10799: TOE 7200 is selected.
3. Evaluate G01 at SOW 10801: TOE 14400 is selected and the cursor advances.
4. Evaluate the original SOW 10799 again: TOE 14400 is now selected.

The synthetic broadcast states intentionally differ by 100 m to make the
changed selection visible. This is not a measured 100 m error in Medium.
Both calls use the same observation and receiver position; only call history
differs. `code_factor` reevaluates callbacks during optimization and numerical
Jacobian calculations, and preparation already traverses all epochs before
optimization. The callback is therefore not the deterministic function
required by the [graph contract](../../../docs/runtime-fusion.md).

**Required repair:** make selection independent of evaluation order at the
project boundary, consistently in code and Doppler paths. Preserve the
selected ephemeris for an observation or search deterministically across the
eligible records. Do not patch the external checkout or silently change the
selection policy. Add A→B→A and reverse/shuffled-order regression tests spanning
a transition, then exercise full provider residuals and factor evaluations.

**Impact on existing results:** not established. The previous residual replay
is evidence of consistency on its tested windows, not proof against this
failure at other transitions. No existing error or Doppler excursion is
attributed to F1 without a targeted saved-input comparison.

### F2 — P1: inventory output can overwrite a supposedly immutable input

Location: [`investigate.py`](../doppler_initialization/investigate.py),
lines 125–141.

The inventory verifies hashes, then writes to any `--output` path with no
alias/protected-tree/existing-artifact check. Passing the observation,
navigation or plan path as output overwrites it **after** the integrity check.
The resulting report still says `complete: true`. Pointing into the component
checkout or synced `sources/` is likewise not prohibited.

The reproduction uses a temporary observation fixture and a mocked decoder;
the production CLI write path overwrites that fixture. No raw file is touched.

**Required repair:** reject resolved input aliases and outputs within protected
input/component/source trees before computation. Require fresh output or an
explicit, narrowly scoped artifact replacement policy. Add tests for direct
aliases, symlinks, protected directories and existing output preservation.
Review older experiment writers for the same missing guard rather than
assuming the safer baseline/solver CLI behavior applies to every runner.

**Impact on existing results:** the user reran the inventory at its intended
result path, not a raw-input path. The reviewed inventory hash remains the
same. No evidence of raw-input corruption was found in the saved reports.

### F3 — P2: completed fused audit can skip all residual replay

Location: [`batch_audit.audit`](../../../src/gnss_imu_fgo/evaluation/batch_audit.py),
lines 338–358.

Replay iterates only over `epoch['code_residuals_m']`. If a completed saved
graph has empty residual dictionaries, it performs zero comparisons. The
failure predicate `(replay and max(replay) > 1e-5)` is false, so the window is
`audited` and the overall audit can be `complete: true` with replay maximum
`null`. A partially missing residual set can similarly lose measurements
without being counted as incomplete.

Reproduction reuses the existing synthetic audit fixture, empties the saved
residual dictionaries, and obtains `complete: true` with zero replay checks.
Fixture provenance/decoding is mocked to isolate this completeness defect.

**Required repair:** save and bind the original admitted satellite IDs/counts
and graph/preparation artifact hashes at run time, then verify the saved set
and expected replay count during audit. Distinguish legitimate code-free
epochs from missing residual serialization; do not require every currently
usable satellite to have been admitted, since seed admission is frozen.
Completed graphs with missing expected replay data must fail. Genuine
failed-position windows may still receive a reference-only residual audit,
explicitly separate from successful fused replay.

**Impact on existing results:** the full saved Medium audit reports actual
replay differences up to 1.87e-9 m, not `null`. This review does not invalidate
those comparisons, but its current report does not prove the expected
measurement count was replayed.

### F4 — P2: compact batch comparison uses unequal epoch support

Location: [`batch_run`](../../../src/gnss_imu_fgo/workflow.py), lines 557–565.

`job['metrics']` exports `fused_all_matched`, while `gnss_seed_metrics` exports
`common_epoch_gnss`. During GNSS dropout, fusion is scored on additional epochs
that the GNSS initializer cannot supply. The compact record omits both the
paired fused metric and its matching epoch count, inviting an unfair method
comparison even though the detailed evaluator already computes
`common_epoch_fused` correctly.

Synthetic example with two reference-matched epochs: fused horizontal errors
are 1 m and 100 m; only the first epoch has a GNSS seed with 1 m error. The
exported fields correspond to 70.714 m fused RMSE versus 1 m GNSS RMSE.
The actual paired comparison is 1 m versus 1 m on one epoch. All-epoch fused
error remains useful, but must be labelled separately from the paired result.

**Required repair:** retain all-epoch fused accuracy and availability, export
paired fused and GNSS metrics under explicit names with the common count,
and make compact tables use the intended support. Add an outage regression at
the batch-export boundary, not only at the evaluator boundary.

**Impact on existing results:** compact case summaries for all ten completed
Medium jobs were checked: each has ten all-fused and ten common-GNSS epochs.
Thus this support mismatch does not explain their reported RMSE values.

## Scope and checks

| Area | Review coverage and outcome |
| --- | --- |
| Readers, GPS/UTC and slicing | Read active modules and boundary tests. GPS continuous seconds, strict source-gap checks, no extrapolation and left-held slicing are consistent with the declared dataset contract. |
| GNSS code model/provider/loader | Traced transmit time, clock/TGD signs, Sagnac sign, correction refresh, health/age masks, accuracy units and external loading. F1 is a reproducible provider determinism defect. |
| Initialization and frames | Traced antenna-to-IMU position, ENU/ECEF rotation, Pose3 tangent conventions, seed policies and callback timing. GNSS-displacement velocity remains a disclosed diagnostic hypothesis, not validated instantaneous IMU velocity. |
| IMU/fusion/marginals | Reviewed GTSAM force/gravity convention, accelerometer/gyro bias ordering, density squaring, elapsed-time bias walk, code factor derivatives, admission, independent clocks and QR covariance ordering. Existing tests pass; no additional confirmed implementation defect in these areas was found in this pass. |
| Frozen workflow/evaluation/audits | Reviewed selection, reservation, provenance, failure retention, common-epoch scoring and replay. F3/F4 weaken reporting/acceptance checks. |
| Doppler | Reviewed units/sign, satellite velocity, finite-difference relativistic clock drift, four-state design matrix, rank/condition checks, residual DOF and header sensitivity. The fixed-transmit-state/atmosphere-rate omissions remain disclosed model limitations, not newly proven code defects. |
| Experiments/reference harnesses | Inspected Python entrypoints and project-owned C probes. F2 is demonstrated in the active inventory; older writers also need a common output policy. Historical C/Python agreement is valuable but shares RTKLIB ancestry and is not an independent physical validation. |
| Tests/configs | Existing 115 tests and Ruff pass. Test coverage is targeted, not a line-by-line proof or an exhaustive dependency audit. |

The existing end-to-end synthetic code observations are generated through
`evaluate_code`; those tests can miss a common forward-model error. Analytic
Jacobian and C-reference checks provide additional evidence, but we should add
an independent geometric/rate oracle and a turning, accelerating sensor scenario
with an independently constructed trajectory before claiming foundational
closure. Existing known-bias examples do not establish real bias observability.

Physical gates remain separate: antenna/truth-point geometry, actual IMU noise
definitions, device timing, AHRS dependence, reference quality/covariance and
local-frame model suitability. This review cannot resolve them from source
inspection. Numerical covariance is not calibrated uncertainty.

## Reproduction and next work

```sh
uv run pytest -q
uv run ruff check .
uv run python experiments/completed/repository_review/checks.py \
  --component /absolute/path/to/clean-pinned-RTKLIB-py \
  --output results/repository_review/checks.json
```

The checker now verifies the repaired behavior on temporary fixtures. To reproduce the original defects, use the script from reviewed revision/PR #21 instead. No real observations, sensor streams, saved graphs or truth are loaded by the checker. Historical exact artifact/source hashes remain in `records.foundation-code-review` in [evidence JSON](../../../notes/evidence.json).

The original repair recommendation is implemented below. Archived-result impact still needs a targeted model comparison; do not rerun completed real workflows or change Doppler initialization yet.

## Repair contract and validation

- **F1:** `GpsProvider.select_ephemeris` gives the pinned selector a shallow navigation view with a private zeroed cursor array. Broadcast data stays shared and unchanged. `satellite_state` selects at the raw-code transmit estimate and retains that ephemeris through clock correction; code, inventory and Doppler use the same path. Nearest-TOE/tie policy is the fresh-search upstream policy, not a new orbit model. The actual-selector transition check now gives zero satellite-state, factor-cost and factor-Jacobian change under A→B→A. Unit tests also cover reverse order, exact ties and exceptions without cursor mutation.
- **F2:** shared output preflight rejects resolved aliases, protected raw/component/source/data trees and existing artifacts before computation. File writers use exclusive creation; build/result directories are fresh. Older audit/reference, calibration, provider/adapter, discrepancy, slicing and synthetic runners use this policy too. Calibration snapshots have their own fresh directory. Existing outputs are never silently replaced.
- **F3:** graphs now declare `code_admission_schema: 1` and per-epoch `admitted_satellites`, checked against residuals before export. The baseline summary binds preparation and every repeated graph with original SHA-256. Audit verifies those hashes and original admission, counts expected/actual replays, rejects absent/partial data and preserves genuine code-free epochs without adding newly usable final-position satellites. Old unbound artifacts cannot produce a new complete audit. Failed-position windows retain a separate reference-only audit status.
- **F4:** `metric_schema_version: 2` keeps all-fused accuracy, paired fused/GNSS RMSE and their epoch counts separate. JSON/Markdown/CSV export shared support explicitly; legacy aggregates do not acquire invented paired counts.

**Validation:** 146 tests and Ruff pass. New regressions cover every finding, older writer preflights and complete synthetic baseline manifest creation. The actual pinned selector checker, prepared synthetic pipeline and graph-only synthetic command pass. One real Doppler epoch (index 80) was smoke-tested using the existing inventory, explicitly labelled historical; no full workflow, audit, truth scoring or real fusion was rerun. Exact hashes and commands are in `records.foundation-correctness-fixes` in [evidence JSON](../../../notes/evidence.json).

These repairs change implementation/provenance contracts, not noise, mounting, selected windows or the runtime velocity policy. Source hashes intentionally differ from the old frozen runs; do not regenerate surveys/plans, fabricate old manifests or weaken the compatibility guard to make them pass. Old reports remain historical evidence. The next task is a bounded, explicitly versioned comparison of legacy versus canonical satellite selection on the existing frozen windows, followed by independent physical-model checks before Doppler integration. No new user computation is requested at this checkpoint.

The bounded comparison is now [implemented and documented](../selection_impact/report.md). Its two-epoch agent smoke is incomplete and shows zero input differences in that scope. The full frozen-window comparison remains for the user; the next step is reviewing its compact report, not rerunning fusion.
