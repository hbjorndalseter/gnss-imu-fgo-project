# Short batch GNSS/IMU graph

**Implemented and synthetic-tested; not an accepted real-data baseline.** Runtime API is `gnss_imu_fgo.estimation.fusion.solve_batch`. [Runnable example](../experiments/completed/synthetic_fusion/run.py) constructs all inputs. No new library or sensor-calibration defaults are introduced.

## Input and frame contract

- `Frame`: caller-supplied ECEF origin, proper ENU-to-ECEF rotation and signed IMU-origin-to-antenna vector in IMU body axes. Caller must establish that rotation actually defines ENU at that origin; a matrix check alone cannot establish physical frame provenance.
- `Epoch`: strictly increasing continuous GPS seconds and a deterministic `records_at(antenna_ecef)` callback returning normalized GPS records. A real caller can use the checked `GpsProvider.records`. Every record's receive time must match the epoch within 1 µs. No bare seconds-of-week or UTC accepted implicitly.
- `ImuSample`: actual duration, specific force in body m/s², body angular rate in rad/s. Samples are ordered, nonoverlapping zero-order-held intervals partitioned by the caller, with durations summing to the exact GNSS interval within 1 µs. Gaps above an explicit maximum are errors. This API does not read timestamps or discover duplicated samples; `io/imu.py` now validates original timestamps and supplies exact boundary slices. Physical time-alignment/latency validation remains open.
- `Seed`: Pose3 mapping IMU body to local ENU, ENU velocity, accel/gyro bias, clock metres at each epoch, plus a required initialization-provenance string for the run. `estimation/prepare.py` now generates seeds from a first GNSS position plus supplied attitude/velocity/bias and their provenance; their real observability/uncertainty remains unresolved.
- `Settings`: positive continuous accel/gyro densities, GTSAM integration covariance, accel/gyro bias-walk densities, prior sigmas, fixed code variance, gravity magnitude, maximum IMU gap and optimizer iteration limit. Real UrbanNav coefficient conversion remains unresolved. No AHRS measurement or truth enters the graph API.

## States and factors

Each epoch has IMU pose, ENU velocity and accel/gyro bias. Epochs with admitted code also have an independent clock bias in metres; code-free epochs return `clock_m: null`. By default there is no clock drift/evolution prior, Doppler or interpolation of missing clocks. The optional direct-rate extension below adds independent clock-rate states only where rates are present.

First pose, velocity and bias receive explicit Gaussian priors centred on their supplied seeds. Between epochs, GTSAM `ImuFactor` uses continuous accel/gyro PSDs (density squared), fixed up gravity, the actual sample durations and the interval's bias linearization seed. `BetweenFactorConstantBias` uses zero mean increments and per-axis sigma `bias_walk_density * sqrt(elapsed_seconds)`. The bias order is accelerometer then gyroscope. This is a discrete Brownian-bias model, not a translation of published bias-instability coefficients. One bias is assumed over each IMU preintegration interval; GTSAM supplies its bias correction at optimization.

For each admitted satellite:

`antenna_ECEF = origin_ECEF + R_ECEF_ENU * (position_IMU_ENU + R_ENU_BODY * lever_BODY)`.

The factor uses prediction minus corrected observation from the existing measurement boundary, with constant Gaussian code variance. Clock, group delay, Earth rotation and atmosphere stay under that boundary's correction contract. Every factor evaluation refreshes its provider at the trial antenna position. Pose derivatives use central differences (rotation step 1e-4 rad, translation 0.1 m), including refreshed atmosphere. Clock derivative is +1. An independent analytic derivative test covers geometric range, lever arm, Earth rotation and a position-dependent atmosphere field. Finite differences and repeated provider evaluations are intentionally simple and potentially expensive; no full-drive throughput claim is made.

Satellite admission is frozen at each seed and rejection reasons are retained. A selected measurement disappearing, duplicating or becoming invalid aborts explicitly; it does not silently change the cost function. Previously rejected observations are not admitted during optimization. Seeds near elevation-policy boundaries may therefore require a separately justified admission policy before real use.

## Output and limitations

Levenberg–Marquardt uses explicit absolute/relative error tolerances 1e-8 and the supplied iteration limit. `status: optimized` records completion of numerical optimization, **not navigation quality acceptance**. Iteration count, limit flag, initial/final cost, per-epoch trajectory/rotation/velocity/bias/clock, final code residuals and seed rejection reasons are returned. Solver, provider and singular-marginal exceptions propagate; they do not produce a successful result.

Marginal position covariance is the IMU-origin ENU covariance: rotate the Pose3 local translation block into ENU. It is not antenna-point covariance, and it is not calibrated uncertainty. Proper antenna covariance would also include lever-arm/attitude terms. Finite positive IMU-position marginals and finite final cost are required. Short fixed local gravity and a nonrotating local frame omit Earth-rate/Coriolis/gravity variation; their acceptability on a chosen real segment is still untested.

Run `uv run python experiments/completed/synthetic_fusion/run.py --output results/synthetic_fusion/report.json`, `uv run pytest`, and `uv run ruff check .`. The experiment includes acceleration, a tilted body, nonzero antenna offset, known nonzero sensor biases, changing clocks and one code-free epoch; it repeats the outage case and compares the full numerical output excluding runtime. Separate tests check yaw rotation, bias whitening/time scaling, invalid gaps/coverage, code Jacobians and increased marginal covariance with larger code noise. Ideal noiseless data and known first pose/velocity/bias make this a mechanics check, not a bias-identification, Monte Carlo consistency or real positioning result.

## Timestamp preparation

`io.imu.xsens_stream` uses recorded GPS week/SOW and raw accel/gyro only. `ImuStream` rejects duplicate/nonfinite/non-increasing timestamps; `slice` left-holds values on [t_i,t_i+1), splits at exact GNSS boundaries, checks original source gaps before clipping and forbids extrapolation. The final timestamp bounds support rather than permitting a last-sample hold forever. Returned indices/gap diagnostics expose source coverage.

`estimation.prepare.prepare_batch` validates all interval support before solving the first GNSS seed. `InitialConditions` requires approximate antenna ECEF, body-to-ENU rotation, ENU velocity, accel/gyro bias, clock seed and nonempty provenance for antenna/attitude/velocity/bias. First GNSS convergence is required. Antenna position is converted to IMU position by subtracting the rotated lever arm. Later states use inertial prediction with GNSS position/clock updates when converged; insufficient satellites retain the inertial seed and carried clock starting guess, explicitly reported. Rank/exhaustion failures stop. No GNSS heading, gravity-only attitude estimator, automatic zero bias, AHRS or truth factor is introduced. `solve_prepared` checks epoch/slice matching and appends initialization and slicing diagnostics to graph output.

[Testing guide](testing.md) exercises timestamp preparation through fusion and separately checks real Medium boundaries without running real fusion. The recorded 0.02 s gap threshold is a diagnostic policy, not validated hardware synchronization tolerance.

## Real-data command

`python -m gnss_imu_fgo.baseline` now connects these APIs to real Medium inputs under an explicitly diagnostic, hash-pinned protocol. It supplies a disclosed AHRS initial seed, offline GNSS displacement velocity and zero-bias hypothesis, then evaluates only after optimization. See [real-baseline guide](real-baseline.md) for commands, output semantics and unresolved scientific gates.


## Short-graph covariance recovery

After optimization, `estimation/marginals.py` first requests all pose covariance blocks from GTSAM. A GTSAM indeterminate-system exception during construction or block extraction enables a dense QR fallback for short graphs only (<=256 state dimensions, <=1024 factors, <=8192 whitened rows). Other errors propagate. Explicit `Values.dims()` ordering maps each tangent block, including independent clocks and bias/velocity variables.

For whitened Jacobian `A = QR`, compute the inverse of the upper-triangular R with a triangular solve, then `Cov = R^-1 R^-T`. This avoids forming `A^T A`. SVD is used only to check numerical rank and report conditioning, never to truncate singular values or form a pseudoinverse. Full numerical rank at `eps * max(rows, columns) * largest_singular_value`, finite entries, a triangular inverse residual <=1e-8 and positive full covariance are required. Covariance blocks remain in each Pose3's local rotation/translation tangent order; position blocks are rotated to ENU as before.

Graph output includes `covariance_diagnostics`; successful default calls report `method: gtsam`. Fallback diagnostics retain rank, singular range, condition number, inverse residual and the original exception. The optimizer, factors, settings and solution are unchanged. A truly rank-deficient or oversized case fails rather than receiving jitter, damping or invented priors. These numerical checks do not establish physical observability, calibrated uncertainty or full-drive scalability.

## Admission and artifact integrity

Graph outputs now declare `code_admission_schema: 1`; every epoch carries its original `admitted_satellites` as well as `code_residuals_m`. Their sets must match before a graph is returned. Code-free epochs have empty lists/dictionaries and a null clock. The baseline runner binds `preparation.json` and every repeated `graph-N.json` by SHA-256 in the case metadata retained in `summary.json`. These hashes are recorded before evaluation and are checked by the post-run audit against the original summary. Current audits count expected and actual replayed measurements and reject missing/extra residuals; final-position usability is not substituted for the original seed admission. Existing unbound historical runs are not retroactively upgraded.

## Controlled starting-point experiments

`solve_batch(..., controls=GraphControls(...))` explicitly pins first prior means, per-epoch code admission and per-edge IMU integration biases independently of starting states. Default callers retain their existing seed-based behavior and output. Missing/invalid controlled admissions fail; code-free epochs retain no clock. Controlled output records the applied priors/support/bias points. The [fusion seed comparison](../experiments/completed/fusion_seed_comparison/report.md) uses this to distinguish warm-start changes from recentered prior means without changing noise or adding factors. It does not provide calibrated priors or certify historical graphs.

## Explicit classical code-noise policies

`GraphControls.code_variances_m2` optionally supplies one positive finite variance per admitted satellite/epoch, with exact support coverage. `GraphControls.huber_k` optionally wraps each scalar code noise model in GTSAM Huber loss on its whitened residual. Default calls retain uniform Gaussian code factors. Controlled metadata records applied maps/loss; code-free epochs remain code-free. The [observation-quality comparison](../experiments/completed/observation_quality/report.md) freezes weights independently of final estimates and crosses classical models with robust loss. These variances and robust-weighted local marginals are not calibrated uncertainty.

## Optional direct Doppler measurements

`solve_batch(..., doppler=DopplerControls(...))` adds direct GPS L1 range-rate factors to the existing pose/velocity graph. Omitting the argument preserves the original output/model. `RangeRate` freezes each satellite's transmit-time ECEF position/velocity, satellite clock derivative, receive GPS timestamp and observed range rate `-c/f_L1 * Doppler_Hz`. Predictions use LOS relative velocity, the existing first-order Sagnac derivative and receiver clock rate minus `c * satellite_clock_drift`. Analytic pose-local, ENU-velocity and clock-rate Jacobians are tested against independent differences and the prior standalone observable equation. Atmospheric-rate and transmit-time derivatives remain omitted as in the declared checked diagnostic rate model.

The extension currently **requires an explicit zero IMU-to-antenna lever arm**. It does not pretend IMU velocity is antenna velocity with a nonzero rotating offset. Nonzero lever arms require a separate angular-rate convention/model. Nonfinite observations, duplicate satellites, timestamp mismatches and rate support outside frozen code admissions fail. Missing/zero/nonfinite recorded Doppler is excluded with a retained per-satellite reason by `collect_rates`; no residual- or truth-selected deletion occurs.

Each epoch with rates has an independent receiver range-clock-rate state in m/s, initialized at zero. It has no continuity prior and no artificial coupling to the pseudorange clock bias. Rate-free epochs add no clock-rate variable and report null clock rate. The caller supplies a positive finite sigma explicitly; the bounded correction uses 1 m/s and L2 as an engineering assumption inherited from prior diagnostics, not calibrated noise. Rate/code correlation and physical timing remain unverified.

Outputs add clock rate, Doppler residuals, admitted rate satellites, sigma and schema only when enabled. Position marginals remain local numerical information, not calibrated uncertainty. The [frozen correction protocol/results](../experiments/completed/fusion_contribution/report.md#doppler-correction-on-the-original-development-support) retain the unchanged baseline and all failures; no runtime default replacement is made.

## Optional Galileo E1 code boundary

`load_gps_galileo` opts into GPS C1C/S1C plus Galileo E1 C1C/S1C; `load_gps` remains GPS-only. `GalileoCode` retains the I/NAV data-source bits, selected E1/E5b BGD, SISA metres and health mask. `evaluate_galileo` uses the common scalar code geometry with Galileo PRN/SISA/source validation, while `evaluate_code` preserves GPS-only semantics. The provider scans immutable I/NAV messages with unambiguous E1/E5b clock source before nearest-TOE selection; health/staleness rejection occurs on that selected message, without falling back to an older healthy message. Full nonzero health masks are conservatively rejected; no signal-specific relaxation is claimed. GPSA/B Klobuchar at the shared E1/L1 frequency is an explicit approximation, not native NeQuick correction. No additional GST/GPS offset is applied to RINEX GPS-tagged epoch/week values; the independent code offset absorbs inter-system clock/hardware terms.

Pass a finite `galileo_offsets_m` vector of epoch starting values to `solve_batch` to enable Galileo. Each admitted Galileo epoch adds an independent scalar `g` relative to GPS clock `c`, and its code factor predicts using `c+g`. There is no offset prior, continuity factor or Galileo rate state. At least one admitted GPS code is required at each admitted Galileo epoch to avoid the two-clock gauge; an epoch without Galileo has no `g` variable. This conservative anchor requirement is not a full observability/geometry guarantee; normal marginal/rank failures still remain explicit. An absent extension leaves the existing GPS graph unchanged; an enabled extension with no Galileo leaves the entire tested GPS report identical.

Mixed record order matches decoded observation row order. Existing GPS rate collection is supported only with GPS-filtered code support; Galileo rates are refused. GPS-code/IMU/GPS-Doppler factors and zero-lever rate restriction retain their meanings. Galileo code factors still support the explicit code lever arm. Initializer/real-run CLI/default policies are unchanged; supplying validated seeds remains the caller's responsibility. A new five-window comparison must freeze controls before execution; the previously failed 0210 needs separately specified initialization and coverage reporting.

[Boundary verification and reproduction](../experiments/completed/fusion_contribution/report.md#galileo-e1-boundary-verification) records the independent C observables, scalar tests, separate-clock synthetic recovery, GPS parity and remaining limits. Engineering parity is not physical acceptance or an accuracy improvement result.
