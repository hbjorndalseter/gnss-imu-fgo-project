# Local navigation for report writing

This guide locates existing material; it creates no new scientific authority. Experiments are complete. Read saved evidence for the report; do not run experiments, re-score results, regenerate figures or modify frozen artifacts unless the owner explicitly asks.

## Start with the question

1. Read the root [working rules](../AGENTS.md) and [current status](status.md#now).
2. Use the table below to open only the documents relevant to the question.
3. For a numerical claim, follow the [report evidence index](report-evidence.md) to its decision, results-log entry and saved evidence. Report missing evidence rather than filling gaps from memory.

| Report question | First source | Follow up only when needed |
| --- | --- | --- |
| What may the report claim? | [Report evidence index](report-evidence.md) | [Accepted decisions](decisions.md), [results log](../notes/results.md) |
| What are the final numbers? | [Frozen score tables](../notes/scores/README.md) | The corresponding local `scores/score.json` below |
| What was compared and how? | [Sprint 03](sprints/03-uncertainty-model-comparison.md) | [Runner guide and protocols](../experiments/uncertainty_model_comparison/README.md) |
| How does the estimator work? | [Architecture](architecture.md) | [Factor graph contract](runtime-fusion.md), [GNSS contract](gnss-adapter.md), then the relevant implementation |
| How does VCE work? | [VCE derivation](../experiments/vce_feasibility/derivation.md) | Frozen specifications in [decisions](decisions.md) and the relevant implementation |
| Sensors, frames, timing, reference or limitations? | [Calibration contract](calibration-contract.md) | [Deep readiness](deep-input-readiness.md), [exposure record](deep-exposure-record.md), relevant decision brief |
| Which figure or plotted value? | [Figure guide and draft captions](../experiments/uncertainty_model_comparison/README.md#report-figures) | Existing figure output and its `manifest.json`; inspect the plotting code if needed |
| Why was a choice made? | [Decisions](decisions.md) | The linked brief; distinguish accepted decisions from agent reasoning and unverified estimates |
| Earlier development or a negative result? | [Results log](../notes/results.md) | Its linked experiment or exact historical revision |

## Local evidence that Git does not list

All paths below are relative to this experiment repository, not to the report repository or a temporary checkout. Check that the named files exist before claiming to have inspected them. A clone or worktree may contain the documentation but lack this evidence.

| Path | Role |
| --- | --- |
| `results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-939b71a/` | Complete scored Medium root, including D54 ablation and diagnostics |
| `results/full_sequence/uncertainty_model_comparison/deep/vce-deep-v1-d19e05d/` | Frozen scored Deep root |
| `scores/score.json`, inside each root above | Detailed cell scores, contrasts and credibility results |
| `scores/tables.md`, inside each root above | Compact score tables; tracked copies are in `notes/scores/` |
| `diagnostics/`, inside those roots | Saved diagnostics; [evidence index](report-evidence.md) identifies which file supports each claim |
| `results/figures/report-*/` | Existing generated figure sets; inspect each manifest to identify provenance |
| `results/legacy_windowed/medium_provenance/` | Preserved Medium truth-SD export used by the scorer; keep immutable |
| `data/` | Local sensor/reference inputs; dataset manifests are tracked, large inputs are ignored |
| `sources/` | Local reference material, if present; ignored and read-only |

Other roots have distinct roles, including void or readiness-only runs. See the [status root inventory](status.md#result-roots-owners-machine-outside-git); do not substitute an older or similarly named root for a scored result.

## Search without overlooking ignored evidence

`.gitignore` affects Git and default searches; it does not make a local file unreadable. `git ls-files` and ordinary `rg --files` are not complete inventories of the project.

Run from the experiment repository root:

```sh
# List the saved score/diagnostic files, including ignored files.
rg --files --hidden --no-ignore results/full_sequence/uncertainty_model_comparison \
  -g 'score.json' -g 'tables.md' -g 'd58.json' -g 'mechanism.json'

# Search the small documentation set first.
rg -n 'SEARCH TERM' docs notes experiments/uncertainty_model_comparison/README.md
```

Use explicit paths for ignored evidence. Inspect JSON keys and selected entries before reading large trajectories or graph files. Avoid a recursive scan of the entire Mac, `.git`, virtual environments or raw datasets. Missing paths are an access/location issue, not a reason to rerun the study. Do not remove ignore rules or copy large outputs into Git to make searching work.

## Revisions and neighboring materials

- **Frozen implementation:** `evaluation-frozen`, commit `4b6011abf5839cff1ca6e4af9b84b5b14db9030e`. Read a historical file with `git show evaluation-frozen:path/to/file`; no checkout or reset is required. Current `main` also contains later documentation, so preserve that distinction when describing the method.
- **Windowed-era material:** `legacy-windowed-v1`, commit `5be4a71`; follow exact historical pointers in the results log. History remains available even where files have left `main`.
- **Report:** a separate repository named `Project-Assignment`. Ask the owner or use the supplied workspace path if it is not available; do not assume a sibling checkout exists. Give the agent access to both local folders. Read the report's own instructions before editing it.
- **External literature and planning:** [the evidence index](report-evidence.md#6-outside-this-repository) lists Notion, Drive and Figma materials. Folder access does not grant access to those services. State which source is unavailable if it is needed for the question.

Access to the full project does not require loading every file into context. Start from a claim or method question, follow its evidence, and retain exact paths/revisions for anything used in the report.
