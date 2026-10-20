# Baseline capability requirements

Implementation foundation is open under D03/D04/D06 in [decisions](decisions.md). The requirements below support the options assessment; language, library, solver and module layout are not final choices. Current progress lives in [status](status.md).

## Existing assets for assessment

`io/medium.py` reads Xsens and truth text and converts DMS coordinates; `io/rinex.py` loads GPS C1C/S1C and indexes navigation record times. `time.py` makes GPS calendar and UTC distinctions explicit. `audit.py` checks input existence, cadence, overlap and broad navigation coverage. The navigation scan does not propagate satellite states or establish ephemeris validity. `evaluation/rtklib_reference.py` matches GPST XYZ solutions to truth within 0.5 s and computes position errors; it does not assess covariance credibility. `config/medium_baseline.yaml` is an input inventory, not a runnable estimator.

The [GPS C1C adapter](gnss-adapter.md) now implements normalized observation validation, explicit correction/residual/variance accounting and rejection reasons. The pinned provider and position/clock initializer are implemented; no ambiguous mounting values are applied.

## Pipeline and implemented synthetic graph

Target pipeline: raw inputs → explicit time/frame conversion → GPS satellite position/clock and corrections → per-satellite pseudorange factors + IMU preintegration/bias factors → short batch graph → trajectory, residuals and covariance → independent evaluation. Assess whether to reuse, adapt or replace existing components. Batch/window strategy depends on the chosen foundation and demonstrated runtime needs.

Candidate state at GNSS epochs: position, velocity, attitude, accelerometer/gyro bias and receiver clock bias in metres. Clock drift is conditional on an explicit temporal or Doppler model. Specify prior and bias evolution models before coding. GPS L1 code first is a provisional simplification. Select observables with the foundation decision; multi-GNSS, Doppler, TDCP and carrier phase require explicit justification and validation.

Specify WGS84 satellite/receiver positions, Earth rotation treatment, gravity, body/navigation frames, quaternion convention and GNSS antenna/IMU/truth reference points. A candidate pseudorange prediction is geometric antenna-to-satellite range + receiver clock bias − c·satellite clock offset + atmospheric/code corrections, with transmit-time and Earth-rotation conventions documented to prevent double correction.

The weighting interface supplies a positive bounded variance in m² per observation, with feature provenance and a deterministic fallback for absent C/N0/history. Robust loss is a separate setting. Ground truth is evaluation input, not a reliability feature. Adaptive updates must document whether they use past information or offline smoothing and prevent evaluation leakage.

Marginal position covariance must be transformed to the same evaluation frame/reference point as error. Record whether it comes from Gaussian linearization, a robust Hessian or adaptive weights; these are not automatically calibrated posteriors. Confirm gauge/prior constraints and numerical conditioning before interpreting uncertainty.

[Runtime fusion contract](runtime-fusion.md) documents the implemented short batch graph, explicit inputs, models, outputs and synthetic-only validation. Timestamp slicing and real-data initialization/calibration are still required before real fusion.
