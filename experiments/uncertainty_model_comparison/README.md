# Revised uncertainty-model comparison

**Status (7 Nov):** Medium runner for the frozen VCE spec (D44–D52) and the frozen evaluation (`score`, D53). The Medium cells are scored in root `vce-medium-v1-23deeff`, and the D54 ablation is in progress ([results log](../../notes/results.md)). Roots `vce-medium-v1-305a560` and `…-b866a42` are void for the A cells and stay unread. Deep: adapter in [Deep adapter (D56)](#deep-adapter-d56); protocol [`protocol_deep.json`](protocol_deep.json) declared by D56 and frozen by D57 ([brief](../../docs/decision-briefs/2026-11-07-deep-freeze.md)); run flow in [Deep frozen run](#deep-frozen-run-d56-d57). The read-only Deep input audit utility is also here; it does not run positioning. Background: [VCE derivation](../vce_feasibility/derivation.md), [frozen-spec brief](../../docs/decision-briefs/2026-11-05-vce-frozen-spec.md).

Goal: separate satellite variance modelling from robust loss on Medium, then evaluate frozen methods on Deep. Governing protocol: [sprint 03](../../docs/sprints/03-uncertainty-model-comparison.md). Step: comparison sequence 4–5. Current work: [status](../../docs/status.md).

## What is declared

[`protocol_medium.json`](protocol_medium.json) is the declaration the runner executes. It is committed before any comparative run; change it only by an owner decision. It holds:

| Cell | Config | Code variances | Role |
| --- | --- | --- | --- |
| U-L2 | `config/medium_full_sequence.yaml` | uniform 100 m² | primary; reuse candidate `fused_baseline/d32_baseline` |
| U-C | `stage_c_robust/configs/uniform_cauchy.yaml` | uniform | primary; reuse candidate |
| G-L2 | `stage_c_classical/configs/gogps.yaml` | goGPS, geometric mean 100 m² | primary; **is the stage-1 run** |
| G-C | `stage_c_robust/configs/gogps_cauchy.yaml` | goGPS | primary; reuse candidate |
| A-L2, A-C | `configs/final_l2.yaml`, `configs/final_cauchy.yaml` | VCE native, `min_redundancy` 20 | primary |
| A-L2-norm, A-C-norm | same | primary map rescaled to geometric mean 100 m² | diagnostic (D50) |
| A-L2-r10, A-C-r10 | same | VCE native, `min_redundancy` 10 | sensitivity (D48) |
| A-L2-ustart, A-C-ustart | same | converged VCE map from the D49 F uniform start after one relinearization | start sensitivity, Medium only (D53) |
| A-L2-ablate | `configs/final_l2.yaml` | primary map with C27 and G21 set to their goGPS variances | diagnostic, Medium only (D54) |

- **Frozen specs:** [`configs/vce_primary.json`](configs/vce_primary.json) and [`configs/vce_sensitivity_r10.json`](configs/vce_sensitivity_r10.json); the runner refuses to start if their SHA-256 differs from the values in the protocol (D50).
- **Stage 1** is the goGPS + quadratic WLS solve with `--vce primary=… --vce r10=…`. The graph is solved once, linearized once, and both specs are estimated on that one linear system. Each VCE report records the same `linearization_sha256`, and the runner refuses a stage 1 where they differ. Its trajectory is the G-L2 cell.
- **Iteration cap (D52):** 1,000 per pooling pass, from the measured convergence rate of the D51 solver; tolerance unchanged. The A-cell maps are estimated by `reestimate` on the saved stage-1 system into `stage1_vce/`. Solves whose code is unchanged can be carried from an earlier root (`carry`, hash-checked; only the runner may differ on the solve path).
- **Solver (D51):** a Fisher-scoring step larger than the previous scoring step of the pass is replaced by a Förstner step, and the pass continues with Förstner steps; the estimator, fixed point and spec files are unchanged. Stage 1 also saves its linear system (`G-L2/vce_linearization.npz`, about 20 MB, fingerprinted).
- **Solver check (D51), gating the A cells:** on the saved system, the frozen D49 solver and a Förstner-only run are estimated for each spec. A spec passes if:
  - its repaired estimate converged and is estimable (nonsingular component normal matrix);
  - the frozen solver does not converge (reproducing the 6 Nov failure);
  - the repaired map agrees with the Förstner-only map (median |Δ log θ| < 0.01, max < 0.1).

  A cells whose spec fails are reported failed; there is no second repair. `normalize`, `final` and `validate-start` refuse non-converged maps.
- **Normalized map (D50):** the native primary map times one constant c = 100 m² / (geometric mean over all code rows). Not clipped; rows that fall below the native floor are only counted. Labelled a relative-weight diagnostic.
- **Matched settings** are checked automatically when planning. All cell configs must be identical except `code_weighting`, `code_loss` and the `assumptions.code` text, and every Cauchy cell uses the same k = 2.3849 (D49 E). The A-cell configs are the D32/U-C configs with a new header.
- **Reuse check** for U-L2, U-C and G-C. A cell is reused only if all three pass; otherwise it is rerun:
  1. Metadata: optimized; clean tree; current config and input hashes; component pin; gtsam/numpy versions; epoch count; no options used.
  2. Every solve-path commit since the old run is on the reviewed list in the protocol, each with its reason. Commits after the review base, this runner included, are listed and covered only by step 3.
  3. The new G-L2 stage 1 reproduces the old G-L2 graph: same iterations, positions within 1 µm, final cost within 1e-9 relative. A failed identity rejects every reuse. If the uniform-start validation has run, its first solve is the U-L2 graph and is checked the same way.
- **Frozen evaluation (D53), the `score` step:** the only step of this runner that reads truth. It needs the raw truth file and the maintainers' SD export, both hash-checked against the declaration.
  - Every number comes from `evaluation/credibility.py` on the GNSS epochs with interpolated truth (655 on Medium): accuracy at the antenna point, credibility at the IMU point.
  - The primary contrasts P1–P5 and the exploratory ones are declared in the protocol's `scoring` section; the claim class requires both 30 s and 60 s blocks to agree.
  - Each contrast is cross-checked against the `summary.json` scorer within 0.1 m; disagreements are flagged.
  - The start reading compares P1/P2 with S1/S2 (ustart cells).
  - A cell that is missing, not optimized, not from this root or its recorded carry, or not on its verified map is listed as failed and its contrasts as missing; nothing is dropped silently. Smoke roots are refused.
- **Dominant-track ablation (D54), the `ablate` step:** truth-free. It replaces every row of C27 and G21 in the verified primary map with that row's goGPS variance from the hash-checked G-L2 graph, and writes `maps/primary_ablate.json` and its report (rows replaced, weight share before and after). `score` adds D1 (A-L2-ablate − G-L2) and D2 (A-L2-ablate − A-L2) and the ablation reading.
- **Mechanism diagnostics (D54 b):** [`mechanism_diagnostics.py`](mechanism_diagnostics.py) reads only `graph.json` files. Per cell it reports the effective number of satellites (1/Σw²), the top-satellite and C27/G21 weight shares (canyon/open), per-constellation code-residual means and the IMU bias states relative to G-L2.
- **Carry (D53 extension):** every solve and VCE output can be carried from an earlier root. A run made at an earlier commit is accepted only if the source root carried it with that commit recorded, and the solve paths are checked from that commit to HEAD (only the runner and the scoring module may differ).
- **Uniform-start validation (D49 F):** uniform config with `--vce primary`, then one relinearization (final L2 on that map with `--vce primary` again), then |Δ log θ| against the goGPS primary map over all code rows. The support must be exactly equal. Verdict `start_independent` if the median < 0.1 and p95 < 0.32, otherwise `dependence_disclosed`; the owner decides what follows, and the primary method is not changed.

## Run (owner, on the Mac, from the repository root after merging)

Each step refuses to run if HEAD or the protocol file differs from the plan, if the tree is dirty, or if its output exists. Every step is appended to `runs.jsonl` in the root. Final solves score truth after optimization, as every earlier full-sequence run; the VCE maps, the normalization and the start validation never read truth.

**Current flow (D54, continuing from root `vce-medium-v1-23deeff`).** Everything is carried (scores are not); the ablation map is written, A-L2-ablate is solved, then every cell is scored again (the D53 numbers must reproduce exactly) and the mechanism diagnostics are written:

```sh
uv run python -m gnss_imu_fgo.uncertainty_comparison plan --raw data/UrbanNav/HK-Medium-Urban-1/raw --component ../RTKLIB-py --rtklib results/full_sequence/rtklib_reference/no_chi2/f9p_all.pos
uv run python -m gnss_imu_fgo.uncertainty_comparison carry --root ROOT --source results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-23deeff
uv run python -m gnss_imu_fgo.uncertainty_comparison ablate --root ROOT
uv run python -m gnss_imu_fgo.uncertainty_comparison final --root ROOT A-L2-ablate
uv run python -m gnss_imu_fgo.uncertainty_comparison score --root ROOT --truth data/UrbanNav/HK-Medium-Urban-1/raw/ground_truth/UrbanNav_TST_GT_raw.txt --truth-sd results/legacy_windowed/medium_provenance/sources/UrbanNav_TST_GT_raw_with_std.txt
uv run python experiments/uncertainty_model_comparison/mechanism_diagnostics.py ROOT
```

Earlier flows (D52 from `…-b866a42`, D53 from `…-a73e53a`) are kept at [commit 939b71a](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/939b71ab1d8c4b7c9f862f8700398ab19bb7d55f/experiments/uncertainty_model_comparison/README.md); their roots and run logs are listed in the [results log](../../notes/results.md).

**From scratch** (a new dataset or no earlier root), in order: `plan`; `stage1`; `reestimate`; the four `solver-check run` variants (`--variant frozen|forstner` per spec); `solver-check evaluate`; `normalize`; `final` for U-L2, U-C, G-C and the A cells; `validate-start stage1`, `relin`, `compare`; then the cells that need the start validation or the ablation map (`final A-L2-ustart A-C-ustart`, `ablate`, `final A-L2-ablate`); `score`. `--max-epochs N` on `plan` makes the whole chain a truth-free smoke (and `score` refuses it).

## Deep adapter (D56)

Decided in [D56](../../docs/decisions.md#d56--nov-7--the-deep-adapter-and-the-deep-protocol-gate-1) on the [brief](../../docs/decision-briefs/2026-11-07-deep-adapter.md). Truth-blind throughout: no Deep accuracy, coverage or ranking is computed before the freeze, and `full_sequence` refuses a Deep run without `--max-epochs`.

- **Configs:** [`configs/deep/`](configs/deep/) holds HK-Deep copies of the six Medium cell configs (U-L2 `u_l2.yaml`, U-C `u_cauchy.yaml`, G-L2 `gogps_l2.yaml`, G-C `gogps_cauchy.yaml`, A cells `final_l2.yaml`, `final_cauchy.yaml`). They differ from Medium only in `dataset`, the input hashes and the calibration citation (tested).
- **IMU reader check** (Medium, truth-free): converting Medium's `xsense_imu_medium_urban1.csv` must reproduce `xsense_imu_medium_urban1_update.txt` (row count, times within 0.5 µs, values within 5e-11):

  ```sh
  uv run python experiments/uncertainty_model_comparison/check_ros_imu_reader.py data/UrbanNav/HK-Medium-Urban-1/raw/imu/xsense_imu_medium_urban1.csv data/UrbanNav/HK-Medium-Urban-1/raw/imu/xsense_imu_medium_urban1_update.txt
  ```

- **Deep readiness** (never opens the reference file): input hashes, IMU integrity and support, epoch phase changes, records and ephemeris availability per system:

  ```sh
  uv run python experiments/uncertainty_model_comparison/deep_readiness.py --config experiments/uncertainty_model_comparison/configs/deep/gogps_l2.yaml --raw data/UrbanNav/HK-Deep-Urban-1/raw --component ../RTKLIB-py
  ```

- **Full-length truth-free runtime run** (owner): the stage-1 cell over all 1,534 epochs, which never reads truth:

  ```sh
  uv run python -m gnss_imu_fgo.full_sequence --config experiments/uncertainty_model_comparison/configs/deep/gogps_l2.yaml --raw data/UrbanNav/HK-Deep-Urban-1/raw --component ../RTKLIB-py --output results/full_sequence/uncertainty_model_comparison/deep/readiness-<commit7>/G-L2 --max-epochs 1534 --vce primary=experiments/uncertainty_model_comparison/configs/vce_primary.json --vce r10=experiments/uncertainty_model_comparison/configs/vce_sensitivity_r10.json --save-linearization
  ```

- **Medium identity proof (T2).** (1) Solve-input fingerprints of every solve in `vce-medium-v1-939b71a` at main `11167b6` and at the branch, compared run by run (agent-run; G-L2 and the uniform stage 1 were run at `b866a42` with that commit's VCE spec files, passed with `--spec-dir`):

  ```sh
  PYTHONPATH=<checkout>/src uv run python tools/solve_input_fingerprint.py ROOT --repo <checkout> --raw data/UrbanNav/HK-Medium-Urban-1/raw --component ../RTKLIB-py --spec-dir <dir with b866a42 vce_*.json> > fp_<rev>.json
  uv run python tools/solve_input_fingerprint.py --compare fp_11167b6.json fp_<branch>.json
  ```

  (2) End to end (owner): rerun G-L2 with both VCE specs and A-C at the branch commit into a scratch directory and compare with the root:

  ```sh
  R=results/full_sequence/uncertainty_model_comparison/medium/vce-medium-v1-939b71a
  N=results/full_sequence/uncertainty_model_comparison/medium/identity-<commit7>
  C=experiments/uncertainty_model_comparison/configs
  uv run python -m gnss_imu_fgo.full_sequence --config experiments/stage_c_classical/configs/gogps.yaml --raw data/UrbanNav/HK-Medium-Urban-1/raw --component ../RTKLIB-py --rtklib results/full_sequence/rtklib_reference/no_chi2/f9p_all.pos --output $N/G-L2 --vce primary=$C/vce_primary.json --vce r10=$C/vce_sensitivity_r10.json --save-linearization
  uv run python -m gnss_imu_fgo.full_sequence --config $C/final_cauchy.yaml --raw data/UrbanNav/HK-Medium-Urban-1/raw --component ../RTKLIB-py --rtklib results/full_sequence/rtklib_reference/no_chi2/f9p_all.pos --output $N/A-C --code-variances $R/stage1_vce/vce_code_variances_primary.json --case A-C
  uv run python tools/medium_identity_check.py $N/G-L2 $R/G-L2 --maps-reference $R/stage1_vce
  uv run python tools/medium_identity_check.py $N/A-C $R/A-C
  ```

  Expected: both `identity.passed` true and `vce_linearization.npz` equal. The G-L2 maps are compared with the root's `stage1_vce/` maps (the converged re-estimates on the same linearization; the root's own `G-L2/` maps came from the pre-D52 spec). A map SHA difference with a passed identity is reported, not a failure, because the in-run estimate and the re-estimate are separate computations.

## Deep frozen run (D56, D57)

[`protocol_deep.json`](protocol_deep.json) declares the ten D56 cells on [`configs/deep/`](configs/deep/) with the Medium method and scoring unchanged, and the Deep settings (no canyon split, no reference SDs, Q strata as a diagnostic, solver check without the Medium recorded failure). Its `freeze` record says `frozen` (D57, 7 Nov); without that committed record `plan` accepts only `--max-epochs` roots and `full_sequence` refuses any Deep run that would read truth. On `main` with a clean tree, in order:

```sh
P=experiments/uncertainty_model_comparison/protocol_deep.json
uv run python -m gnss_imu_fgo.uncertainty_comparison plan --protocol $P --raw data/UrbanNav/HK-Deep-Urban-1/raw --component ../RTKLIB-py
ROOT=results/full_sequence/uncertainty_model_comparison/deep/vce-deep-v1-<commit7>   # printed by plan
uv run python -m gnss_imu_fgo.uncertainty_comparison stage1 --root $ROOT
uv run python -m gnss_imu_fgo.uncertainty_comparison reestimate --root $ROOT
for s in primary r10; do for v in frozen forstner; do uv run python -m gnss_imu_fgo.uncertainty_comparison solver-check run --root $ROOT --spec $s --variant $v; done; done
uv run python -m gnss_imu_fgo.uncertainty_comparison solver-check evaluate --root $ROOT
uv run python -m gnss_imu_fgo.uncertainty_comparison normalize --root $ROOT
uv run python -m gnss_imu_fgo.uncertainty_comparison final --root $ROOT U-L2 U-C G-C
uv run python -m gnss_imu_fgo.uncertainty_comparison final --root $ROOT
uv run python -m gnss_imu_fgo.uncertainty_comparison score --root $ROOT --truth data/UrbanNav/HK-Deep-Urban-1/raw/ground_truth/UrbanNav_whampoa_raw.txt
```

`final` without cell names runs the A cells; a spec that failed the solver check makes its A cells refuse, and `score` reports them as failed (D51). `score` takes no `--truth-sd` on Deep (R2). The final solves pass `--protocol` themselves. Do not merge anything into `main` while this root has steps to run: every step checks that HEAD is the planned commit.

A 60-epoch truth-free smoke of this whole chain (agent, 7 Nov) is at `results/.../deep/vce-deep-v1-2ac05f2-smoke60/`: every step ran, and the non-smoke `plan` was refused. The solver check failed on that segment (repaired and Förstner-only maps disagreed beyond the bound), so `final A-L2` was refused as D51 prescribes. That is not the Deep verdict.

## Report figures

[`report_figures.py`](report_figures.py) draws the report figures (20 figures, each as PNG and PDF) from the scored Medium root (`vce-medium-v1-939b71a`) and the frozen Deep root (`vce-deep-v1-d19e05d`). It reads `scores/score.json` and the cells' `graph.json`, and takes per-epoch errors from the frozen scorer's loader, so each plotted error is one the score tables summarize. Nothing is fitted. Run it on `main` with a clean tree (its `manifest.json` records the commit and input hashes):

```sh
R=results/full_sequence/uncertainty_model_comparison
uv run python experiments/uncertainty_model_comparison/report_figures.py \
  --medium-root $R/medium/vce-medium-v1-939b71a --medium-truth data/UrbanNav/HK-Medium-Urban-1/raw/ground_truth/UrbanNav_TST_GT_raw.txt \
  --deep-root $R/deep/vce-deep-v1-d19e05d --deep-truth data/UrbanNav/HK-Deep-Urban-1/raw/ground_truth/UrbanNav_whampoa_raw.txt \
  --output results/figures/report-$(git rev-parse --short HEAD)
```

Encoding: colour is the variance family (uniform blue, goGPS orange, VCE-adaptive aqua; the first three slots of the dataviz reference palette, validated for all pairs including colour-vision deficiency); line style or marker fill is the loss (L2 solid or filled, Cauchy dashed or hollow). Draft captions (the evidence is in the [report evidence index](../../docs/report-evidence.md)):

| File | Draft caption |
| --- | --- |
| `fig1_error_cdf` | Horizontal error CDF (antenna point) of the six primary cells on Medium (655 scored epochs) and Deep (1,534). The x-axis is cut at 30 m; on Medium about 1% of the uniform L2 errors lie beyond it. |
| `fig2_contrasts` | Primary contrasts P1–P5 (first cell minus second, horizontal RMSE). Dot: estimate, filled when the interval excludes zero at both block lengths; thick bar: 95% interval with 30 s blocks; thin bar: 60 s blocks. Claim class at right (D53). |
| `fig3_timeseries_medium`, `fig3_timeseries_deep` | Horizontal error over time for goGPS and VCE-adaptive weighting (L2 and Cauchy); lower panel: the largest single-satellite share of the VCE code weight. Medium: the 130 s receiver gap (D38) is shaded and excluded. |
| `fig4_concentration` | Effective number of satellites per epoch (1/Σw² of the normalized code weights) for uniform, goGPS and VCE-adaptive weighting. |
| `fig5_coverage` | 95% coverage of the predicted horizontal covariance at the IMU point (raw and residual-scaled), with the nominal 0.95 and the D35 T1 floor 0.85 (legacy diagnostic). Deep has no reference SDs (D56 R2). |
| `fig6_trajectories_medium`, `fig6_trajectories_deep` | Horizontal trajectories of the six primary cells (antenna point, scored epochs) over the full post-processed SPAN reference, in a local East/North frame at the first reference epoch; panel titles give the frozen horizontal RMSE. At this scale metre-level differences are visible only where errors reach several metres; fig1 and fig3 quantify them. |
| `fig7_{medium,deep}_{cell}` (twelve) | One map per cell and drive: one dot per scored epoch (antenna point) coloured by its horizontal error, darker = larger, joined by a thin grey line, on one fixed 0–20 m scale shared by all twelve maps (clipped above 20 m), over the post-processed SPAN reference; the title gives the frozen RMSE, median and p95. Medium is two laps of the same loop (3.6 km in 786 s), so both laps overlap where errors are small and separate where they are large; no line crosses the excluded receiver gap. |

## Outputs

`results/full_sequence/uncertainty_model_comparison/{medium,deep}/<protocol>-<commit7>[-smokeN][-tag]/` (the protocol's `results_dir`):

- `manifest.json` (written once): commit, hashes, matched-settings result, environment.
- `runs.jsonl`: append-only log of every step.
- One directory per cell, each with the full-sequence `summary.json`, `graph.json` and, for full runs, `trajectory.csv`. `G-L2/` also holds `vce_code_variances_{primary,r10}.json`.
- `maps/primary_normalized.json` and `maps/primary_ablate.json` (D54), each with its report.
- `diagnostics/mechanism.json` (D54 b, truth-free).
- `reuse_check_<UTC>.json`.
- `start_validation/{uniform_stage1,uniform_relin,result.json}`.
- `carry.json` (what was carried, from which commits, with hashes).
- `scores/score.json` (authoritative) and `scores/tables.md` (compact tables), written once by `score`.

The metric hierarchy, contrasts and claim rule are frozen by D53 in the protocol's `scoring` section. Existing D39 hybrids and D40 probes stay in their original folders with their original semantics.

The planning-era implementation contract this runner replaces is kept at [`7f08a3c`](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/7f08a3c2257f3ec1ccd6ee4863a4ec7490f2f90a/experiments/uncertainty_model_comparison/README.md).

Code: [`uncertainty_comparison.py`](../../src/gnss_imu_fgo/uncertainty_comparison.py), [`vce.from_graph_specs`](../../src/gnss_imu_fgo/estimation/vce.py); [`evaluation/comparison_score.py`](../../src/gnss_imu_fgo/evaluation/comparison_score.py); tests: `tests/test_uncertainty_comparison.py`, `tests/test_comparison_score.py`, `tests/test_vce.py`.

## Deep input audit (read-only)

```sh
uv run python experiments/uncertainty_model_comparison/audit_deep_inputs.py data/UrbanNav/HK-Deep-Urban-1 > /tmp/deep-input-audit.json
```

Findings: [readiness](../../docs/deep-input-readiness.md).
