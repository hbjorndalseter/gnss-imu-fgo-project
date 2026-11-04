# Implementation map

`src/gnss_imu_fgo/` is the installable package (`uv sync`). It uses Python and GTSAM, with GNSS primitives from an external, pinned RTKLIB-py checkout that is loaded explicitly and not vendored (see [testing](testing.md#external-gnss-component)).

| Stage | Module | What it does / limits |
| --- | --- | --- |
| Read inputs | `io/medium.py`, `io/rinex.py`, `time.py` | Xsens IMU and ground-truth readers, RINEX navigation scan, GPS/UTC time conversions. GNSS observations are decoded through the external loader. |
| Slice IMU | `io/imu.py` | Strict GPS-timestamped slicing between GNSS epochs; source-gap checks; no extrapolation. |
| GNSS measurements | `gnss/load.py`, `gnss/provider.py`, `gnss/code_measurement.py`, `gnss/galileo.py`, `gnss/range_rate.py` | GPS C1C and Galileo E1 pseudoranges with satellite/correction data, Doppler range rates for all three systems (`collect_multi_rates`). Satellite orbit/clock state is cached per (epoch, satellite, code) because it does not depend on the receiver position; position-dependent terms are recomputed every call. BeiDou B1I lives in `gnss/beidou.py`, written in-repo because the pinned RTKLIB-py has BeiDou disabled; its orbits and clocks match C RTKLIB 2.4.3 `eph2pos` to under a micrometre (GEO and IGSO/MEO). GLONASS is not implemented. Model contract: [GNSS adapter](gnss-adapter.md). |
| Measurement weighting | `gnss/quality.py` | Classical variance factors (uniform, elevation, C/N0, goGPS) and the Huber weight; fed to the graph as per-observation variances (Stage C). |
| Adaptive weighting | `estimation/adaptive_reliability.py` | Stage C step 4 (D39): per-satellite reliability `m` (normalized per pass) and correlation inflation `f` from residual history, as per-epoch variance maps; truth-free, no file I/O. Driven by `experiments/stage_c_adaptive/compute_maps.py` and passed to `full_sequence.py --code-variances`. |
| Initialization | `estimation/initialize.py`, `estimation/bootstrap.py`, `estimation/prepare.py` | GNSS position/clock fix, truth-free position/velocity bootstrap, and state seeds for the graph. |
| Factor graph | `estimation/fusion.py`, `estimation/doppler.py`, `estimation/marginals.py` | Pose, velocity and bias states; pseudorange, optional Doppler (with lever-arm antenna velocity) and IMU-preintegration factors; batch solve; residuals and local covariance. Model contract: [runtime fusion](runtime-fusion.md). |
| Evaluate | `evaluation/fused.py`, `evaluation/rtklib_reference.py`, `evaluation/block_bootstrap.py`, `evaluation/credibility.py` | Reference interpolation and error metrics; RTKLIB scoring (exit criterion 2); gap-aware moving-block bootstrap; uncertainty credibility against truth (check 3, D35). |
| Full-sequence runner | `full_sequence.py` | Stage B runner (D28/D30): one 1 Hz batch graph over the whole Medium drive on the ordinary F9P, GPS+Galileo(+BeiDou) code with per-system clock offsets, GPS/Galileo/BeiDou Doppler, the dataset's front-antenna lever arm, IMU; IMU-only states where the receiver has no data. Assumptions in `config/medium_full_sequence.yaml`; scores with the RTKLIB scorer after optimization. |
| Windowed runner (legacy) | `baseline.py` | Windowed-era real-data diagnostic on the splitter receiver with `config/medium_diagnostic.yaml`. Superseded by `full_sequence.py`; kept for reproducing legacy runs. |

`tools/synthetic_fusion.py` and `tools/prepared_fusion.py` run the graph on an analytic synthetic trajectory with known initial conditions. They check mechanics, not real accuracy.

Defaults: constant code variance, independent receiver clocks per epoch, no clock-drift factor. Optional per-observation variances, Huber loss, direct Doppler factors, Galileo and BeiDou codes are implemented but off by default in `solve_batch`; the full-sequence config turns on Galileo, BeiDou and Doppler. Not yet implemented: GLONASS, carrier phase or TDCP factors, sliding-window fusion, learned weighting.
