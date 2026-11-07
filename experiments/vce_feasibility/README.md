# VCE feasibility checkpoint

> **Done (5 Nov 2026, sprint 03 Gate 0).** The derivation is the method's reference and draft methods text; the frozen spec is in [the comparison experiment](../uncertainty_model_comparison/README.md). Current work: [status](../../docs/status.md).

**Goal:** the bounded VCE feasibility checkpoint of the [handoff](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/939b71ab1d8c4b7c9f862f8700398ab19bb7d55f/docs/vce-handoff.md) (retired by D55) (sprint 03 Gate 0): source-backed derivation, satellite-component estimability, synthetic verification, sparse cost and a short truth-free smoke of preliminary solve → VCE map → final L2/Cauchy solves, for the uniform and goGPS starts ([D43](../../docs/decisions.md#d43--nov-5--preliminary-start-weights-assessed-not-fixed)). **Derivation, results and verdict: [derivation.md](derivation.md).** Not a comparative experiment: nothing here scores accuracy, and the smoke spec is not frozen.

**Code:** [`estimation/vce.py`](../../src/gnss_imu_fgo/estimation/vce.py) (estimator, pooling, precision), [`estimation/vce_synthetic.py`](../../src/gnss_imu_fgo/estimation/vce_synthetic.py) (generator), `solve_batch(vce_spec=...)` (output-only stage-1 map), and two runner options in `full_sequence`: `--vce SPEC.json` writes `vce_code_variances.json` beside the run; `--max-epochs N` runs only the first N grid epochs and never reads or scores truth (`truth_read: false`). Tests: `tests/test_vce.py`.

## Commands (from the repository root)

```sh
# Synthetic checks: one case per call (each fits a few minutes), then merge.
uv run python experiments/vce_feasibility/synthetic_checks.py results/full_sequence/vce_feasibility/synthetic all
uv run python experiments/vce_feasibility/synthetic_checks.py results/full_sequence/vce_feasibility/synthetic merge

# Truth-free Medium smoke, first 120 epochs: both starts, stage 1 + A-L2 + A-C, and U-C/G-C references.
experiments/vce_feasibility/smoke.sh
uv run python experiments/vce_feasibility/compare_smoke.py results/full_sequence/vce_feasibility/smoke_N120

# One relinearization (diagnostic, section 5 of derivation.md): VCE again at each A-L2 solution.
for s in uniform gogps; do
  uv run python -m gnss_imu_fgo.full_sequence --config experiments/vce_feasibility/configs/final_l2.yaml \
    --raw data/UrbanNav/HK-Medium-Urban-1/raw --component ../RTKLIB-py --max-epochs 120 \
    --code-variances results/full_sequence/vce_feasibility/smoke_N120/${s}_stage1/vce_code_variances.json \
    --case relin_$s --vce experiments/vce_feasibility/configs/vce_smoke.json \
    --output results/full_sequence/vce_feasibility/smoke_N120_relinearized/${s}_relin
done
```

Configs in `configs/` are verbatim copies of the frozen D32 / Stage C configs (`prelim_uniform` = `config/medium_full_sequence.yaml`, `prelim_gogps` = stage C `gogps`, `final_cauchy` from stage C `uniform_cauchy`) with only the header and the `assumptions.code` text changed for the map cases. `vce_smoke.json` is labelled SMOKE ONLY: its block length, redundancy threshold, floor and ceiling are unresolved choices.

## Outputs

`results/full_sequence/vce_feasibility/`: `synthetic/` (one JSON per case and the merged `synthetic.json`), `smoke_N120/` (eight runs and `compare.json`), `smoke_N120_relinearized/`. Runs of 5 Nov 2026 were made by the agent with the user's authorization for the smoke, on this branch's working tree on top of `7673bb4` (runtime sources unchanged in the commit). Results log: [notes/results.md](../../notes/results.md).

## Not done here

No full-sequence VCE run, no accuracy or credibility scoring, no Deep inputs. The design questions of derivation.md section 9 were decided on 5 Nov (D44, D46–D48; [brief](../../docs/decision-briefs/2026-11-05-vce-design.md)); the remaining numbers were decided the same day (D49, D50) and the specs are frozen in [uncertainty_model_comparison](../uncertainty_model_comparison/README.md), which also holds the Medium runner.
