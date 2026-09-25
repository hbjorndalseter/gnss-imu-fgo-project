# Medium Urban baseline: input audit

Run the audit with `uv run python -m gnss_imu_fgo.audit`. It writes a detailed local report to `results/medium_baseline/input_audit.json`. The raw inputs and generated report are excluded from Git.

## Receiver choice

| Input | Epochs | GPS C1C observations | Epochs with ≥4 GPS C1C | Largest gap |
| --- | ---: | ---: | ---: | ---: |
| `ublox.f9p.splitter` (first baseline) | 786 | 4,554 | 753 | ~1 s |
| `ublox.f9p` (outage experiment) | 657 | 3,792 | 635 | 131 s |

Both files cover the same drive. The original F9P file has no observations between GPS seconds-of-week 96150.005 and 96281.005, giving 130 missing nominal one-second epochs. This matches the [dataset's documented F9P blackout](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/11). The splitter file has no comparable gap, so it is the first receiver for a continuous baseline. The dataset lists two F9P receivers; verify which antenna and lever arm belong to this file before interpreting sub-meter errors. Reproduce the outage audit with `uv run python -m gnss_imu_fgo.audit --config config/medium_f9p_outage.yaml`.

## Shared timing and data checks

- GPS week: 2158. The IMU and ground-truth paired timestamps consistently show GPS time 18 seconds ahead of UTC.
- Xsens IMU: 314,194 samples, median spacing 0.002498 s (about 400 Hz), largest gap 0.010218 s.
- Ground truth: 787 samples at 1 Hz. Its horizontal path length is 3,639.5 m after converting DMS coordinates, consistent with the dataset's published 3.64 km. Its quality field takes values 1–4; their meaning has not yet been confirmed.
- Continuous baseline overlap across GNSS, IMU, and ground truth: GPS seconds-of-week 95593.549–96378.006.
- The downloaded navigation file has nearby records for all GPS satellites with C1C observations. This is a coverage check, not validation of each ephemeris or correction.

## Calibration needed before estimation

The [UrbanNav Medium documentation](https://github.com/IPNL-POLYU/UrbanNavDataset) identifies the IMU as an Xsens MTi-10 and ground truth as postprocessed SPAN-CPT. Its [extrinsic file](https://raw.githubusercontent.com/IPNL-POLYU/UrbanNavDataset/master/UrbanNav-HK-Medium-Urban-1/extrinsic.yaml) says the body frame is fixed at the IMU, with x right, y forward, and z up. It lists an antenna-to-IMU translation with components (0, 0.86, -0.31) m, measured manually to roughly 0.1 m, and a separate 0.14 m vertical offset for SPAN. Confirm the transform direction and both reference points before applying these values.

The [Xsens noise file](https://raw.githubusercontent.com/IPNL-POLYU/UrbanNavDataset/master/UrbanNav-HK-Medium-Urban-1/xsens_imu_param.yaml) supplies gyro and accelerometer noise parameters. Confirm the definitions and units of `gyr_n`, `gyr_w`, `acc_n`, and `acc_w` before turning them into GTSAM preintegration covariances.

## Next validation gate

Build an independently checked GNSS-only pseudorange solution on a short continuous section using the splitter file. Verify satellite states, transmit-time iteration, clocks, atmospheric terms, coordinate frames, and solution error before adding IMU factors. Keep ground truth out of the pseudorange fit; use it for initialization only if explicitly documented and for final evaluation.
