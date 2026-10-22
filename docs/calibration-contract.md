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

[Issue #11](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/11) identifies the Medium splitter as another F9P connected to a geodetic antenna. The bounded follow-up recovered stronger, previously omitted evidence: [Medium-linked issue #20](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/20#issuecomment-1226702584) and [issue #37](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/37#issuecomment-1477896168) explicitly reserve `ANTENNA_T_IMU` for front M8T/F9P antennas and identify the rear splitter antenna as shared with truth. They give an approximate RFU vector labelled **GNSS→Reference** `[0,-0.560,-0.070]` m. [Issue #34](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/34#issuecomment-1367958518) gives the rear splitter vector labelled **GNSS→Xsens IMU** `[0,-0.560,-0.210]` m. Their 0.14 m vertical difference is consistent in scale with the YAML SPAN/body separation, but the written direction labels and exact IE export point do not establish an executable IMU-to-antenna transform. Preserve these labels rather than silently reversing/combining them. Broad splitter identity is resolved; exact signed point/export mapping remains open. Do not assign the front `[0,0.86,-0.31]` vector to splitter data.

`body_T_SPAN` lists identity rotation and `[0,0,0.14]` m. Upstream truth-to-SLAM tooling applies a separate 0.42 m LiDAR transform; it is not a substitute for the IMU transform. Confirm whether the raw truth is at SPAN's IMU center or an exported offset point and confirm the signed SPAN/IMU relation before applying any correction. The IE manual explicitly permits transferring exported coordinates to another sensor point. Generic IMU-center defaults therefore cannot prove this dataset’s export settings.

### Bounded mounting conclusion

For any orthogonal body-to-ENU rotation, `|Up(R v)| <= ||v||`; reversing a vector changes a fixed point by at most `2 ||v||`. Thus the published rear-to-reference vector has norm **0.564 m** (sign-reversal bound **1.129 m**), and rear-to-Xsens has norm **0.598 m** (sign-reversal bound **1.196 m**). These bounds hold regardless of attitude or which source direction label is intended. A deliberately conservative illustrative ±0.1 m per-axis box gives 0.173 m vector error, rear-reference omission bound **0.738 m**, and sign-reversal bound **1.475 m**. The box is a scenario based on the YAML comment, not verified rear-antenna uncertainty. Even the sum of front/rear nominal norms is only **1.512 m**.

These are direct point-transfer bounds on a fixed trajectory, **not bounds on the response of an ill-conditioned refitted graph**. They cannot account directly for the +44.185 m mean 0300 discrepancy. Unknown datum/export settings and unmodelled errors are not bounded by this arithmetic. Keep zero lever explicitly diagnostic until the signed mapping and antenna angular-velocity model are specified; no runtime/default change follows.

**Update (D32, 21 Oct 2026).** The full-sequence baseline uses the ordinary F9P, which is on the front u-blox antenna, so it now uses the dataset's front vector `ANTENNA_T_IMU` `[0, 0.86, -0.31]` m as IMU-to-antenna (RFU), with the direction stated by the maintainer in issue #89. The user instructed relying on dataset-reported values rather than derived ones. The Doppler factor now models the antenna angular velocity ([runtime fusion](runtime-fusion.md#optional-direct-doppler-measurements)). The rear/splitter mapping and truth export point above remain open; scoring stays at the antenna point, with an IMU-point score as sensitivity.

The current public source revision is `e53717a40c94803cd479a140433f6d803b1a0876`. Its Medium YAML retains the same front/SPAN values. The truth-to-SLAM converter explicitly calls its 0.42 m transform a LiDAR-frame transfer; it does not prove raw IE export settings. [Issue #95](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/95) already asks for exact Medium export-point/datum/receiver metadata and has no replies as checked 21 October 2026. Its question is not evidence that its assumptions are correct. No author contact occurred.

The maintainer-linked [standard-deviation export in issue #53](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/53#issuecomment-1873209155) is now retained locally. All 787 rows and all 20 original fields match our raw truth numerically exactly. The eleven reference rows bracketing the frozen ten 0300 epochs report `SDHeight` **0.058–0.066 m**; these are reported postprocessor standard deviations, not independently verified accuracy or calibrated full covariance. No new trajectory scoring or uncertainty interpolation was performed. The header still says `H-Ell` and supplies no exact export-point/datum/profile settings. [Issue #54](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/54#issuecomment-1890938592) also links a 100 Hz propagated reference; it was not downloaded or scored. Source snapshots, bound calculation and reference-field parity are in `results/medium_provenance/`; exact hashes are in `records.medium-provenance-bound`.

**Scope recommendation:** retain the current splitter diagnostic support and stop treating missing broad antenna identity as the main unexplored explanation. Exact mapping remains necessary for physical acceptance, but another seed/noise sweep or a guessed height shift is unsupported. Next quantify how satellite-dependent code errors couple into height/clock using the saved design and frozen support, without fitting or deleting satellites. This can establish sensitivity, not identify a uniquely faulty satellite.

## Parameter recovery update

[Targeted source findings](../notes/evidence.md#calibration-findings) add the original paper and IE manual. The paper reports two-hour static Allan calibration, but does not close coefficient semantics. It names MTi-30 while the Medium README names MTi-10, and reports better-than-5-cm mechanical lever-arm precision versus the YAML’s approximately ±0.1 m. Preserve these conflicts; do not choose model-specific noise specifications or tighten uncertainty silently. Published host-arrival IMU timestamping also leaves device latency open.

## Noise and reference credibility

The pinned noise file provides average-axis values `gyr_n=0.010270904839480961`, `gyr_w=0.000091355383994881894`, `acc_n=0.011197412605492375`, `acc_w=0.00011751767903346351`. It lists gyro rad/s and accel m/s² but does not explicitly document density bandwidth, sampled versus continuous noise, bias-walk dimensions or estimation method. Preserve these as source coefficients, not ready-made GTSAM covariances. Matching imu_utils export code includes sampling-frequency scaling in `_n` and exports minimum fitted Allan deviation for `_w` (bias instability), rather than a bias random-walk coefficient. Provenance remains inferred; neither direct squaring nor automatic division by sqrt(400) is justified. See the source findings before designing noise conversion.

GTSAM preintegration requires continuous-time noise covariance; if a coefficient is confirmed as a white-noise density, its square supplies the corresponding PSD. A per-sample standard deviation requires different time scaling. Bias random-walk conversion needs its own definition. [GTSAM documentation](https://borglab.github.io/gtsam/preintegrationparams/) supports the continuous-time requirement, not the meaning of UrbanNav's coefficients. CSV covariance arrays and first-five-second sample variability do not settle that ambiguity; the vehicle has vibration even at low speed.

Raw reference `Q` values are 1–4. The IE 8.70 manual supplies a plausible interpretation: Q1 fixed integer, Q2 converged float/noisy fixed, Q3–4 converging float. Dataset-specific profile/version confirmation and calibrated uncertainty remain missing; the newly recovered issue #53 export supplies reported per-epoch standard deviations, as bounded above; the manual’s rough accuracy ranges are not covariances. They must not be mapped to generic receiver INS status codes or centimetre covariance. Keep Q for stratified diagnostics; determine a justified inclusion/sensitivity policy before final scoring. Generic advertised SPAN accuracy is not an epoch covariance for NEES/coverage calibration.

## Gate to real baseline

Core file/time/coverage, provider, slicing and synthetic graph checks are implemented; this does not resolve physical calibration. A **validated** real fused baseline still requires: physical antenna/reference-point mapping; documented noise conversion or explicitly justified conservative assumptions with sensitivity checks; initialization and AHRS dependence policy; and reference-quality treatment. Source clarification or bounded calibration analysis may resolve these without additional datasets or dependencies. No full-rosbag download or author contact was performed or implied by this audit.

## Four author questions — prepared, not sent

For **UrbanNav-HK-Medium-Urban-1, 2021-05-17**:

1. Confirm for Medium that the rear shared geodetic antenna described in issues #20/#37 is the splitter input, and express its signed Xsens-origin-to-antenna RFU vector under `p_ANT = p_IMU + R * lever`. Reconcile the written GNSS→Reference `[0,-0.560,-0.070]` and GNSS→Xsens `[0,-0.560,-0.210]` labels; the front antenna assignment is already documented.
2. Is `UrbanNav_TST_GT_raw.txt` at SPAN's inertial center or a transferred export point? Provide the signed Xsens-to-exported-point vector, `body_T_SPAN` interpretation, IE version/profile/coordinate-transfer settings and datum/realization.
3. Is the actual Xsens MTi-10 or MTi-30? Which calibration tool/revision/rate/Allan curves generated `xsens_imu_param.yaml`, and what units/model and definitions were intended for `_n` and `_w`?
4. Does Q mean IE Quality Number? The issue #53 export already supplies reported standard deviations; clarify their confidence scaling, zero `AzStDev` versus nonzero `HdngSD`, full covariance, forward/reverse separation and processing report at the export point; if unavailable, state reference-uncertainty limitations.

No message has been sent. If records remain unavailable, explicitly justify/bound diagnostic assumptions and freeze sensitivities before outcomes; do not fit lever/noise to held-out truth. Simple density-vs-sample-sigma cases remain hypotheses, and bias instability requires a separate model from Brownian evolution.


## Manufacturer nominal sensitivity and real-run review

The user-supplied 2020 Xsens MTi 10-series brochure lists MTi-10/20/30 in the same series, without proving the recorded unit. Page 2 supplies typical white-noise densities: gyro 0.03 deg/s/sqrt(Hz), accel 60 micro-g/sqrt(Hz). The separate [manufacturer-noise configuration](../config/medium_manufacturer_noise.yaml) treats their SI conversions as continuous-density hypotheses; it does not resolve spectral conventions, filtering or per-unit calibration. In-run stability 18 deg/hour and 15 micro-g is not a Brownian bias-walk density. Original settings remain unchanged.

The [real-run investigation](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/5be4a719b0ff6df780e6845a65266b8cd74c23e0/experiments/completed/gnss_discrepancy/report.md) rules out a straightforward coordinate-conversion error but retains source datum/export uncertainty. G07 has low CN0 and large clock-centered reference residuals; no truth-selected exclusion is applied. The original manufacturer-noise case failed during marginal covariance extraction after optimization; a bounded dense QR recovery now completes the declared cases with explicit numerical diagnostics. Position discrepancies remain essentially unchanged; this does not resolve noise semantics or calibrate uncertainty. Scientific gates above remain open.

The [optional Doppler correction](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/5be4a719b0ff6df780e6845a65266b8cd74c23e0/experiments/completed/fusion_contribution/report.md#doppler-correction-on-the-original-development-support) uses the same zero-lever placeholder, fixed satellite-rate model and an uncalibrated 1 m/s sigma. Reduced vertical drift does not verify actual antenna velocity, timing, code/rate independence, reference mapping or uncertainty. It supplies actual measurements rather than reusing a Doppler solution as a tighter prior; default code/IMU behavior remains unchanged.
