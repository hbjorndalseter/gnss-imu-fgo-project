# Implementation map

`src/gnss_imu_fgo/` is the installable package (`uv sync`). It uses Python and GTSAM, with GNSS primitives from an external, pinned RTKLIB-py checkout that is loaded explicitly and not vendored (see [testing](testing.md#external-gnss-component)).

| Stage | Module | What it does / limits |
| --- | --- | --- |
| Read inputs | `io/medium.py`, `io/rinex.py`, `time.py` | Xsens IMU and ground-truth readers, RINEX navigation scan, GPS/UTC time conversions. GNSS observations are decoded through the external loader. |
| Slice IMU | `io/imu.py` | Strict GPS-timestamped slicing between GNSS epochs; source-gap checks; no extrapolation. |
| GNSS measurements | `gnss/load.py`, `gnss/provider.py`, `gnss/code_measurement.py`, `gnss/galileo.py`, `gnss/range_rate.py` | GPS C1C and Galileo E1 pseudoranges with satellite/correction data, Doppler range rates. GLONASS and BeiDou are not implemented. Model contract: [GNSS adapter](gnss-adapter.md). |
| Measurement weighting | `gnss/quality.py` | Declared constant, elevation and C/N0 variance policies and the Huber weight; used in Stage C. |
| Initialization | `estimation/initialize.py`, `estimation/bootstrap.py`, `estimation/prepare.py` | GNSS position/clock fix, truth-free position/velocity bootstrap, and state seeds for the graph. |
| Factor graph | `estimation/fusion.py`, `estimation/doppler.py`, `estimation/marginals.py` | Pose, velocity and bias states; pseudorange, optional Doppler and IMU-preintegration factors; batch solve; residuals and local covariance. Model contract: [runtime fusion](runtime-fusion.md). |
| Evaluate | `evaluation/fused.py`, `evaluation/rtklib_reference.py` | Reference interpolation and error metrics; scoring of an RTKLIB solution against UrbanNav truth (exit criterion 2). |
| Real-data runner | `baseline.py` | Wires real Medium inputs, the frozen assumptions in `config/medium_diagnostic.yaml`, seeds and fusion, then scores against the reference. Still windowed; to be adapted to the full sequence. |

`tools/synthetic_fusion.py` and `tools/prepared_fusion.py` run the graph on an analytic synthetic trajectory with known initial conditions. They check mechanics, not real accuracy.

Defaults: constant code variance, independent receiver clocks per epoch, no clock-drift factor. Optional per-observation variances, Huber loss, direct Doppler factors and Galileo codes are implemented but off by default. Not yet implemented: GLONASS/BeiDou, carrier phase or TDCP factors, sliding-window fusion, learned weighting.
