# Factor graph model

The model behind `gnss_imu_fgo.estimation.fusion.solve_batch`, as used by the full-sequence runner (`full_sequence.py`, frozen configuration `config/medium_full_sequence.yaml`, D32). Synthetic tests check its mechanics; the frozen baseline is its real-data acceptance (Stage B). The earlier version of this contract, with windowed-era context and links to the retired experiments, is at [commit 1f25d85](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/docs/runtime-fusion.md).

## Inputs and frames

- **`Frame`:** ECEF origin, ENU-to-ECEF rotation at that origin, and the signed IMU-origin-to-antenna lever arm in IMU body axes (RFU; [calibration contract](calibration-contract.md#lever-arm-d32)).
- **`Epoch`:** strictly increasing continuous GPS seconds and a deterministic `records_at(antenna_ecef)` callback (normally `GpsProvider.records`); every record's receive time must match the epoch within 1 µs.
- **`ImuSample`:** duration, specific force (m/s², body), angular rate (rad/s, body). Samples are ordered, non-overlapping, zero-order-held intervals whose durations sum to the GNSS interval within 1 µs; gaps above an explicit maximum are errors.
- **`Seed`:** body-to-ENU pose, ENU velocity, accel/gyro bias and clock per epoch, plus a required provenance string. Seeds are starting values only.
- **`Settings`:** continuous accel/gyro noise densities, GTSAM integration covariance, accel/gyro bias-walk densities, prior sigmas, code variance, gravity magnitude, maximum IMU gap, iteration limit. No AHRS measurement or truth enters the graph.

## States and factors

- **States per epoch:** IMU pose, ENU velocity, accel/gyro bias. Epochs with admitted code add a receiver clock (metres); epochs with Galileo or BeiDou add an independent offset relative to the GPS clock; epochs with Doppler add a clock-rate state (m/s). There are no clock-continuity or drift priors, and no interpolation of missing clocks. Code-free epochs report `clock_m: null`.
- **Priors:** Gaussian priors on the first pose, velocity and bias, centred on their seeds.
- **IMU:** GTSAM `ImuFactor` with continuous PSDs (density squared), fixed up gravity, actual sample durations and the interval's bias linearization point. `BetweenFactorConstantBias` with zero mean and per-axis sigma `bias_walk_density * sqrt(dt)` (accelerometer, then gyroscope): a discrete Brownian bias, not a bias-instability model. Fixed local gravity and a non-rotating local frame omit Earth rate, Coriolis and gravity variation.
- **Code:** for each admitted satellite, `antenna_ECEF = origin_ECEF + R_ECEF_ENU (p_IMU_ENU + R_ENU_BODY lever_BODY)`; residual = prediction minus corrected observation from the [measurement boundary](gnss-adapter.md), constant Gaussian variance by default (frozen baseline: 10 m sigma, L2). Galileo and BeiDou codes predict with `clock + offset`; each admitted Galileo or BeiDou epoch needs at least one GPS code (gauge anchor). The provider is refreshed at every trial antenna position. Pose derivatives are central differences (1e-4 rad, 0.1 m), including the refreshed atmosphere; the clock derivative is +1. An independent analytic test covers range, lever arm, Earth rotation and a position-dependent atmosphere.

### Doppler factors

- Direct range-rate factors for GPS L1 (`-c/f_L1 * D1C`), Galileo E1 (`-c/f_L1 * D1C`) and BeiDou B1I (`-c/1561.098 MHz * D2I`), built by `collect_multi_rates` on the admitted code support. Each `RangeRate` freezes the transmit-time satellite position and velocity, satellite clock drift, receive time and observed rate. Satellite velocity is the provider's for GPS and a ±10 ms central difference of the same ephemeris for BeiDou; clock drift is that difference for Galileo and BeiDou.
- Prediction: line-of-sight relative velocity, first-order Sagnac derivative, receiver clock rate minus `c * satellite_clock_drift`. Atmospheric-rate and transmit-time derivatives are omitted.
- **Lever arm (D32):** antenna velocity `v_ANT = v_IMU + R_ENU_BODY (omega_body x lever_BODY)`, with the measured gyro at the epoch (left-held, bias not removed; 0.01 rad/s changes the term by under 0.01 m/s). A nonzero lever without angular rates fails. Earth-rate terms in the lever velocity are omitted.
- One shared receiver clock-rate state per epoch for all systems (one oscillator), initialized at zero, no continuity prior, not coupled to the clock bias. Sigma is supplied explicitly (frozen baseline: 1 m/s, L2, an engineering assumption). Inter-system rate offsets, code/rate correlation and physical timing are not modelled or verified.
- Analytic Jacobians for translation, velocity and clock rate; the rotation Jacobian is a central difference (1e-4 rad); both are tested against independent differences.
- Missing, zero or non-finite recorded Doppler is excluded with a per-satellite reason; non-finite observations, duplicate satellites, timestamp mismatches and rates outside the code support fail. No residual- or truth-based deletion.

## Admission

Satellite admission is frozen at each seed, with rejection reasons kept. A selected measurement that disappears, duplicates or becomes invalid during optimization aborts; previously rejected observations are never admitted. Outputs declare `code_admission_schema: 1`, and each epoch's `admitted_satellites` must match its `code_residuals_m` before a graph is returned.

## Optimization and output

Levenberg–Marquardt with absolute and relative error tolerances 1e-8 and the supplied iteration limit. `status: optimized` means the numerical optimization finished, not that the navigation is acceptable. Outputs: iterations, limit flag, initial and final cost, per-epoch pose, velocity, bias, clocks, offsets, clock rate, code and Doppler residuals, admitted satellites and seed rejections. Solver and provider exceptions propagate.

## Covariance recovery

After optimization, `estimation/marginals.py` requests every pose covariance block from GTSAM. Position covariance is the IMU-origin ENU block (the Pose3 translation block rotated to ENU); it is not antenna-point covariance and not calibrated uncertainty. If GTSAM reports an indeterminate system, a dense QR fallback runs for short graphs only (≤ 256 state dimensions, ≤ 1024 factors, ≤ 8192 whitened rows): `A = QR`, `Cov = R⁻¹R⁻ᵀ` by triangular solve, never `AᵀA`, never truncation or jitter. Full numerical rank, finite entries, inverse residual ≤ 1e-8 and positive covariance are required. `covariance_diagnostics` reports `method: gtsam` or the fallback's rank and conditioning. With `require_marginals=False` (the full-sequence runner) a failed recovery is recorded and positions are kept. Local Gaussian marginals do not establish observability or calibrated uncertainty; check 3 (D35) tests that against truth.

## Per-observation code variances

`solve_batch(..., code_variances_m2=...)` takes one map {satellite: variance} per epoch, used for every admitted code instead of the constant variance; an admitted satellite without a declared variance fails. The map is computed before the solve and frozen. The full-sequence runner builds it from the optional `code_weighting` config block (`gnss/quality.py: shape_multiplier`: uniform, elevation, cn0, gogps; scale `base` or `match_baseline_geometric_mean`), and records the applied variances in `graph.json` and a summary in `summary.json`. Absent, the frozen baseline is unchanged. `code_loss=('huber' | 'cauchy', k)` (config block `code_loss`) wraps every code factor in that GTSAM M-estimator on the whitened residual; Doppler stays L2.

**From a file (adaptive cells).** `full_sequence --code-variances FILE --case NAME` reads the map from a JSON list with one {satellite: variance in m²} row per epoch, with exactly the admitted support. It records the file's hash in `summary.json` (`code_variances_file`). The comparison runner passes the VCE maps this way ([experiment](../experiments/uncertainty_model_comparison/README.md)).
**VCE output hook.** `--vce [NAME=]SPEC` estimates code variance components on the converged, linearized quadratic-loss graph after the solve, and writes `vce_code_variances_<NAME>.json` with its report. It does not change the solve; `--save-linearization` keeps the linear system for re-estimation (D51/D52). Estimator: `estimation/vce.py`, derivation in [the VCE checkpoint](../experiments/vce_feasibility/derivation.md).
**Covariance under a robust loss.** In Cauchy cells the reported marginals are the curvature at the robust solution, not a calibrated covariance (D53 G2-3).

## Optional controls (`GraphControls`)

Off by default; default calls are unchanged.

- Pin first-prior means, per-epoch code admission and per-edge IMU bias linearization points independently of starting values.
- `code_variances_m2`: one positive variance per admitted satellite and epoch, with exact coverage (Stage C classical and adaptive models).
- `huber_k`: wraps each code noise model in a GTSAM Huber loss on the whitened residual (Stage C robust losses).

Applied controls are recorded in the output. Variances and robust-weighted marginals are not calibrated uncertainty.

## Preparation

- `io.imu.xsens_stream` uses recorded GPS week/SOW and raw accel/gyro; `ImuStream` rejects duplicate, non-finite or non-increasing timestamps; `slice` left-holds on [t_i, t_i+1), splits at exact GNSS boundaries, checks source gaps before clipping and never extrapolates. The 0.02 s gap threshold is a diagnostic policy, not a validated synchronization tolerance.
- `estimation.prepare.prepare_batch` validates all interval support, converts antenna to IMU position by subtracting the rotated lever arm, and propagates seeds inertially with GNSS position/clock updates where a fix converges. No GNSS heading, automatic zero bias, AHRS factor or truth factor.
- The full-sequence runner (`build_seeds`) seeds positions from per-epoch GPS WLS antenna fixes, linearly interpolated where no fix converged (so the seed is a straight line across the 130 s gap), and converts them to IMU position with the AHRS attitude and the lever arm. Attitude comes from the Xsens AHRS, bias is zero. **Velocity seeds are the time gradient of the antenna positions** (`np.gradient`, then a 5-epoch median filter, `velocity_median_window`), used as IMU velocity without the lever-arm term `R (omega x lever)`, 0.91 m times the turn rate, so under about 0.5 m/s for urban turns up to 0.5 rad/s, against WLS-difference noise of metres per second. Seeds are starting values, except that the first epoch's velocity prior (10 m/s sigma) is centred on its seed. Truth is read only after optimization ([experiment](../experiments/full_sequence_baseline/README.md)).
