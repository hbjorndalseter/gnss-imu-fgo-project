# Calibration and data readiness audit — 13 October 2026

**Verified audit, with unresolved calibration gates.** User authorized retrieving upstream calibration sources and checking real sensor conventions before the baseline. [Contract](../docs/calibration-contract.md) separates facts, working conventions and open physical assignments. [Summary](2026-10-13-calibration-summary.json) records base revision, tested-source/input/source hashes, measurements and explicit `ready_for_validated_real_fusion: false`.

## Provenance and retained sources

Inspected UrbanNav revision `b9d4b9c0e0c2d4ccdb6411e0a36f9955d25483f4`, including Medium extrinsics/noise files, README, `docs/GETTING_STARTED.md` and truth conversion code. Exact calibration bytes were copied unchanged to local ignored `results/calibration_readiness/upstream/`; immutable links/hashes persist in the summary. They are not silently normalized into executable calibration or vendored into production code. Use pinned checkout and [audit command](../experiments/calibration_readiness/README.md) to regenerate snapshots in a new session.

Primary sources: [Medium extrinsics](https://github.com/IPNL-POLYU/UrbanNavDataset/blob/b9d4b9c0e0c2d4ccdb6411e0a36f9955d25483f4/UrbanNav-HK-Medium-Urban-1/extrinsic.yaml), [noise coefficients](https://github.com/IPNL-POLYU/UrbanNavDataset/blob/b9d4b9c0e0c2d4ccdb6411e0a36f9955d25483f4/UrbanNav-HK-Medium-Urban-1/xsens_imu_param.yaml), [synchronization documentation](https://github.com/IPNL-POLYU/UrbanNavDataset/blob/b9d4b9c0e0c2d4ccdb6411e0a36f9955d25483f4/docs/GETTING_STARTED.md), [truth converter](https://github.com/IPNL-POLYU/UrbanNavDataset/blob/b9d4b9c0e0c2d4ccdb6411e0a36f9955d25483f4/tools/gt_vis/convert_novatel_to_pose.py), [Medium sensor description](https://github.com/IPNL-POLYU/UrbanNavDataset/blob/b9d4b9c0e0c2d4ccdb6411e0a36f9955d25483f4/README.md). Issue comments #11/#89 were read on 13 October 2026; their date and scope must be considered separately from pinned source files. No messages were sent to authors.

## Reproduced recording checks

- 786 splitter GNSS epochs and 4554 GPS C1C observations; continuous 1 s cadence. 314194 Xsens samples; median interval 0.002498 s, max 0.010218 s, 29 intervals greater than twice the median. 787 truth samples at 1 Hz.
- GPS/UTC paired offsets exactly 18 s in both IMU and truth. Original CSV message-header time versus updated text UTC differs by at most 0.24 μs in floating-point comparison. Gyro, accel and quaternion values agree within 5.1e-11; row counts agree. This supports the text conversion, not hardware-latency precision.
- CSV receive time is after sensor header time: median 0.304 ms, max 7.158 ms. Use header timestamps, not receive timestamps, for processing.
- Common interval: week 2158, SOW 95593.548635–96378.006. 785 GNSS epochs lie inside it; first GNSS epoch is earlier than IMU start. Nearest-IMU spacing inside overlap: median 0.648 ms, max 1.433 ms. The all-record max of 0.543 s comes from that outside-overlap first epoch, not a synchronization failure.
- All 4554 selected code observations have healthy nearby ephemerides at estimated transmit times; max selected TOE age 2793.93 s, below declared 7200 s guard. 753 GNSS epochs have at least four such codes before elevation/geometry/rejection checks. Navigation availability does not imply a valid position solution.
- IMU quaternions have norm effectively one. Under their recorded rotation, the first-five-second median acceleration is approximately [0.030, 0.006, 9.794] m/s² in world coordinates, supporting gravity-up behavior. Truth speed is approximately 0.010–0.017 m/s in that window, but gyro/accel scatter shows vibration; it is not a clean noise-calibration recording.
- One-second averaged gyro z and reference orientation increments correlate 0.999965 at zero grid lag; best lag is also zero on the -1..1 s / 0.05 s grid. This supports sign/scale/coarse timing consistency. It does not justify fitting a clock shift or claiming sub-50-ms synchronization from a 1 Hz reference. Reference truth is used here diagnostically, not in measurement estimation/tuning.
- Xsens AHRS versus reference-convention attitude difference: median 4.16°, max 13.69°. Do not treat AHRS orientation as a perfect initial attitude or independent truth. The source of this difference remains open.
- Truth Q counts: 1=56, 2=590, 3=125, 4=16. `H-Ell` header supports ellipsoidal height. Q meaning/reference epoch covariance still require documentation.

## Material findings and remaining gates

1. The splitter uses a geodetic antenna per the dataset maintainer. It is useful for debugging, but “low-cost F9P receiver” is not equivalent to “low-cost antenna system.” Keep that distinction in research claims and receiver selection.
2. Published u-blox antenna translation and maintainer clarification support front/below RFU direction, but splitter/physical antenna correspondence is unresolved. Issue #89 concerns Deep Urban, so do not transfer that clarification to the Medium splitter unconditionally. SPAN offset direction/export reference point also remains unresolved; upstream LiDAR conversion is not an IMU correction.
3. Noise coefficients were retrieved, but their dimensions are insufficient to certify density/random-walk conversion into GTSAM. No covariance defaults were invented from names or raw sample variance.
4. Reference Q semantics and covariance are absent from the inspected export. Generic SPAN defaults or nominal 5 cm specifications cannot close covariance-credibility gates.

Bounded source searches did not resolve these physical/exporter-specific details; this is not a claim that no clarification exists anywhere. Best next step is targeted source clarification or a carefully scoped sensitivity/calibration analysis, while the minimal GPS adapter can progress independently. Avoid downloading the complete large ROS bag just to repeat data already available unless a specific missing time-reference/metadata field makes it necessary.

## Validation and handoff

16 tests pass, including physical RFU heading/pitch conversion cases and timestamp-duplicate rejection; Ruff passes. Audit checks full selected recording and hashes all five raw inputs before/after, which are unchanged. No production source/config/dependency change, real fused trajectory, sensor recalibration or accuracy improvement claim. Local report/snapshots remain ignored; compact evidence and provenance persist in Git.

Next: resolve antenna/reference-point and noise/reference-quality policy, then implement the minimal measurement adapter and freeze a short real fusion interval. See current status and D12. Audit completion is not baseline calibration acceptance.
