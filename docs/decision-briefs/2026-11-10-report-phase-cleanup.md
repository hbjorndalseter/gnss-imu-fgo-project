# Decision brief: repository cleanup for the report phase (10 Nov 2026)

Requested by the owner on 10 Nov, before report writing: discard unused data, Markdown and redundancy, reviewed critically. Follows [D55](../decisions.md#d55--nov-7--repository-cleanup-before-deep), which deferred code removal "until after Deep". Format: [decision briefs](README.md). Inventory at main `4b6011a`.

## What is decided

What is deleted outside Git, which entry documents are rewritten, and which code leaves `main` (and when), now that the experiments are complete (D59) and only correctness repairs are allowed until the 15 Nov cutoff.

## What the inventory found (measured)

- **Git:** 197 tracked files (1.4 MB). The 87 MB history is almost entirely old revisions of `notes/evidence.json` (removed from main on 22 Oct, D36).
- **GitHub:** only `main` and the tag `legacy-windowed-v1` exist; the 37 branches on the owner's laptop were stale tracking references.
- **Stale entry documents:** `README.md` ("Current stage (7 Nov): … Deep adapter next"), `experiments/README.md` ("Active … Deep next"), and `AGENTS.md`, which still describes the experiment phase.
- **Code that produced none of the frozen Medium/Deep results** (import graph on `4b6011a`):
  - imported by nothing: `baseline.py`, `config/medium_diagnostic.yaml`, `config/medium_manufacturer_noise.yaml`;
  - imported only by its own test: `io/rinex.py`, `evaluation/blindness.py`;
  - only by the historical step-4 experiment: `estimation/adaptive_reliability.py`;
  - only by the README's no-data check, which exercises the old preparation path and not the full-sequence runner: `estimation/bootstrap.py`, `estimation/prepare.py`, `tools/prepared_fusion.py`;
  - one-off debugging: `experiments/full_sequence_baseline/beidou_check/`, `configs/placeholder.yaml`.
- **The carry constraint still applies.** `protocol_medium.json` treats any change under `src/`, `config/`, `pyproject.toml` and `uv.lock` as a solve-path change. Deleting an unused module there would make every Medium carry from the existing roots refuse, and a correctness repair before 15 Nov might still need one.
- **Outside Git (owner's machine):**
  - `results/legacy_windowed/` was 169 MB from the windowed era. **Exception found while checking:** `medium_provenance/` holds the maintainer truth-SD export (`UrbanNav_TST_GT_raw_with_std.txt`) that the frozen Medium scorer reads through `--truth-sd`, and the Stage C run scripts use it too. It must stay at that path.
  - The three Medium 60-epoch smoke roots are cited in the results log (mechanics of the D51/D52 chain), so they stay.
  - `results/agent_transfer/` (copies of the figure script) was safe to delete.
  - The report figures existed only in `results/figures/`.

## Options and recommendation (as presented 10 Nov)

- **Tier 1, now:** delete `results/agent_transfer/`; delete `results/legacy_windowed/` *except `medium_provenance/`*; remove `.DS_Store` and the tool caches; prune the stale branch references; copy the report figures into the report repository. No information is lost.
- **Tier 2, now (documentation only, not a solve path):** rewrite `README.md`, `experiments/README.md`, the agent rules for the report phase, and status. Branch references to the legacy material become the tag.
- **Tier 3, after 15 Nov:** remove the code listed above, plus its tests and historical experiment folders (`stage_c_adaptive`, `stage_c_sandwich` except the shared `sandwich.py`), with a permalink to the tag `evaluation-frozen`. Make `tools/synthetic_fusion.py` the no-data check.
- **First, before any removal:** tag `4b6011a` as `evaluation-frozen` and cite that tag in the report.
- **Not recommended:**
  - Rewriting the Git history (it would break every permalink in the docs).
  - Trimming `notes/results.md`, `docs/decisions.md` or the decision briefs (they are the report's raw material and the D45 record).
  - Deleting the void or carried result roots.

**Why Tier 3 is safe to remove from main:** the proof that thresholds came before results is the Git timestamp, which stays in the history and in the tag whether or not the file is still on `main` (agent reasoning). **Why it waits until after 15 Nov:** the carry rule above (measured from the protocol).

## Where each argument comes from

- **Measured:** `git ls-files`, the import graph, `du`, `git ls-remote`, and grep for result paths on 10 Nov; the carry rule in `protocol_medium.json`.
- **Rules:** AGENTS.md (slim repo, permalinks, assessment before code deletion), D36, D45, D55.
- **Agent reasoning:** the tier classification, and treating the no-data check as giving false reassurance.
- **Correction during execution (agent, 10 Nov):** the first inventory called all of `legacy_windowed/` and the three smoke roots unreferenced. Grep showed `medium_provenance/` is a live scorer input and the smoke roots are cited, so they were kept.

## Status

**Owner-decided 10 Nov:** all three tiers in the proposed order: "I agree … You go ahead and do the rest." Recorded as [D60](../decisions.md#d60--nov-10--repository-cleanup-for-the-report-phase). The owner deleted `results/agent_transfer/` and copied the result plots to the report repository.
