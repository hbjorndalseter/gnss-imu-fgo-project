# What the saved fusion adds

## Finding and scope

The existing diagnostic reports already contain a usable **system-level contrast** between per-epoch GPS C1C position/clock solutions and the uniform/L2 GPS/IMU graph. No new GPS-only fit is needed to describe that contrast. On the same 50 matched epochs out of 60 selected, fusion reduces pooled horizontal/vertical raw-reference RMSE from **71.45/166.14 m to 25.70/73.37 m**. Most of that reduction comes from window 0540. The system does not show a consistent vertical improvement across the other windows.

This is not a causal estimate of IMU benefit: fusion also adds first-state priors, AHRS-based attitude initialization, a GNSS-difference velocity prior, bias dynamics and cross-epoch constraints. The code-only comparator is the saved numerical initializer, not a native-quality-accepted RTKLIB solution or the staged code/Doppler/motion bootstrap. [D22](../../../docs/decisions.md#d22--oct-20--diagnose-fusion-contribution-before-expansion) keeps paper replication and broader execution paused.

## Paired saved results

All rows use the same per-window ENU frame, timestamps, interpolated raw-reference point and Q policy within the original report. Each executable window has ten paired epochs; all five original fused graphs are below the 30-iteration budget and have identical saved repeats. Both systems fail to supply an executable result for 0210; it stays in the selected denominator.

| Window | GPS-only H RMSE m | Fused H RMSE m | GPS-only V RMSE m | Fused V RMSE m |
| --- | ---: | ---: | ---: | ---: |
| 0100 | 14.47 | 14.61 | 37.05 | 38.43 |
| 0210 | failed | failed | failed | failed |
| 0540 | 150.14 | 23.43 | 349.74 | 105.63 |
| 0080 | 18.25 | 16.03 | 24.14 | 22.51 |
| 0300 | 3.50 | 4.46 | 35.55 | 39.86 |
| 0480 | 49.32 | 47.58 | 111.65 | 110.41 |
| All 50 paired epochs | 71.45 | 25.70 | 166.14 | 73.37 |
| 40 paired epochs excluding 0540 | 27.33 | 26.24 | 62.62 | 62.77 |

The last row is an influence diagnostic, not a replacement benchmark. The machine report retains every leave-one-window-out result as well as the full cohort. Horizontal mean/median/P95 for the full paired cohort are 33.05/18.40/71.42 m (code-only) versus 19.59/15.47/58.72 m (fused). Saved-row aggregation also reports vertical/3D statistics, signed vertical bias, quality counts, full-computed coverage and convergence-qualified support. No Q category or hard window is removed from the main result.

## Specific unresolved behavior: vertical motion

Saved trajectories show substantial changing height error, beyond a single constant position offset:

| Window | Original fused vertical error endpoint rate m/s | Recentered-prior rate m/s | Saved reference endpoint average Up m/s |
| --- | ---: | ---: | ---: |
| 0100 | -4.98 | -4.56 | 0.004 |
| 0540 | 6.45 | 1.80 | 0.009 |
| 0080 | -3.31 | -2.93 | -0.034 |
| 0300 | -3.41 | -2.59 | 0.003 |
| 0480 | -23.96 | -21.68 | -0.018 |

Rates are endpoint displacement divided by the nine-second span, not instantaneous reference velocities. Recentered values reuse the completed motion-sigma-1 prior experiment for interpretation; no scale or arm is newly chosen as a replacement. The other scales and their historical outcomes remain in the original evidence.

In 0480 the original fused Up velocity is -23.98 to -24.24 m/s, while its vertical error changes by approximately -215.64 m across the window. Its GNSS-difference seed Up velocity was -29.76 m/s. In the nearly stationary reference window 0300, fused Up velocity stays near -3.4 m/s. These are saved-state consistency clues, not a diagnosis of a particular sensor fault. Recentering the first priors reduces but does not eliminate these trends; the completed seed-only stopping rule still applies.

A fixed reference translation cannot explain a changing discrepancy on its own. Point assignment, time alignment, attitude/noise and local-model errors remain open, and no signed transform or reference correction is inferred from these rates. The next useful question is which terms in the declared objective support the persistent vertical motion.

## Compatibility and provenance

The audit checks the original plan and batch hashes against the completed control-comparison record, then checks bound summary/preparation/graph hashes. It requires the report's graph to equal that bound graph, its compact evaluation to equal the bound summary, its epoch rows to match the original selection, and recomputed RMSE to reproduce the stored values. It reads only the six selected diagnostic jobs, never reserved epoch artifacts, raw sensors or raw truth. Legacy reports retain their historical status; this audit does not retrospectively grant modern residual-replay certification.

The saved code initializer and graph share GPS C1C, the provider/correction family, uniform 100 m² variance and reference matching. Initialization refreshes elevation/admission during its iterations; the graph freezes admission at its starting states. Saved counts agree at all 50 executable epochs, but exact final initializer satellite IDs were not retained. Therefore equal counts do not prove identical final support. The numerical initializer uses its own 15-iteration/1 mm update rule; fusion uses LM with 30 iterations and 1e-8 error tolerances. Neither is native GNSS quality acceptance. Related C-model agreement and selector checks are already complete and need no repetition.

The staged bootstrap is separate: it uses Doppler and motion factors, so its better velocity estimates cannot be labelled a code-only baseline. The controlled warm-start study already shows that changing starts alone reproduces the original fused solution. These facts limit attribution without preventing the descriptive paired comparison above. Physical/reference/noise acceptance remains open under the [calibration contract](../../../docs/calibration-contract.md).

## Reproduce the metric audit only

From the repo root with the existing environment and original result trees available:

```sh
.venv/bin/python experiments/completed/fusion_contribution/audit.py \
  --workflow /absolute/path/to/results/medium_workflow_01 \
  --control results/fusion_seed_comparison/final \
  --output results/fusion_contribution/new-audit.json
```

The output must be fresh and outside the input trees. This command aggregates saved rows; it does not run optimization or load raw truth. The completed command wrote `results/fusion_contribution/final-audit.json`. `audit.json` preserves the initial metric audit, and `supplement.json` plus `supplement-command.py` bind the saved prior-arm/reference endpoint diagnostics. Validation logs and exact command/source/artifact hashes are retained locally and in `records.fusion-contribution-audit` in [evidence JSON](../../../notes/evidence.json).

Five focused tests cover paired/full coverage, empty support, duplicate/nonfinite epochs, unmatched reference errors, failed-window retention, bound-graph tampering and report/epoch mismatch. They pass, and Ruff passes. The real saved-artifact CLI ran successfully. No new fit, raw-data processing, reference scoring, reserved evaluation or historical workflow ran.

## Saved-state factor replay: why vertical drift is accepted

The four declared objectives (0300 and 0480, original and already-recentered motion-sigma-1 priors) replay successfully using the bound saved states, original raw GPS/IMU inputs and pinned provider. Maximum recorded/replayed cost difference is below 6e-14. No optimization or truth loading occurs. This checks objective construction at those states, not physical calibration or global optimality.

| Window / prior | Code cost | IMU cost | Velocity prior cost | Total cost |
| --- | ---: | ---: | ---: | ---: |
| 0300 original | 0.860577 | 0.000228 | 0.033053 | 0.924804 |
| 0300 recentered | 0.846609 | 0.000107 | 0.009689 | 0.868624 |
| 0480 original | 251.989831 | 0.025750 | 0.374656 | 253.101445 |
| 0480 recentered | 252.787844 | 0.030033 | 3.863622 | 261.953875 |

Costs are half the squared whitened residual norm. The report also retains first pose/bias priors and bias-walk costs and every factor residual. Small IMU cost means consistency with the IMU motion model, not small velocity error.

The diagnostic applies two fixed perturbation families: (a) common ENU Up translation, and (b) a constant Up-velocity increment with coherent position increments `delta_p_i = delta_v * (t_i-t_0)`. For the latter, the preintegrated motion residual is unchanged: a constant added velocity cancels between the position and velocity transitions. Both an independent synthetic test and the real saved-state probes verify this to numerical precision. This is expected inertial observability, not evidence of an IMU-factor implementation defect.

At the saved solutions, code and velocity-prior derivatives balance to below 2e-7 along this constant-velocity direction. IMU and bias-walk derivatives are effectively zero. The graph therefore has no inertial evidence against a *constant* descent; its absolute velocity is anchored by the code trajectory and initial prior. Relative acceleration/rotation consistency can coexist with an implausible absolute velocity.

Independent receiver clocks matter. The replay also analytically removes the mean code residual at each epoch (uniform variance and independent clocks), without changing trajectory/attitude/bias or optimizing them. Conditional Up-velocity code-cost curvature falls from 7.777 to 0.5645 in 0300 and from 8.174 to 0.9173 in 0480; the velocity-prior curvature is 0.01. These are conditional directional curvatures, not marginal information or calibrated uncertainty. Horizontal motion, position offsets and attitudes are held fixed, so full correlated observability can be weaker. Central differences at 0.1 and 0.05 give curvature agreement within 5e-6 in these probes.

**Diagnosis:** the saved objective accepts code-driven vertical velocity under weak initial-velocity information; the IMU cannot independently reject its constant component. This explains why replacing starts does nothing and why first-prior recentering helps only modestly. It does not prove which individual pseudorange errors, geometry or physical/timing conventions caused the preferred trajectory, nor does it rule out other implementation errors. Repeatedly adjusting seeds or arbitrary height/velocity priors is not a justified correction.

### Replay command and checks

```sh
.venv/bin/python experiments/completed/vertical_replay/run.py \
  --comparison results/fusion_seed_comparison/final \
  --component /absolute/path/to/RTKLIB-py \
  --raw /absolute/path/to/HK-Medium-Urban-1/raw \
  --output results/vertical_replay/new-replay
```

The output must be fresh. The runner binds original/controlled graph and preparation hashes, raw GPS/navigation/IMU hashes, selected epoch times, satellite admission, factor counts and saved costs. It checks whitened-cost equality, then retains fixed finite differences at both step sizes and ±1 m or m/s probes. It stops with a failure record on cost mismatch. It does not construct an optimizer, parse truth, score reference or fit a new state. Only the original selected 0300/0480 windows are evaluated; the loader may decode preceding observations to address their original indices.

`results/vertical_replay/guarded/review.json` holds the final replay; earlier `run01` and `final` outputs are retained as engineering iterations. Five new tests check runtime/replay agreement while prohibiting optimizer construction, constant-velocity invariance versus an inconsistent velocity-only perturbation, analytic clock profiling, and cost/admission mismatch refusal, and refusal to write into original artifact trees. Commands/logs/source/input hashes are in the evidence record.

### Correction decision (implemented below)

The replay identified missing absolute-velocity information and proposed actual pseudorange-rate factors rather than another starting velocity or recycled tight prior. That decision was implemented under D24 below with frozen rate/sign/clock-drift, noise, antenna-velocity and development-support conventions. The completed rate-model tests and saved artifacts were reused; no Doppler inventory or noise search was repeated.

Adding Doppler changes the declared pseudorange/IMU model; the subsequent user-authorized implementation is optional and documented below. The replay itself remains unchanged. If the intended baseline must remain strictly code+IMU, report its demonstrated velocity-information limitation and obtain independent initialization/calibration evidence instead of assuming IMU alone fixes it. Physical/reference/noise gates remain open. [Status](../../../docs/status.md#planned-steps-for-the-next-conversation) is the sole assignment of current work; historical next-step prose elsewhere is not a queue.

## Doppler correction on the original development support

The user authorized continuing with the specific correction proposed after the replay. [D24](../../../docs/decisions.md#d24--oct-20--optional-direct-doppler-correction) records that explicit measurement-model extension. The [policy](../../../config/doppler_fusion.json) was frozen before new fitting: direct GPS L1 Doppler, sigma 1 m/s, L2, two repeats, 30 iterations, original six selected windows and unchanged code/IMU/priors/starts. One sigma is inherited from the prior diagnostic; no noise/threshold search occurred. Code-only/IMU remains the default.

The archived `warm_start_only / motion_sigma_1` graph repeats are reused as the baseline. Both baseline and candidate use its exact saved starts and original first priors; no bootstrap motion or Doppler-derived prior is added. Direct rate factors and independent per-epoch receiver clock-rate states are the only graph additions. Rates are frozen on finite nonzero L1 Doppler intersected with original admitted code support. Satellite states and central 0.01 s satellite-clock derivatives follow the existing checked fixed-transmit-state rate model. The zero-lever placeholder is retained explicitly; it is not a newly verified physical mounting.

All five executable windows converge within 4–9 iterations; ten new fits have byte-identical pairs. 0210 retains the original three-code geometry failure and is not rescued by invented initialization. There are 292 admitted rate factors across the five windows. Both systems supply 50/60 selected epochs; all-computed and convergence-qualified paired supports therefore coincide in this run. Both repeats and original/new graph/preparation hashes are retained. Recorded optimizer-call times sum to 52.01 s for ten solves (2.46–8.30 s each); an end-to-end pipeline wall time was not recorded, so no throughput claim is made.

| Window | Baseline H RMSE m | With Doppler H RMSE m | Baseline V RMSE m | With Doppler V RMSE m |
| --- | ---: | ---: | ---: | ---: |
| 0100 | 14.61 | 8.02 | 38.43 | 36.20 |
| 0210 | failed | failed | failed | failed |
| 0540 | 23.43 | 17.37 | 105.63 | 100.35 |
| 0080 | 16.03 | 12.55 | 22.51 | 20.98 |
| 0300 | 4.46 | 2.97 | 39.86 | 44.33 |
| 0480 | 47.58 | 43.70 | 110.41 | 100.78 |
| All 50 paired epochs | 25.70 | 22.10 | 73.37 | 69.20 |

Horizontal mean changes from 19.59 to 16.82 m. The report retains horizontal/vertical/3D mean, RMSE, median/P95, signed vertical bias, every repeat/window and reference Q rows. All reference categories and the existing 1.1 s ECEF interpolation bound remain fixed. Errors compare estimated antenna against the raw exported truth point; physical acceptance remains open.

The targeted 0480 vertical-error endpoint rate changes from **-23.96 to +0.945 m/s** (nine-second error change approximately -216 m versus +8.5 m). Its estimated Up velocity endpoints change from about -24 m/s to +2.02/-0.51 m/s. In 0300 the rate improves from -3.41 to -1.23 m/s, but vertical RMSE worsens. These are development results: the missing velocity measurement reduces the demonstrated descent failure, while substantial absolute position errors and residual drift remain. No calibrated uncertainty, integrity, full-drive acceptance or default replacement follows.

### Run the declared correction and separate reference evaluation

```sh
.venv/bin/python experiments/completed/doppler_fusion/run.py fit \
  --comparison results/fusion_seed_comparison/final \
  --component /absolute/path/to/RTKLIB-py \
  --raw /absolute/path/to/HK-Medium-Urban-1/raw \
  --config config/doppler_fusion.json \
  --output results/doppler_fusion/new-fit

.venv/bin/python experiments/completed/doppler_fusion/run.py evaluate \
  --fit results/doppler_fusion/new-fit \
  --truth /absolute/path/to/HK-Medium-Urban-1/raw/ground_truth/UrbanNav_TST_GT_raw.txt \
  --output results/doppler_fusion/new-reference
```

These are reproduction commands, not instructions to rerun completed fits. The completed outputs are `results/doppler_fusion/run01` and `reference-guarded`. Fitting binds raw observations/navigation/IMU, saved controls/starts and source/config hashes before optimization; it never parses truth. Evaluation verifies the frozen graphs and original reference hash before loading truth in a separate process. Per-repeat failure JSONs, preparation/admission exclusions, iteration limits and repeat mismatches remain visible; no successful repeat erases a failure. Original workflows and the 46-window manifest are untouched.

All 223 tests and Ruff pass, including eleven new factor/protocol tests: independent rate/sign and derivative checks, clock/velocity recovery, synthetic code-driven drift correction, default/empty-rate behavior, missing-rate reasons, finite immutable inputs, nonzero-lever/timestamp/support refusal frozen-policy/report semantics, pre-truth artifact binding and protected output trees. The actual fit and evaluate commands ran. The original fit-runner source snapshot and initial reference aggregation are preserved alongside final reports and logs.

The subsequent 0300 height diagnosis below explains the offset/drift split and identifies unresolved measurement/reference provenance. It does not justify a height clamp or Doppler-sigma tuning. [Status](../../../docs/status.md#planned-steps-for-the-next-conversation) remains the sole assignment of current work.

## Window 0300 height diagnosis

Three bounded subtasks are complete: **B1** offset/drift separation, **B2** saved code/clock/height geometry and per-satellite residual replay, and **B3** reference-convention check plus correction/provenance conclusion. No optimization, changed admissions, new trajectory or parameter search occurred.

| Vertical diagnostic | Original GPS/IMU | With Doppler |
| --- | ---: | ---: |
| RMSE m | 39.857 | 44.325 |
| Mean signed discrepancy m | +38.636 | +44.185 |
| RMS after subtracting mean m | 9.791 | 3.518 |
| Mean squared / total mean-squared discrepancy | 93.97% | 99.37% |
| Linear discrepancy slope m/s | -3.409 | -1.225 |

Subtracting a mean or trend here is an algebraic diagnosis, **not a corrected estimate**. Doppler reduces motion error/scatter while leaving a larger positive offset; this explains the worse vertical RMSE in 0300 without contradicting its velocity improvement. The first pose prior already carries approximately +58.68 m Up discrepancy at the first reference epoch; the Doppler solution starts at +49.79 m. This is an inherited GNSS-derived anchor, not proof that changing it alone would solve the height error.

Only four or five GPS codes are admitted per epoch, giving zero or one per-epoch code residual degree of freedom. Projecting Up sensitivity away from East/North/clock gives formal code-only height sigma **34.98–79.94 m**, under the existing uncalibrated 10 m code sigma. This is a geometry diagnostic, not fused or calibrated uncertainty. The four-code epochs 302–303 have the weakest height separation. Small fitted residuals therefore do not establish correct height.

At the reference point, after analytically removing a common receiver clock, G16 has +27.61/+26.59 m residual in epochs 300–301 (C/N0 19 dB-Hz, elevation about 15.7°). G16 is absent in 302–303; G04 appears in 304–309 with approximately +12.8 to +17.3 m centered residual and C/N0 18–23 dB-Hz. All satellite rows, including the others, are retained. These patterns show satellite-dependent disagreement, not certified NLOS labels or permission to remove particular satellites using truth.

The sum of clock-profiled code costs is 1.135 at fitted positions versus 17.412 at saved reference positions, holding each position fixed and profiling only its independent clock. The objective can thus prefer a biased height while fitting the available codes better. This comparison does not isolate whether observations, corrections or reference conventions are responsible; the latter comparison also fixes East/North at the reference point.

The raw truth header explicitly says `H-Ell` and GPS week/time. Re-parsing only the same frozen ten timestamps with the existing 1.1 s matching policy reproduces saved reference ECEF positions exactly. No new reference scores are generated by that check. Agreement with the existing parser validates artifact consistency, not independent physical truth. No ellipsoid/MSL conversion fix is supported by this evidence.

The splitter RINEX header leaves receiver and antenna identity fields blank and records zero antenna deltas. Those fields do not prove a zero physical lever arm or identify the truth export point. The [calibration contract](../../../docs/calibration-contract.md) already records the unresolved splitter-to-published-extrinsics assignment and IE export-point settings. That missing metadata is **not itself evidence that it explains 44 m**. Weak GNSS height geometry and satellite-dependent discrepancies are measured clues; unique attribution remains unresolved.

**B3 conclusion:** no defensible software correction, constant height subtraction or satellite deletion follows from this diagnosis. Before changing the physical comparison, obtain the exact Medium splitter antenna identity/signed point mapping and the IE export-point/datum settings, or explicitly bound their absence. Do not reopen completed seed studies or tune the previously tested variance formulas from this one window. The existing baseline remains diagnostic and physically unaccepted. The subsequent [bounded provenance check](../../../docs/calibration-contract.md#bounded-mounting-conclusion) recovered rear splitter vectors and bounds their direct point-transfer effect below the observed height scale; exact export settings remain open.

### Reproduce the bounded height diagnostic

```sh
.venv/bin/python experiments/completed/height_diagnosis/run.py \
  --fit results/doppler_fusion/run01 \
  --reference results/doppler_fusion/reference-guarded \
  --component /absolute/path/to/RTKLIB-py \
  --output results/height_0300/new-diagnosis.json
```

The runner checks fitted core-source/input and graph/preparation/reference hashes, selected epochs and saved residual replay before calculating finite-difference geometry. Only 0300 is evaluated. Reference points come from saved errors; clock profiling is an explicitly post-fit diagnostic. Earlier results are preserved; the final artifact is `results/height_0300/verified.json`, with a separate `reference-check.json` for the raw-header/matching check.

Three new tests distinguish bias/drift/scatter, exact vertical/clock degeneracy and a known full-rank projection scale. All 235 tests, Ruff and documentation checks pass. No runtime/configuration or historical result changed. [Status](../../../docs/status.md#planned-steps-for-the-next-conversation) records the next action; B1–B3 are complete.

## Saved code-to-height sensitivity

The saved 0300 design now quantifies positive code-observation perturbations through `delta_ENU_clock = pinv(A) * delta_code`, with equal per-epoch code weights and the original four/five satellites. This is a local code-only diagnostic, not a fused-graph response or a new estimate. `A` differentiates predicted code in East/North/Up/clock at the saved fitted position; positive receiver clock adds to predicted code. All ten epochs and satellite rows are retained.

A common +1 m code perturbation produces +1 m clock and less than 2e-15 m position change. Satellite-dependent perturbations behave very differently: the largest absolute height gain is **5.309 m per metre of code**, for G21 in epoch 302. In 300–301 G16's gain is approximately +1.354; in 304–309 G04's is +1.862 to +1.867. Other admitted satellites also have substantial signed gains. C/N0 does not determine height leverage, and these coefficients do not certify faults.

Let `h` be the Up row of `pinv(A)`. The minimum Euclidean-norm code pattern producing a declared height shift `u` is `delta_code = u*h/dot(h,h)`. This permits horizontal and clock shifts; it is not the minimum pattern for a pure Up-only displacement or the temporally coupled fused graph. For the actual saved per-epoch height discrepancies **38.760–49.788 m**, its code RMS is only **2.876–6.364 m**. This shows that metre-scale satellite-dependent disagreements are geometrically sufficient to reach the observed height scale; it does not measure actual satellite errors or attribute their cause.

Projecting the saved clock-centered reference residual vector into the local code-only model gives Up shifts **13.663–58.671 m** across epochs. These are linear projections, not new GNSS solutions or fused/reference scores. In four-code epochs 302–303 the projections are about +14.40/+13.66 m, while actual fused discrepancies remain +47.22/+45.98 m. The graph's temporal/IMU/Doppler/prior coupling therefore cannot be replaced by independent per-epoch code geometry in an attribution claim. Per-satellite signed projection terms are retained but depend on the shared residual/clock convention; they are not causal fault contributions.

As a sign/scale check, the reference-minus-fitted residual difference is predicted by the centered design times the saved full ENU displacement to within **0.000126 m** per code. Its inverse projection reproduces the saved Up displacement. This is a finite-displacement consistency check on already-bound inputs, not independent validation of reference truth or the full nonlinear model.

**Conclusion:** the recorded weak geometry is quantitatively sufficient to amplify modest differential code errors to tens of metres in height. Common receiver-clock bias is not the direct height mechanism in this local model. No unique code defect, satellite deletion, weight, constant height shift or runtime correction is justified. Together with the mounting bound, this closes the declared sensitivity question; further identical replay will not supply missing absolute GNSS information. A next scope decision is whether to assess multi-constellation code support on the existing development windows before specifying a frozen extension. That assessment and any implementation/fitting remain unstarted and require explicit authorization; the paused broader protocol is not activated.

### Reproduce the saved sensitivity check

```sh
.venv/bin/python experiments/completed/height_diagnosis/code_sensitivity.py \
  --diagnosis results/height_0300/verified.json \
  --expected-sha256 3bd5b02026137d973f4bfe32d39037cf65d8c4c15c78028e3f05a7c042ea0fb8 \
  --output results/code_height_sensitivity/new.json
```

The runner accepts only the bound completed 0300 diagnosis, rejects rank-deficient ENU/clock designs and finite-displacement inconsistency above 1 cm, and requires a fresh output outside the input tree. The bound saved JSON retains original satellite insertion order matching design rows. It reads no raw data, runs no optimizer and uses saved reference discrepancies only diagnostically. Final output is `results/code_height_sensitivity/verified.json`; source/result hashes are in `records.code-height-sensitivity`. Four independent known-design tests cover signed recovery, pure clock common mode, minimum-norm scale/orthogonality and unobservable-height refusal. All **239 tests and Ruff pass**; runtime/configuration and historical artifacts remain unchanged.

## Multi-constellation support assessment

The user authorized this bounded assessment after merging PR #40. It inspects only raw signals at the original six development windows and existing broadcast navigation metadata; no position solution, satellite propagation, truth parsing, reserved scoring or historical workflow runs. The new inventory is separate from the GPS-only runtime loader and does not change its signal policy.

| Window | Positive GPS C1C per epoch | Positive Galileo C1C per epoch | Galileo candidates with conservative message support |
| --- | ---: | ---: | ---: |
| 0100 | 5–7 | 4–6 | 3–5 |
| 0210 | 3 | 4–6 | 3–5 |
| 0540 | 4–6 | 4–5 | 3–4 |
| 0080 | 6–8 | 3–5 | 2–4 |
| 0300 | 4–5 | 6 | 5 |
| 0480 | 5–9 | 3–4 | 2–3 |

“Conservative message support” means positive finite E1 C1C plus at least one I/NAV record with E1/E5b clock-source bit, zero full health mask and TOE within two hours. It is **not estimator admission**: elevation, exact transmit-time selection, SISA and corrected observable validity remain untested. Full zero health is deliberately stricter than signal-specific health; two hours is an inventory screen, not a newly selected runtime policy. Raw Galileo totals are **285 code observations**, of which **225** pass this screen; all 225 also have D1C. E18 accounts for all 60 failures and has nonzero recorded health masks. No truth or residual ranking selected satellites. Candidate C/N0 spans 12–43 dB-Hz; no new C/N0 cutoff is applied.

The same selected epochs contain GLONASS C1C (1–6 per epoch across windows), BeiDou C2I (4–8) and QZSS C1C (1–4). The broadcast file contains G/R/E/C/J messages (404/1153/5183/1096/96 records over its full navigation day). Message count does not prove healthy epoch coverage for those other systems. BeiDou is absent from the pinned Python decoder's system table; GLONASS adds FDMA/frequency-dependent bias handling, while QZSS needs its own signal/time/group-delay audit. Galileo is the smallest useful first candidate because E1 uses the L1 frequency, the pinned decoder/Kepler propagator already have Galileo branches, and it offers several message-supported observations throughout these frozen windows. This is an engineering scope recommendation, not a result-selected policy or demonstrated geometry/accuracy improvement.

### Required Galileo conventions and proposed implementation boundary

The checked component remains RTKLIB-py `5d8968d85902b94e29e5b221e5f7ba35b22ca8a4`, unmodified. Existing GPS validation does not validate its Galileo branches. Its `rinex.py` retains both BGDs and the source/health bits; `ephemeris.py` uses Galileo constants and message-source selection; but `pntpos.prange` always requests `tgd[0]`. The current project loader, provider, code boundary and initializer explicitly accept GPS only. Enabling Galileo in configuration alone would therefore be incorrect.

The [GSC RINEX description](https://www.gsc-europa.eu/gsc-products/galileo-rinex-navigation-parameters) distinguishes I/NAV source bits 0/2, E1/E5b clock bit 9, health fields and both BGD values. The [Galileo OS SIS ICD §5.1.5, Table 71](https://www.gsc-europa.eu/sites/default/files/sites/all/files/Galileo_OS_SIS_ICD_v2.1.pdf) pairs single-frequency E1 with I/NAV E1/E5b clock and the matching BGD. Select the matching message and BGD deliberately; do not inherit the Python `tgd[0]` shortcut. Decode/reject message health and unavailable SISA with Galileo semantics rather than GPS URA semantics. Common GPS-time tagging must preserve the RINEX week/time convention; the navigation header's GAGP/GST offset must not be applied twice.

A proposed first extension adds **Galileo E1 C1C pseudorange only** to the existing optional GPS-code/IMU/GPS-Doppler path. Keep the GPS measurement path unchanged and introduce one unconstrained Galileo clock-offset scalar per epoch relative to the GPS code clock, with explicit absence/rank handling. This absorbs inter-system time/hardware code offsets without assuming a known constant or adding a strong prior. It costs an additional nuisance dimension; one Galileo satellite alone cannot add net independent position information. The [interoperability reference](https://gssc.esa.int/navipedia/index.php/Principles_of_Interoperability_among_GNSS) describes the additional unknown alternative to a supplied time-system correction. GPS Doppler factors/clock-rate states remain unchanged; Galileo Doppler, additional constellations, carrier phase and dual-frequency combinations are outside this proposed first change.

Atmosphere must also be declared before fitting. A bounded first engineering model can reuse the GPS Klobuchar coefficients at the common E1/L1 frequency and existing troposphere model, explicitly as an approximation matching a conventional RTKLIB broadcast-ionosphere route; it must not feed the three Galileo NeQuick coefficients into Klobuchar or claim native Galileo ionosphere correction. Satellite clock/BGD consistency remains mandatory regardless of that approximation. [Instrumental delay conventions](https://gssc.esa.int/navipedia/index.php/Instrumental_Delay) explain why single-frequency group delays must match the clock/code definition.

**Implementation gate:** verify decoding and Galileo state/clock/BGD residuals against a pinned independent C reference on this support; add independent scalar/finite-difference tests, synthetic separate-clock recovery and GPS-only parity before any new fit. No truth-derived corrections, satellite exclusions, weights or uncertainty calibration. Then declare a frozen comparison with original controls/priors and the existing 50-epoch paired support; report potential new 0210 coverage separately rather than pooling it into the old paired metric. Its initializer/clock handling needs a protocol because the original window failed. No new estimator extension or fitting ran in this assessment. The broader 46-window/paper protocol remains paused.

### Reproduce the signal and message inventory

```sh
.venv/bin/python experiments/completed/height_diagnosis/constellation_inventory.py \
  --fit results/doppler_fusion/run01 \
  --expected-sha256 c132c75c1ba76762cff5230a137c33350d965b1674e9d0de343c6b6d3d381896 \
  --output results/constellation_assessment/new.json
```

The runner verifies raw observation/navigation hashes, fixed source indices, a fresh protected output and input immutability. It consumes the raw prefix only to reach those indices and interprets observations only at the selected 60 epochs; it does not inventory intervening development/reserved observations. Its RINEX 3 long-record parser rejects unsupported event/wrapped epochs rather than silently reindexing. The full-day navigation metadata inventory is not trajectory expansion. Four independent fixtures check signal/LLI separation, frozen indexing, Galileo message fields and nonfinite/wrapped refusal. All **243 tests and Ruff pass**. Final artifact: `results/constellation_assessment/verified.json`; exact hashes, source snapshots and limits: `records.multiconstellation-assessment`.

## Galileo E1 boundary verification

Following merged PR #41, the opt-in [runtime boundary](../../../docs/runtime-fusion.md#optional-galileo-e1-code-boundary) is implemented: GPS code behavior delegates unchanged, Galileo E1 uses explicitly paired I/NAV E1/E5b clock/BGD and SISA validation, and admitted Galileo epochs add an independent code-clock offset. Defaults, initialization, real-run CLI, noise/physical parameters and historical artifacts are unchanged. No new real-data fitting or truth scoring occurred; only independent synthetic graphs were optimized in tests.

On the original 60 development epochs at the RINEX header position, an independent C/Python check decodes **285 positive Galileo codes**, including rejected health cases. Source bits/health/selected TOE agree. **225** are usable under the code boundary; **60** reject as unhealthy. Maximum satellite-position difference is **3.48e-8 m**, satellite-clock difference **1.50e-9 m**, and corrected-code residual difference **7.69e-9 m**. Raw code and selected BGD agree exactly. Ionosphere/troposphere differences are below 5.1e-13 m. These checks establish numerical agreement, not signal truth, calibrated noise or fused accuracy.

The historical C revision `71db0ff` caps Galileo at PRN 30 and cannot cover observed E33. The new Galileo-only reference is pinned separately to [RTKLIB `180043ee24b6d2b168f98b64be15f69d50046b1a`](https://github.com/tomojitakasu/RTKLIB/tree/180043ee24b6d2b168f98b64be15f69d50046b1a), compiled in a fresh disposable tree. The upstream checkout remains immutable; only a POSIX compatibility macro is changed in the build copy. The C wrapper independently reads RINEX/selects the matching I/NAV family and invokes C orbit/clock/atmosphere primitives, applying the ICD E1/E5b BGD explicitly. Native C `pntpos` BGD shortcuts/variance are not treated as an oracle. The earlier limited probe attempt was rejected and retained; only the final full-support comparison is current evidence. Neither historical C workflows nor old trajectory fits were repeated.

The GPS-only and mixed loaders/providers give **exactly identical 358 GPS code records and 322 GPS rate records** at these timestamps/header position, including original correction/state metadata. Mixed output retains raw observation ordering for Doppler indexing. This checks the observation boundary; it does not rerun old fused trajectories. An independent synthetic static/IMU problem recovers three varying Galileo offsets (-31, +44, +12 m) and GPS clocks (17, 21, 25 m) within 1e-6 m, both with and without GPS Doppler. An empty Galileo opt-in gives the entire GPS synthetic report identically. Twelve new cases also check scalar clock/BGD sign, SISA/rejection semantics, source selection without hidden unhealthy-message fallback, wrong/ambiguous clock-source refusal, missing GPS anchor both clock Jacobians and a rotated-lever pose Jacobian against an independent scalar gradient. All **255 tests and Ruff pass**.

### Reproduce Galileo boundary checks

Run each loader mode in a fresh process. `--fit` refers to the preserved bound review solely for original indices/raw hashes; its old source hash is intentionally historical. These commands do not refit it:

```sh
.venv/bin/python experiments/completed/height_diagnosis/verify_galileo.py --mode gps \
  --fit results/doppler_fusion/run01 --component /absolute/path/to/RTKLIB-py \
  --output results/galileo_boundary/new-gps.json
.venv/bin/python experiments/completed/height_diagnosis/verify_galileo.py --mode mixed \
  --fit results/doppler_fusion/run01 --component /absolute/path/to/RTKLIB-py \
  --output results/galileo_boundary/new-mixed.json
.venv/bin/python experiments/completed/height_diagnosis/build_galileo_reference.py \
  --rtklib /absolute/path/to/RTKLIB-at-180043ee --output results/galileo_boundary/new-c-build
```

The existing final C build manifest records the exact build command and source hashes; the probe takes observation file, broadcast file, selection file and fresh output CSV in that order. `results/galileo_boundary/selection.txt` contains the frozen 60 indices, and `c-reference-command.json` records the actual invocation. Compare the saved final outputs without any new raw-data processing:

```sh
.venv/bin/python experiments/completed/height_diagnosis/verify_galileo.py --mode compare \
  --gps results/galileo_boundary/gps-final.json \
  --mixed results/galileo_boundary/mixed-final.json \
  --c-csv results/galileo_boundary/c-verified.csv \
  --output results/galileo_boundary/new-comparison.json
```

Export modes check the frozen review/raw hashes, external component pin/cleanliness, current core source hashes and fresh protected output. Compare requires matching GPS/mixed input/source bindings, identical GPS records/rates, matching Galileo support/message metadata and a 1e-4 m maximum numerical-difference gate. No calibration or position-accuracy threshold is implied. Final report is `final-comparison.json`; exact commands/build/input/source/artifact hashes are in `records.galileo-e1-boundary`.

**Next gate:** freeze a single paired-support GPS+Galileo code comparison before fitting. Preserve the GPS-code/IMU/GPS-Doppler baseline, original controls/priors and known failures. Compare the original 50 paired epochs as primary support; if 0210 requires a new initializer, keep it failed/deferred for this first comparison or declare its bootstrap and new coverage separately before execution. No truth-based seed, bias/weight search, extra constellation or broader protocol is authorized by these engineering checks. The current baseline remains physically unaccepted.

## Frozen GPS+Galileo comparison

[D27](../../../docs/decisions.md#d27--oct-21--frozen-gpsgalileo-comparison) freezes the first extension in `config/galileo_fusion.json`, separately from the earlier GPS+Doppler protocol. The original six windows/60 selected epochs remain listed; **0210 stays explicitly deferred** because its original GPS geometry/initialization failed. The primary paired support is at most the original **50 epochs**. This comparison does not test a mixed initializer or claim recovery of that window.

Original warm-arm starts and first priors, GPS code support/100 m² variance, saved GPS rate factors/1 m/s sigma, IMU samples/integration bias points, gravity/noise, zero-lever placeholder, L2 loss and 30-iteration budget remain fixed. Only Galileo E1 C1C factors at **100 m²** and independent epoch code-clock offsets initialized at **zero** are added. Admission uses the established I/NAV/BGD/SISA/health/elevation boundary at the unchanged original starts; all accepted satellites and rejection reasons are frozen before optimization. There are **184 Galileo code additions** and 50 offset variables over the executable windows. No offset prior/continuity, Galileo Doppler, dual-frequency, weight/noise search or reference-dependent admission occurs.

### Preflight and historical source compatibility

The runner requires the exact policy and original baseline-review hashes, the completed PR #42 boundary qualification, and a declared source bridge. The only historical/current source differences are the three modified boundary/fusion modules and added `gnss/galileo.py`, each pinned to its reviewed hash; every other core file must match. Current GPS/mixed boundary exports must bind the same current source map. This is an explicit compatibility qualification, not a relaxation of existing historical replay guards.

At unchanged saved starts and final states, the preflight reconstructs all **ten** original GPS-code/IMU/GPS-Doppler objectives, code/rate residuals, admissions and factor counts without optimizing or parsing truth. Maximum initial/final cost differences are **1.17e-10/2.28e-13**. It checks original IMU slice lengths, copies the original seeds/controls/rates, and freezes new admission and preparation hashes. All 14 new protocol tests and the full **269-test/Ruff** suite pass. Tests cover policy tuning/coverage refusal, exact source bridge, preservation of seeds/GPS support/rates/offset starts, plan tampering before engine calls, bound inputs before reference processing and path escape refusal.

### Run the declared comparison

These are fresh-output reproduction commands, not instructions to repeat completed runs. The first preflight was preserved; the final bound preflight is `results/galileo_protocol/preflight-final/plan.json`.

```sh
.venv/bin/python experiments/completed/galileo_fusion/run.py preflight \
  --baseline results/doppler_fusion/run01 \
  --boundary results/galileo_boundary/final-comparison.json \
  --component /absolute/path/to/RTKLIB-py --config config/galileo_fusion.json \
  --output results/galileo_protocol/new-preflight

.venv/bin/python experiments/completed/galileo_fusion/run.py fit \
  --plan results/galileo_protocol/preflight-final/plan.json \
  --expected-plan-sha256 4913d5cb316f30acbb75e5aafca6a8ba846282d6e0bb9e0372390b5762fd58be \
  --component /absolute/path/to/RTKLIB-py --output results/galileo_protocol/new-fit

.venv/bin/python experiments/completed/galileo_fusion/run.py evaluate \
  --fit results/galileo_protocol/new-fit \
  --truth /absolute/path/to/HK-Medium-Urban-1/raw/ground_truth/UrbanNav_TST_GT_raw.txt \
  --output results/galileo_protocol/new-reference
```

The fit command requires the exact plan hash, runner/core/helper hashes, bound raw/artifact hashes and unchanged copied starts/controls/rates. Fresh outputs protect raw/reference, component and previous result trees. It attempts both repeats independently, retaining failures and limits; the baseline is not refitted. Evaluation runs in a separate process after checking source/fit/input/artifact bindings and the original truth hash. It reuses the established evaluator with the saved GPS+Doppler graphs as its baseline, all Q and 1.1 s ECEF reference matching. All-computed repeat-1 and matching convergence-qualified pooled metrics retain their actual paired counts; both repeats and all failures remain visible. Convergence qualification alone is not repeat agreement, physical accuracy or calibrated uncertainty.

### Completed frozen comparison results

The declared ten new fits completed: all five executable windows converge within 30 iterations and both repeats are byte-identical. Iterations per repeat are 7 (0100), 5 (0540), 9 (0080), 4 (0300) and 9 (0480); total recorded optimization/marginal runtime is approximately 292 s. 0210 remains deferred with no new fit or score. All-computed and convergence-qualified supports coincide at **50/60 selected epochs**. The baseline is the saved GPS-code/IMU/GPS-Doppler system; no baseline optimization was repeated, and its paired metrics match the existing saved reference report exactly.

| Window | Horizontal RMSE m, baseline → +Galileo | Vertical RMSE m, baseline → +Galileo |
| --- | ---: | ---: |
| 0100 | 8.020 → 3.908 | 36.197 → 25.891 |
| 0540 | 17.372 → 6.095 | 100.353 → 76.788 |
| 0080 | 12.549 → 9.813 | 20.980 → 25.081 |
| 0300 | 2.966 → 2.769 | 44.325 → 31.884 |
| 0480 | 43.698 → 36.164 | 100.778 → 104.035 |
| **Pooled, same 50 epochs** | **22.099 → 17.113** | **69.198 → 61.702** |

Horizontal mean changes from 16.818 to 11.615 m; 3D RMSE from 72.641 to 64.031 m. Signed mean Up discrepancy remains large and positive: **+60.459 → +52.608 m**. The report retains each repeat, signed error, all Q, quantiles, counts and the deferred window. Pooled improvements do not erase vertical regressions in 0080/0480, and no parameter/weight/satellite policy is selected from these results.

Additional absolute GNSS observations improve pooled discrepancies on this development support, but do not resolve the height problem or establish physical accuracy. No baseline default is replaced, and `accepted_real_baseline: false` remains. The next bounded question concerns which GPS/Galileo code and first-prior terms constrain absolute height in the **new 0480 objective**; this is distinct from repeating the completed GPS-only seed/drift studies. Use saved-state family-cost/sensitivity analysis, not another fit or tuning sweep.

Completed artifacts are `results/galileo_protocol/preflight-final`, `fit01`, and `reference01`; these local outputs are ignored by Git. Fourteen new protocol guards, the full 269-test/Ruff suite, input/source/plan bindings, exact repeat comparison and baseline-metric parity pass. The actual preflight, fit and separate evaluate commands ran. Original results, raw inputs and reference files remain immutable. Exact hashes/commands/results: `records.galileo-fusion-comparison` in [evidence JSON](../../../notes/evidence.json).

## Window 0480 mixed absolute-height constraint

The saved GPS+Galileo objective from PR #43 was reconstructed on main `2f8e702`, without fitting or changing any completed output. Both saved repeats agree. All 179 factors and every saved GPS/Galileo code and GPS Doppler residual match; final cost is 617.189600143811 versus recorded 617.189600143811 (difference 2.27e-13). Raw GNSS/IMU are read only to reconstruct the frozen factors; no raw truth is read. The already-saved ten reference discrepancies define a single coherent ENU Up translation of −103.969447 m. This removes the mean Up discrepancy while keeping horizontal position, rotation, velocity and bias fixed; it does not move every epoch onto the reference trajectory or produce a corrected estimate.

| Family | Saved cost | Cost increase at −103.969447 m, both code clocks profiled | Local gradient per m | Local curvature per m² |
| --- | ---: | ---: | ---: | ---: |
| GPS code | 439.521498 | 196.395382 | +0.126206 | 0.038766 |
| Galileo code | 22.987317 | 33.640418 | −0.027305 | 0.005700 |
| Initial pose prior | 5.083864 | 15.942690 | −0.095545 | 0.001112 |
| Initial velocity prior | 5.540662 | 0 | 0 | 0 |
| IMU | 0.590434 | <1e-11 | approximately 0 | approximately 0 |
| GPS Doppler | 141.325801 | 0.350721 | −0.003355 | 0.00000035 |
| Bias prior / walk | 2.109483 / 0.030541 | 0 / 0 | 0 / 0 | 0 / 0 |

Costs use the frozen objective's half squared whitened residual convention. Derivatives use ±0.1 m and are confirmed with ±0.05 m (largest curvature difference below 4.4e-6 per m²). Positive translation is Up. GPS `c` and Galileo total clock `c+g` are independently profiled per epoch: subtract the GPS mean residual from `c`, then change `g` by GPS mean minus Galileo mean. Profiling only `c` would couple the two groups incorrectly. This is exact analytic clock elimination under the existing uniform L2 variance, not trajectory optimization.

With fixed clocks, GPS/Galileo curvature is 0.277359/0.159561 per m²; profiling reduces it to 0.038766/0.005700. Fixed-clock cost increases at the diagnostic shift are 1485.953978/865.236111, so fixed-clock probes greatly overstate the height constraint. Even after profiling, code contributes about 97.6% of the total conditional curvature and 230.04 of the 246.33 total cost increase; the pose prior contributes 15.94. Both code groups and the inherited pose anchor resist this finite downward displacement. The anchor alone does not explain the remaining height discrepancy.

The local gradients sum to approximately 4.5e-7 per m: GPS code locally favors downward motion, while Galileo code, pose prior and Doppler favor upward motion. Thus finite resistance by Galileo must not be confused with its local gradient direction. IMU translation invariance and the unchanged velocity prior explain why those families do not anchor absolute height. Doppler's small position-dependent effect comes from its range-rate geometry; clock-rate states remain at their saved values.

These are conditional sensitivities, with only code clocks eliminated. They are not full-graph marginal height uncertainty, a satellite fault attribution, evidence that the reference is exact, or a noise calibration. The prior mean itself is inherited and GNSS-derived. No parameter correction, prior removal, reference-selected deletion or default replacement is justified by this cost decomposition alone. Physical/export/noise/reference gates remain open. The next bounded diagnostic is to separate the saved within-constellation differential code residual patterns and their Up leverage in 0480, retaining both clock groups and all observations, before proposing any correction.

### Reproduce the mixed saved-height replay

Use a fresh output directory; completed fit, preparation and reference trees are protected. No fit/evaluate command is invoked:

```sh
.venv/bin/python experiments/completed/height_diagnosis/mixed_replay.py \
  --fit results/galileo_protocol/fit01 \
  --preflight results/galileo_protocol/preflight-final \
  --reference results/galileo_protocol/reference01 \
  --component /Users/hjalmarbjorndalseter/Programmering/RTKLIB-py \
  --output results/mixed_height_0480/run01
```

This exact command completed. The report binds input/source/script hashes and retains per-factor residuals, fixed/profiled costs, two finite-difference steps and ±1 m/the saved-reference-mean shift probes. Existing result hashes were checked before and after replay. Two independent synthetic tests verify separate-clock coupling, known raw/conditional curvature, no optimizer use and translation preservation. Full validation: 271 tests and Ruff pass. Local report: `results/mixed_height_0480/run01/review.json`; exact provenance: `records.mixed-height-0480` in [evidence](../../../notes/evidence.json). Results are ignored local artifacts, not included in a fresh clone.
