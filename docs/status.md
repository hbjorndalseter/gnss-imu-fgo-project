# Current execution state

Updated 18 Nov 2026 (report-phase context finalization; no experiment or result changes). The previous version, with the step-by-step history of 5–7 Nov, is at [commit 939b71a](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/939b71ab1d8c4b7c9f862f8700398ab19bb7d55f/docs/status.md). History lives in the [results log](../notes/results.md) and the [decisions](decisions.md); this page holds only the current state and the next task.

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
- **Deep (frozen, D57; root `vce-deep-v1-d19e05d`, 8 Nov):**
  - horizontal RMSE A-L2 8.92 m and A-C 8.09 m, against G-L2 7.79 m and G-C 7.33 m (U-L2 14.14, U-C 9.45);
  - P3, P4, P5 better; P1, P2 not resolved; every cross-check agrees; both VCE specs passed the solver check;
  - coverage is far below nominal for every cell on both drives (T1 fails).
- **Repository:** cleaned under D55 and D60. Frozen state: tag `evaluation-frozen` (`4b6011a`). Code that produced none of the frozen results leaves `main` after 15 Nov (D60, separate PR).

## Now

1. **Done 8 Nov:** the frozen Deep evaluation (D57) ran in one root, `deep/vce-deep-v1-d19e05d` (about 19 h). It is scored, and the agent has read it ([results log](../notes/results.md)). Reading accepted by the owner (D59): **P3 and P4 are headline claims** (Cauchy helps uniform and goGPS, better on both drives); **the Medium VCE gain does not replicate** (P1/P2 not resolved on Deep, point estimates against A); P5 is a Deep-only "better".
2. **Done 8 Nov:** D58 explanatory diagnostics, declared before computing: weight concentration does **not** explain the Deep A result under the declared rule ([results log](../notes/results.md)).
3. **Done 10 Nov:** repository cleanup for the report phase ([D60](decisions.md#d60--nov-10--repository-cleanup-for-the-report-phase)); the report figures were run and copied to the report repository by the owner.
4. **Next: writing.** The experiments are complete (sprint 03 Gates 0–3 closed; D59). The [report evidence index](report-evidence.md) maps every claim to its decision, results-log entry and file; the frozen score tables are copied into [notes/scores](../notes/scores/README.md). Figures: the [runner README](../experiments/uncertainty_model_comparison/README.md#report-figures). Substantial drafting now. The 15 Nov experiment cutoff has passed; no further experimental work is active. Any reopening requires an explicit owner request. Chapter plan in the [Drive planning record](https://docs.google.com/document/d/1nmiDqrcS3NbdG3-6rtjzY8E-QG2-4bwA0BWhLv3U7oI/edit).

**Documentation checkpoint (18 Nov):** Report-first startup instructions now distinguish current writing from conditional development procedures; historical scope and environment notes are explicitly labelled. [PR #101](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/101) supplied the navigation guide.

**Local navigation:** [The report navigation guide](local-navigation.md) maps report questions to existing contracts, decisions and evidence, and explains how to locate ignored artifacts. This is a documentation change only; the frozen results, accepted claims and report-only scope are unchanged.

## Result roots (owner's machine, outside Git)

| Root under `results/full_sequence/uncertainty_model_comparison/medium/` | Role |
| --- | --- |
| `vce-medium-v1-23deeff` | **Scored** by D53 (the Medium result) |
| `vce-medium-v1-939b71a` | D54: all cells plus A-L2-ablate, re-scored (identical D53 numbers) and diagnostics; the current complete Medium root |
| `vce-medium-v1-a73e53a` | converged D52 chain, carried forward; read only through a later root's `score` |
| `vce-medium-v1-305a560`, `vce-medium-v1-b866a42` | **void** for the A cells (D51/D52 evidence); never read their A-cell accuracy |
| `../deep/vce-deep-v1-d19e05d` | **Scored** frozen Deep evaluation (D57) |
| `identity-4c2ece5` | D56 solve-input fingerprints (agent); the owner's end-to-end reruns go here too |

Deep, under `results/full_sequence/uncertainty_model_comparison/deep/`: `readiness-4c2ece5` (truth-blind readiness and smokes; never compare its trajectories with truth). `results/legacy_windowed/medium_provenance/` holds the Medium truth-SD export the scorer reads (`--truth-sd`); the rest of `legacy_windowed/` and `agent_transfer/` were deleted under D60.

## Resume here

Follow [working rules](../AGENTS.md), then [local navigation](local-navigation.md) to select the documents and evidence needed for the current report question. Read sprint 03, derivations, runner instructions or code only when the question requires them.

### Historical execution environment

The notes below record the earlier cloud/VM workflow. They are retained for provenance, not assumptions about a current local agent session. Check the actual environment if execution is explicitly requested; report reading needs no environment setup.

- The cloud workspace has push access.
- The owner's Linux VM runs Python 3.10, so use `uv run --no-project --python 3.12 --with …` there for scripts, and `GIT_OPTIONAL_LOCKS=0` for read-only git.
- Shell calls stop after 3 minutes.
