# Foundation feasibility — 13 October 2026

## Outcome

**Conditional go for established GNSS components + explicit GTSAM graph. No-go for adopting RTKLIB-py unchanged or using its native standalone solution as the baseline.** This is evidence from a bounded exercise authorized by the user after merging assessment PR #3, not a real GNSS/IMU trajectory or covariance-credibility result.

Retain the pinned low-level component as a candidate behind a tested boundary. Do not migrate stacks or delete existing work. Before real fusion, establish calibration and a controlled code-only model/solution whose correction ownership and validity policy are explicit. D09 authorizes feasibility only; D10 is the resulting recommendation.

## Reproduction and scope

Base main revision is recorded in the [machine-readable summary](2026-10-13-feasibility-summary.json); tested code is that revision plus the feasibility scripts/tests in this PR. Commands and predeclared thresholds are in [experiment README](../experiments/feasibility/README.md). Pins: RTKLIB-py `5d8968d85902b94e29e5b221e5f7ba35b22ca8a4`, C RTKLIB `71db0ffa0d9735697c6adfd06fdf766d0e5ce807`, locked GTSAM 4.3.0, Python 3.12.2 on Darwin arm64. No production dependencies changed. No external code is vendored. Pins/licenses were inspected in the [foundation assessment](2026-10-13-implementation-foundation.md).

The local Medium dataset was available under the existing external project folder, contrary to the fresh checkout's empty placeholders. It was read in place. Inputs: F9P splitter RINEX observations and merged navigation file; hashes in summary. First 30 epochs: GPS week 2158, seconds-of-week 95593.006–95622.006 (2021-05-17 02:33:13.006–02:33:42.006 GPST). No IMU or ground truth data entered the real-data component comparison. Geometry used the approximate receiver ECEF from the RINEX header, not a truth position.

C reference was rebuilt from the pinned official source. Initial temporary build used the documented POSIX feature-macro change and macOS `-lm` linking. The committed builder reproduces this in a disposable source copy and leaves the upstream checkout intact. The comparison harness saves observation-header position before reading navigation (the second read resets the station struct). Both the initial harness and final disposable-builder harness were exercised; final primitive outputs agree. Harness bookkeeping errors were corrected, not treated as component failures.

## Real-data component results

All 200 GPS records in the 30-epoch C reference matched. No observation was rejected by the probe's health/7200 s age checks in this segment; failure cases need additional production coverage. C1C and S1C matched exactly. Satellite transmit-time ECEF position maximum difference was 4.79e-8 m; satellite-clock maximum difference 5.42e-19 s; Earth-rotation-corrected range 1.12e-8 m. After explicit boundary handling, ionosphere and troposphere differences were below 5e-10 m (limited partly by printed C precision). All declared primitive tolerances passed. These figures show shared-model implementation agreement, not absolute physical accuracy; Python and C have common RTKLIB ancestry.

**Observed integration defect:** RTKLIB-py `rinex.py::decode_nav` writes both GPSA/B and QZSA/B into `nav.ion`. This file contains QZSS coefficients after GPS coefficients, so stock parsing silently uses the wrong constellation coefficients. Before the boundary fixes, maximum ionosphere disagreement was 1.334 m and the check failed. The original Python output is retained locally and summarized in Git. The probe explicitly reloads GPSA/B only, requires both coefficient rows, and sets ionosphere below the horizon to zero to match C's guard. This is a visible adapter rule, not a silent upstream edit.

Troposphere comparison sums the component's dry/wet **slant** returns once. Native `pntpos.py` additionally applies `tropmapf` to these returns; this requires resolution before reuse. Its variance and solution-validity logic also differ from official C RTKLIB. The component initializes tracing through `tracelevel(0)` and injects upstream's configuration module in memory; no config file is written into the checkout. The temporary prototype is single-process and not an approved general library API.

## Standalone diagnostic: not accepted

On the same 30 raw epochs, C RTKLIB with the versioned GPS single-point options produced 11 solutions; native Python pntpos reported 30. With GPS coefficient correction, a 10° elevation mask and no C/N0 threshold, the 11 common epochs differed by median 23.49 m and maximum 29.17 m in 3D. Matching used raw GPST within 0.02 s because C output is rounded/receiver-clock adjusted to integer seconds while raw epochs are at .006 s.

This comparison is deliberately diagnostic: different mapping, variance and acceptance logic prevent claiming solver equivalence. The discrepancy has not been quantitatively decomposed, and neither solution is being declared more accurate against truth here. Native SPP must not be used for initialization or baseline acceptance on the strength of the primitive pass. `gnss.json` distinguishes primitive `passed` from standalone `accepted: false`.

## Synthetic tightly coupled graph

Two epochs, eight satellite ranges per epoch, Pose3/velocity/clock/bias states, preintegrated IMU, nonzero yaw/pitch/roll and antenna offset [0.3, 0.8, -0.2] m. Clock variables are explicitly metres; this custom factor uses corrected code and does not double-apply satellite/atmospheric terms. Priors constrain initial state and bias. This verifies an explicit research graph boundary, not production initialization or motion observability.

Pose Jacobians checked against manifold finite differences: maximum discrepancy 2.34e-6 (threshold 1e-5). A one-metre clock increment changes the residual by one metre. Noiseless trajectory errors are below 1e-8 m; clock errors below 2e-9 m. Position covariance is finite and positive definite. Transforming the Pose3 local translation covariance to navigation coordinates and changing only code sigma from 1 m to 10 m increases final position-covariance trace from 0.442918 to 0.777203 m², with the same 21-factor structure and observations.

This is covariance response, not empirical credibility/calibration. Priors and synthetic perfect data matter. No robust/adaptive weighting experiment, runtime benchmark, Earth-scale fusion, real mounting correction or real-IMU validation is claimed.

## Validation and artifacts

Seven tests passed (four existing plus mixed-header coefficient regression, missing-coefficient rejection and synthetic fusion/covariance contract); Ruff passed. Final primitive probe passed after the boundary fixes. Repeated synthetic and primitive runs reproduced results. Documentation links/diff checks performed before delivery. Negative primitive comparison before the fixes is reported, not hidden. External full test suites and real fused trajectory are unrun.

Persistent artifacts: scripts/C harness under `experiments/feasibility/`, tests, this note and compact JSON summary with input/output hashes and metrics. Full local outputs are ignored under `results/feasibility/`: C CSV, GNSS JSON with satellite records, original failed-probe JSON, standalone .pos and synthetic JSON. Binary/build logs are local only. See summary for checksums; regenerate with the documented commands if this checkout is unavailable. No raw files or bulky generated results were committed.

## Next action

Proposed: keep the component-based direction, explicitly exclude native Python pntpos, and resolve a controlled code-only estimator/adapter (or narrow C preprocessing boundary) with agreed correction and validity rules. Extend missing/stale/unhealthy/navigation tests and verify calibration/reference points before combining real IMU. Discuss the standalone mismatch and adapter scope before promoting this feasibility code into production; the full baseline gate remains open.
