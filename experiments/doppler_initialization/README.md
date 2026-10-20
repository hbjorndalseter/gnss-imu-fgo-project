# Doppler initialization investigation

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
uv run python experiments/doppler_initialization/investigate.py \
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
[`records.doppler-initialization-mechanics`](../../notes/evidence.json).

Next: review the full compact inventory, implement an isolated velocity/clock
least-squares diagnostic with explicit rank/conditioning/failure reporting,
validate it on independently generated known-motion observations, then freeze
the comparison and failure policy before any development truth scoring.
