# Implementation map

`src/gnss_imu_fgo/` is the active package installed by `uv sync`. Experiments and tests import it; it is not an obsolete scaffold. Current implementation uses Python/GTSAM with an explicitly loaded, pinned external RTKLIB-py source checkout for GNSS primitives. This checkout is not vendored or installed into the dependency lock. Native `pntpos` is not used for runtime acceptance.

| Stage | Implementation | Status / limitation |
| --- | --- | --- |
| Read inputs | `io/medium.py`, `io/rinex.py`, `time.py` | Xsens/truth, audit-only GeoRINEX and time conversions; production GNSS decoding is through the external loader |
| Slice IMU | `io/imu.py` | Strict GPS timestamps, exact boundaries, left-held samples, source-gap checks, no extrapolation |
| GNSS measurements | `gnss/load.py`, `provider.py`, `code_measurement.py` | GPS C1C/S1C, refreshed satellite/correction data, explicit validity and variance; [contract](gnss-adapter.md) |
| Position/clock seed | `estimation/initialize.py` | Approximate antenna ECEF required; numerical convergence separate from quality |
| Prepare state seeds | `estimation/prepare.py` | First GNSS fix plus supplied attitude/velocity/bias/provenance; later GNSS positions and inertial prediction |
| Batch graph | `estimation/fusion.py` | Pose/velocity/bias, code and clock factors, IMU/bias evolution, residuals and IMU-position marginals; [contract](runtime-fusion.md) |
| Audit/evaluate | `audit.py`, `evaluation/rtklib_reference.py` | Input coverage and historical GPS-only reference evaluation; historical scoring retained; new fused diagnostic interpolation/metrics live in `evaluation/fused.py` |

Flow: timestamped IMU + GNSS callbacks → strict interval slicing → explicit seed preparation → short batch graph → trajectory/residuals/local covariance. `experiments/prepared_fusion/run.py` exercises this path on synthetic data. It uses known synthetic initial conditions. `baseline.py` now wires real inputs, a frozen diagnostic configuration, explicit AHRS/GNSS/zero-bias seed hypotheses, fusion and post-fit raw-reference reporting; see [the real run guide](real-baseline.md). There is still no calibrated acceptance claim.

Default fusion uses constant code variance, independent clocks at observed epochs and no clock drift factor. Optional exact per-observation variance maps and standardized Huber loss are implemented for the [bounded classical comparison](observation-quality.md); defaults remain unchanged. Adaptive weighting must preserve the declared controls and comparison policy. Multi-GNSS, fused Doppler/TDCP/carrier factors, sliding-window fusion and learned weighting remain future scope. The offline Doppler/bootstrap diagnostics do not add those factors to fusion. A paper-facing GNSS-only arm is paused. The [saved system contrast](fusion-contribution.md) required no new comparator fit; the [active diagnosis](status.md#planned-steps-for-the-next-conversation) now targets vertical objective balance at saved states.

Older feasibility/discrepancy/calibration and adapter scripts remain reference/reproduction tools; tests and C-reference generation still use them. Their existence does not make them the runtime pipeline. [Evidence](../notes/evidence.md) separates historical checks from present acceptance.

`baseline.py` is the real-data CLI; `evaluation/fused.py` supplies bounded reference interpolation, qualified/common-epoch/Q-stratified metrics. The CLI saves failure evidence and source/input/config provenance, checks repeated outputs and never selects calibration by truth error.

An isolated Doppler velocity/clock diagnostic now lives in `evaluation/doppler.py`, invoked only by [the Doppler experiment](../experiments/doppler_initialization/README.md#isolated-velocity-and-receiver-clock-diagnostic). It is not connected to runtime initialization or the fusion graph. Its first-order rate model, geometry checks and synthetic validation do not establish physical velocity accuracy or calibrated uncertainty.
