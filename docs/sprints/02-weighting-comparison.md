# Sprint 02: weighting comparison (Stage C)

Comparison-sequence steps 2–4 in the [overview](../project-overview.md#comparison-sequence): classical variance models, robust losses, then adaptive per-satellite reliability. Every method runs on the frozen Stage B baseline ([D32](../decisions.md#d32--oct-21--stage-b-go-no-go-after-three-prs)): same receiver, constellations, factors, lever arm, IMU noise, seeds, epochs and scorer. Only the code-noise model or loss changes.

Not started. Starts when the frozen baseline PR is merged.

## Falsification checks (user-agreed 21 Oct 2026, D33)

The work should meet resistance before it is believed. These checks are designed so that each one can fail, and each failure has a declared consequence. Thresholds marked *to be fixed* must be written here before the corresponding results are computed.

| # | Question | Test | If it fails |
| --- | --- | --- | --- |
| 1 | Is the pipeline credible? | Add classical elevation/C/N0 weighting close to the goGPS model used by GraphGNSSLib, the GNSS-only FGO behind the published ~8 m RMSE ([Hsu et al. 2023](https://navi.ion.org/content/navi/70/4/navi.602.full.pdf), Table 6; [Wen & Hsu 2021](https://arxiv.org/pdf/2106.01594)). Expect roughly 8–10 m horizontal RMSE on the frozen graph. | Likely implementation fault: the D32 reopening trigger applies and Stage B reopens before any further comparison. |
| 2 | Is our adaptive method competitive on accuracy? | Compare against published adaptive results on UrbanNav, e.g. adaptive Barron loss in tightly coupled FGO, 8.13 m ([Ahmadi et al. 2025](https://arxiv.org/html/2511.23017v1)), and learned GNSS-only weighting, 4.71 m mean ([Qian et al. 2026](https://arxiv.org/html/2605.06100v2)), stating metric and epoch differences. | Accuracy is not a headline claim; report it as comparable or worse. The contribution must rest on checks 3–4. |
| 3 | Is our uncertainty more credible? | Covariance consistency against truth for baseline, classical, robust and adaptive models. Metric(s), reference-uncertainty treatment and pass thresholds: *to be fixed before any Stage C result* (candidates: NEES, coverage of 1/2/3-sigma regions, Gaussian NLL, energy score as in CredibleDFGO). | The core claim fails; report it as a negative result. |
| 4 | Does it hold in an unseen environment? | Tune on Medium only; evaluate on HK-Deep without retuning (Stage D). | Generalisation fails; results are limited to the development scene. |
| 5 | Has it already been done? | Bounded literature check for tightly coupled GNSS/INS with per-satellite adaptive weighting **and** uncertainty-credibility evaluation, before the adaptive method is designed. Record the search strings, databases and closest papers in [notes/results.md](../../notes/results.md). | The gap is closed; reframe the question with the user before continuing. |

**Excluded framing.** "Per-satellite weighting improves accuracy over our own unweighted baseline" is not reported as a contribution: it is established in the literature. The research gap is the combination stated in the user's Notion working research question: satellite-level reliability in tightly coupled GNSS/IMU with statistically credible uncertainty across environments/receivers.

## Order of work

1. Check 5 (literature) and fixing check 3's metric and thresholds; neither needs new runs.
2. Check 1: classical models on the frozen baseline.
3. Robust losses as a separate dimension.
4. Adaptive reliability (design informed by check 5), then checks 2 and 3.
5. Check 4 belongs to Stage D.

Every result is reported with a moving-block bootstrap interval and a paired comparison on identical epochs (D32 condition 3).
