# Stage C classical code-noise models (check 1, comparison step 2)

> **Historical (22 Oct 2026).** Reproducible record of the classical-model runs; the goGPS config is the G cells' config in sprint 03. Current work: [status](../../docs/status.md).

**Goal:** change only the pseudorange noise model of the frozen D32 graph and measure accuracy (D34 expectations) and uncertainty credibility (D35) against the frozen baseline. **Step:** 2, classical variance models; the `gogps` case is falsification check 1 (D33).

## Cases (declared 22 Oct 2026, before any run)

| Case | Variance factor per admitted code | Source |
| --- | --- | --- |
| `gogps` (check 1) | goGPS: 1 for C/N0 ≥ 50 dB-Hz, else (1/sin² el) · 10^(−(S−50)/20) · ((30/10^(2) − 1)(S−50)/(10−50) + 1) | Herrera et al. 2016, goGPS (GPS Solutions 20); parameters A, a, s0, s1 = 30, 20, 10, 50 as in pyrtklib (arXiv 2409.12996); used as the classical model in CredibleDFGO |
| `elevation` | 1/sin² el | elevation term of RTKLIB/goGPS |
| `cn0` | 10^(max(40 − C/N0, 0)/10) | Chen et al. 2023, Remote Sensing 15:2506, Eq. 13 |

- **Scale:** every case multiplies its factors by one constant chosen so the geometric-mean variance over all admitted codes equals the baseline's 100 m² (truth-free). Only the relative weighting between satellites changes, not the overall trust in GNSS against IMU and Doppler.
- **Fixed:** factors are computed once at admission from the seed position (elevation) and the recorded C/N0, then frozen. Missing C/N0 falls back to the elevation factor (counted in `summary.json`). Everything else (receiver, constellations, Doppler, lever arm, IMU noise, seeds, epochs, L2 loss) is the frozen baseline.
- **Smoke check (cloud, 22 Oct):** `gogps` reached optimization: 10,197 codes, no C/N0 fallbacks, scaled sigma 5.1 / 9.2 / 27.9 m (5th / 50th / 95th percentile).
- **Expectations (D34):** `gogps` 9.5–10.5 m horizontal RMSE at the GNSS epochs; a result outside is investigated before it is believed. No range was declared for `elevation` and `cn0`.

## Run (user's machine)

From the repository root, on a clean checkout of `main`:

```sh
experiments/stage_c_classical/run.sh
```

Defaults: raw data in `data/UrbanNav/HK-Medium-Urban-1/raw`, RTKLIB-py at `../RTKLIB-py`, outputs in `results/full_sequence/stage_c_classical/<case>/` (plus `<case>.log`). The three cases run in parallel (`PARALLEL=0` for one at a time, `CASES="gogps"` for one case). Each case runs the full-sequence solve, then `evaluation.credibility --compare` against `results/full_sequence/fused_baseline/d32_baseline`, and `report.py` prints one table. Existing case folders are skipped, never overwritten.
