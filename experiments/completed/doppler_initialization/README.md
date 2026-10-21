# Doppler initialization investigation

**Status: completed bounded work.** Follow [current status](../../../docs/status.md) before running any real-data command.

This first stage inventories the already frozen development windows. It does not
solve receiver velocity, change a seed, load truth, run fusion or score reserved
windows. Keep the GNSS-displacement initializer as control. The inventory uses
the RINEX approximate antenna position for the existing code usability mask;
counts do not establish four-state velocity rank, position quality or observability.

## Conventions verified

The clean RTKLIB-py revision is `5d8968d85902b94e29e5b221e5f7ba35b22ca8a4`.
Its `rinex.py` stores D1C directly in `obs.D[:, 0]` with the loader's `1C`
restriction. The Medium splitter header declares C1C/L1C/D1C/S1C on GPS L1.
Missing, unparsable and exact-zero Doppler all collapse to zero in this decoder;
the report conservatively calls only finite nonzero values present. It retains
code failures and missing Doppler rather than filtering failed epochs.

[IGS RINEX 3.04 section 3.4 and observation tables](https://files.igs.org/pub/data/format/rinex304.pdf)
define Doppler in Hz, positive for approaching satellites. Thus L1 observed
range rate is `-c / 1575.42e6 * D1C` (m/s). A candidate measurement model is
`-lambda*D = range_rate + receiver_clock_rate_mps - c*satellite_clock_drift_sps`.
Receiver velocity and receiver clock drift are separate unknowns: zero receiver
clock drift is not a valid default. Carrier atmosphere-rate and tracking effects
are not modeled by the current diagnostic helper.

Pinned `ephemeris.py:ephpos` computes unrotated transmit-time ECEF velocity in
m/s by a forward 0.001 s position difference. `satpos` returns this six-vector,
variance and a **scalar clock bias**, despite `satposs` documentation mentioning
drift. The second clock value `dtst` is discarded. `eph2pos` includes the
relativistic clock correction and excludes TGD. The inventory centrally
differences that same clock function at 0.01 s and 0.1 s on one fixed ephemeris;
it reports their difference in m/s. Do not reinterpret scalar bias as drift or
use only `f1` (which would omit relativity and quadratic-clock derivatives).

The synthetic helper differentiates the first-order ECEF Sagnac range:
`norm(s-r) + omega/c * (s_x*r_y-s_y*r_x)`. Tests compare it with independently
evaluated range differences for stationary and moving receivers, including
vertical motion, then check Doppler and both clock signs. These are mechanics
checks; a velocity solver and comparison to the full transmit-time code model
are still required before runtime use. Earth rotation must be applied once.

## Reproduce

From the repository root, use the existing clean component and raw inputs:

```sh
uv run pytest -q tests/test_doppler_investigation.py
COMPONENT=/absolute/path/to/RTKLIB-py
MEDIUM_RAW=/absolute/path/to/HK-Medium-Urban-1/raw
PLAN=/absolute/path/to/results/medium_workflow_01/plan/overview.json
uv run python experiments/completed/doppler_initialization/investigate.py \
  --component "$COMPONENT" \
  --observations "$MEDIUM_RAW/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs" \
  --navigation "$MEDIUM_RAW/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx" \
  --plan "$PLAN" --output results/doppler_initialization/inventory.json
```

The plan must contain only development selections. Indices and epoch bounds
are checked, and observation/navigation/plan hashes are recorded and checked
for changes during execution. Compare these hashes to the prior workflow
before interpreting results: this command does not independently authenticate
the plan or bind it to the earlier raw-input hashes. The loader may decode
preceding epochs but the script inspects only selected indices. It does not
read any previous graph, epoch audit or truth output.

Add `--smoke` and choose another output for one selected epoch (the smallest
selected source index); this explicitly sets `complete: false`. A full run
should retain all 60 selected epochs, including window 0210. Counts below four
remain failures for a future unconstrained velocity/clock solution. No fallback
to reference velocity or assumed stationary motion is permitted.

## Checked outcome

Agent checks: 102 tests and Ruff pass. One-epoch smoke at source index 80 found
seven C1C/D1C pairs usable at the header position. The largest clock-step
difference was `8.94e-10 m/s`. No full inventory or velocity accuracy evaluation
was run. Exact input, script and smoke hashes are in
[`records.doppler-initialization-mechanics`](../../../notes/evidence.json).

The user has completed the full inventory: all 60 selected epochs and input
hashes match. Usable pair counts are 5–7 (0100), 3 (0210), 4–6 (0540), 6–8
(0080), 4–5 (0300) and 5–9 (0480). Maximum clock-step discrepancy is
`2.28e-9 m/s`. Do not rerun this completed stage.

## Isolated velocity and receiver clock diagnostic

`solve.py` uses `evaluation/doppler.py`; runtime initialization does not import
or call it. It solves three antenna ECEF velocity components and receiver
clock rate in m/s by unweighted least squares with the first-order Sagnac
derivative above. Satellite clock drift enters as `+c*drift` on the corrected
observation side. No Doppler noise variance, robust loss or uncertainty estimate
is assumed. No IMU, truth, displacement seed or fused graph is loaded.

The primary diagnostic uses a separate GPS code position fix at each epoch,
seeded from the RINEX header with the existing initializer. Code variance
`100 m²` matches the existing diagnostic configuration; this constant does not
provide a Doppler weight or calibrated uncertainty. Position-dependent masks
are refreshed at each returned fix. A separate header-position solve exposes
position sensitivity; it is never substituted when the primary solve fails.
All velocities are also reported in the fixed ENU frame at the RINEX header.
Both position and velocity reuse GNSS data and are not statistically independent.

The script rejects incomplete inventories, changed raw/navigation/plan hashes,
unknown inventory-script hashes, missing/duplicate epochs and time mismatch.
It records all Python package source hashes. The exact original inventory script fingerprint from PR #19 is also recognized as explicitly historical inventory provenance, so completed inventory work need not be rerun; velocity states are recomputed with the current deterministic provider. Unknown fingerprints are refused. A complete run inspects only the
same 60 selected epochs, retaining failed windows. Outputs must use a new
directory outside inputs, prior inventory/plan and synced `sources/`.

The numerical condition guard `1e6` below is an explicit engineering guard,
chosen before inspecting the full velocity results. Rank uses NumPy's default
SVD machine-precision criterion. Neither guard certifies useful geometry or
physical accuracy; the condition number and singular values are always exposed.
Four satellites give zero residual degrees of freedom, so a near-zero fitted
residual cannot demonstrate a good velocity. There is no automatic velocity
magnitude, residual, reference-error or fallback policy.

From your local repository root, retain `COMPONENT`, `MEDIUM_RAW` and `PLAN`
from the inventory command and run:

```sh
uv run python experiments/completed/doppler_initialization/solve.py \
  --component "$COMPONENT" \
  --observations "$MEDIUM_RAW/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs" \
  --navigation "$MEDIUM_RAW/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx" \
  --plan "$PLAN" \
  --inventory results/doppler_initialization/inventory.json \
  --max-condition 1000000 --code-variance-m2 100 \
  --output results/doppler_velocity_01
```

Review **`results/doppler_velocity_01/review.json` first**. It contains retained
per-window status counts, first-epoch solutions, velocity ranges, conditioning,
residuals, zero-redundancy counts and header-position sensitivity. Detailed
per-epoch fixes, rejections and satellite-aligned residuals are in `epochs.json`,
whose hash is included in the review. Window 0210 should retain its position
failure and three-satellite header failure. Additional failures are possible;
do not remove windows or change policies to hide them.

For a smoke only, add `--smoke` and use a different new output directory. This
inspects source index 80 and marks the report incomplete. Agent validation:
115 tests and Ruff pass; tests independently finite-difference synthetic ranges
with known three-axis motion and both satellite/receiver clock terms. They also
cover rank loss, condition rejection, four-satellite residual overfitting,
nonfinite/missing data, provider clock units, ENU conversion, provenance guards
and retained failures. The agent ran only one selected real epoch for this
solver, not the full diagnostic. Source index 80 solved with rank four and
condition about 6.05; this is a numerical smoke, not accuracy validation.

After reviewing the user-run compact report, freeze a seed-comparison policy
(epoch choice, failure handling, position dependence and uncertainty) before
any runtime integration or subsequent development truth scoring. The existing
displacement initializer remains the control. The full transmit-time derivative
and atmosphere-rate limitations remain open; synthetic success does not resolve
those physical modeling questions.

## Foundation repair compatibility

Code and Doppler now share canonical zero-cursor ephemeris selection at the raw-code transmit estimate, retaining that record through clock correction/differencing. Inventory and older experiment writers reject output/input aliases and protected trees before loading, refuse existing outputs and create result files exclusively. Do not overwrite the completed inventory or velocity report. The current synthetic/contract suite has 146 passing tests and Ruff passes. A one-epoch repaired-provider smoke at source index 80 accepts the existing inventory with an explicit historical label; this does not establish full-run equivalence or fix physical velocity outliers. The next work is a targeted selection-impact comparison on the same frozen inputs, before any new initialization/fusion run.
