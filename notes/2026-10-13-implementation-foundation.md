# Implementation foundation assessment — 13 October 2026

## Recommendation and authority

**Proposed, awaiting user decision:** combine established GNSS processing components with a small, explicit tightly coupled GTSAM graph. Retain Python/uv/GTSAM as the leading candidate because it offers direct experimental control with less platform migration than the inspected end-to-end packages, not because the old repository chose it. Do not yet replace dependencies, delete files, import upstream code or implement the full baseline.

Use an established implementation for RINEX/ephemeris/corrections; own the sensor adapters, graph assembly, per-observation variance policy and evaluation. Initially assess GPS L1 code with IMU preintegration on a short batch segment. This is a proposed simplification, not a new accepted scope constraint. Keep satellite identity, epoch, raw code, C/N0, geometry, correction provenance and residuals accessible. Robust loss must remain independently configurable.

**Verified by source inspection:** the three approaches and concrete candidates below have identifiable implementation tradeoffs. **Not verified:** any candidate runs correctly on UrbanNav Medium or yields credible covariance. No external candidate was built or benchmarked and no real-data run was performed. This fulfills the assessment deliverable, not baseline readiness or approval of a stack.

## Revision and retrieval record

Project base: `30596b05e4fefede6004bc51b6f30d0c32e30ff6` (merged workflow PR #2). Inspected project source, tests, configs, setup, inventory and planning documents. External repositories were cloned shallowly to `/private/tmp/gnss-foundation-review/` for read-only source inspection; these temporary copies are not persistent evidence requirements. The immutable links below are the reproducible source record. Retrieval date: 2026-10-13.

| Candidate | Inspected revision / primary source |
| --- | --- |
| GICI-LIB | [f2b8579f4fab9dff2b0950b11cc04aefe6d48e3a](https://github.com/chichengcn/gici-open/tree/f2b8579f4fab9dff2b0950b11cc04aefe6d48e3a) |
| Suzuki gsdc2023 | [29923f9f370f09ebc00f96d8cca375007a18e7d5](https://github.com/taroz/gsdc2023/tree/29923f9f370f09ebc00f96d8cca375007a18e7d5) |
| inuex35 tightly-coupled-gnss-imu-fgo | [31d71c0c8f23504d57fb3ab68ea695fe38d7de14](https://github.com/inuex35/tightly-coupled-gnss-imu-fgo/tree/31d71c0c8f23504d57fb3ab68ea695fe38d7de14) |
| GraphGNSSLib | [d861802ce69de420b7d99f4becac44ed85be4c42](https://github.com/weisongwen/GraphGNSSLib/tree/d861802ce69de420b7d99f4becac44ed85be4c42) |
| RTKLIB-py | [5d8968d85902b94e29e5b221e5f7ba35b22ca8a4](https://github.com/rtklibexplorer/RTKLIB-py/tree/5d8968d85902b94e29e5b221e5f7ba35b22ca8a4) |
| Installed GTSAM | Existing locked 4.3.0 distribution, Python 3.12.2, Darwin arm64; official [IMU](https://borglab.github.io/gtsam/imufactor/), [pseudorange](https://borglab.github.io/gtsam/pseudorangefactor/), [custom-factor](https://borglab.github.io/gtsam/customfactor/) documentation consulted. Online examples can target develop, so installed API inspection is the version-specific evidence. |

## Three approaches

| Approach | Experimental control / covariance | Reproduction and effort (assessment, not measured) | Verdict |
| --- | --- | --- | --- |
| Adapt end-to-end tightly coupled fusion | Existing factors and initialization; internal weighting/outlier/marginalization behavior must be exposed and controlled. Covariance access does not imply calibration | Less estimator code to write, but potentially large data/platform adaptation and hidden defaults to audit | GICI strongest inspected fallback; do not adopt wholesale yet |
| Established GNSS components + small graph | Explicit satellite variance and robust controls; GTSAM preintegration and marginals; own frame/lever-arm and uncertainty interpretation | Moderate integration/testing effort; avoids implementing orbital mechanics and a solver; Python GNSS adapter remains unproven | Recommended candidate |
| Build pipeline ourselves | Maximum design control, but all correction, Jacobian and covariance assumptions become our responsibility | Highest validation burden; risks spending project on navigation infrastructure | Reject full custom GNSS/solver development as initial strategy; custom graph glue remains necessary |

No numerical schedule estimates are justified without a bounded feasibility exercise. User familiarity with MATLAB/C++ and available Linux hardware remain relevant unknowns; recommendations assume continuing on the available Mac unless a migration is chosen.

## Candidate findings

### GICI-LIB: viable complete-system alternative

[README](https://github.com/chichengcn/gici-open/blob/f2b8579f4fab9dff2b0950b11cc04aefe6d48e3a/README.md) documents SPP tightly coupled GNSS/INS, optional ROS, Ubuntu 18.04/20.04/22.04, Ceres and C++ dependencies. [SppImuTcEstimator](https://github.com/chichengcn/gici-open/blob/f2b8579f4fab9dff2b0950b11cc04aefe6d48e3a/src/fusion/spp_imu_tc_estimator.cpp) adds raw pseudorange residuals, IMU measurements and window marginalization. This is a genuine fusion candidate rather than a position-only GNSS adapter.

[PseudorangeError::setInformation](https://github.com/chichengcn/gici-open/blob/f2b8579f4fab9dff2b0950b11cc04aefe6d48e3a/src/gnss/pseudorange_error.cpp) computes a measurement covariance including elevation and error terms. [GnssEstimatorBase](https://github.com/chichengcn/gici-open/blob/f2b8579f4fab9dff2b0950b11cc04aefe6d48e3a/src/gnss/gnss_estimator_base.cpp) constructs per-observation residuals and optional Huber losses: a concrete modification point, not a verified drop-in adaptive-weight plugin. [Graph::computeCovariance](https://github.com/chichengcn/gici-open/blob/f2b8579f4fab9dff2b0950b11cc04aefe6d48e3a/src/estimate/graph.cpp) uses Ceres covariance; inspect robust-loss defaults, marginalization and frame conversion before interpreting it as an uncertainty estimate.

Top-level [license](https://github.com/chichengcn/gici-open/blob/f2b8579f4fab9dff2b0950b11cc04aefe6d48e3a/LICENSE) is GPL-3.0; retain applicable notices and review third-party terms before reuse/distribution. UrbanNav text inputs, extrinsics, truth references and Mac build were not demonstrated by this inspection. Choose this route if a Linux environment is acceptable and a short feasibility run proves adaptations are smaller than component assembly.

### Suzuki gsdc2023: valuable later smartphone reference

[README](https://github.com/taroz/gsdc2023/blob/29923f9f370f09ebc00f96d8cca375007a18e7d5/README.md) specifies MATLAB R2024a, Ubuntu/Windows testing, a fork for GTSAM MATLAB wrappers, gtsam_gnss and MatRTKLIB. [fgo_gnss_imu.m](https://github.com/taroz/gsdc2023/blob/29923f9f370f09ebc00f96d8cca375007a18e7d5/fgo_gnss_imu.m) constructs satellite-specific pseudorange noise and robust factors and adds ImuFactor constraints. Its preprocessing includes base-observation corrections; it is not a direct undifferenced UrbanNav baseline. Marginal covariance export for our metrics was not established in the inspected entry point. MIT top-level license; wrapper/dependency licenses require separate checks. Strong GSDC reference, but MATLAB availability, wrapper builds and data conversion add uncertainty for the initial Medium work.

### inuex35 tightly-coupled-gnss-imu-fgo: real fusion, different experiment

[README](https://github.com/inuex35/tightly-coupled-gnss-imu-fgo/blob/31d71c0c8f23504d57fb3ab68ea695fe38d7de14/README.md) targets PPC urban-driving RTK, Linux x86_64, fork-specific GTSAM wheels and pinned cssrlib. [Factor builders](https://github.com/inuex35/tightly-coupled-gnss-imu-fgo/blob/31d71c0c8f23504d57fb3ab68ea695fe38d7de14/src/gnss_fgo/factors/factors.py) build double-differenced code/carrier factors with lever arms; [IMU code](https://github.com/inuex35/tightly-coupled-gnss-imu-fgo/blob/31d71c0c8f23504d57fb3ab68ea695fe38d7de14/src/gnss_fgo/factors/imu_preintegration.py) uses preintegration. [Ambiguity code](https://github.com/inuex35/tightly-coupled-gnss-imu-fgo/blob/31d71c0c8f23504d57fb3ab68ea695fe38d7de14/src/gnss_fgo/ar/problem.py) requests joint marginal covariance for ambiguity handling, not demonstrated position-credibility reporting.

BSD-3-Clause top-level license. Differencing couples observations through reference satellites, changing the meaning/correlation of “per-satellite” weights; AR, FDE, hold/reset and vehicle constraints add experimental dimensions. This is not a minimal substitution for our undifferenced weighting comparison. Keep as a reference rather than importing its full pipeline. Its reported performance was not reproduced.

### GraphGNSSLib: GNSS reference, not ready-made GNSS/IMU foundation

[README](https://github.com/weisongwen/GraphGNSSLib/blob/d861802ce69de420b7d99f4becac44ed85be4c42/README.md) describes pseudorange/Doppler and RTK FGO with RTKLIB decoding; tested setup is Ubuntu 16.04/ROS Kinetic. [psr_spp.cpp](https://github.com/weisongwen/GraphGNSSLib/blob/d861802ce69de420b7d99f4becac44ed85be4c42/global_fusion/src/gnss_estimator/psr_spp.cpp) passes per-observation noise from a weight matrix to pseudorange factors. This inspected path does not establish a raw-IMU tightly coupled baseline. The global_fusion package.xml license is TODO and no top-level license was found in the inspected tree (the rviz subpackage license does not license the estimator). Do not copy estimator code until permissions are clarified. Useful algorithm/reference context, not initial adoption recommendation.

### RTKLIB-py + GTSAM: promising component boundary, not yet validated integration

[ephemeris.py](https://github.com/rtklibexplorer/RTKLIB-py/blob/5d8968d85902b94e29e5b221e5f7ba35b22ca8a4/src/ephemeris.py) exposes ephemeris selection, broadcast propagation and satposs at estimated transmit time with clocks/health/variance; [rtkcmn.py](https://github.com/rtklibexplorer/RTKLIB-py/blob/5d8968d85902b94e29e5b221e5f7ba35b22ca8a4/src/rtkcmn.py) contains geodist Earth-rotation correction and atmospheric models; [rinex.py](https://github.com/rtklibexplorer/RTKLIB-py/blob/5d8968d85902b94e29e5b221e5f7ba35b22ca8a4/src/rinex.py) retains observation fields including signal strength. [pntpos.py](https://github.com/rtklibexplorer/RTKLIB-py/blob/5d8968d85902b94e29e5b221e5f7ba35b22ca8a4/src/pntpos.py) illustrates correction composition, not a covariance model to copy unquestioningly.

MIT top-level license; preserve notices and verify included component provenance. This inspected revision's last commit is 2023-10-07. Modules use flat imports and mutable navigation structures rather than a clean installed-library API. seleph selects nearby ephemerides without an explicit age rejection in the inspected function: the adapter must enforce message age/health. This is the first GNSS-component feasibility candidate, not an approved dependency. Compare its actual outputs with the separately pinned C RTKLIB reference; shared ancestry makes agreement useful for implementation checks but not independent proof of the physical model. If integration proves fragile, evaluate a narrow pinned C RTKLIB preprocessing boundary before migrating the whole fusion stack.

The installed locked GTSAM 4.3.0 exposed `PseudorangeFactor`, `CustomFactor`, `ImuFactor`, `CombinedImuFactor` and `Marginals` when inspected with Python. Its pseudorange constructor accepts a Point3 receiver position, clock variable, satellite position/clock and noise model. Do not confuse this with a Pose3 antenna lever-arm factor: IMU pose-to-antenna coupling and frame transforms must be explicit, using an appropriate verified built-in factor or a small tested custom factor. Establish clock units and correction ownership numerically to avoid double-counting Earth rotation/clock terms. GTSAM licensing and all chosen binary/dependency notices must be recorded at adoption; the [GTSAM 4.3.0 license record](https://github.com/borglab/gtsam/blob/4.3.0/LICENSE) specifies simplified BSD terms with separately licensed components.

Marginals are local linearized uncertainty, not demonstrated calibrated covariance. Robust and adaptive experiments need explicit treatment of weighting/Hessian assumptions; retain raw residuals, applied variances and posterior reference frame for analysis. Start without adding AR, carrier phase, ZUPT/NHC or learned weights unless required by a documented decision.

## File-level proposal (no changes executed)

| Current files | Proposed action after discussion | Reason / required follow-up |
| --- | --- | --- |
| README.md, AGENTS.md, PROJECT_REFERENCE.md, docs/*.md, docs/sprints/01-baseline-readiness.md | Keep; update selected architecture only after approval | Valid scope/workflow; historical storage details remain labelled |
| data/UrbanNav-HK-Medium-Urban-1.manifest.yaml and data placeholders | Keep | Provenance and inventory remain useful; verify paths/hashes locally |
| notes/README.md and existing dated/research/audit/navigation/reference notes | Keep as evidence; label prior runs unreproduced until used | Do not erase provenance or promote results to accepted baseline |
| src/gnss_imu_fgo/io/medium.py | Retain candidate; strengthen only against chosen data contract | Simple useful adapters; units/quality/reference-point semantics still need verification |
| src/gnss_imu_fgo/time.py | Retain candidate | Explicit GPS versus UTC; add boundary/week rollover checks if broader inputs require them |
| src/gnss_imu_fgo/io/rinex.py | Keep audit scanner; replace/extend estimation reader boundary if component uses its own decoder | Header indexing is not ephemeris validation; avoid inconsistent dual parsing without comparison |
| src/gnss_imu_fgo/audit.py | Retain as inventory diagnostic; adapt input interface as necessary | Not a positioning baseline; hashes/calibration are not established by current report |
| src/gnss_imu_fgo/evaluation/rtklib_reference.py | Retain as reference utility; extend or replace baseline evaluator | Needs controlled epoch policy, reference-point corrections, RMSE/coverage/covariance diagnostics and alignment validation |
| src/gnss_imu_fgo/gnss/__init__.py, estimation/__init__.py and other package __init__.py files | Keep minimal packages for component route; populate only when needed | No implemented estimator to preserve or remove; deletion buys little |
| config/medium_baseline.yaml | Keep as candidate input inventory; later separate input mapping from actual solver/method config | It is explicitly not runnable FGO configuration |
| config/medium_f9p_outage.yaml | Keep as optional later input variant | Outage experiment is outside first baseline; no deletion benefit |
| config/medium_rtklib_gps_single.conf | Keep with historical protocol | Independent-reference settings, not baseline fusion configuration |
| tests/test_nav_scan.py, tests/test_time_and_coordinates.py, tests/README.md | Keep existing focused checks; add behavior-based adapter/model tests when implemented | Four tests do not validate GNSS corrections or inertial fusion |
| pyproject.toml, uv.lock, .python-version | Keep provisionally; change only after component feasibility | Existing environment is usable; do not install an unverified GNSS dependency merely to match recommendation |
| .gitignore, .vscode/settings.json, results/.gitkeep | Keep | Small environment hygiene; generated run evidence remains governed by notes protocol |

No immediate deletion is recommended. This follows from the small useful scaffold, not a requirement to preserve old work. If a complete alternative is chosen, replace the superseded Python implementation/config/build files together with links from docs in a separate PR; Git history preserves them without a duplicate legacy tree. Project lacks a top-level LICENSE; choose an appropriate license with the user before distributing derivative code, and record upstream attribution when code is reused.

## Proposed next feasibility gate (requires direction decision)

1. Approve or reject the component-based direction; record authority under D09. Do not imply PR merge alone approves dependencies unless expressly stated.
2. Pin the GNSS component revision and expose a small observation/state/correction adapter outside the production path initially. Verify GPS C1C and S1C, time scale, health and message age on a short available Medium section; fail clearly on missing data.
3. Compare selected satellite position/clock/correction outputs and standalone solutions with pinned C RTKLIB using predeclared tolerances. Explain shared ancestry and all discrepancies. Confirm provenance and licensing before incorporation.
4. Demonstrate a short synthetic GTSAM graph with raw code, IMU coupling, nonzero lever arm and finite transformed position marginals. Test Jacobians and clock units; prove weights can change without changing graph/corrections. No need to benchmark all candidate stacks.
5. Go/no-go: continue only if the adapter is reproducible, correction ownership is explicit, factor/variance/covariance control works and no fork-only dependency is needed for the proposed minimum. Otherwise reassess a pinned C RTKLIB boundary or GICI/Linux with the user before a major migration.

The feasibility gate does not authorize adaptive tuning or claim a real baseline. Calibration and input access remain open under Sprint 01 gates 2–3.

## Checks and artifacts for this assessment

Commands: shallow `git clone --depth 1` of the five listed repositories; `git rev-parse HEAD`; targeted reads/searches of README, LICENSE and cited source functions. Local installed-API probe: `.venv/bin/python` with `import gtsam`, `importlib.metadata.version('gtsam')`, `hasattr` for the five APIs and `gtsam.PseudorangeFactor.__init__.__doc__`; all five APIs present, version 4.3.0. This is API availability only, not factor numerical validation. Previous solver smoke results remain historical in the repository review.

Persistent artifacts: this note, immutable source links, decision proposal and current status in the assessment PR. No raw data/outputs were generated; temporary cloned repositories need not be retained. Relative documentation file links and `git diff --check` are checked before delivery. Candidate builds, external test suites, performance and real-data outputs are explicitly unrun. Source inspection is bounded, not an exhaustive ecosystem or license audit.
