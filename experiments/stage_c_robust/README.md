# Stage C robust losses (comparison step 3)

> **Historical (22 Oct 2026).** Reproducible record of the robust-loss runs; the Cauchy configs are the U-C/G-C configs in sprint 03. Current work: [status](../../docs/status.md).

**Goal:** add a robust loss on the whitened pseudorange residual, separately from the noise model, and measure accuracy and credibility (D35, D37) against the frozen baseline and the goGPS classical model. **Step:** 3, robust losses as a separate controlled dimension.

## Cases (declared 22 Oct 2026, before any run)

| Case | Code noise model | Loss on the whitened code residual |
| --- | --- | --- |
| `uniform_huber` | uniform 10 m (frozen baseline) | Huber, k = 1.345 |
| `uniform_cauchy` | uniform 10 m | Cauchy, k = 2.3849 |
| `gogps_huber` | goGPS, scaled to the baseline (check 1 model) | Huber, k = 1.345 |
| `gogps_cauchy` | goGPS, scaled to the baseline | Cauchy, k = 2.3849 |

- **Constants:** the standard 95%-efficiency tuning constants for Gaussian data (Huber 1981; Zhang 1997), GTSAM `mEstimator.Huber` / `Cauchy`. Not tuned on this data (Ahmadi et al. 2025 grid-searched a Barron loss instead; we do not tune on the development drive).
- **Everything else** as the frozen D32 graph; Doppler stays L2. Covariances are GTSAM marginals of the reweighted problem at the solution.
- **Expectations (declared, not thresholds; a result outside is investigated):** uniform + Huber close to the baseline (12.5–14.5 m), uniform + Cauchy 10–11.5 m, from Ahmadi et al. 2025 (tightly coupled FGO on UrbanNav: L2 13.79, Huber 14.95, Cauchy 10.66 m). On top of goGPS a smaller extra gain: Cauchy 7.5–8.7 m, Huber 8.0–9.0 m. Robust losses enlarge the ellipses only where residuals are large, so a modest coverage gain is expected and T1 is still expected to fail.
- **Smoke check (cloud, 22 Oct):** `gogps_cauchy` reached the optimization with the Cauchy loss attached to all 10,197 code factors, then stopped.

## Run (user's machine)

```sh
experiments/stage_c_robust/run.sh
```

Same runner, options and safety checks as the [classical cases](../stage_c_classical/README.md) (`CASES`, `PARALLEL=0`, paths). Outputs: `results/full_sequence/stage_c_robust/<case>/`. Four cases in parallel; if the Mac struggles, use `PARALLEL=0`.
