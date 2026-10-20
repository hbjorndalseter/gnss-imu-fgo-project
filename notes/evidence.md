# Evidence summary

Consolidated 20 October 2026. Current tasks/acceptance live in [status](../docs/status.md), models in [architecture](../docs/architecture.md), and runnable commands in [testing](../docs/testing.md). These are historical results at named revisions, not new scientific runs. [Exact metrics, input/source/artifact hashes and original-note links](evidence.json) are retained separately; read only the required `records` entry. Original prose is recoverable at revision `5934df6` through that index.

## Implementation choice

The October 13 assessment compared end-to-end integration, established GNSS primitives plus a small graph, and a fully custom pipeline. Component assembly was recommended for direct per-satellite variance/factor/marginal control without rebuilding orbital mechanics. The user authorized bounded feasibility and subsequent implementation; Python/GTSAM now implements the engineering path, while RTKLIB-py remains an explicit external checkout rather than a locked dependency. Native Python `pntpos` was not adopted. No real fused baseline or stack-wide performance claim follows.

Inspected source revisions: [RTKLIB-py](https://github.com/rtklibexplorer/RTKLIB-py/tree/5d8968d85902b94e29e5b221e5f7ba35b22ca8a4), [C RTKLIB](https://github.com/tomojitakasu/RTKLIB/tree/71db0ffa0d9735697c6adfd06fdf766d0e5ce807), [GICI](https://github.com/chichengcn/gici-open/tree/f2b8579f4fab9dff2b0950b11cc04aefe6d48e3a), [gsdc2023](https://github.com/taroz/gsdc2023/tree/29923f9f370f09ebc00f96d8cca375007a18e7d5), [inuex35](https://github.com/inuex35/tightly-coupled-gnss-imu-fgo/tree/31d71c0c8f23504d57fb3ab68ea695fe38d7de14), [GraphGNSSLib](https://github.com/weisongwen/GraphGNSSLib/tree/d861802ce69de420b7d99f4becac44ed85be4c42). GICI was a Linux/Ceres fallback; Suzuki's MATLAB ecosystem a later smartphone reference; differenced RTK/ambiguity systems change the experimental problem; GraphGNSSLib estimator licensing was unresolved. Candidate builds and cross-stack benchmarks were not performed. Historical license inspection: RTKLIB-py/gsdc MIT, GICI GPL-3.0, inuex35 BSD-3-Clause; verify component notices before incorporation/distribution. This repo has no project-wide license; choose one explicitly before distributing derivative code.

## Data and navigation

[Manifest](../data/UrbanNav-HK-Medium-Urban-1.manifest.yaml) identifies the existing external raw-data root. Medium has 314194 Xsens samples, 787 truth epochs, 786 splitter GNSS epochs/4554 GPS C1C values; 753 epochs contain at least four codes. Original F9P has 657 epochs/3792 codes and a 131 s gap (SOW 96150.005–96281.005). Splitter is a geodetic-antenna debugging candidate, not an automatic low-cost-antenna choice.

GPS week 2158; paired UTC is GPS minus 18 s for this recording. Common GNSS/IMU/truth interval is SOW 95593.548635–96378.006; 785 GNSS epochs inside it do not imply 785 integrable edges. Timing does not prove hardware latency. Raw values/cadences and quaternion conventions were checked; no fitted latency or calibrated quiet-window bias/noise was adopted.

Broadcast file `BRDM00DLR_S_20211370000_01D_MN.rnx` was obtained September 25 from [IGS/BKG, day 137](https://igs.bkg.bund.de/root_ftp/IGS/BRDC/2021/137/BRDM00DLR_S_20211370000_01D_MN.rnx.gz). Extracted SHA-256 `5bb4e5ee76b4b8b014ab35aa578c7bb0ce64639366ecd24410cf1ac522c6e915`; archive `904e70cc2b0fe61e2751f216196b7a6f9769d932e8d7868ebffcc3789b012955`. All observed GPS codes had healthy nearby navigation in the audit; production still rejects invalid messages per observation. `2026-10-13-calibration-summary` retains counts, source snapshots and raw hashes.

## GNSS reference and discrepancy

The historical full-drive C GPS-only reference produced 406/787 matched truth epochs (51.6%); median/p95 horizontal error 7.31/38.02 m, 3D 17.81/136.19 m; maximum horizontal/3D 125.28/227.70 m. Reference-point offsets were not applied. These are qualified reference results, not fusion acceptance; evaluation uses nearest truth within 0.5 s and is not the planned interpolated fused evaluation. An all-constellation trial yielded 235 solutions and was not selected. [Reproduction](../docs/testing.md#historical-reference-and-diagnostics).

Initial component feasibility matched 200 GPS primitive rows in the first 30 epochs. A mixed-header bug overwrote GPSA/B with QZSA/B (up to 1.334 m ionosphere disagreement); explicit GPS-only parsing fixed it. Native `pntpos` remained unacceptable: it double-mapped slant troposphere, used different weighting, and could overwrite iteration-failure status with success.

The discrepancy investigation preselected discovery indices 0–29 and verification 300–329 from the same drive. Final model matched 377 C residual/variance rows; max differences 1.17e-8 m / 4.99e-10 m². Corrected code matched exactly. Median solution discrepancies across ablations (discovery/verification): native 23.49/26.26 m; one trop mapping 0.95/2.10 m; C weights with upstream ephemeris variance 0.26/0.70 m; correct RINEX URA interpretation <1e-8 m. Final max accepted-position disagreement 1.81e-8 m; all 60 reference acceptance decisions matched (11/30 and 26/30 accepted). This is shared-model numerical agreement, not physical accuracy or independent dataset validation. The C probe and [fixed selection](../experiments/gnss_discrepancy/selection.txt) remain reproducible. Exact `2026-10-13-feasibility-summary` / `2026-10-13-gnss-discrepancy-summary` records retain failed stages and hashes.

## Provider and fusion checks

| Work / merged PR | Verified result | Limit / exact record |
| --- | --- | --- |
| [Adapter #7](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/7) | 377 C rows; constant variance changes weight only; explicit rejection/correction terms; 29 tests then | No provider or fusion at that revision; `2026-10-13-adapter-summary` |
| [Provider #9](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/9) | Pinned clean loader; refreshed corrections; position/clock initializer; 753 numerically converged and 33 insufficient-satellite epochs across 786; 37 tests then | Convergence is not quality; no truth loaded; `2026-10-20-provider-summary` |
| [Graph #10](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/10) | Accelerating/outage/doubled-code-noise cases optimized in 3 iterations; positive IMU-position marginals; repeat identical excluding runtime; 43 tests then | Ideal data and known initial pose/velocity/bias; `2026-10-20-runtime-fusion-summary` |
| [Preparation #11](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/11) | Exact timestamp splitting and explicit seed policy; 784 valid Medium edges, first rejected outside support; zero duration error; 53 tests then. Prepared synthetic position error 5.087e-9 m under 0.001 m criterion; repeats identical | Real slicing only, synthetic fusion only; `2026-10-20-preparation-summary` |

Synthetic checks cover stationarity, turning, known-bias compensation, accel/gyro ordering, Brownian bias variance proportional to elapsed time, rate/density scaling, antenna/clock derivatives and outage handling. They do not establish real initialization, bias identifiability, Monte Carlo consistency or calibrated covariance. The early standalone two-node graph remains a historical regression, separate from the runtime pipeline.

Full outputs are ignored local-only under `results/{feasibility,gnss_discrepancy,calibration_readiness,adapter_validation,provider_validation,synthetic_fusion,prepared_fusion}/`. JSON retains input/artifact hashes; regenerate when local artifacts are unavailable. Temporary external clones are not durable artifacts. Old source hashes identify their tested revisions and may differ from current source.

## Calibration findings

The [calibration contract](../docs/calibration-contract.md) owns current physical conventions and four unsent author questions. Original [UrbanNav revision](https://github.com/IPNL-POLYU/UrbanNavDataset/tree/b9d4b9c0e0c2d4ccdb6411e0a36f9955d25483f4), [paper](https://navi.ion.org/content/navi/70/4/navi.602.full.pdf) §§3.1–3.2, and [IE 8.70 manual](https://hexagondownloads.blob.core.windows.net/public/Novatel/assets/Documents/Waypoint/Downloads/Inertial-Explorer-User-Manual-870/Inertial-Explorer-User-Manual-870.pdf) pp. 89, 91, 179 were inspected October 13. Paper: SHA-256 `0bbf71956c44c5882e25cece3b6f10f6f53d3830de8e750f1afb42d8cf6b98fd`; IE manual `c60a1605df86410334e4bdf3b5ed95a0d8dbae9011cf9b4c3d87258fc7e1d770`.

Noise-export provenance is inferred, not proven. [imu_utils revision](https://github.com/gaowenliang/imu_utils/tree/f8a770cc81f8c86e93ee3c94518d2456dc722ad3) exports `_n` as sqrt(calibration frequency) times fitted Allan deviation at 1 s, potentially containing multiple noise terms; `_w` is minimum fitted deviation (bias instability), not Brownian random-walk density. The historical pre-acquisition revision `2cdda91d5b7206517abb080e585c4f2793e523f1` uses identical fitter formulas. UrbanNav Medium/Deep/Harsh/Tunnel coefficients are byte-identical. Direct squaring, division by sqrt(400), and instability-to-walk mapping are unjustified without tool/settings/units provenance. Older sensitivity scenarios were hypotheses, not confirmed interpretations.

IE Q1 fixed integer, Q2 converged float/noisy fixed, Q3–4 converging float is a provisional dataset mapping. Manual accuracy ranges are not covariances; raw truth has no uncertainty columns. IE supports coordinate transfer at export, so the actual exported point cannot be assumed. IMU identity (paper MTi-30 vs README MTi-10), lever precision (<5 cm paper vs ±0.1 m YAML), signed antenna/truth mapping and uncertainty remain open. No source search, quiet-window statistic or generic SPAN specification closes these gates.

## Consolidation provenance

This alignment changes documentation only. All original seven summary objects remain structurally unchanged in `evidence.json`; former prose and the September reference are recoverable through `original_notes` at the pinned revision. `PROJECT_REFERENCE.md` storage guidance moved to the README; its full text and the former onboarding review remain in Git at that revision. Historical four-test environment smoke results did not establish scientific acceptance. Future results should extend this summary and JSON rather than recreate daily handoff narratives. No source code, executable tests, dependency lock, raw inputs or external Miro/Notion content was changed. The redundant tests README and former onboarding/process documents were consolidated; reference harnesses remain intact. The user’s concurrent cleanup commit `1cdae7f` was integrated, preserving its removal of `data/.gitkeep` and removing the obsolete ignore-rule exception.

## Real-data diagnostic

User authorized completing runnable real-baseline testing. Tested source commit `3b2ffc3` adds `baseline.py`, a frozen diagnostic config, bounded fused-reference evaluation and CLI/protocol tests; no dependency changes. Original Medium indices 1–10 (week 2158, SOW 95594.006–95603.006) were declared before inspecting fused truth errors. Initial AHRS orientation, offline GNSS velocity, zero bias, white/bias-walk densities and lever cases are explicit unverified hypotheses. Truth is parsed for positions only after fitting; raw antenna-to-export-point mismatch remains unresolved. No fitted calibration, held-out evaluation, method gain or credible covariance claim.

All four cases optimize with 10/10 selected states and 10/10 bounded reference matches; each repeats with exactly identical graph output. Raw hashes unchanged. Reported discrepancies are intentionally retained rather than choosing a favorable case:

| Case | Iterations | Horizontal RMSE (m) | Absolute vertical RMSE (m) | Repeat identical |
| --- | ---: | ---: | ---: | --- |
| base | 5 | 12.674 | 31.154 | yes |
| lever_plus | 5 | 12.674 | 31.155 | yes |
| lever_minus | 5 | 12.674 | 31.154 | yes |
| noise_high | 5 | 12.670 | 31.154 | yes |

59 tests and Ruff pass, including frozen selection, missing/invalid assumptions, input-hash mismatch, protected outputs/failure evidence, bounded truth interpolation and common-epoch/Q-stratified metrics. The final four-case verification took about 37 s on the recorded Mac environment (not a cross-platform benchmark); each optimization roughly 4–5 s. Plots were generated and visually inspected. Root/case reports, preparation/graph JSON, CSVs and PNGs are local-only in `results/real_baseline_verified/`; exact source/input/config/artifact hashes are under `records.real-baseline-diagnostic-2026-10-20` in [evidence JSON](evidence.json). The first preflight and single-case runs remain exploratory local artifacts; this record refers to the final committed-source verification.

[Run guide](../docs/real-baseline.md) provides preflight, repeated base and all-case commands. Completion is diagnostic software execution, with `accepted_real_baseline: false`; calibration, initial-state/reference uncertainty and suitability still gate scientific acceptance. No raw files, dependencies or receiver policy were changed, and no author messages were sent.


### Saved-run investigation

User runs on main `31a2018` were reviewed and the base rerun matched the saved graph exactly, including repeated output. The [investigation findings](../docs/medium-investigation.md) retain vertical and satellite discrepancies, an independent height-conversion check and the manufacturer-noise failure. The failure is in first-pose marginal covariance extraction after six optimizer iterations (cost 183.532625), not a completed baseline; QR experimentation also failed and was not adopted. No satellite exclusion, noise retuning, geoid/empirical offset or raw-file change was made. Validation: 64 tests, Ruff and diff checks. Exact source/artifact hashes and paths: `records.medium-real-run-investigation` in the evidence JSON.


### Short-graph covariance recovery

The [covariance follow-up](../docs/medium-investigation.md#covariance-recovery-follow-up) resolves manufacturer-noise extraction failure with bounded full-rank dense QR, retaining failed attempts as history. All four manufacturer cases now complete/repeat identically; all original cases retain their numerical graph contents with GTSAM as the covariance method. Rank 160/160, condition ~234240, QR/SVD covariance relative difference 9.21e-12. Validation: 75 tests, Ruff, real original/manufacturer all-case repeat runs and unchanged raw hashes. No physical calibration or vertical-discrepancy fix is claimed. Exact matrix/source/run hashes, commands and checks are in `records.medium-covariance-conditioning`.


### Script-first multi-interval workflow

The [local workflow](../docs/medium-workflow.md) implements reception/motion survey without truth-field access, deterministic temporal/indicator selection, frozen development batch execution and compact review files. Failed GNSS initialization remains eligible; technical exclusions, missing categories and failed jobs remain visible. Workflow-local reservation does not prove historical test independence. Validation: 85 tests, Ruff, and a 12-epoch real survey smoke check (no initializer failures, unchanged raw hashes, no truth fields used). Selection correctly refuses that incomplete survey. **No full survey or development batch was run by the agent**; the user performs that computation. Exact source/artifact hashes and checks: `records.medium-multi-interval-workflow`.


### Saved development GNSS/initialization audit

User `medium_workflow_01` attempted all twelve jobs: ten completed identically on repeat; two retained first-position failures in the three-GPS-code weak window. All six categories were selected and 16 windows remained reserved. Cross-interval signed vertical differences vary; manufacturer noise barely changes the discrepancies. The [post-run audit](../docs/medium-gnss-audit.md) now retains known-reference-point correction/geometry diagnostics, saved fused residual replay, flagged code/carrier continuity and same-interval displacement-seed comparison. It runs no optimizer and changes no measurements/settings. Validation: 95 tests, Ruff, and an explicitly incomplete real smoke audit of two epochs in one selected window, with matching saved residuals and unchanged raw hashes. The full audit remains user-run. Exact source/result hashes and checks: `records.medium-gnss-batch-audit`.


### Reviewed full user GNSS audit

The user completed `medium_gnss_audit_01`: six windows/60 reference matches, matching saved fused residuals within 1.87e-9 m, unchanged raw hashes and no reserved scoring. Original batch outcomes remain 10 completed/2 failed. [Reviewed findings](../docs/medium-gnss-audit.md#reviewed-user-results) show severely contaminated displacement-based velocity seeds, alongside large satellite discrepancies; no causal fraction or physical model correctness is established. Next proposed work is Doppler convention/availability inspection and synthetic validation before a frozen truth-independent initialization comparison. No replacement is implemented. Script-first execution preference and local artifact paths are persisted in status/AGENTS. Exact reviewed hashes and seed checks: `records.medium-gnss-audit-user-results`.

### Doppler initialization mechanics

Pinned component inspection found direct D1C decoding, forward-difference satellite velocity and scalar satellite clock bias with drift discarded. The [investigation](../experiments/doppler_initialization/README.md) adds a frozen-development inventory and synthetic range-rate/clock/sign checks. 102 tests and Ruff pass; only a source-index-80 smoke was run (seven usable pairs; clock-step difference <8.94e-10 m/s). No velocity solution, replacement seed, full inventory, fusion or truth scoring. Exact provenance: `records.doppler-initialization-mechanics` in [JSON](evidence.json).

The full user-run Doppler inventory is now reviewed: all 60 frozen epochs and hashes match, five windows have 4–9 usable pairs and 0210 has only three throughout; maximum clock-step discrepancy 2.28e-9 m/s. The isolated velocity/clock diagnostic is implemented, with 115 total tests and Ruff passing. Agent execution is limited to one real epoch (index 80, rank four, condition 6.05), not the full velocity run. No truth scoring, runtime integration or acceptance gain. Exact user inventory and solver smoke provenance: `records.doppler-inventory-user-results` and `records.doppler-velocity-diagnostic` in [JSON](evidence.json).

### Foundational repository code review

[Review of main bfe202c](../docs/reviews/foundation-review.md) covers the active pipeline and experiment runners. All 115 existing tests and Ruff pass, while disposable-fixture probes reproduce four defects: stateful ephemeris selection, inventory output/input alias overwrite, completion without residual replay and unequal compact metric support during dropout. No runtime fixes or real workflows were run. Archived impact of selection is unestablished; ten completed batch summaries have matching 10/10 metric support. The completed user Doppler diagnostic retains 60 epochs/50 solves/10 failures; 0540 has large velocity/position sensitivity. Exact provenance: `records.foundation-code-review` and `records.doppler-velocity-user-results` in [JSON](evidence.json).

The user authorized F1–F4 repairs and continuous documentation alignment. [Repair validation](../docs/reviews/foundation-review.md#repair-contract-and-validation): 146 tests/Ruff pass; actual pinned-selector transition has zero state/cost/Jacobian change, protected writers preserve artifacts, new baseline summaries bind original admission/graphs, and paired summaries retain matched counts. Prepared/graph-only synthetic CLIs and a completed synthetic baseline manifest test pass. Only one real Doppler epoch was smoked; completed real workflows remain untouched. Legacy artifacts retain original provenance and cannot acquire new replay certification. Exact tested sources, commands and output hashes: `records.foundation-correctness-fixes` in [JSON](evidence.json).

### Frozen selection-impact diagnostic

The [new bounded comparison](../docs/selection-impact.md) loads the fingerprint-checked historical provider from Git and compares it with the repaired provider using the same decoder, code model and frozen development windows. Four fixed call schedules expose legacy/current and first/revisit input differences without fitting or truth. 163 tests and Ruff pass; the agent smoked only indices 100–101 (104 cross-model satellite comparisons, 52 revisits per model, zero differences, incomplete report). The full comparison was subsequently completed by the user and reviewed below. Exact commands/source/artifact hashes: `records.selection-impact-comparison` in [JSON](evidence.json).

### Reviewed full selection-impact result

The user completed `results/selection_impact_01/review.json`: all six windows/60 epochs and four call schedules are covered; canonical invariants pass. All 2,864 legacy/current satellite comparisons and 1,432 revisits per model show zero selection, usability, state or numerical differences. Report/detail hashes and original plan/batch hashes were verified; recorded current source hashes match the reviewed source. Inputs are reported unchanged; no reserved epochs, truth, IMU, fitting, fusion or seed changes were used. This gives no evidence that the cursor defect explains the frozen-window errors under these schedules; it does not reconstruct archived optimizer calls or validate physical models. Next: independent GNSS forward/rate-model and rotating/accelerating IMU checks before adopting Doppler initialization or another fusion run.

Exact provenance: `records.selection-impact-user-results` in [JSON](evidence.json). No runtime changes or repeated real computations.

### Research-inspired reference comparison

The agent completed the authorized full comparison on the original six windows/60 epochs. Independent C/Python decoding and masks agree; 322 code residuals differ by at most 1.164e-8 m. Both equal-weight position solves complete the same 50 epochs and agree within 0.285 mm. Native weighted RTKLIB accepts 25: 23 residual-test, two GDOP and ten insufficient-satellite rejections remain visible. Accepted weighted versus unweighted positions differ by up to 4.45 m; this is model/quality behavior, not accuracy truth. Header Doppler differences reach 0.091 m/s; applying the same current rate equation to C/Python inputs reduces the maximum difference to 0.000397 m/s. The differing pinned RTKLIB/GVINS Earth-rotation conventions are isolated, not silently reconciled. Exact-rotation geometric rate recovery errors are below 8e-8 m/s; analytic simultaneous turning/acceleration IMU errors decrease with step refinement. All 168 tests, Ruff, prepared and synthetic graph CLIs pass. No runtime policy, raw data, original result, frozen selection or scientific acceptance changed. This narrows the next task to explicit initialization/observation-quality handling for an ordinary reproducible baseline. C/Python share RTKLIB ancestry; actual sensor calibration and Doppler accuracy remain unvalidated.

[Run guide and interpretation](../docs/reference-comparison.md). All run/build/raw CSV/analytic/test logs and exact research snapshots are retained under `results/reference_comparison/`; `run01` is exploratory and `final` is the committed-source result. Exact provenance: `records.research-reference-comparison` in [JSON](evidence.json).

### Bounded GSDC dataset feasibility

A bounded GSDC feasibility assessment downloaded 13 pinned public sample/reference files (212,489 bytes), with no full training-drive or multi-gigabyte archive download. The Stanford Pixel 7 Pro unit-test fixture contains five GNSS/reference epochs over four seconds, 180 observations, 169 finite positive pseudoranges, and no accelerometer/gyro samples or device_imu.csv. Reference horizontal accuracy fields are populated while vertical accuracy and elapsed realtime are empty. This is schema evidence only, not a full-drive or fused-baseline test. Inspected Suzuki processing requires staged initialization, Android/device clock handling, synchronization/mounting assumptions, base-assisted corrections and other factors/offsets; it is not a direct replacement for our standalone graph. MATLAB was not on PATH and the published estimator was not run. Recommendation is to retain UrbanNav and borrow staged GNSS position/velocity initialization; GSDC remains a later cross-device candidate. No runtime dataset/configuration, frozen window, original output or scientific acceptance changed. Final audit, 172 tests and Ruff pass; all downloads, manifests and command/log outputs are retained locally.

[Assessment and reproduction](../docs/dataset-assessment.md). Exact provenance: `records.gsdc-dataset-feasibility` in [JSON](evidence.json). No full GSDC fusion readiness or comparative accuracy claim.

### Staged GNSS bootstrap

The offline [bootstrap](../docs/staged-bootstrap.md) implements truth-free joint code/Doppler and trapezoidal-motion fitting on the original frozen windows, with three declared motion sensitivities and two starts per case. Saved isolated fits are reused only as starting values; full and compact selection hashes are both preserved. Initial full fitting completed 15 cases over five windows, retaining the three-satellite window as failed. Runtime seeds/fusion, old results and scientific acceptance remain unchanged. Separate post-fit reference evaluation, complete validation and final hashes are recorded in `records.staged-gnss-bootstrap` in [JSON](evidence.json).
