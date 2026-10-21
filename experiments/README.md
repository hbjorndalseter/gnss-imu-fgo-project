# Experiments and investigations

[Current execution state](../docs/status.md) is the only work queue. Folder status describes the bounded experiment, not scientific acceptance of the baseline.

- **[Active](active/README.md):** authorized current work; the bounded foundations review has reached its stopping rule and its report assigns no fits.
- **Completed:** bounded experiments and supporting validation workflows whose recorded scope is complete. Commands are retained for reproducibility, not instructions to rerun saved batches. Open calibration questions do not make the completed audit unfinished.
- **[Paused](paused/development_validation/README.md):** broader validation planning with execution explicitly deferred.
- **Abandoned:** no experiment is assigned this label. Failure cases inside a completed experiment remain evidence rather than abandoned work.

Experiment-specific protocols, reports and commands live with their code. General installation, architecture, configuration, physical contracts, workflow, testing and acceptance documentation remain in [docs](../docs/README.md). Central historical provenance remains in [evidence](../notes/evidence.md).

## Completed work

| Folder | Completed scope / report |
| --- | --- |
| [adapter_validation](completed/adapter_validation/README.md) | GNSS adapter boundary checks. |
| [calibration_readiness](completed/calibration_readiness/README.md) | Bounded calibration-source and convention audit; physical gates remain open. |
| [correctness_audit](completed/correctness_audit/README.md) | A1–A4 declared-model correctness checks. |
| [dataset_feasibility](completed/dataset_feasibility/README.md) | Bounded GSDC feasibility assessment. |
| [doppler_fusion](completed/doppler_fusion/README.md) | Frozen optional Doppler correction. |
| [doppler_initialization](completed/doppler_initialization/README.md) | Frozen inventory and isolated velocity diagnostics. |
| [feasibility](completed/feasibility/README.md) | Dependency, external-reference and synthetic feasibility checks. |
| [fusion_contribution](completed/fusion_contribution/README.md) | Saved fusion-system comparison and cross-experiment investigation overview. |
| [galileo_fusion](completed/galileo_fusion/README.md) | Frozen GPS+Galileo comparison. |
| [gnss_discrepancy](completed/gnss_discrepancy/README.md) | GNSS discrepancy investigation. |
| [height_diagnosis](completed/height_diagnosis/README.md) | 0300 sensitivity, Galileo boundary and saved mixed-0480 height diagnostics. |
| [observation_quality](completed/observation_quality/README.md) | Frozen classical weighting/loss comparison. |
| [prepared_fusion](completed/prepared_fusion/README.md) | Prepared synthetic and Medium slicing checks. |
| [provider_validation](completed/provider_validation/README.md) | Pinned provider verification. |
| [reference_comparison](completed/reference_comparison/README.md) | Independent C/Python reference comparison. |
| [repository_review](completed/repository_review/README.md) | Bounded foundation/repository audit. |
| [synthetic_fusion](completed/synthetic_fusion/README.md) | Synthetic fusion mechanics. |
| [vertical_replay](completed/vertical_replay/README.md) | Saved vertical-mode objective replay. |

Additional completed reports are retained in [fusion seed comparison](completed/fusion_seed_comparison/report.md), [Medium GNSS audit](completed/medium_gnss_audit/report.md), [selection impact](completed/selection_impact/report.md) and [staged bootstrap](completed/staged_bootstrap/report.md); their implementation lives in the package's evaluation/workflow modules.

## Migration and provenance

[path-map.json](path-map.json) maps every moved tracked file from its old location to its new one. Update current commands and imports using this map. Historical paths, commands, revisions and hashes in `notes/evidence.json`, frozen configuration/manifest JSON and saved results are intentionally unchanged. Resolve their historical paths through this map when browsing current source; use the recorded revision to reproduce historical code exactly.

No raw data or generated result directory was moved. No executable was deleted. Changes to path-bearing scripts or package helpers change their source hashes; historical source/runner guards may therefore reject current-source replay of an old plan. Preserve those guards: use the recorded revision for historical reproduction or explicitly review a new compatibility bridge before future execution. Do not regenerate completed fits or rewrite frozen hashes to make them pass.
