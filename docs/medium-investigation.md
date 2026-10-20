# Medium diagnostic investigation

Review of the user's completed `medium_base` and `medium_sensitivity` on main `31a2018`, 20 October 2026. All five case invocations converged in five iterations; repeated graph files matched byte-for-byte, including base across independent invocations. Ten epochs matched truth. Raw integrity checks passed. These are the existing nine-second discovery interval, not held-out evidence.

| Case | Horizontal RMSE m | Absolute vertical RMSE m | 3D RMSE m |
| --- | ---: | ---: | ---: |
| GNSS initialization (base) | 16.313835 | 33.330110 | 37.108456 |
| Base fused | 12.673972 | 31.154019 | 33.633353 |
| Lever plus | 12.674372 | 31.154534 | 33.633981 |
| Lever minus | 12.673574 | 31.153510 | 33.632732 |
| Noise high | 12.670405 | 31.153713 | 33.631726 |

Maximum antenna trajectory displacement from base: lever plus 0.005653 m, lever minus 0.005638 m, noise high 0.072310 m. Weak discrimination here does not establish the correct calibration. Geometry changes can be absorbed in the estimated IMU position; antenna-output sensitivity alone is not physical mounting validation.

## Height and correction audit

The raw reference header says `H-Ell`. The parser retains that height and converts longitude/latitude/height through EPSG 4979 to 4978. An independent WGS84 forward formula agrees across all 787 source reference rows within 4.66e-10 m. At the first evaluated epoch, fused ellipsoidal height is -26.504368 m versus reference 3.471090 m; height difference -29.975458 m agrees closely with local-up difference -29.974208 m. Mean local-up discrepancy is -31.143331 m, range -32.534238 to -29.974208 m.

This checks implementation consistency and rules out a straightforward height-omission/axis-order mistake. It does not prove source datum/export settings, synchronization, reference accuracy or physical point assignment. No geoid correction or empirical offset is justified/applied.

At the raw reference positions, with the existing provider/corrections and one equal-weight receiver clock removed per epoch, G07 remains +47.158 to +78.814 m (nine epochs). Its mean CN0 is 20.44 dB-Hz and mean elevation 56.01 degrees. Its fused post-fit mean is +43.810 m. G08 has a reference-clock-removed mean -18.318 m and fused post-fit mean -26.988 m. Clock centering couples all satellite residuals: these are relative discrepancies, not independently measured satellite biases. Low G07 signal and large differential discrepancies motivate observation/correction scrutiny; they do not establish multipath or justify a truth-selected exclusion. No satellite, correction policy or receiver was changed. Prior provider/C-reference agreement remains engineering evidence, not proof of physical modelling completeness.

## Manufacturer-noise hypothesis

The user supplied the 2020 Xsens MTi 10-series brochure, page 2; local source `mti-10-series.pdf`, SHA-256 `b9dd498026419967d070b29faa449e75eb6404f9a81a5e02e9f89df97a0fe086`. The PDF stays outside Git. Product table includes MTi-10, MTi-20 and MTi-30; this clarifies series naming without identifying the actual recorded unit.

Nominal gyro white density 0.03 deg/s/sqrt(Hz) converts to 0.0005235987755982988 rad/s/sqrt(Hz); accel 60 micro-g/sqrt(Hz), using standard g=9.80665, converts to 0.000588399 m/s²/sqrt(Hz). These are approximately 19 and 170 times smaller than the original diagnostic amplitudes. `medium_manufacturer_noise.yaml` records this separate hypothesis and preserves bias-walk assumptions. Bias stability (18 deg/hour, 15 micro-g) is not Brownian bias-walk density. Spectral conventions, filtering and actual device identity remain open.

The base comparison was attempted with repeat=2 but failed during marginal covariance extraction, after optimization, with `IndeterminateSystemException` near bias `b2`; no second successful repeat or accuracy comparison exists. Temporary diagnostic wrappers confirmed that marginal construction succeeds and the subsequent per-pose covariance extraction fails. An experimental QR elimination also failed near `b2`; it was not adopted. Failure summaries record unchanged raw hashes. The committed runtime now names marginal covariance extraction in the error and includes optimizer iterations/final cost. This is a conditioning/observability investigation target, not permission to tune noise against truth.

## Next work

1. Diagnose the confirmed manufacturer-noise marginal failure: inspect linearized rank/scaling and bias/attitude observability without changing physical noise merely for success.
2. Independently audit G07 observation continuity, signal identification and correction terms; use the retained per-epoch terms rather than drop G07 from this truth-inspected interval.
3. Obtain the prepared geometry/truth-export/calibration clarifications. No author message has been sent.
4. Resolve or explicitly bound these assumptions before freezing a separate held-out interval. Do not claim calibrated uncertainty, full-drive readiness or weighting gains.

[Run commands](real-baseline.md#investigate-saved-results) reproduce the audit. Large generated reports remain under ignored `results/`; compact hashes are retained in the existing evidence record.
