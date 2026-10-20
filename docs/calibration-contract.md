# Medium sensor and reference contract

**Status: draft with explicit open gates; not an executable calibrated fusion configuration.** [Current status](status.md) owns progress; [audit evidence](../notes/evidence.md#data-and-navigation) and [numeric report](../notes/evidence.json) support the facts below. Do not use unresolved items as silent defaults.

## Inputs and timing

| Item | Contract / evidence | Readiness |
| --- | --- | --- |
| GNSS | F9P splitter GPS C1C/S1C at 1 Hz, GPS week 2158; GPS seconds-of-week retained explicitly | Verified file/time stream; receiver/antenna scope unresolved |
| IMU | Xsens (Medium README: MTi-10; paper: MTi-30 — identity unresolved); `/imu` CSV message-header timestamps; text fields gyro rad/s and accel m/s²; quaternion x/y/z/w | Original/text values agree; raw gyro/accel are primary fusion inputs |
| UTC conversion | UTC epoch seconds = GPS epoch offset + week*604800 + SOW −18 s for this May 2021 recording | Verified paired timestamps; not a universal leap-second constant |
| Full overlap | GPS SOW 95593.548635–96378.006; 785 GNSS epochs inside overlap | First GNSS epoch precedes IMU; do not extrapolate/preintegrate before IMU begins |
| Matching | Integrate actual IMU intervals and interpolate reference at GNSS epochs; retain original timestamps | Exact left-held IMU slicing is implemented; bounded ECEF truth interpolation and qualified diagnostic evaluation are implemented |
| Navigation | Correct 2021-05-17 merged broadcast file, all 4554 observed GPS codes have healthy ephemerides within 7200 s in audit | Coverage verified; runtime must still reject missing/stale/unhealthy messages and own correction rules |

Use sensor header time, not CSV receive time. Median receive delay is 0.304 ms and max 7.158 ms; these are logging delay diagnostics, not IMU hardware latency. Do not infer synchronization accuracy from nearest-sample spacing. Averaged gyro/reference heading-rate agreement supports consistency, but no fitted time shift is applied.

## Frame and position convention

The implemented graph defines `R_ENU_BODY` as mapping body vectors into ENU; body basis is right/forward/up (RFU). ENU is east/north/up. `p_ANT_ENU = p_IMU_ENU + R_ENU_BODY * lever_IMU_to_ANT_BODY` defines the lever arm unambiguously. Every reference-point correction must use this vector convention, regardless of ambiguous source variable names.

The upstream truth converter uses `Rz(-heading) Rx(pitch) Ry(roll)` with degrees converted to radians. Heading zero points forward north; heading +90° points forward east. This is not the ordinary aerospace yaw/pitch/roll order. Tests check these physical cases. Source truth height field is `H-Ell`, supporting ellipsoidal height; do not substitute a generic web UI's MSL-height description. WGS84 is the existing working geodetic convention; exact reference realization and postprocessing output settings still need provenance for precision claims.

The published body is fixed to the IMU and RFU is documented in the extrinsics comment. Data checks support the z/up and heading-rate convention, but they do not independently measure every mounting angle. Xsens quaternions appear consistent with a gravity-up rotation; their attitude differs from the truth converter by median 4.16°, max 13.69°. Cause is not established. Do not turn AHRS attitude into ground truth or add it as an independent factor alongside its own inertial inputs without modelling dependence.

## Extrinsics and antenna scope

Pinned source values: `ANTENNA_T_IMU` identity rotation and translation `[0, 0.86, -0.31]` m; manual translation uncertainty stated as approximately ±0.1 m. A maintainer's [issue #89 reply](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/89) says the u-blox antenna is in front/below the IMU, consistent with treating this vector as IMU-to-u-blox antenna in RFU. However, the question concerns Deep Urban, and source identifiers/comments do not alone prove the exact Medium splitter assignment.

[Issue #11](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/11) explicitly identifies the continuous splitter receiver as another F9P connected to a **geodetic antenna**. It does not assign that antenna to the published u-blox vector or document the splitter connection/reference point. Do not apply `[0,0.86,-0.31]` to the splitter observations merely because the receiver is F9P. Opposite vector signs move the antenna by approximately 1.83 m, so the ambiguity is material.

`body_T_SPAN` lists identity rotation and `[0,0,0.14]` m. Upstream truth-to-SLAM tooling applies a separate 0.42 m LiDAR transform; it is not a substitute for the IMU transform. Confirm whether the raw truth is at SPAN's IMU center or an exported offset point and confirm the signed SPAN/IMU relation before applying any correction. The IE manual explicitly permits transferring exported coordinates to another sensor point. Generic IMU-center defaults therefore cannot prove this dataset’s export settings.

**Scope recommendation:** retain splitter data for debugging with an explicitly labelled geodetic-antenna setup. A continuous interval of the other F9P may better represent the intended low-cost antenna experiment, once its antenna/mounting is identified; its known outage must be handled rather than hidden by switching receivers. Receiver and antenna grade are separate properties. Do not change the chosen dataset/config or main experimental receiver silently.

## Parameter recovery update

[Targeted source findings](../notes/evidence.md#calibration-findings) add the original paper and IE manual. The paper reports two-hour static Allan calibration, but does not close coefficient semantics. It names MTi-30 while the Medium README names MTi-10, and reports better-than-5-cm mechanical lever-arm precision versus the YAML’s approximately ±0.1 m. Preserve these conflicts; do not choose model-specific noise specifications or tighten uncertainty silently. Published host-arrival IMU timestamping also leaves device latency open.

## Noise and reference credibility

The pinned noise file provides average-axis values `gyr_n=0.010270904839480961`, `gyr_w=0.000091355383994881894`, `acc_n=0.011197412605492375`, `acc_w=0.00011751767903346351`. It lists gyro rad/s and accel m/s² but does not explicitly document density bandwidth, sampled versus continuous noise, bias-walk dimensions or estimation method. Preserve these as source coefficients, not ready-made GTSAM covariances. Matching imu_utils export code includes sampling-frequency scaling in `_n` and exports minimum fitted Allan deviation for `_w` (bias instability), rather than a bias random-walk coefficient. Provenance remains inferred; neither direct squaring nor automatic division by sqrt(400) is justified. See the source findings before designing noise conversion.

GTSAM preintegration requires continuous-time noise covariance; if a coefficient is confirmed as a white-noise density, its square supplies the corresponding PSD. A per-sample standard deviation requires different time scaling. Bias random-walk conversion needs its own definition. [GTSAM documentation](https://borglab.github.io/gtsam/preintegrationparams/) supports the continuous-time requirement, not the meaning of UrbanNav's coefficients. CSV covariance arrays and first-five-second sample variability do not settle that ambiguity; the vehicle has vibration even at low speed.

Raw reference `Q` values are 1–4. The IE 8.70 manual supplies a plausible interpretation: Q1 fixed integer, Q2 converged float/noisy fixed, Q3–4 converging float. Dataset-specific profile/version confirmation and per-epoch uncertainty remain missing; the manual’s rough accuracy ranges are not covariances. They must not be mapped to generic receiver INS status codes or centimetre covariance. Keep Q for stratified diagnostics; determine a justified inclusion/sensitivity policy before final scoring. Generic advertised SPAN accuracy is not an epoch covariance for NEES/coverage calibration.

## Gate to real baseline

Core file/time/coverage, provider, slicing and synthetic graph checks are implemented; this does not resolve physical calibration. A **validated** real fused baseline still requires: physical antenna/reference-point mapping; documented noise conversion or explicitly justified conservative assumptions with sensitivity checks; initialization and AHRS dependence policy; and reference-quality treatment. Source clarification or bounded calibration analysis may resolve these without additional datasets or dependencies. No full-rosbag download or author contact was performed or implied by this audit.

## Four author questions — prepared, not sent

For **UrbanNav-HK-Medium-Urban-1, 2021-05-17**:

1. Which antenna/phase center feeds `ublox.f9p.obs` and `ublox.f9p.splitter.obs`? Provide signed Xsens-origin-to-each-antenna RFU vectors, identify which uses `[0,0.86,-0.31]` m, and clarify any antenna shared with truth GNSS.
2. Is `UrbanNav_TST_GT_raw.txt` at SPAN's inertial center or a transferred export point? Provide the signed Xsens-to-exported-point vector, `body_T_SPAN` interpretation, IE version/profile/coordinate-transfer settings and datum/realization.
3. Is the actual Xsens MTi-10 or MTi-30? Which calibration tool/revision/rate/Allan curves generated `xsens_imu_param.yaml`, and what units/model and definitions were intended for `_n` and `_w`?
4. Does Q mean IE Quality Number? Supply per-epoch position/attitude standard deviations/covariance, confidence scaling, forward/reverse separation and processing report at the export point; if unavailable, state reference-uncertainty limitations.

No message has been sent. If records remain unavailable, explicitly justify/bound diagnostic assumptions and freeze sensitivities before outcomes; do not fit lever/noise to held-out truth. Simple density-vs-sample-sigma cases remain hypotheses, and bias instability requires a separate model from Brownian evolution.


## Manufacturer nominal sensitivity and real-run review

The user-supplied 2020 Xsens MTi 10-series brochure lists MTi-10/20/30 in the same series, without proving the recorded unit. Page 2 supplies typical white-noise densities: gyro 0.03 deg/s/sqrt(Hz), accel 60 micro-g/sqrt(Hz). The separate [manufacturer-noise configuration](../config/medium_manufacturer_noise.yaml) treats their SI conversions as continuous-density hypotheses; it does not resolve spectral conventions, filtering or per-unit calibration. In-run stability 18 deg/hour and 15 micro-g is not a Brownian bias-walk density. Original settings remain unchanged.

The [real-run investigation](medium-investigation.md) rules out a straightforward coordinate-conversion error but retains source datum/export uncertainty. G07 has low CN0 and large clock-centered reference residuals; no truth-selected exclusion is applied. The original manufacturer-noise case failed during marginal covariance extraction after optimization; a bounded dense QR recovery now completes the declared cases with explicit numerical diagnostics. Position discrepancies remain essentially unchanged; this does not resolve noise semantics or calibrate uncertainty. Scientific gates above remain open.

The [optional Doppler correction](fusion-contribution.md#doppler-correction-on-the-original-development-support) uses the same zero-lever placeholder, fixed satellite-rate model and an uncalibrated 1 m/s sigma. Reduced vertical drift does not verify actual antenna velocity, timing, code/rate independence, reference mapping or uncertainty. It supplies actual measurements rather than reusing a Doppler solution as a tighter prior; default code/IMU behavior remains unchanged.
