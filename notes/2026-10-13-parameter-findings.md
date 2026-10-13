# Parameter recovery — 13 October 2026

**Outcome: partial recovery, no calibrated runtime defaults.** User authorized targeted investigation and confirmed having only public data. Base: main `3d42078b6493f66d273993c20760de477bb20ec4` (PR #7 merged). Documentation-only investigation; no receiver switch, dependency installation, estimator run or external message.

## Evidence and classification

| Item | Finding | Remaining gate |
| --- | --- | --- |
| Antenna assignment | **Reported:** paper distinguishes patch-antenna F9P and F9P with NovAtel GPS-703-GGG; maintainer issue #11 identifies splitter as geodetic-antenna F9P | Medium filename-to-physical-point mapping and signed splitter offset remain unproved |
| IMU calibration | **Reported:** paper §3.2.1 describes two hours of static Allan analysis | Generating tool/revision, calibration sample rate, fitted curves and exact coefficient definitions are absent |
| Noise export | **Verified tool behavior; inferred provenance:** UrbanNav YAML schema matches imu_utils export, including units, axis groups and coefficient keys | Matching format does not prove which tool/version/settings generated these numbers |
| Truth Q | **Verified manufacturer definition; inferred dataset mapping:** IE 8.70 defines Quality Number, 1 best to 6 worst; dataset header Q and reported IE processing fit this interpretation | Actual export profile/version and uncertainty metadata remain absent |
| Truth point | **Verified capability:** IE can transfer exported IMU coordinates to another sensor | Raw truth's actual export point and signed transform remain unknown |
| Hardware identity | **Source conflict:** paper says Xsens MTI-30, Medium README says MTi 10; both report 400 Hz | Confirm actual Medium unit; do not select model-specific specifications yet |
| Lever-arm precision | **Source conflict:** paper says better than 5 cm, Medium YAML comment says approximately ±0.1 m | Preserve YAML's wider stated uncertainty provisionally; neither statement is a measured error distribution |

The [paper](https://navi.ion.org/content/navi/70/4/navi.602.full.pdf), §§3.1–3.2, Table 2 and Figures 3–4, also describes host-arrival IMU timestamps with Chrony/PPS synchronization. Thus common GPS time does not establish device latency. Its diagrams support distinct antenna locations but provide no complete signed Medium splitter transform. Its urban truth accuracy is conditional, not an epoch covariance guarantee. The paper does not identify imu_utils by name in its calibration description.

## Why the noise names are insufficient

Inspected [imu_utils](https://github.com/gaowenliang/imu_utils/tree/f8a770cc81f8c86e93ee3c94518d2456dc722ad3) without building/installing it. `src/imu_an.cpp` exports `_n` through `getWhiteNoise()` and `_w` through `getBiasInstability()`. Both gyro/accel fitters compute white output as `sqrt(freq)` times fitted Allan deviation at tau=1 second (gyro units converted back to rad/s). The fitted curve contains several noise terms, rather than only the isolated white-noise term. Bias output is the minimum fitted deviation over available averaging times, not the random-walk coefficient K. README density labels therefore do not by themselves resolve the implementation's scaling.

**Consequence:** do not square UrbanNav `_n` directly into a continuous PSD, or use `_w` as a bias random-walk density. Even dividing `_n` by sqrt(400) is only a conditional hypothesis: calibration frequency is unknown and the fitted value can include non-white contributions. Earlier density-versus-sample-sigma sensitivity scenarios remain hypothetical, not two proven interpretations. Bias instability and Brownian bias evolution require separate models.

Historical check: latest pre-acquisition commit `2cdda91d5b7206517abb080e585c4f2793e523f1` (2018-08-27) has identical fitter formulas; export source differs only in includes from inspected HEAD. This establishes historical availability, not UrbanNav provenance. Medium, Deep, Harsh and Tunnel noise files are byte-identical at the pinned UrbanNav revision. They are shared published coefficients, not independently calibrated drive-specific files.

## Truth-quality interpretation and limits

[IE 8.70 manual](https://hexagondownloads.blob.core.windows.net/public/Novatel/assets/Documents/Waypoint/Downloads/Inertial-Explorer-User-Manual-870/Inertial-Explorer-User-Manual-870.pdf), printed pp. 91 and 179: Q1 denotes fixed integer, Q2 converged float/noisy fixed, Q3–4 converging float. The table's approximate accuracy ranges are guidelines, not standard deviations or covariance bounds. Page 89 documents optional coordinate transfer at export; page 179 lists covariance output variables. These features do not establish what the UrbanNav export contains. Use this as a provisional Q interpretation, retaining all categories and reporting stratified errors; do not claim Q2–4 are centimetre truth, discard them silently, or manufacture covariance from the table.

The existing raw header contains position/attitude/velocity/acceleration and Q, but no uncertainty columns. Covariance may require a new export from the authors' original processing project. Generic SPAN specifications cannot replace it. Absolute NEES/coverage acceptance remains open; future consistency analysis must account for reference uncertainty and possible shared GNSS errors.

## Questions ready for author clarification

Not sent. Ask specifically about **UrbanNav-HK-Medium-Urban-1, 2021-05-17**, attaching filenames rather than generic sensor names:

1. Which antenna/phase center feeds `ublox.f9p.obs` and `ublox.f9p.splitter.obs`? Please provide signed vectors **from Xsens IMU origin to each antenna**, in right/forward/up, and clarify which uses `[0,0.86,-0.31]` m. Are any antennas shared with truth GNSS?
2. Does `UrbanNav_TST_GT_raw.txt` represent SPAN's inertial center or an export-transferred point? What is the signed vector from Xsens origin to that exported point? Please clarify `body_T_SPAN` and supply IE version, export profile/coordinate-transfer settings and datum/realization.
3. Is Medium's Xsens MTi-10 or MTi-30? What tool/revision, calibration sampling rate and Allan curves produced `xsens_imu_param.yaml`? Are `_n` values scaled sample noise or continuous densities, and are `_w` instability values or random-walk densities? What stochastic model/units were intended?
4. Does raw Q mean IE Quality Number? Could you supply per-epoch position/attitude standard deviations or covariance, forward/reverse separation and processing-quality report, with confidence scaling and export point? If unavailable, which uncertainty limitations should users report?

## Next work and stop boundary

**Recommended:** request these records through the user while progressing provider wiring, initializer checks and synthetic noise/time-scaling validation independently. If clarification remains unavailable, propose a short diagnostic real run with explicit unverified assumptions and sensitivity cases. Do not present it as the validated baseline or allow it to open weighting experiments. Do not fit lever arms/noise to held-out truth to substitute for missing provenance. No new framework or full rosbag download is justified by this investigation alone.

## Reproduction and artifacts

Sources reviewed on 2026-10-13. UrbanNav source revision `b9d4b9c0e0c2d4ccdb6411e0a36f9955d25483f4`; [Medium noise file](https://github.com/IPNL-POLYU/UrbanNavDataset/blob/b9d4b9c0e0c2d4ccdb6411e0a36f9955d25483f4/UrbanNav-HK-Medium-Urban-1/xsens_imu_param.yaml), [README](https://github.com/IPNL-POLYU/UrbanNavDataset/blob/b9d4b9c0e0c2d4ccdb6411e0a36f9955d25483f4/README.md), [issue #11](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/11), [issue #89](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/89). Earlier audit records raw input hashes; no raw inputs changed.

Local-only artifacts: ignored `results/parameter_findings/sources/` contains publisher paper, IE manual and rendered relevant pages; `results/parameter_findings/paper-text.txt` is extracted search text. Reviewed paper pages 8, 11–12 and manual pages 89, 91 visually; manual p.179 text checked. Downloads from the institutional repository failed (502/timeout); publisher download succeeded. No claim based solely on failed retrieval. Used bundled pypdf/pypdfium2; no project dependency changes. Source clones: `/private/tmp/urbannav-calibration-review`, `/private/tmp/parameter-imu-utils`; these temporary local artifacts are not durable shared storage. Immutable source links and hashes below permit retrieval.

SHA-256:

- Paper: `0bbf71956c44c5882e25cece3b6f10f6f53d3830de8e750f1afb42d8cf6b98fd`.
- IE manual: `c60a1605df86410334e4bdf3b5ed95a0d8dbae9011cf9b4c3d87258fc7e1d770`.
- Medium noise YAML: `55da278a30572015d2ab4024ae1dfc11abb1fb54f252498ce318152c6d39ecd5`.
- imu_utils export: `b6541d38f94a649ba921d4b5ecd85705d1979a489fd6c9d7f6cdb7cbde522b92`.
- Gyro fitter: `f2d4d62fa3fef43abd05e0da427f3781d607c1e16f3d810a9857f138c884ab92`.
- Accel fitter: `9abe7934360e04bf4fb05b505c1da9bd27ad05c0c48608eaa02724293826de69`.

Checks: source comparison, hashes, relevant PDF visual/text review, local Markdown links and diff consistency. No scientific tests rerun for this documentation-only change; PR #7's 29-test result remains historical evidence at its revision. See D14 and current status for execution impact.
