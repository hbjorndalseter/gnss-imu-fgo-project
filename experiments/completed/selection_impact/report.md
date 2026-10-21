# Compare legacy and canonical satellite selection

The [foundation review](../repository_review/report.md) demonstrated a stateful
ephemeris selector; PR #22 repaired the active provider. This diagnostic tests
selection sensitivity on the **existing frozen development windows**. It does
not rerun a baseline, select windows, solve position/velocity, load truth/IMU,
change a seed or score physical accuracy.

## Run the new comparison

From the repository root, using the same clean pinned component and raw-data
variables as earlier commands:

```sh
uv run python -m gnss_imu_fgo.evaluation.selection_impact \
  --workflow results/medium_workflow_01 \
  --component "$COMPONENT" \
  --observations "$MEDIUM_RAW/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs" \
  --navigation "$MEDIUM_RAW/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx" \
  --output results/selection_impact_01
```

Return **`results/selection_impact_01/review.json`** first. Choose a new output
directory; inputs, the original workflow and prior artifacts are protected.
The existing inventory, Doppler report, graphs, survey and plan stay unchanged.
Do not regenerate them to satisfy source compatibility guards.

The command expects the original full `plan/plan.json` and `batch/batch.json`
under `--workflow`. It checks their original hash link, original source/input
agreement, raw observation/navigation hashes, development-only membership,
temporal guard, unique windows/indices and one-second bounds. It enforces a
maximum of six windows and sixteen epochs per window, with the exact frozen
window length. For this workflow the full run must inspect all 60 selected
epochs, including the three-satellite window 0210. No position solver is used,
so insufficient geometry is retained as available/missing measurement data.

The pinned legacy provider is loaded from local Git revision
`bfe202cdf0d8676f02e4fe4fa778abcff4fdaf1c`; its source bytes must match both a
known fingerprint and the original plan. Missing repository history produces
an explicit error; fetch the Git history rather than recomputing data. The
legacy source is checked before execution. Both implementations use the same
clean pinned RTKLIB-py component. The current loader and code-measurement model
must still match their frozen hashes; only the provider implementation is
intentionally compared across versions. The normal workflow/audit source guards
are not weakened.

## What is compared

Both providers receive the same decoded observations and fixed RINEX header
antenna position, with receiver clock set to zero. No estimate or reference
trajectory is supplied. A passive wrapper observes the actual selected
navigation-record index/TOE and satellite state returned by the component.
Each implementation has an isolated cursor array; raw navigation data is shared
read-only. Every input is hashed again after the comparison.

| Scenario | First pass | Revisit pass | Legacy cursor scope |
| --- | --- | --- | --- |
| `forward_repeat` | Forward within each window | Forward again | Fresh per window |
| `reverse_then_forward` | Reverse within each window | Forward | Fresh per window |
| `shuffle_then_forward` | Fixed permutation, seed 20261020 | Forward | Fresh per window |
| `plan_order_repeat` | Selected windows in original plan order | Repeat that order | Retained across selected windows |

These schedules are declared before the full result is inspected. The final
scenario stresses cross-window history relevant to tools that reuse a provider;
the original baseline launched a separate process per window. None is claimed
to reproduce GTSAM's exact archived evaluation trace.

For every satellite, including missing/unusable observations, report:

- Changed selected ephemeris identity, state presence or code-usability status.
- Satellite ECEF position difference (m), velocity difference (m/s) and clock
  **bias** difference expressed in metres. Clock drift is not compared.
- Predicted-code difference at the common fixed receiver point, when both
  observations are usable.
- Legacy-versus-current differences on both passes and each provider's own
  first-pass-versus-revisit differences.

Differences are reported exactly, without a tuned tolerance or an accuracy/gain
classification. Different ephemeris identities are retained even if their
numeric outputs agree. Missing records cannot silently disappear from a pair.
The canonical provider must be invariant on revisit: a violation saves an
incomplete review plus failure evidence and exits nonzero. Legacy differences
are expected diagnostic outcomes and do not themselves fail the command.

## Outputs and interpretation

`review.json` has overall and per-window/scenario counts and maximum input
differences, inspected/frozen epoch counts, invariant status, original/current
source hashes, input hashes, environment and scenario policy. `calls.json`
retains both snapshots and every paired comparison; its hash is bound in the
review. Read it only if a particular window/scenario needs investigation.
`failure.json` preserves an input, coverage or invariant error. A full successful
run has `complete: true`; a smoke never does.

Zero differences support agreement only for these observations, receiver point
and call schedules. They do not prove the old optimizer used the right
ephemeris in every evaluation. Nonzero differences show potential selection
impact, not final trajectory error or proof that a specific saved graph was
wrong. The original Doppler runner's additional ephemeris reselection and full
clock-drift/velocity-solving path are not reconstructed. Noise, physical
reference geometry, displacement seed quality and uncertainty remain open.

## Checked scope

Agent validation: **163 tests and Ruff pass**. Synthetic transition tests use
the exact legacy provider source and a forward-only selector fixture. They
detect changed satellite position/velocity and cross-window cursor carryover,
while the canonical provider stays invariant. Tests cover provenance/source
guards, reserved/duplicate/bad windows, missing observations, coverage, fresh
outputs, incomplete smoke and canonical-invariant failures.

The agent ran only the first frozen window's first two epochs (indices 100 and
101), using `--smoke` and a separate output directory. Across all four schedules,
104 legacy/current satellite comparisons and 52 revisits per model showed zero
differences; `complete: false`. This is not the full 60-epoch outcome. Exact
commands and artifact/source hashes are in `records.selection-impact-comparison`
in [evidence](../../../notes/evidence.json).

## Reviewed full user result

The user completed `results/selection_impact_01/review.json`: all six windows/60 epochs and four call schedules are covered; canonical invariants pass. All 2,864 legacy/current satellite comparisons and 1,432 revisits per model show zero selection, usability, state or numerical differences. Report/detail hashes and original plan/batch hashes were verified; recorded current source hashes match the reviewed source. Inputs are reported unchanged; no reserved epochs, truth, IMU, fitting, fusion or seed changes were used. This gives no evidence that the cursor defect explains the frozen-window errors under these schedules; it does not reconstruct archived optimizer calls or validate physical models. The subsequent [reference comparison](../reference_comparison/report.md) completed the independent GNSS and analytic IMU checks. See [status](../../../docs/status.md#planned-steps-for-the-next-conversation) for the active diagnosis; do not repeat this comparison.

Exact provenance: `records.selection-impact-user-results` in [evidence](../../../notes/evidence.json). No completed computation was rerun by the agent.
