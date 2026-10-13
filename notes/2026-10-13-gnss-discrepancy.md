# GNSS discrepancy resolved — 13 October 2026

## Finding and recommendation

**Verified on two short Medium segments:** differences in measurement composition, weighting and success criteria explain the previously reported Python/C standalone discrepancy. A small explicit diagnostic GPS model matches pinned C RTKLIB without changing upstream source or adding dependencies. Do not adopt native Python pntpos or maintain a patched positioning fork.

**Proposed implementation direction:** retain the checked low-level GNSS primitives behind an explicit project-owned measurement contract, with GPS header selection, health/age checks, correction ownership and a tested variance policy. Use C RTKLIB offline as the regression reference. The controlled weighted least-squares diagnostic can inform a small initializer; it is not yet a production adapter or baseline. There is no evidence here that a full C pipeline migration or extra GNSS framework is needed. Sensor calibration is the next scientific gate.

This conclusion revises the earlier uncertainty in [feasibility evidence](2026-10-13-foundation-feasibility.md), not its historical measurements. User authorized investigating the discrepancy and selecting the simplest sound solution. Production incorporation and full real-IMU fusion remain separate work.

## Experiment and provenance

[Reproduction instructions](../experiments/gnss_discrepancy/README.md); [metrics and hashes](2026-10-13-gnss-discrepancy-summary.json). Base commit, source/input/output hashes and upstream pins are recorded in the summary. Tested code is the base plus this PR's diagnostic/tests diff. Python 3.12.2 / Darwin arm64 / existing locked NumPy/SciPy environment. C was built from the pinned source through the disposable feasibility builder. No raw inputs, existing production code, configs or dependencies were modified.

Discovery: indices 0–29, GPS SOW 95593.006–95622.006. Verification: indices 300–329, GPS SOW 95893.006–95922.006; selected by index **before evaluating the fixes**, not selected for favorable results. Both are from the same drive, so verification is not an independent dataset/generalization claim. GPS C1C only, 10° elevation mask, no C/N0 threshold, health and 7200 s age guards, cold-start each epoch from the same RINEX approximate ECEF. No truth enters the solver. Previous solution differences reproduced (small ~0.00004 m change comes from comparing full-precision C harness coordinates rather than rounded .pos output).

At identical position/zero clock, 377 selected satellite records match raw and code-bias-corrected observations exactly. After aligning the model, maximum residual difference is 1.17e-8 m and total variance difference 4.99e-10 m². Satellite geometry/clock and atmospheric terms match the C calculations. Required tolerances were residual 0.1 m, variance 0.01 m² and shared accepted-epoch position 0.1 m; intermediate failures were retained rather than thresholds relaxed.

## Causal ablations

Median 3D position disagreement with C on shared accepted epochs:

| Stage | Discovery (11 shared) | Verification (26 shared) |
| --- | ---: | ---: |
| Native pntpos, GPS coefficient boundary already corrected | 23.4857 m | 26.2592 m |
| Remove only extra troposphere mapping | 0.9546 m | 2.1009 m |
| Explicit model, same native measurement weights | 0.9546 m | 2.1009 m |
| Reference variance composition, upstream satellite variance | 0.2621 m | 0.7006 m |
| Reference variance composition and RINEX accuracy interpretation | <1e-8 m | <1e-8 m |

Final maximum accepted-epoch position difference across both segments: 1.81e-8 m. This is numerical agreement for related implementations under the same model, not nanometre physical positioning accuracy. The high agreement is useful to isolate implementation errors; it does not establish correctness of all shared physical assumptions or covariance calibration.

1. **Extra troposphere mapping is the dominant native residual error.** The component tropmodel already returns slant dry/wet delays, while native pntpos multiplies them by another mapping function. Fixed-state native residual disagreement reaches 24.06 m. One reversible ablation removes the second mapping and explains most of the solution shift. The explicit model sums the slant components once.
2. **Native weighting is a different model, not merely a scale change.** Native variance is approximately `(0.003 m)^2 * (1 + 1/sin(el)^2)`. The pinned C reference instead combines elevation measurement variance `0.09*(1+1/sin(el))`, satellite ephemeris variance, code-bias variance, ionosphere variance and troposphere variance. This changes relative satellite weights. The tiny native variance is not being accepted as credible measurement uncertainty. Reference variances are reproduced for diagnosis; they do not automatically become the uniform experimental baseline.
3. **A separate ephemeris-variance mismatch surfaced while aligning weights.** RINEX GPS accuracy is stored in metres. Pinned Python code applies an index-like lookup to it, while C quantizes it to the GPS URA upper bound and squares that standard deviation. Differences reached 5.8 m² in the interim aligned calculation. The diagnostic explicitly handles the supported GPS RINEX accuracy range and rejects unsupported/nonfinite values. Native pntpos ignores satellite variance, so this mismatch is not incorrectly claimed as a direct cause of the original native solution; it matters when composing the controlled reference variance.
4. **Native success is not C-equivalent validity.** All 60 Python epochs were reported successful. C accepts 11/30 discovery and 26/30 verification, rejecting the remaining 23 for chi-square residual failures. With the explicit convergence plus reference chi-square/GDOP policy, all 60 acceptance decisions match C. Forcing native MAXITR to one still reports SOLQ_SINGLE (5); source inspection shows failure status is overwritten after the iteration-limit branch. It must not be trusted as a convergence check.

Primary inspected source: [Python pntpos](https://github.com/rtklibexplorer/RTKLIB-py/blob/5d8968d85902b94e29e5b221e5f7ba35b22ca8a4/src/pntpos.py), [Python ephemeris variance](https://github.com/rtklibexplorer/RTKLIB-py/blob/5d8968d85902b94e29e5b221e5f7ba35b22ca8a4/src/ephemeris.py), [Python RINEX decoding](https://github.com/rtklibexplorer/RTKLIB-py/blob/5d8968d85902b94e29e5b221e5f7ba35b22ca8a4/src/rinex.py), [C residual/variance/validity](https://github.com/tomojitakasu/RTKLIB/blob/71db0ffa0d9735697c6adfd06fdf766d0e5ce807/src/pntpos.c), [C URA variance](https://github.com/tomojitakasu/RTKLIB/blob/71db0ffa0d9735697c6adfd06fdf766d0e5ce807/src/ephemeris.c), [C RINEX URA decoding](https://github.com/tomojitakasu/RTKLIB/blob/71db0ffa0d9735697c6adfd06fdf766d0e5ce807/src/rinex.c).

## Limits and best-solution check

We stopped after the two segments met the declared model/solution thresholds and acceptance agreement. No need to emulate every constellation or retrofit native PPK code. No monkey patches are part of the proposed production design; the temporary mapping and iteration-limit ablations are restored immediately. No upstream fork or new runtime dependency was introduced (SciPy was already locked).

The explicit policy is reference-equivalent, not a safety/integrity guarantee. C thresholds are tabulated/rounded while diagnostic chi-square quantiles are calculated; no boundary disagreements occurred here. Real graph usage may retain partial observations instead of copying standalone epoch rejection. Future uniform/elevation/C/N0/robust/adaptive comparisons must define their own controlled variance/rejection protocol without changing corrections or hiding failures.

Full-drive behavior, missing/stale/unhealthy navigation cases, code mappings beyond GPS C1C, week rollover, broad initialization robustness, performance, ground-truth error and uncertainty credibility remain unvalidated. Initial receiver position from the header is far from the true moving receiver; successful convergence here is evidence for these samples, not a universal initializer. The C harness accesses static routines by including pinned upstream source from the build tree; this is a diagnostic technique, not an integration interface to ship.

## Validation and retained artifacts

12 tests passed, including new GPS accuracy conversion/boundary rejection and insufficient/rank-deficient geometry tests; Ruff and documentation/diff checks passed. End-to-end runner rebuilds C diagnostics and reproduces both-segment agreement. Existing synthetic GNSS/IMU regression still passes. Two datasets were not used; the verification segment is a second part of the same dataset.

Full local-only outputs under ignored `results/gnss_discrepancy/`: per-satellite C CSV, C solutions with rejection reasons, and per-stage/per-epoch report JSON. Compact metrics, code/input/artifact hashes and source links persist in Git. Regenerate using the README if this checkout is unavailable; no private data is committed. No real fused trajectory or new ground-truth result was generated.

## Next action

Verify real sensor calibration and reference-point/time/frame contract for the selected Medium GNSS/IMU pair. In parallel with that gate, specify the minimal measurement adapter from these findings: explicit GPS correction/variance fields, fail-closed navigation handling, and a solver status separating convergence from quality. Promote only tested necessary code in a focused subsequent PR; do not carry diagnostic stages or private C routines into the runtime pipeline. Then freeze a short real fusion segment under Sprint 01. Adaptive weighting remains after baseline validation.
