# Medium sensor and reference contract

Conventions and values the full-sequence baseline uses, and the physical items that are still open. Do not turn an open item into a silent default. The provenance investigation behind these rules (windowed era, splitter receiver, bounded mounting arithmetic, real-run reviews) is kept at [commit 1f25d85](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/docs/calibration-contract.md), with its evidence log beside it.

## Inputs and timing

| Item       | Contract                                                                                                                                                                                                                                                    | Status                                                                                                                                                                                                                                                                                                      |
| ---------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GNSS       | Ordinary F9P (`ublox.f9p.obs`, front u-blox antenna, D30): GPS C1C, Galileo E1, BeiDou B1I code, C/N0 and Doppler at 1 Hz, GPS week 2158; GPS seconds kept explicitly. The splitter F9P (rear geodetic antenna shared with truth) is a secondary check only | Verified stream. The 130 s gap (GPST 02:42:30–02:44:41) is a receiver or logging malfunction, not blockage: other receivers on the vehicle tracked satellites throughout and the F9P's NMEA stops too (D38, [issue #11](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/11)). Excluded from evaluation |
| IMU        | Xsens MTi-30 (D62: the recorded AHRS heading is output only by the MTi-30; the README's MTi-10 is a documented discrepancy); `/imu` message-header timestamps; gyro rad/s, accel m/s²; quaternion x/y/z/w                                                                                                   | Raw gyro/accel are the fusion inputs                                                                                                                                                                                                                                                                        |
| Time       | UTC = GPS − 18 s for this May 2021 recording                                                                                                                                                                                                                | Verified on paired timestamps; not a universal constant                                                                                                                                                                                                                                                     |
| Overlap    | IMU covers GPS SOW 95593.55–96379.021895; the first GNSS epoch precedes IMU support                                                                                                                                                                         | Never extrapolate or preintegrate before the IMU begins                                                                                                                                                                                                                                                     |
| Matching   | Integrate actual IMU intervals; left-hold samples; interpolate truth at GNSS epochs                                                                                                                                                                         | Implemented                                                                                                                                                                                                                                                                                                 |
| Navigation | Merged 2021-05-17 broadcast file; runtime rejects missing, stale (> 7200 s) or unhealthy messages                                                                                                                                                           | Implemented                                                                                                                                                                                                                                                                                                 |

Use sensor header time, not CSV receive time (median receive delay 0.3 ms, max 7.2 ms; logging delay, not hardware latency). Device latency is open: published IMU timestamps are host-arrival times. No fitted time shift is applied.

## Frames and position

- `R_ENU_BODY` maps body vectors into ENU; body axes are right/forward/up (RFU).
- `p_ANT_ENU = p_IMU_ENU + R_ENU_BODY * lever_IMU_to_ANT_BODY`. Every reference-point correction uses this convention, whatever the source variable names say.
- Truth attitude converter: `Rz(-heading) Rx(pitch) Ry(roll)` in radians; heading 0 = forward north, +90° = forward east (not the aerospace order; tested). Truth height is ellipsoidal (`H-Ell`), datum WGS84 as the working convention.
- Xsens AHRS attitude differs from the truth converter by median 4.2°, max 13.7° (cause unknown). It is used only as an initial seed, never as truth or as a factor alongside its own inertial inputs.

## Lever arm (D32)

The baseline uses the dataset's front-antenna vector `ANTENNA_T_IMU` = `[0, 0.86, -0.31]` m RFU, IMU to u-blox antenna, identity rotation, stated uncertainty about ±0.1 m (UrbanNav `extrinsic.yaml`, source revision `e53717a4`; direction from the maintainer in [issue #89](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/89)). The user instructed using dataset-reported values, not derived ones. The Doppler factor models the antenna velocity from this lever and the measured gyro ([runtime fusion](runtime-fusion.md#doppler-factors)). Errors are scored at the antenna; the IMU point is a sensitivity (0.05 m difference on the frozen baseline).

Do not apply the front vector to splitter data. The rear (splitter) antenna is described in issues [#20](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/20#issuecomment-1226702584), [#37](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/37#issuecomment-1477896168) and [#34](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/34#issuecomment-1367958518) with vectors labelled GNSS→Reference `[0,-0.560,-0.070]` m and GNSS→Xsens `[0,-0.560,-0.210]` m, whose signs and export point are not established. `body_T_SPAN` is identity with `[0,0,0.14]` m.

## Reference trajectory

- Truth file `UrbanNav_TST_GT_raw.txt` (SPAN, processed in Inertial Explorer). Its export point (SPAN centre or a transferred point) is **not confirmed** ([issue #95](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/95), unanswered as of 21 Oct 2026). The largest documented antenna/reference offset is about 0.6 m.
- The maintainer-linked [export with standard deviations](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/53#issuecomment-1873209155) matches our truth exactly on all 787 rows and 20 fields and adds per-epoch `SDNorth` (median 0.08 m, max 0.26 m), `SDEast` (median 0.12 m, max 0.36 m) and `SDHeight` (median 0.14 m, max 0.40 m). These are reported post-processor values, not verified accuracy; check 3 (D35) adds them as reference uncertainty. Local copy: `results/legacy_windowed/medium_provenance/sources/UrbanNav_TST_GT_raw_with_std.txt` in the user's checkout.
- The dataset's sensor-setup figure (UrbanNav repository, Hong Kong platform; no dimensions, not to scale) shows the u-blox antennas at the front of the roof, the SPAN directly below the Xsens IMU in the sensor rack, and the geodetic antenna behind the rack. Read with the maintainers' vectors, this suggests the rear-antenna labels are reversed: IMU→rear antenna `[0,-0.560,-0.210]` and SPAN→rear antenna `[0,-0.560,-0.070]`, consistent with the SPAN 0.14 m below the IMU (`body_T_SPAN`). The truth point is then either near the SPAN centre (about 0 m horizontally from the IMU) or at the rear antenna (about 0.56 m behind it). This is an interpretation of a schematic, not confirmed by the maintainers; it supports the IMU point as the check 3 scoring point and the 0.6 m allowance (D35).
- A 100 Hz propagated reference is linked in [issue #54](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/54#issuecomment-1890938592); not downloaded or used.
- Quality flag Q is 1–4 (plausibly Inertial Explorer quality numbers: 1 fixed, 2 converged float, 3–4 converging). Keep Q for stratified diagnostics; do not map it to covariances.

## IMU noise (D31)

The default is the dataset calibration `xsens_imu_param.yaml`, average-axis: `acc_n` 0.011197, `gyr_n` 0.010271, `acc_w` 1.1752e-4, `gyr_w` 9.1355e-5, used as continuous white-noise densities (`_n`) and bias random-walk densities (`_w`), the Kalibr/imu_utils convention ([GTSAM preintegration parameters](https://borglab.github.io/gtsam/preintegrationparams/) require continuous-time densities). The semantics are **unverified**: imu_utils export code suggests `_n` may include sampling-rate scaling and `_w` may be a bias-instability value, not a random-walk density. The manufacturer brochure values (gyro 0.03 °/s/√Hz, accel 60 µg/√Hz; in-run stability 18 °/h, 15 µg, which is not a random-walk density) are a sensitivity case in `config/medium_manufacturer_noise.yaml`. The paper reports a two-hour static Allan calibration and lever-arm precision better than 5 cm (against ±0.1 m in the YAML); these conflicts are kept, not resolved.

## HK-Deep (D56)

Same platform and contract as above, with these dataset-specific facts:

- Inputs: ordinary F9P `UrbanNav-HK-Deep-Urban-1.ublox.f9p.obs` (1,534 epochs, no receiver gap), BKG day-141 navigation, Xsens `xsense_imu_deep_urban1.csv` (ROS CSV only; `io/ros_imu.py` reads `field.header.stamp`, GPS − UTC = 18 s), reference `UrbanNav_whampoa_raw.txt` (Q 1–5). Hashes: [readiness](deep-input-readiness.md) and the Deep configs.
- Epoch times: tags move from .004 to .005 s at epoch 640; states sit at the recorded times (D56 T1).
- Lever arm and IMU noise: the Deep `extrinsic.yaml` and `xsens_imu_param.yaml` (UrbanNav `e53717a4`) give exactly the D32 lever and D31 average-axis values; the open items below apply unchanged (D56 C1).
- Reference: treated as on Medium (D56 R1); Q is a diagnostic stratum only. Reference SDs: open (D56 R2).

## Open items

Carried as stated limitations; none blocks Stage C.

1. Truth export point and datum realization (affects sub-metre claims only).
2. IMU noise coefficient semantics (the MTi-10/MTi-30 identity is resolved by D62).
3. IMU timestamp latency.
4. Rear/splitter antenna mapping (only matters if the splitter is used).

Four author questions covering these were drafted and not sent; their wording is in the [historical contract](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/docs/calibration-contract.md#four-author-questions--prepared-not-sent). Do not fit lever arm, noise or offsets to truth.
