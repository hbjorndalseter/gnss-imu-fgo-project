# Decision brief: the HK-Deep adapter and the Deep protocol (7 Nov 2026)

Requested by the owner on 7 Nov: the Deep adapter (sprint 03 Gate 1), so that the frozen D53 comparison can be evaluated on Deep. This brief comes before any code. Format: [decision briefs](README.md). Inventory at main `11167b6`. No Deep accuracy, coverage or ranking exists or was read; every Deep number below is a timestamp, count, header or calibration-file value.

## Plan

Two focused PRs; the owner merges and runs the batches.

1. **`claude/deep-adapter` (Gate 1, adapter).**
   - A dataset description (file names, expected hashes, IMU reader) chosen by the config; the Medium entries are today's constants, unchanged.
   - Actual epoch timestamps instead of the snapped grid (T1).
   - A deterministic reader for the UrbanNav ROS IMU CSV (`field.header.stamp`, UTC→GPST with the dataset's 18 s), validated by converting **Medium's own** `xsense_imu_medium_urban1.csv` and reproducing the `_update.txt` file Medium uses. Raw files are only read.
   - A truth-blind Deep readiness report: epochs, the phase change, IMU support, admission and ephemeris counts per system, a short `--max-epochs` smoke and a full-length truth-free runtime run.
   - The Medium identity proof (T2). `fusion.py`, `gnss/` and `estimation/` are not touched.
2. **`claude/deep-protocol` (closes Gate 1, prepares the Deep freeze).**
   - `protocol_deep.json`, Deep cell configs (new files; `config/` and the Medium cell configs untouched).
   - The scoring step parameterized by protocol (canyon split, reference SD, Q codes) as decided below; Medium values unchanged.
   - The exposure audit record (X1) and a guard that refuses Deep scoring until the freeze is committed.
   - The freeze itself is the owner's decision; then the owner runs all Deep cells.

Both PRs advance Gate 1; the second closes it, so the three-PR rule is not reached.

## What was measured for this brief (truth-blind)

- **Medium epochs are exactly on the grid.** All 657 Medium F9P epochs have fractional second .005, and the loader's GPS seconds equal `t0 + k` bit for bit (130 missing slots, the D38 gap).
- **Deep epochs:** 1,534, contiguous at 1 s (no missing slot); fractional second .004 for epochs 1–639 and .005 from epoch 640 on (one phase change, maximum deviation from the first epoch's phase 1.000166 ms).
- **The clock model tolerates the change.** Each epoch has its own receiver clock, with no continuity factor (`fusion.py`: "Independent epoch clocks have no drift/evolution factor"), so a receiver millisecond adjustment cannot break a clock link.
- **Deep calibration files equal Medium's values.** `xsens_imu_param.yaml` average-axis `acc_n` 0.011197, `gyr_n` 0.010271, `acc_w` 1.1752e-4, `gyr_w` 9.1355e-5 and `extrinsic.yaml` `ANTENNA_T_IMU` [0, 0.86, −0.31] m and `body_T_SPAN` [0, 0, 0.14] m are identical to the values in `config/medium_full_sequence.yaml` and the calibration contract.
- **IMU CSV:** the ROS CSV has the same columns as Medium's own CSV; Medium's `_update.txt` is that CSV's `field.header.stamp` (rounded to 1 µs) with GPS SOW = UTC + 18 s, the same gyro/accel/quaternion values, and the same row count (314,194). Deep at rest: mean accel (−0.002, −0.086, 9.79) m/s², consistent with RFU and z up.
- **Truth file:** same 20-column format as Medium, readable by the existing parser; Q codes 1–5 (counts 525/796/103/87/28, readiness audit); 1,539 rows at 1 s covering SOW 455342–456880, which spans every GNSS epoch.
- **No reference SD file** for Deep is in the downloads. The Medium SD export came from a maintainer comment in [UrbanNav issue #53](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/53#issuecomment-1873209155); GitHub issues are not reachable from the agent's tools here, so it is unknown whether a Whampoa export exists.
- **Cost of Medium solves** (from `vce-medium-v1-939b71a` summaries): U-L2 43 min, U-C 34, G-L2 36, G-C 12, A-L2 15, A-C 50; about 3.2 h for the six primary cells.
- **Disclosure (agent, this session):** while checking the truth file format, the agent printed the header and the first two data rows of `UrbanNav_whampoa_raw.txt` (static start position and attitude). No candidate trajectory existed or was compared. Recorded for X1.

## T1: how actual epoch timestamps are handled

**Decided:** where each graph state sits in time when the receiver's epoch tags change phase by 1 ms. Touches every Deep cell; Medium only through the identity proof.

**Why:** `epoch_grid` places states at `t0 + k·step` and rejects epochs more than 1 ms off that phase; Deep is 1.000166 ms off for 895 epochs ([readiness](../deep-input-readiness.md), problem 1). Widening the tolerance would silently place 895 states 1 ms away from their own pseudoranges, Dopplers and IMU interval ends.

| Option | Consequence |
| --- | --- |
| **(a) Actual epoch time.** Each GNSS epoch's state sits at its own tag; slots (only for epochs with no data) are assigned by rounding the offset to the step, with an explicit unambiguity bound (|offset − slot| < 0.1 step, otherwise an error); IMU-only slots stay at `t0 + k·step`. The summary records each phase change (epoch, size). | Faithful: no timestamp is changed. Medium is unchanged bit for bit (measured: actual = `t0 + k` on all 657 epochs). IMU preintegration then covers 1.001 s and 0.999 s intervals where the phase moves, which it already supports. A real-time filter would do the same (states at measurement time). Cost: none. |
| (b) Keep the grid and widen the tolerance to 2 ms | Silent 1 ms rounding of 895 state times: about 1 cm of position at 10 m/s, small against metre-level errors, but exactly what the readiness audit forbids. |
| (c) Shift the measurements to the grid (Doppler × 1 ms) | Alters measurements with a new model; adds an unvalidated step. |
| (d) Split Deep at the phase change | Two graphs, a broken drive, a dataset-specific choice. |

**Recommendation: (a).** It is the only option that keeps every timestamp as recorded and changes nothing on Medium. A targeted test covers a phase change, a gap with a phase change, and an ambiguous offset.

**Limits kept, not fixed:** the tag is receiver time; its offset from true GPST (at most about 1 ms here) is absorbed by the per-epoch clock in the range model but not in the truth-interpolation time. At 10 m/s this is about 1 cm; it applies to Medium equally and is disclosed.

**Sources:** measurement above; `fusion.py` clock policy; readiness audit.

## T2: the Medium identity proof

**Decided:** what evidence shows the adapter changes no Medium result, against the scored root `vce-medium-v1-939b71a`.

**Why:** the protocol's carry rule treats all of `src/` as a solve path; after the adapter, every Medium carry from existing roots needs this evidence (the [cleanup brief](2026-11-07-repository-cleanup.md) found the same constraint). The protocol's `reuse.identity` rule (positions within 1 µm, final cost within 1e-9 relative, equal iterations) already declares what "identical" means.

| Option | Consequence |
| --- | --- |
| **(a) Input fingerprint for every cell, plus two full solves.** A tool stops each Medium cell just before `solve_batch` and hashes everything it would receive (epoch times, records at the seeds, IMU intervals, seeds, frame, settings, code-variance map, loss, Doppler controls). Run at main `11167b6` (same solve code as `939b71a`: `git diff` of the solve paths is empty) and on the branch, for every Medium solve in the root (13 cells and the uniform start-validation solve). Then the owner reruns G-L2 with the stage-1 VCE (its linearization and both maps must reproduce `939b71a`'s SHA-256) and A-C (the longest, robust path), compared with `939b71a` under `reuse.identity` and by `graph.json` SHA-256. | Covers every cell's inputs exhaustively and the solver end to end on the path that produces all A maps. Agent can run the fingerprints (minutes per cell, truth-free); owner about 1.5 h. |
| (b) Rerun all 14 Medium solves and rescore | Strongest, about 7–8 h on the owner's machine; the score must reproduce D53 exactly. |
| (c) Fingerprints only | Fast, but does not exercise the solver. |

**Recommendation: (a).** The solver code is not changed, so fingerprint equality plus two full reproductions is complete evidence; (b) adds hours and no new failure mode. If any fingerprint or full solve differs, the agent stops and reports before anything else. The evidence goes in the results log and `reuse.reviewed_commits`.

## R1: Deep reference point and quality codes

**Decided:** where Deep errors are measured and what happens to truth epochs by Q code.

**Why:** D53 fixed accuracy at the antenna point and credibility at the IMU point with a 0.6 m point allowance, from the Medium contract (the SPAN export point is not confirmed, [issue #95](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/95)). Deep has Q 1–5; Medium had 1–4 and scored all epochs.

| Option | Consequence |
| --- | --- |
| **(a) Same as D53; all Q scored; Q reported as a stratified diagnostic.** | The frozen evaluation is unchanged. Justified by the identical rig values in the Deep `extrinsic.yaml` (antenna and SPAN translations). No claim depends on Q. |
| (b) Exclude high Q (e.g. Q 5, or Q ≥ 4) from scoring | A Deep-specific mask. Needs a source for what Q means; the contract only says "plausibly Inertial Explorer quality numbers" (agent recollection, unverified: 1 fixed … 5 DGPS-level). Changes the frozen definition. |

**Recommendation: (a).** It keeps the D53 evaluation as frozen and does not interpret Q without a source. Q 5 is 28 epochs (1.8%); with metre-level errors its decimetre reference effect cannot change a claim class, and the stratified table makes that checkable after the freeze.

**Sources:** D53 G2-1; calibration contract; Deep `extrinsic.yaml` (revision `e53717a4`); readiness Q counts.

## R2: Deep reference standard deviations

**Decided:** what replaces the Medium SD export (`truth_sd_sha256`) in the credibility variants on Deep.

| Option | Consequence |
| --- | --- |
| **(a) A maintainer-published Whampoa SD export, if it exists.** The owner checks issue #53 (and the maintainers' other links) in a browser; the agent can also try the built-in browser on request. | Same treatment as Medium; hash declared in the freeze. |
| **(b) If none exists: no reference SD on Deep, declared now.** T2 credibility uses the covariance alone (`raw`) and the residual-scaled covariance, with the 0.6 m allowance variants as sensitivity. | Coverage on Deep is slightly stricter than on Medium (reference noise is not credited; Medium SDs had median 0.1 m, small against the 0.6 m allowance). Paired comparisons are affected about equally for every cell. |
| (c) Map Q to SDs, or reuse Medium SDs | Forbidden: the contract says not to map Q to covariances, and the readiness audit says not to reuse Medium SDs. |

**Recommendation: (a) if found, otherwise (b), both declared before the freeze** so the freeze does not wait on the search.

## C1: Deep IMU noise and lever arm

**Decided:** confirm the Deep values. **Measured:** the Deep files give exactly the Medium values (above). **Recommendation:** the Deep configs keep the D31 average-axis noise and the D32 lever, with `lever_source`/`assumptions` citing the Deep files at `e53717a4` and their SHA-256; the open semantics (calibration contract items 2–3) carry over as limitations. No sensitivity case is added on Deep (none was declared). **Sources:** the two Deep YAML files; D31; D32.

## E1: canyon/open split on Deep

**Why:** `CANYONS_S` (0–100 s, 400–520 s) are Medium's D34 stretches; they are secondary columns, used in no claim.

| Option | Consequence |
| --- | --- |
| **(a) Not reported on Deep** (columns null, stated) | Deep is the "deep urban" drive throughout; no Deep-specific choice is invented. |
| (b) Strata from the dataset skymask along the reference path | Uses a dataset file, but the stratification needs positions (truth) and new code; out of budget. |
| (c) Strata by admitted-satellite count | Truth-free and identical across cells, but an agent-invented threshold. |

**Recommendation: (a).**

## E2: gap and validity mask on Deep

**Measured:** Deep has no receiver gap (1,534 contiguous epochs) and the truth covers every epoch. **Recommendation:** no Deep-specific exclusion. The D53 mask rule applies unchanged: GNSS epochs with interpolated truth (gap ≤ 1.5 s); epochs without admitted satellites fall out identically for every cell because admission does not depend on the cell. The receiver-gap diagnostic is empty on Deep and reported as such.

## E3: the D51 solver check on Deep

**Why:** the check requires the frozen solver to reproduce the recorded **Medium** non-convergence (`solver_check.recorded_failure`), which cannot apply to Deep. **Recommendation:** on Deep, keep every other condition (repaired estimate converged and estimable; agreement with the Förstner-only route at the declared bounds), report the frozen solver's outcome without requiring non-convergence, and gate the A cells as D51 (a). **Sources:** D51, protocol `solver_check`.

## P1: the Deep protocol's cell list

| Option | Consequence |
| --- | --- |
| **(a) Ten cells:** the six primary, A-L2-r10 and A-C-r10 (scale sensitivity, D48), A-L2-norm and A-C-norm (diagnostic, D50); plus stage 1 (G-L2 with both VCE specs), the reestimate step and the solver check. No ustart (D53 G2-5) and no ablate (D54). | Matches D53 G2-4 ("the declared cells run on Deep unchanged") and Gate 3 ("evaluate the frozen scale sensitivity as declared"). Contrasts P1–P5, E1–E4, U1–U4; S and D contrasts dropped. Owner time: Deep is 1,534 epochs against Medium's 787, so roughly 2× the Medium per-cell cost, about 6–12 h in total (estimate; measured by the runtime run first). |
| (b) The six primary cells only | Halves the time; drops the declared scale sensitivity, which Gate 3 asks for. |

**Recommendation: (a).** Deep A maps come from Deep's own stage-1 solve, as the method prescribes; nothing from Medium's maps is reused.

## X1: the exposure audit

**Decided:** what the record contains and how the independence claim is worded.

Proposed content:

1. **Repository (agent, measured):** every commit and branch touching Deep (`git log --all`), every Deep path under `results/` (none found today), and the results-log mentions (published Deep benchmarks only, as context).
2. **This session:** the disclosure above.
3. **Owner statement (needed):** whether you, or the other AI app where this project also runs, ever ran a solver on Deep or looked at Deep errors, coverage or plots, and whether any Medium design choice was made after seeing Deep performance. Published Deep results in the literature (UrbanNav paper benchmarks) count as context, not exposure, because no setting was tuned to them.
4. **Wording rule:** clean 1–3 → "held out: not used for any development choice"; otherwise the finding is disclosed and the claim narrowed (sprint 03 scope).

**Recommendation:** as proposed; the agent writes 1–2, you give 3 in conversation.

## G1: a technical guard (agent recommendation)

The Deep `score` step and every Deep final run refuse unless `protocol_deep.json` carries a freeze record (owner decision, commit) that is an ancestor of HEAD; truth-free runs (`--max-epochs`) are the only Deep runs before that. A full-length runtime run therefore uses `--max-epochs 1534`, which never reads truth. This turns the held-out rule into code rather than discipline.

## Agent choices (no owner decision needed)

- The Deep configs keep the Medium coarse Hong Kong WLS seed (the F9P header has no position on either drive; it is a start point only, rounded to 1 km).
- The CSV reader keeps `field.header.stamp` at full nanosecond precision for Deep; the Medium path keeps reading `_update.txt` exactly as now.

## Status

Owner-decided 7 Nov ([D56](../decisions.md#d56--nov-7--the-deep-adapter-and-the-deep-protocol-gate-1)): all as recommended except **R2, open**. The SD file supplied on 7 Nov is the Medium export (same SHA-256 as the declared Medium file; GPS SOW 95593–96379, 17 May), not a Deep one. Needed: a Whampoa export from the issue #53 thread, or the fallback (b).
