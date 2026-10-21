# Decision authority

Accepted = explicit user direction; implemented = code merged under that scope, not scientific acceptance; proposed/open = unresolved; superseded = historical. Keep IDs stable and add consequential decisions here. [Status](status.md) owns current tasks, [evidence](../notes/evidence.md) measured support.

| ID / date | Decision and authority | Consequence / status |
| --- | --- | --- |
| D01 / Oct 13 | User agreed repo execution state, Notion literature, Miro roadmap | Accepted workflow; external writes need authorization |
| D02 / Oct 13 | User scope: low-cost GNSS/MEMS, Medium baseline before weighting; accuracy and uncertainty credibility | Accepted; no novelty, gain or transfer demonstrated |
| D03 / Oct 13 | Earlier agent treated preservation of Python/stack as mandatory | Superseded by user's reopening of foundation choices; no automatic preservation/migration rule |
| D04 / Oct 13 | User approved comparison of full-system adaptation, component assembly and custom pipeline | Assessment completed; [findings](../notes/evidence.md#implementation-choice); substantial replacement still needs agreement |
| D05 / Oct 13 | Splitter F9P + Xsens debugging pair | Proposed physical/receiver policy; continuous data does not prove antenna assignment or low-cost antenna scope |
| D06 / Oct 13 | GPS L1 custom model, short batch then sliding window | Historical proposal: current engineering uses checked GNSS primitives and short batch graph; custom orbit model/window extension not mandated |
| D07 / Oct 13 | Uniform/elevation/C/N0, separately controlled robust loss, then adaptive reliability | Planned under accepted scope; gated by real baseline, formulas/splits still open |
| D08 / Oct 13 | Deep held-out; learned/context and cross-device extensions | Proposed/deferred evaluation detail; no unconditional ML requirement |
| D09 / Oct 13 | User authorized bounded RTKLIB-py + GTSAM feasibility | Implemented engineering direction after further authorization; external component remains opt-in, no locked dependency adoption |
| D10 / Oct 13 | Feasibility conditionally supported components; native Python SPP rejected | Verified engineering evidence; real calibration/accuracy remained open |
| D11 / Oct 13 | User authorized simplest discrepancy diagnosis; explicit correction/rejection boundary and offline C reference recommended | Two-segment model/solution agreement verified; no upstream positioning fork adopted |
| D12 / Oct 13 | User authorized data/calibration audit | Coverage verified; physical/noise/truth gates remain open in [contract](calibration-contract.md) |
| D13 / Oct 13 | User authorized normalized GPS residual/variance/rejection boundary | Implemented and merged #7; no implicit mounting defaults |
| D14 / Oct 13 | User authorized public-source parameter recovery | Partial provenance/inferred mappings; hardware/offset/noise/reference conflicts remain; author questions unsent |
| D15 / Oct 20 | User requested provider/position-clock initialization and synthetic scaling | Implemented and merged #9; convergence separate from accuracy |
| D16 / Oct 20 | User requested continuing with graph/motion/bias checks | Implemented and merged #10; known-state synthetic checks are not real initialization/consistency evidence |
| D17 / Oct 20 | User requested finishing planned slicing/initialization before documentation alignment | Implemented and merged #11; explicit supplied seeds and exact support checks, no calibrated real run |
| D18 / Oct 20 | User authorized relevant-doc alignment, compressed notes and branch `hjalmar/docs-alignment`; user creates PR | Current documentation work; exact summary objects retained, prose recoverable from Git; no runtime/test removal or new scientific acceptance |

| D19 / Oct 20 | User requested completing runnable real-baseline testing | Implemented real-input diagnostic CLI, frozen discovery segment and explicit unverified assumptions; no fabricated calibration or real-baseline acceptance. Configured sensitivities are reported without truth-based selection; user creates PR |

| D20 / Oct 20 | User agreed to repair the foundational review findings and explicitly required continuous documentation alignment | Implement canonical fresh-cursor upstream selection without changing the pinned component or physical settings; protect immutable inputs, bind original graph admission/artifacts and export paired comparisons explicitly. Preserve old runs and provenance; no retrospective baseline acceptance or automatic real-data reruns. |

## D21 / Oct 20 — repository-informed engineering baselines

The user agreed to close the seed-only investigation, requested a broader baseline improvement, and explicitly accepted reviewing established observation-quality pipelines before implementation. Complete agent-run testing with stored results is authorized. Implement the bounded classical uniform/elevation/CN0 × ordinary/Huber comparison documented in [observation quality](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/5be4a719b0ff6df780e6845a65266b8cd74c23e0/experiments/completed/observation_quality/report.md), preserving fixed windows, non-quality graph controls, failures and all outcomes. This is engineering comparison authority; no calibrated physical baseline, adaptive/learned reliability, held-out gain, tuned winner or dataset migration is accepted.

## D22 / Oct 20 — diagnose fusion contribution before expansion

The user agreed that exact paper replication and broader execution were distracting from the unresolved baseline, and authorized a bounded repo/Miro cleanup. Pause paper replication, the 46-window expansion and its runner; preserve PR #32's protocol/manifest and all completed artifacts. Prioritize what IMU fusion contributes relative to matching GPS-only estimates on the existing six development windows. Inventory saved evidence and comparator compatibility first; predeclare the smallest necessary additional computation only if existing artifacts cannot answer the question. Bootstrap code/Doppler/motion results are not automatically a code-only comparator. No new fit, runtime change, acceptance, source deletion or restructuring is authorized by this cleanup. Physical/reference/noise gates and original reservations remain in force. Miro progress and next-action updates are authorized; Notion and author messages are outside this cleanup.

## D23 / Oct 20 — one active baseline diagnosis

The user requested focus on fixing the baseline rather than trying unrelated alternatives and approved the saved-state factor replay and a short instruction clarification. Status alone assigns current work; historical next-action prose is not an execution queue. Use saved-cost reproduction, residual/sensitivity diagnosis, one justified correction and regression verification. Preserve completed outputs and the full-project Miro roadmap. This replay does not authorize an implicit change from pseudorange/IMU to another measurement model; the diagnosis identifies actual velocity information (Doppler candidate) as a correction decision, rather than a seed/noise sweep.

## D24 / Oct 20 — optional direct Doppler correction

After the saved replay identified the absolute-velocity limitation, the assistant proposed actual Doppler measurement factors, fixed modeling conventions, synthetic tests and an original-six-window controlled comparison. The user said “Keep working” and asked for aligned workflow documentation. This authorizes the bounded optional pseudorange/Doppler/IMU correction and its separate reference evaluation, preserving unchanged baseline controls and all outcomes. It does not select a tuned noise model, replace the default, remove physical gates or authorize broader/reserved scoring.

## D25 / Oct 20 — bounded correctness audit before interpretation

The user requested verifying current implementation accuracy before proceeding, with a resumable plan split into bounded subtasks because usage was limited. Audit independent measurements/Jacobians, independent motion recovery and current saved-artifact reconstruction, then state bounded conclusions and remaining assumptions. Preserve all results and avoid historical reruns. A1–A4 passed without exposing a defect; this permits specific residual diagnosis under the declared model, not absolute correctness or physical acceptance.

## D26 / Oct 21 — opt-in Galileo E1 code boundary

After merging PR #41, the user requested continuing its documented implementation gate. Add Galileo E1 C1C/S1C through an explicit loader and per-epoch inter-system code-clock offset while preserving GPS defaults and GPS Doppler. Pair I/NAV E1/E5b clock/BGD explicitly; conservatively reject unavailable SISA/nonzero health and require a GPS anchor at each admitted Galileo epoch. GPS Klobuchar at E1 remains a declared engineering approximation. Independent scalar/synthetic/C observable checks and GPS parity precede any frozen comparison. No real fitting, physical calibration, default replacement, Galileo Doppler or broader validation is authorized merely by this implementation. [Verification](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/5be4a719b0ff6df780e6845a65266b8cd74c23e0/experiments/completed/fusion_contribution/report.md#galileo-e1-boundary-verification).

## D27 / Oct 21 — frozen GPS+Galileo comparison

After merging PR #42, the user requested continuing the documented comparison task; complete agent-run testing remains authorized for this investigation. Freeze `config/galileo_fusion.json` before fitting: original six windows/60 selected epochs, 0210 explicitly deferred, 50-epoch maximum primary paired support, two repeats and 30 iterations. Preserve original warm starts, first priors, GPS code, IMU samples/bias points, GPS Doppler observations/sigma and noise/physical controls. Add only E1 code factors at 100 m² and independent Galileo code-clock offsets initialized at zero. Admit Galileo using the established boundary at the unchanged original starts; no residual/truth selection or tuning. Qualify the exact historical/current source bridge by saved initial/final objective and residual replay. Old graph/source guards remain intact. Run only the ten new declared fits and separate post-fit evaluation; reuse original baseline graphs. Keep both repeats, failures, iteration limits and actual paired denominators. No extra constellation, held-out/expanded scoring or physical acceptance follows. [Protocol](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/5be4a719b0ff6df780e6845a65266b8cd74c23e0/experiments/completed/fusion_contribution/report.md#frozen-gpsgalileo-comparison).

## D28 / Oct 21 — numeric baseline exit criterion on the full sequence

**User-accepted in conversation, 21 Oct 2026.** Stage B is judged by the [exit criterion](sprints/01-baseline-readiness.md#exit-criterion-user-agreed-21-oct-2026-d28): continuous evaluation on Medium (preferably the full sequence), an all-constellation RTKLIB sanity check near the published 16.67 m RMSE, and tightly coupled horizontal RMSE ≤ 10 m that beats our own RTKLIB on the same epochs. Reference values come from the official UrbanNav paper (NAVIGATION 2023, Tables 4 and 6). This supersedes the six-window development set as the acceptance basis; windowed results remain historical evidence. The first task tests the simplest explanation for the weak baseline (GPS-only or GPS+Galileo geometry versus all constellations) before further detailed diagnosis; the queued L1C phase check is deferred.

## D29 / Oct 21 — legacy cleanup for full-sequence work

**User-accepted in conversation, 21 Oct 2026.** Execute the [keep/retire assessment](legacy-cleanup-plan.md): retire the windowed-era experiments, their evaluation modules, tests, configuration and run guides; keep the readers, GNSS models, factor graph, initialization, evaluation metrics, RTKLIB scorer and `baseline.py`. The pre-cleanup state is commit `5be4a71` on main (branch `claude/legacy-windowed-v1`); `notes/evidence.*` is frozen as the legacy record and new results go to `notes/results.md`. Links to removed files in kept documents point to that commit.

## D30 / Oct 21 — receiver and next steps for the full-sequence baseline

**User-accepted in conversation, 21 Oct 2026: the ordinary F9P (`ublox.f9p.obs`) is the primary receiver for the fused baseline; the splitter is a secondary check.** Criterion 2 used C RTKLIB 2.4.3 b34 (`180043ee`). Matching the paper's availability required disabling RTKLIB's chi-square rejection in a diagnostic build; that build is the like-for-like reference ([experiment](../experiments/rtklib_reference/README.md)). Choice considered: the ordinary F9P (patch antenna, 657/787 epochs, about a 2-minute data gap) is the receiver the paper used and the more representative low-cost setup; its gap is a real GNSS outage the IMU should bridge. The splitter F9P (geodetic antenna shared with truth, 786/787 epochs) is what the windowed baseline used. Next steps: full-sequence runner, then BeiDou factors.

## D31 / Oct 21 — IMU noise values for the full-sequence baseline

**User-accepted in conversation, 21 Oct 2026: the UrbanNav dataset calibration values are the Stage B default (`config/medium_full_sequence.yaml`); the manufacturer values remain a sensitivity case and the placeholder values are kept only as `experiments/full_sequence_baseline/configs/placeholder.yaml`.** The placeholder IMU noise copied from the windowed config (accel 0.1, gyro 0.01, bias walk 0.01/0.001) has no source and makes the IMU nearly uninformative (148 m RMSE in the GNSS gap). Two sourced alternatives were run, declared before outcomes ([experiment](../experiments/full_sequence_baseline/README.md)): the UrbanNav dataset's own calibration file (gap 20.8 m, covariances recovered) and the Xsens datasheet white noise (gap 13.2 m, covariance recovery failed). Chosen on provenance rather than score: adopt the dataset values as the Stage B default, because they are the dataset authors' calibration of this unit and keep the graph well conditioned; keep the manufacturer case as a reported sensitivity. Both carry the unresolved semantics noted in the [calibration contract](calibration-contract.md).

## D32 / Oct 21 — Stage B go/no-go after three PRs

**Proposed, awaiting the user (AGENTS time-box rule: #52, #53 and the BeiDou PR leave the Stage B gate open).** Criteria 1 and 2 are met. Criterion 3 is half met: the tightly coupled GPS+Galileo+BeiDou solution beats our all-constellation RTKLIB on the same epochs (14.6 vs 17.4 m) but not the 10 m threshold (16.4 m full sequence, 14.6 m on GNSS epochs). Options: (A) continue Stage B with GLONASS, multi-system Doppler and the lever arm; (B) accept the baseline with these stated limits and move to Stage C, where robust and adaptive weighting target exactly the remaining multipath/NLOS error; (C) change approach, e.g. a different receiver or dataset. Recommendation: B, with GLONASS optional later.

