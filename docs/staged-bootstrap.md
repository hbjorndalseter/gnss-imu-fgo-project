# Staged GNSS position/velocity bootstrap

This is an offline, truth-independent initialization experiment on the original
six frozen UrbanNav development windows. It borrows the staged GNSS-to-fusion
approach examined in the [dataset assessment](dataset-assessment.md), without
copying smartphone-specific clock repairs, offsets or tuned thresholds.
Runtime initialization/fusion and all original results remain unchanged.

## Model and scope

Each epoch has eight antenna ECEF states: position (3), velocity (3), receiver
clock bias in metres and clock rate in metres/second. The batch fits checked
pseudorange and first-order Doppler observations and the inter-epoch residual

`p[j+1] - p[j] - dt * (v[j] + v[j+1]) / 2`.

This trapezoidal motion term constrains kinematic consistency; it does not
assert constant velocity. There is no IMU, attitude, bias, initial-state prior,
clock continuity, robust loss or satellite deletion. A bootstrap from these GNSS
observations is not an independent prior on the same observations in fusion.

The [frozen policy](../config/medium_bootstrap.json) uses code sigma 10 m (the
existing diagnostic code scale), Doppler sigma 1 m/s and motion sigma
0.1/1/10 m. The latter two are **uncalibrated sensitivity assumptions**, declared
before real fitting. Report every case; do not select a case using smaller
residuals or reference errors. No estimated covariance or chi-square acceptance
is claimed from these scales.

A bounded backtracked Gauss–Newton solve refreshes code corrections/elevation at
each trial position. Symmetric 0.1 m differences include atmospheric position
derivatives. Rate derivatives use the separately checked fixed-transmit-state
model. Report singular values, scaled Jacobian rank/conditioning, residuals,
iterations and per-epoch measurement redundancy. The numerical stopping bound
is componentwise 0.001 m for position/clock and 0.001 m/s for velocity/clock rate.
It is not a measurement-quality threshold.

Admissions are frozen at the archived per-epoch code solution. An admitted code
becoming invalid aborts that case rather than disappearing from the objective.
Each Doppler record uses the current deterministic provider's transmit state
and satellite-clock drift. Two declared starting points are run for every case;
all outcomes are retained and neither replaces the other. The initial code
geometry must independently have rank four. The known three-satellite window
is retained as a failure, not filled using the motion hypothesis.

## Inputs and reproduction

The runner reuses the saved isolated Doppler position/velocity fits as starting
values; it does not rerun the completed isolated diagnostic. It verifies detail
hash, original raw hashes, selected indices/times and unchanged loader/code/
position-initializer sources. Historical provider provenance is retained, not
retroactively recertified. Current observations, code admissions and rate states
are recomputed for this new batch.

The earlier Doppler command bound the original compact `plan/overview.json`;
the workflow batch bound full `plan/plan.json`. Both hashes are preserved and
selected windows/split must agree exactly. The full plan/batch guard still
checks development membership and source compatibility. Decoded times are
checked for all 60 epochs, including failed windows.

```sh
uv run python -m gnss_imu_fgo.evaluation.bootstrap \
  --workflow /absolute/path/to/results/medium_workflow_01 \
  --doppler /absolute/path/to/results/doppler_velocity_01 \
  --component "$COMPONENT" \
  --observations "$MEDIUM_RAW/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs" \
  --navigation "$MEDIUM_RAW/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx" \
  --config config/medium_bootstrap.json \
  --output results/staged_bootstrap/new-fit
```

Choose a fresh protected output. Each window JSON retains states, admission,
policies, both starting-point solutions, costs and residuals. `review.json`
binds all window files and input/source/config hashes and reports all failures
and sensitivity cases. `complete` means execution completed, not that every
case solved or a runtime seed was accepted. `failure.json` retains a fatal
provenance/input error. Raw inputs and old workflows are unchanged.

## Separate post-fit reference evaluation

The fitting command cannot load truth. Only after its outputs and settings are
frozen, run this separate post-fit command:

```sh
uv run python -m gnss_imu_fgo.evaluation.bootstrap_reference \
  --bootstrap results/staged_bootstrap/new-fit \
  --workflow /absolute/path/to/results/medium_workflow_01 \
  --doppler /absolute/path/to/results/doppler_velocity_01 \
  --truth "$MEDIUM_RAW/ground_truth/UrbanNav_TST_GT_raw.txt" \
  --max-reference-gap-s 1.1 \
  --output results/staged_bootstrap/new-reference
```

This checks original truth/plan/seed hashes and every frozen window hash before
loading reference data. It fits nothing, retains all cases and failed windows,
and reports bootstrap versus saved per-epoch code positions on identical epoch
support. All Q categories are retained. Antenna versus raw exported reference
point remains unresolved; these are diagnostic discrepancies, not calibrated
accuracy. Endpoint reference displacement and integrated velocity are interval
averages, not independent instantaneous velocity truth. No case is selected or
configuration updated after reference inspection.

## Initial result and next use

The first successful full fit retained 60 epochs: all 15 cases over five windows
converged from both starting points; window 0210 remained failed for all three
sensitivities. In 0540, the first up velocity moved from the saved five-second
position-difference seed's +117.996 m/s to about -0.16..-0.20 m/s. Other windows
retain substantial vertical velocity, so numerical agreement and smoother motion
alone cannot establish accuracy. This is an alternative bootstrap, not a new
accepted fused baseline.

Final fit, reference diagnostics, complete test/CLI logs and artifact hashes are
stored under `results/staged_bootstrap/` and recorded in
`records.staged-gnss-bootstrap` in [evidence](../notes/evidence.json). Earlier
attempts remain visible: `run01` refused the full/compact plan hash mismatch;
`run02` is the exploratory full fit. No old provenance guard was weakened.
