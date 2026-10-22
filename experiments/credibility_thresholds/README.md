# Check 3 coverage bands: simulated pass rates

**Goal:** choose the check 3 calibration band (T1, [sprint 02](../../docs/sprints/02-weighting-comparison.md#credibility-metric-and-thresholds-check-3-accepted-22-oct-2026-d35)) so that a correctly calibrated covariance usually passes and a clearly mis-scaled one usually fails, given only 656 correlated epochs. **Step:** Stage C preparation (D33 check 3, D35). Uses no project data and no truth.

**Command:** `uv run python experiments/credibility_thresholds/simulate.py` (seed 0, 4000 drives of 656 epochs, AR(1) 2D Gaussian errors with 30 s and 60 s time constants). Output: JSON on stdout; the run of 22 Oct 2026 is summarised below.

Pass rate of each band (fraction of simulated drives). "Scale" is predicted sigma / true sigma: 1.0 calibrated, below 1 overconfident, above 1 underconfident.

| Band | Correlation | Scale 1.0 | 0.5 | 0.7 | 1.5 | 2.0 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| First proposal: 0.90 ≤ c95 ≤ 0.99 and 0.58 ≤ c68 ≤ 0.78 | 30 s | 0.68 | 0.00 | 0.01 | 0.00 | 0.00 |
| | 60 s | **0.45** | 0.00 | 0.05 | 0.01 | 0.00 |
| 95% only: 0.85 ≤ c95 ≤ 0.99 | 30 s | 0.89 | 0.00 | 0.14 | 0.03 | 0.00 |
| | 60 s | 0.72 | 0.00 | 0.24 | 0.04 | 0.00 |
| **Recommended: c95 ≥ 0.85 and 0.45 ≤ c68 ≤ 0.88** | 30 s | 0.98 | 0.00 | 0.14 | 0.16 | 0.00 |
| | 60 s | **0.90** | 0.00 | 0.22 | 0.21 | 0.00 |
| Looser: c95 ≥ 0.80 and 0.40 ≤ c68 ≤ 0.90 | 30 s | 1.00 | 0.00 | 0.36 | 0.26 | 0.00 |
| | 60 s | 0.96 | 0.01 | 0.40 | 0.28 | 0.01 |

**Reading.** With minute-long correlation, the first proposal would reject a perfectly calibrated method in about half of all drives: its bands are about one standard error wide. The upper limit c95 ≤ 0.99 is the main culprit, because a calibrated method covers 100% of a correlated 11-minute drive surprisingly often. The recommended band passes a calibrated method in 90–98% of drives, always rejects a factor-2 error in either direction, and rejects a 30–50% mis-scaling about 80% of the time. Finer calibration claims need more data (HK-Deep in check 4). Gaussian errors are a simplification; heavy tails make real coverage noisier.
