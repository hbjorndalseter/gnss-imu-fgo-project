# Current execution state

Updated 7 Nov 2026 (Deep adapter and protocol, D56). The previous version, with the step-by-step history of 5–7 Nov, is at [commit 939b71a](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/939b71ab1d8c4b7c9f862f8700398ab19bb7d55f/docs/status.md). History lives in the [results log](../notes/results.md) and the [decisions](decisions.md); this page holds only the current state and the next task.

## At a glance

- **Study:** accuracy-first comparison of satellite pseudorange variance models in tightly coupled GNSS/IMU FGO, uncertainty credibility secondary. Six cells: uniform / goGPS / VCE-adaptive × L2 / Cauchy. Medium is development; HK-Deep is the frozen held-out evaluation. Deadline 16 Dec 2026; experiment cutoff 15 Nov.
- **Method (frozen):** offline VCE (iterated LS-VCE/REML) on the goGPS stage-1 solve gives one variance map for the final L2 and Cauchy solves. Specified by D44–D52; D52 was the last VCE change. No ground-truth fitting.
- **Evaluation (frozen, D53):** one scorer (`credibility.py`, 655 interpolated GNSS epochs). Primary contrasts P1–P5. A claim needs the paired interval to exclude zero at 30 s and 60 s blocks, and a headline claim needs the same class on Deep.
- **Medium result (root `vce-medium-v1-23deeff`, 7 Nov):**
  - horizontal RMSE A-L2 5.04 m and A-C 4.83 m, against G-L2 8.67 m and G-C 6.48 m;
  - P1–P4 better, P5 not resolved; robust to the start;
  - no A cell is more credible; the receiver-gap bridge is worse for A.
- **D54 investigation complete (root `…-939b71a`):**
  - the gain survives removing the two dominant tracks (A-L2-ablate 5.38 m; D1 −3.29 m, better);
  - there is no per-system offset;
  - the D53 scores reproduce exactly.
  - Medium A is a development result; the headline claim needs Deep.
- **Deep:** adapter decided (D56) and implemented on branch `claude/deep-adapter` (PR pending): dataset layouts, recorded epoch times, ROS IMU reader, Deep configs, truth-blind readiness. Medium solve inputs identical on all 15 solves, and the owner's G-L2 rerun is bit-identical. R2: no reference SDs on Deep (b). See the [readiness audit](deep-input-readiness.md#adapter-status-7-nov-d56).
- **Repository:** cleaned under D55. The legacy windowed runner stays until after Deep.

## Now

1. **Done 7 Nov:** adapter PR #92 merged (Medium identity: 15 fingerprints identical, G-L2 rerun bit-identical); R2 (b) and the report-only VCE repair owner-decided (D56).
2. **Owner, running:** the full-length truth-free Deep G-L2 run ([command](../experiments/uncertainty_model_comparison/README.md#deep-adapter-d56)); it crosses the epoch-640 phase change and measures the per-cell cost. The agent reads only its `summary.json` status, iterations, VCE convergence, phase change and runtime.
3. **Agent, done; owner to review:** the Deep protocol PR (`claude/deep-protocol`): `protocol_deep.json` (ten cells, D56 settings, freeze record "not frozen"), runner and scorer per protocol, the held-out guard now tied to a committed freeze record, and the [exposure record](deep-exposure-record.md) (clean). A truth-free 60-epoch smoke ran the whole chain; its solver check failed on that segment ([results log](../notes/results.md)).
   - **Frozen 7 Nov (D57)**, owner decision F1 (a). The freeze record is in the protocol on this PR (#93).
   - **Owner next:** after the full-length truth-free run finishes, merge #93, then run the frozen chain in one root ([run flow](../experiments/uncertainty_model_comparison/README.md#deep-frozen-run-d56-d57)); merge nothing else into `main` while that root has steps to run.
4. **Writing:** methods and history now (derivation sections 2–4 are draft methods text); substantial drafting no later than 15 Nov. Chapter plan in the [Drive planning record](https://docs.google.com/document/d/1nmiDqrcS3NbdG3-6rtjzY8E-QG2-4bwA0BWhLv3U7oI/edit).

## Result roots (owner's machine, outside Git)

| Root under `results/full_sequence/uncertainty_model_comparison/medium/` | Role |
| --- | --- |
| `vce-medium-v1-23deeff` | **Scored** by D53 (the Medium result) |
| `vce-medium-v1-939b71a` | D54: all cells plus A-L2-ablate, re-scored (identical D53 numbers) and diagnostics; the current complete Medium root |
| `vce-medium-v1-a73e53a` | converged D52 chain, carried forward; read only through a later root's `score` |
| `vce-medium-v1-305a560`, `vce-medium-v1-b866a42` | **void** for the A cells (D51/D52 evidence); never read their A-cell accuracy |
| `identity-4c2ece5` | D56 solve-input fingerprints (agent); the owner's end-to-end reruns go here too |

Deep, under `results/full_sequence/uncertainty_model_comparison/deep/`: `readiness-4c2ece5` (truth-blind readiness and smokes; never compare its trajectories with truth). `results/agent_transfer/` holds copies the agent used to run branch code on the VM; safe to delete.

## Resume here

Read [AGENTS.md](../AGENTS.md), this file and [sprint 03](sprints/03-uncertainty-model-comparison.md); for the method, the [VCE derivation](../experiments/vce_feasibility/derivation.md) and the [runner README](../experiments/uncertainty_model_comparison/README.md); then only the relevant contracts and code ([architecture](architecture.md)).

Agent shell notes:

- The cloud workspace has push access.
- The owner's Linux VM runs Python 3.10, so use `uv run --no-project --python 3.12 --with …` there for scripts, and `GIT_OPTIONAL_LOCKS=0` for read-only git.
- Shell calls stop after 3 minutes.
