# Experiments

One folder per experiment. Each README states its goal, the comparison-sequence step it serves, the exact command and where its outputs go (`results/full_sequence/<experiment>/`, outside Git). Outcomes are logged in [notes/results.md](../notes/results.md). [Status](../docs/status.md) is the only work queue; next-step text inside a folder is historical.

| Folder | Step | State |
| --- | --- | --- |
| [uncertainty_model_comparison](uncertainty_model_comparison/README.md) | 4–5: uniform / goGPS / VCE × L2 / Cauchy, Medium → Deep | **Complete** (sprint 03, D59). Medium scored (D53, D54); Deep frozen evaluation scored (D57); report figures: `report_figures.py` |
| [vce_feasibility](vce_feasibility/README.md) | 4: VCE derivation, synthetic checks, smoke | Done 5 Nov (Gate 0); [derivation](vce_feasibility/derivation.md) is draft methods text |
| [stage_c_classical](stage_c_classical/README.md), [stage_c_robust](stage_c_robust/README.md) | 2–3: classical weighting, robust losses | Historical (22 Oct) |
| [stage_c_adaptive](https://github.com/hbjorndalseter/gnss-imu-fgo-project/tree/evaluation-frozen/experiments/stage_c_adaptive) (retired from main under D60; at the tag), [stage_c_sandwich](stage_c_sandwich/README.md) | 4: D39 hybrid, D40 probes | Historical, negative or exploratory (4–5 Nov); diagnostic F code at the tag |
| [credibility_thresholds](credibility_thresholds/README.md), [cioaca_comparison](cioaca_comparison/README.md) | Stage C preparation, literature context | Historical (22 Oct) |
| [full_sequence_baseline](full_sequence_baseline/README.md), [rtklib_reference](rtklib_reference/README.md) | 1: frozen D32 baseline, RTKLIB reference | Done (Stage B); the baseline config is used by every cell |

The windowed-era experiments were retired on 21 Oct 2026 ([D29](../docs/decisions.md#d29--oct-21--legacy-cleanup-for-full-sequence-work)); they remain at commit `5be4a71` (tag `legacy-windowed-v1`).
