# HK-Deep exposure record (D56 X1)

Recorded 7 Nov 2026, before the Deep freeze, for the independence claim of the frozen Deep evaluation (sprint 03 Gate 1: "Audit previous Deep exposure before calling it held out"). Format and wording rule: [D56 X1](decisions.md#d56--nov-7--the-deep-adapter-and-the-deep-protocol-gate-1).

## 1. Repository (agent, measured 7 Nov)

- **History searched:** every commit reachable from `main`, the `claude/deep-protocol` branch and the `legacy-windowed-v1` tag (286 commits, `git log --all`), for "deep", "Whampoa" and "HK-Deep" in messages, paths and content (`-S`).
  - Before 5 Nov the only hits are planning text naming HK-Deep as the held-out set (initial workspace 25 Sep, D08 13 Oct, falsification check 4 on 21 Oct: "tune on Medium only; evaluate on HK-Deep without retuning") and forward references such as "HK-Deep would be the test" (4–5 Nov). No Deep data path, config, script or result.
  - 5 Nov (`d66a012`, `870f23b`, `b801a35`, Codex): the revised Medium→Deep plan and the [input readiness audit](deep-input-readiness.md), which read headers, hashes, timestamps, finite values and reference quality counts only.
  - 7 Nov: the D56 adapter (`c0a6e9d`…`faeb43f`) and this protocol branch.
- **Results on the owner's machine:** the only Deep outputs are `results/full_sequence/uncertainty_model_comparison/deep/readiness-4c2ece5/` (truth-blind readiness report and two truth-free smokes) and `readiness-faeb43f/` (the owner's full-length truth-free G-L2 run). No run directory outside these, and no scored Deep output, exists.
- **When Deep reached the owner's machine:** the reference file and IMU CSV have modification times of 5 Nov 2026 15:24–15:25, the navigation and calibration files 16:26 the same day (the GNSS files keep the provider's 1 Dec 2023 times). The Medium method was then frozen by D44–D52 (5–6 Nov) and its evaluation by D53 (6 Nov); no Deep solve existed before 7 Nov, and none of those decisions cites Deep data.
- **Results log mentions:** only published Deep benchmarks as context (the D33 accuracy context, line "8.13 m (adaptive Barron, tightly coupled, deep urban)"), not our runs.

## 2. Agent sessions

- 7 Nov (D56 adapter session): while checking the reference file format, the agent printed its two header lines and the first two data rows (static start position, attitude and Q). No candidate trajectory existed or was compared. All later Deep work was truth-blind.
- The readiness audit of 5 Nov (Codex) records the same scope: no candidate trajectory compared with truth.

## 3. Owner statement (7 Nov, in conversation)

"No one has looked at Deep's truth." This covers the owner and the other AI app where the project also runs.

## 4. Reading (D56 X1 rule)

Points 1–3 are clean: no Deep accuracy, coverage, plot or ranking was seen, and no Medium choice was made after seeing Deep performance. The report may describe Deep as **held out: not used for any development choice**, with two disclosures: the agent's two-row look at the reference file format, and that published Deep benchmarks were read as literature context.
