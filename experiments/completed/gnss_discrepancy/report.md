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

## Covariance recovery follow-up

The original failed attempts above remain historical evidence. On merged main `3a9d00f`, the manufacturer's base linearized whitened system has 219 rows and 160 columns, full numerical rank 160 at tolerance 4.89e-10, singular values 10056.0570 to 0.04293048 and condition number 234240.5 in the supplied tangent units. Full numerical rank does not imply strong physical observability; priors contribute rank and mixed state units affect condition numbers.

GTSAM's default marginal object constructs successfully, but extracting the first pose covariance fails. The earlier sparse QR experiment still used the Bayes-tree marginal extraction path. Direct dense square-root QR of the complete whitened Jacobian succeeds: `A = QR`, local covariance `R^-1 R^-T`. No normal equations, regularization, pseudoinverse, changed factors, changed priors, or noise floors are used. Relative Frobenius difference against an independent full SVD calculation is 9.21e-12 for the captured base matrix. The full covariance is positive definite (minimum eigenvalue 9.89e-9).

The runtime retains GTSAM as its first method. Only its indeterminate-system exception permits this bounded fallback (at most 256 state dimensions and 1024 nonlinear factors; dense rows also limited to 8192). SVD checks full numerical column rank before triangular inversion; rank-deficient, nonfinite, oversized and failed inversion checks remain errors. The graph report records method, rank, singular values, condition number, inverse residual and original GTSAM error. This is a numerical local covariance, not validated uncertainty or permission to extend to a full drive.

All four manufacturer-noise cases now complete in six iterations, with identical repeated graph outputs and matching raw input hashes:

| Manufacturer case | Horizontal RMSE m | Absolute vertical RMSE m | 3D RMSE m |
| --- | ---: | ---: | ---: |
| Base | 12.674992 | 31.154143 | 33.633853 |
| Lever plus | 12.675397 | 31.154664 | 33.634488 |
| Lever minus | 12.674589 | 31.153630 | 33.633226 |
| Noise high | 12.674349 | 31.154156 | 33.633622 |

The manufacturer's base antenna trajectory differs by at most 0.020633 m from the original base. Thus the narrower white-noise hypothesis does not explain the large vertical discrepancy on this interval. All original diagnostic cases retain their original numeric graph contents and GTSAM marginal method; only covariance-method metadata is added. Tests compare dense QR to analytic covariance, GTSAM with mixed state dimensions, and full synthetic fusion, and reject a pose graph with an unconstrained global gauge. Current validation: 75 tests and Ruff pass.

## Broader user-run development batch

The user ran the six-window workflow from PR #16. All twelve jobs were attempted: ten completed with identical repeats and two failed in the weak-reception window, which has only three GPS codes at all ten epochs. No category was unfilled; 16 windows stayed reserved from fusion/truth scoring. Results for the original diagnostic configuration:

| Window / indicator category | Horizontal RMSE m | Absolute vertical RMSE m |
| --- | ---: | ---: |
| 0100 / stronger reception within early bin | 14.61 | 38.43 |
| 0210 / weaker reception within middle bin | initialization failed | initialization failed |
| 0540 / reception variation within late bin | 23.43 | 105.63 |
| 0080 / higher rotation within early bin | 16.03 | 22.51 |
| 0300 / quieter IMU within middle bin | 4.46 | 39.86 |
| 0480 / larger GNSS displacement within late bin | 47.58 | 110.41 |

Manufacturer-white-noise discrepancies are nearly identical. Signed vertical differences change across time, so the original interval cannot support a fixed -31 m offset diagnosis. These are selected development windows and raw truth-export-point comparisons, not confirmed obstruction categories or representative held-out performance. The batch failure exit correctly retained the two failed initializations; rerunning fusion is unnecessary for the next audit.

The [GNSS/initialization audit](../medium_gnss_audit/report.md) supplies the next post-run checks. It retains failed-window geometry, examines correction terms and carrier continuity, reproduces saved fused residuals, and compares GNSS-displacement velocity seeds against reference displacement over the same interval. It changes no initialization or measurement policy. The agent validates only tests and an incomplete two-epoch smoke audit; the user performs the full selected-window audit.

## Next work

1. Continue independent observation/correction auditing; the covariance extraction failure is resolved for this bounded short graph, while physical observability and uncertainty calibration remain open.
2. Independently audit G07 observation continuity, signal identification and correction terms; use the retained per-epoch terms rather than drop G07 from this truth-inspected interval.
3. Obtain the prepared geometry/truth-export/calibration clarifications. No author message has been sent.
4. Resolve or explicitly bound these assumptions before freezing a separate held-out interval. Do not claim calibrated uncertainty, full-drive readiness or weighting gains.

[Run commands](../../../docs/real-baseline.md#investigate-saved-results) reproduce the audit. Large generated reports remain under ignored `results/`; compact hashes are retained in the existing evidence record.
