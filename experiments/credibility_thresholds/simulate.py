"""How often does a calibrated (or mis-scaled) covariance pass the check 3 coverage bands?

Simulates 656 epochs of 2D Gaussian position error with AR(1) correlation (time
constant tau seconds, as for the frozen baseline's minute-long error correlation),
scores chi-square(2) coverage at 68% and 95% with a predicted sigma equal to
`scale` times the true sigma, and reports the pass rate of each candidate band.
Gaussian errors are a simplification: real urban errors are heavier-tailed.

    python experiments/credibility_thresholds/simulate.py
"""

from __future__ import annotations

import json

import numpy as np

EPOCHS = 656
DRAWS = 4000
Q68, Q95 = 2.2958, 5.9915  # chi-square(2) quantiles
BANDS = {
    "proposed: 0.90<=c95<=0.99 and 0.58<=c68<=0.78": lambda c68, c95: (
        (c95 >= 0.90) & (c95 <= 0.99) & (c68 >= 0.58) & (c68 <= 0.78)
    ),
    "c95-only: 0.85<=c95<=0.99": lambda c68, c95: (c95 >= 0.85) & (c95 <= 0.99),
    "recommended: c95>=0.85 and 0.45<=c68<=0.88": lambda c68, c95: (
        (c95 >= 0.85) & (c68 >= 0.45) & (c68 <= 0.88)
    ),
    "looser: c95>=0.80 and 0.40<=c68<=0.90": lambda c68, c95: (
        (c95 >= 0.80) & (c68 >= 0.40) & (c68 <= 0.90)
    ),
}


def coverages(tau, scale, rng):
    phi = np.exp(-1.0 / tau)
    e = np.empty((DRAWS, EPOCHS, 2))
    e[:, 0] = rng.standard_normal((DRAWS, 2))
    noise = rng.standard_normal((DRAWS, EPOCHS, 2)) * np.sqrt(1 - phi**2)
    for k in range(1, EPOCHS):
        e[:, k] = phi * e[:, k - 1] + noise[:, k]
    nees = (e**2).sum(-1) / scale**2
    return (nees <= Q68).mean(1), (nees <= Q95).mean(1)


def main():
    rng = np.random.default_rng(0)
    report = []
    for tau in (30, 60):
        for scale in (1.0, 0.5, 0.7, 1.5, 2.0):
            c68, c95 = coverages(tau, scale, rng)
            report.append(
                {
                    "tau_s": tau,
                    "predicted_over_true_sigma": scale,
                    "c68_median_ci95": [
                        float(np.median(c68)),
                        *np.percentile(c68, [2.5, 97.5]).tolist(),
                    ],
                    "c95_median_ci95": [
                        float(np.median(c95)),
                        *np.percentile(c95, [2.5, 97.5]).tolist(),
                    ],
                    "pass_rate": {name: float(f(c68, c95).mean()) for name, f in BANDS.items()},
                }
            )
    print(json.dumps({"epochs": EPOCHS, "draws": DRAWS, "seed": 0, "results": report}, indent=2))


if __name__ == "__main__":
    main()
