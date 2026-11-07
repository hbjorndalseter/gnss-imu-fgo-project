# Current execution state

Updated 7 Nov 2026. The previous version, with the step-by-step history of 5–7 Nov, is at [commit 939b71a](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/939b71ab1d8c4b7c9f862f8700398ab19bb7d55f/docs/status.md). History lives in the [results log](../notes/results.md) and the [decisions](decisions.md); this page holds only the current state and the next task.

## At a glance

- **Study:** accuracy-first comparison of satellite pseudorange variance models in tightly coupled GNSS/IMU FGO, uncertainty credibility secondary. Six cells: uniform / goGPS / VCE-adaptive × L2 / Cauchy. Medium is development; HK-Deep is the frozen held-out evaluation. Deadline 16 Dec 2026; experiment cutoff 15 Nov.
- **Method (frozen):** offline VCE (iterated LS-VCE/REML) on the goGPS stage-1 solve gives one variance map for the final L2 and Cauchy solves. Specified by D44–D52; D52 was the last VCE change. No ground-truth fitting.
- **Evaluation (frozen, D53):** one scorer (`credibility.py`, 655 interpolated GNSS epochs). Primary contrasts P1–P5. A claim needs the paired interval to exclude zero at 30 s and 60 s blocks, and a headline claim needs the same class on Deep.
- **Medium result (root `vce-medium-v1-23deeff`, 7 Nov):**
  - horizontal RMSE A-L2 5.04 m and A-C 4.83 m, against G-L2 8.67 m and G-C 6.48 m;
  - P1–P4 better, P5 not resolved; robust to the start;
  - no A cell is more credible; the receiver-gap bridge is worse for A;
  - the gain is carried mostly by two tracks (C27, G21).
  - The result is below the D34 range, so it is under the D54 investigation before being believed.
- **Deep:** inputs checked; the runner is not Deep-ready (CSV adapter, input paths, 1 ms timestamp phase, reference treatment). See the [readiness audit](deep-input-readiness.md).
- **Repository:** cleaned under D55. The legacy windowed runner stays until after Deep.

## Now

1. **Owner run in progress:** the D54 chain in a new root at main `939b71a`:
   - carry from `…-23deeff`;
   - `ablate`;
   - `final A-L2-ablate`;
   - `score`;
   - the mechanism diagnostics script.

   [Run flow](../experiments/uncertainty_model_comparison/README.md#run-owner-on-the-mac-from-the-repository-root-after-merging). **Do not merge anything until it has finished:** every step refuses to run if HEAD differs from the root's planned commit.
2. **Agent, when it finishes:** read the D54 ablation reading (D1 class), and check that every D53 number reproduces exactly in the new root. Log both.
3. **Agent, next task: the Deep adapter** (sprint 03 Gate 1):
   - a dataset-parameterized runner;
   - deterministic Deep CSV conversion and time handling from the [readiness findings](deep-input-readiness.md);
   - timestamps preserved rather than snapped, and raw data immutable;
   - validated without any Deep accuracy, coverage or ranking.

   Then the exposure audit and the Deep freeze (configs, hashes, D53 evaluation) before all Deep cells are run by the owner.
4. **Writing:** methods and history now (derivation sections 2–4 are draft methods text); substantial drafting no later than 15 Nov. Chapter plan in the [Drive planning record](https://docs.google.com/document/d/1nmiDqrcS3NbdG3-6rtjzY8E-QG2-4bwA0BWhLv3U7oI/edit).

## Result roots (owner's machine, outside Git)

| Root under `results/full_sequence/uncertainty_model_comparison/medium/` | Role |
| --- | --- |
| `vce-medium-v1-23deeff` | **Scored** by D53 (the Medium result) |
| the D54 root (planned at `939b71a`) | ablation cell and re-score, in progress |
| `vce-medium-v1-a73e53a` | converged D52 chain, carried forward; read only through a later root's `score` |
| `vce-medium-v1-305a560`, `vce-medium-v1-b866a42` | **void** for the A cells (D51/D52 evidence); never read their A-cell accuracy |

## Resume here

Read [AGENTS.md](../AGENTS.md), this file and [sprint 03](sprints/03-uncertainty-model-comparison.md); for the method, the [VCE derivation](../experiments/vce_feasibility/derivation.md) and the [runner README](../experiments/uncertainty_model_comparison/README.md); then only the relevant contracts and code ([architecture](architecture.md)).

Agent shell notes:

- The cloud workspace has push access.
- The owner's Linux VM runs Python 3.10, so use `uv run --no-project --python 3.12 --with …` there for scripts, and `GIT_OPTIONAL_LOCKS=0` for read-only git.
- Shell calls stop after 3 minutes.
