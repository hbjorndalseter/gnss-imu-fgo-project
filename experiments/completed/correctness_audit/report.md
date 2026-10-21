# Current baseline correctness audit

Scope: the merged code/pseudorange + IMU baseline and optional direct Doppler extension at main `4bd510e`. Pause interpretation/tuning of real-data errors until the relevant audit gates pass. This audit cannot establish “100% correctness” or resolve unknown sensor calibration by testing code.

## Bounded subtasks and resume points

Run sequentially, finish a subtask and save its results before starting another. Read only its listed sources. Preserve all old fits; no historical optimization, reserved scoring or fresh literature sweep is required. Status owns the active subtask. Each checkpoint records exact sources, commands, results, limitations and the next uncompleted row.

| ID | Bounded deliverable | Existing evidence to reuse | Exit criterion / next action |
| --- | --- | --- | --- |
| A1 | Independent first-order code/rate observable oracle and custom-factor Jacobian checks across nontrivial frame rotations and clock scales | Code boundary tests; pinned C RTKLIB residual/position agreement; prior rate-equation comparison | New independent checks pass or a reproducible defect is fixed; explicitly retain omitted physical terms |
| A2 | End-to-end graph recovery from independently generated translating/turning IMU + code + rate data; timing boundaries and density/bias scaling | Existing analytic rotating/accelerating IMU, slicing and Brownian bias tests | New generator does not call runtime measurement predictors; position/velocity/clock recovery meets declared tolerances; known-state synthetic assumptions disclosed |
| A3 | Reconstruct the current Doppler objectives and outputs from bound saved inputs; verify code/rate admissions, priors, clocks, graph counts, residuals and aggregate support | Completed four-objective *code/IMU* replay; current fit source/config/input/preparation hashes | Current Doppler objective replay matches saved costs/residuals without optimization; separate reference bindings and all failure denominators checked |
| A4 | Consolidate defects, passed checks and remaining model/physical limitations; decide whether real-data interpretation may resume | A1–A3 and calibration contract | No unresolved engineering failure silently waived; record an explicit bounded clearance, never absolute correctness |

A1–A4 distinguish implementation verification of the **declared approximate model** from validation of its physical accuracy. Fixed transmit-time satellite states, first-order Sagnac, omitted atmosphere/transmit-time derivatives, zero-lever Doppler, uncalibrated noise and reference/timing uncertainty remain limitations until separately justified. Shared RTKLIB ancestry limits independence of earlier C/Python agreement.

## Completed checkpoints

A1 passed eight seeded cases. An independent scalar first-order range observable (literal constants, Euclidean distance, Sagnac, clocks and atmospheric/group-delay signs) supplies code observations and moving-path finite-difference rate observations. Runtime predictors are not used to generate them. Custom code/rate Jacobians pass in nontrivial ECEF/ENU/body rotations and large receiver-clock scales. Earlier pinned C/Python agreement is reused only after verifying unchanged provider, loader, code boundary and initializer source hashes.

A2 passed independent turning/accelerating recovery with time-varying orientation, explicitly known first state/bias and independently generated code/rate observations. Position/velocity/clock-rate errors meet 1 mm / 1 mm/s / 1 mm/s bounds and rotation matrix error meets 1e-4. Existing analytic IMU, density/bias and exact-slicing tests also pass. This is ideal known-state engineering recovery, not real initialization, statistical calibration or sensor-timing evidence.

A3 replays all ten completed Doppler graphs, preserving the original failed window. Saved total costs match within **2.3e-13**, individual code/rate residuals match, and graph counts/admissions/timestamps/priors are reconstructed from bound preparations. The separate saved reference report has matching trajectory differences, original 50/60 paired coverage and pooled RMSE/median/P95/max. No optimization, raw truth parsing or new reference scoring occurs.

A4: **bounded engineering checks pass; no implementation defect was exposed.** This permits resuming the specific 0300 residual/convention investigation under the declared model. It is not a claim of complete correctness or scientific baseline acceptance. Runtime estimator/configuration and historical results are unchanged by this audit.

| Remaining limitation | Meaning for interpretation |
| --- | --- |
| First-order GNSS rate approximation | Atmosphere-rate/transmit-time terms and fixed transmit-state approximation remain model choices, not proven negligible everywhere |
| Zero-lever Doppler | Nonzero antenna angular-velocity handling remains unsupported and explicitly rejected |
| Actual sensor axes, AHRS, latency and noise | Synthetic correctness does not identify real mounting, time alignment or calibrated noise |
| Reference point/datum/quality | Numerical agreement cannot establish the exported truth point or its uncertainty |
| Known-state recovery | Does not establish robust real initialization, observability in every geometry or calibrated marginals |
| External-reference independence | Prior C/Python comparison shares RTKLIB ancestry; new scalar oracles validate the declared equations, not every physical omission |

## Reproduce only these audit checks

```sh
.venv/bin/pytest -q tests/test_correctness_oracles.py
.venv/bin/python experiments/completed/correctness_audit/replay_doppler.py \
  --fit results/doppler_fusion/run01 \
  --reference results/doppler_fusion/reference-guarded \
  --component /absolute/path/to/RTKLIB-py \
  --output results/correctness_audit/new-replay.json
```

The output must be fresh. The replay verifies fitted core source hashes before reading raw GPS/navigation/IMU, and stops if they differ; review compatibility rather than bypassing that guard. Raw truth and reserved windows are not evaluated. Completed audit artifacts/logs are under `results/correctness_audit/`; the initial mistyped test filename and earlier replay output are retained as engineering provenance. Do not rerun original fits or external reference investigations for handoff.

All 232 tests and Ruff pass. Exact command/source/input/output hashes belong in `records.current-baseline-correctness-audit` in [evidence](../../../notes/evidence.json). A1–A4 are complete; [status](../../../docs/status.md#planned-steps-for-the-next-conversation) owns the next task. If interrupted in future work, finish its declared subtask, save logs and update its checkpoint instead of inventing a new queue.
