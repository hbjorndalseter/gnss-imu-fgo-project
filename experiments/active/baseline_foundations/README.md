# Bounded baseline-foundations falsification review

**Status: bounded review complete; interpretation/correction decision remains open.** [Current status](../../../docs/status.md) owns the next action. No fit, tuning, satellite deletion or wider evaluation was performed. Existing result trees are immutable inputs. This review is not physical baseline acceptance.

## Questions and stopping rule

Trace one saved 0480 epoch from raw reference coordinates and time to the saved comparison point; inspect both constellation residual patterns and Up leverage across the existing ten epochs; distinguish discrepancy inherited from GNSS from fusion behavior. Stop with a concrete inconsistency, a supported measurement/geometry explanation, or a precise missing-evidence statement. Do not turn the exercise into another improvement sweep.

## What was falsified or supported

1. **A simple evaluation arithmetic/time error was not exposed at the traced epoch.** GPS week 2158 / SOW 96073.006 matches the decoded observation and saved graph. Raw reference rows at SOW 96073/96074 have heights 2.537/2.541 m and GPS−UTC = 18 s. Independent closed-form WGS84 conversion and ECEF interpolation at fraction 0.006000042 reproduce the saved reference ECEF exactly at printed double precision. Raw header is `H-Ell`. ENU/ECEF positions agree for all ten saved graph epochs. This does not verify actual sensor latency, IE datum/export point, hardware mounting or reference accuracy.
2. **The +100 m discrepancy is not created solely by adding Galileo or by an optimizer failing to minimize the declared objective.** At the first epoch, reference Up is −0.299 m, inherited original GNSS-prior Up is +182.665 m, saved Doppler warm-start Up is +96.724 m, saved GPS+Doppler Up is +94.511 m, and saved mixed Up is +96.750 m. These are positions in the same fixed frame, not newly fitted states. The already-completed objective replay remains the evidence for optimizer/model agreement; no optimizer was invoked here.
3. **Large differential GPS residuals exist before fusion can resolve them.** At epoch 480, independently clock-centered reference residual RMS is 65.95 m for GPS and 8.71 m for Galileo. Relative to G07 (a comparison observation, not an asserted error-free satellite), G16/G27/G04/G09 differ by +136.05/+114.31/+159.65/+106.40 m. G21/G08/G30 differ by +2.39/−0.51/+0.11 m. The large-difference group has C/N0 16/21/23/26 dB-Hz; this association is not a classifier or proof of NLOS. G04−G07 reaches +191.75 m at epoch 484. A common receiver code-clock error cannot remove these pairwise differences.
4. **Fusion is reconciling time-varying code preferences with motion constraints.** The GPS-only local measurement-space Up projection relative to the saved reference changes from +182.97 m at epoch 480 to −12.62 m at 489; the mixed projection changes from +166.73 to +7.97 m. Saved mixed Up discrepancy changes only +97.05 to +107.98 m. These are pseudoinverse residual projections, not new GNSS position solves or scored trajectories. They illustrate the conflict the short-window motion model must reconcile; they do not quantify causal IMU influence on their own.
5. **Galileo cannot independently settle full 3D position on this support.** Each epoch has two or three Galileo observations; after its independent clock is removed, spatial rank is only one or two. No Galileo-only 3D solution or independent height verdict is claimed. Combining the groups gives rank three; formal code-only Up sigma at epoch 480 is 13.29 m under the unverified 10 m code assumption, not calibrated uncertainty.

## Important distinction from the earlier height-only probe

| Clock-profiled code cost, ten epochs | Saved fused positions | Full saved reference positions |
| --- | ---: | ---: |
| GPS | 439.521498 | 819.221938 |
| Galileo | 22.987317 | 18.774846 |

Galileo code costs **less** at the full saved reference points. The [completed coherent-height probe](../../completed/fusion_contribution/report.md#window-0480-mixed-absolute-height-constraint) moved height alone with horizontal positions fixed, and made both groups cost more. There is no contradiction: horizontal/height coupling and the insufficient Galileo-only spatial rank matter. The earlier conditional probe must not be interpreted as showing both constellations independently favor the same erroneous 3D location.

Both independent clock groups are retained in this review. Finite-difference design steps 0.1/0.05 m agree within 1e-6 m/m. The largest clock-centered difference between exact reference/fitted residual changes and the local geometric displacement is 0.000616 m, so the large residual conflict is not an artifact of this local linear approximation.

## Foundational implication and limits

The concrete concern is **measurement-model suitability**, even though the equations and saved objectives agree. The current uniform/L2 diagnostic accepts every healthy, elevation-admitted code with sigma 10 m; it does not import native SPP residual-quality acceptance. Historical independent C RTKLIB native processing accepts only 4/10 epochs in this window and rejects 6/10 for chi-square error. That was a different weighted solve/acceptance model, not a new mixed-graph test or proof that rejected observations are faulty. Its historical provenance is retained unchanged.

The observed GPS patterns and rapidly changing linear position preference provide a supported explanation for why accurate absolute height does not follow from a converged short-window code/IMU/Doppler solve. They challenge treating the current equal-variance Gaussian code configuration as an adequate physical baseline in this window. They do not prove a unique root cause: receiver tracking/multipath, unmodelled signal effects, provider input errors, and reference/export error remain distinguishable hypotheses. Prior independent observable agreement reduces some implementation concerns but shares RTKLIB ancestry. Known small mounting offsets alone cannot directly explain these differential residual scales, but a refitted graph's response is not bounded by a lever-arm norm.

**Stopping decision:** no new implementation bug or unique justified correction is established. Do not repeat seed/noise/weight sweeps or select observations using reference errors. The next bounded discriminating check should trace the *existing admitted* GPS code changes against frozen Doppler and correction-term changes across epochs 480–489, retaining all observations. That can distinguish a changing receiver-code pattern from a common time/clock or correction inconsistency without fitting. Exact reference/export and sensor/noise metadata remain separate acceptance gates; author questions require explicit authorization to send.

## Reproduce only this diagnostic

The full first command reconstructs admitted GNSS residuals using the bound raw observation/navigation files. It scans reference rows to locate and analyze only the first epoch's two bracket rows, reuses ten already-saved errors, and runs no trajectory optimizer. The exact source bridge permits only PR #45's path-only edit in `evaluation/reference_comparison.py`; every other package source must match the saved fit. It neither rewrites frozen plans nor relaxes their own runner guards.

```sh
.venv/bin/python experiments/active/baseline_foundations/run.py \
  --fit results/galileo_protocol/fit01 \
  --preflight results/galileo_protocol/preflight-final \
  --reference results/galileo_protocol/reference01 \
  --truth /Users/hjalmarbjorndalseter/Programmering/gnss-imu-fgo-project/data/UrbanNav/HK-Medium-Urban-1/raw/ground_truth/UrbanNav_TST_GT_raw.txt \
  --component /Users/hjalmarbjorndalseter/Programmering/RTKLIB-py \
  --output results/baseline_foundations/run02

.venv/bin/python experiments/active/baseline_foundations/summarize.py \
  --review results/baseline_foundations/run02/review.json \
  --expected-sha256 REPLACE_WITH_REVIEW_SHA256 \
  --native-review results/reference_comparison/final/review.json \
  --output results/baseline_foundations/summary02.json
```

Both commands ran with the exact review hash retained in `records.baseline-foundations` in [evidence](../../../notes/evidence.json). Use fresh outputs; do not rerun completed fits. The summary command reads only saved reports. Raw reference use is disclosed and restricted to arithmetic diagnosis, with no new trajectory scores or truth-based fitting/selection. Full validation: 275 tests and Ruff pass, including four independent algebra/coordinate/degeneracy/summary cases. [Historical evidence](../../../notes/evidence.md) remains unchanged except for this new record.


## Completed code/Doppler follow-up

The [temporal consistency report](code-doppler.md) independently checks the admitted code/Doppler stream and raw RINEX fields without truth or fits. It confirms disagreements up to 90.63 m relative to another satellite, versus total differential model contributions below 0.156 m. It does not establish a unique faulty observable or receiver mechanism. Current validation is 278 tests/Ruff; the 275-test result above belongs to the original bounded review.
