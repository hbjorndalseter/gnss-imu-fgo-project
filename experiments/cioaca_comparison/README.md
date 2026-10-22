# Same-sequence comparison: Cioacă et al. 2026

**Goal:** understand the closest published work on our exact data, check whether it duplicates our research question, and place our frozen baseline next to its numbers on comparable epochs. **Step:** literature context for Stage C (D33 checks 2 and 5); no new estimator run.

## The paper

R.-A. Cioacă, P. Irofti, C. Rusu, G. Caparra, A.-A. Marinache, F. Stoican, *Real-time tightly coupled GNSS and IMU integration via factor graph optimization*, [arXiv:2603.03556](https://arxiv.org/html/2603.03556v1) (2026, submitted to IEEE; ESA NAVISP funding). Code: [codeberg.org/3T-NAFGO/TightlyCoupledLocalizationFGO](https://codeberg.org/3T-NAFGO/TightlyCoupledLocalizationFGO) (no licence stated). Companion loosely coupled paper by the same group: [arXiv:2603.03546](https://arxiv.org/html/2603.03546v1).

| Aspect | Cioacă et al. (TC) | This project (frozen baseline, D32) |
| --- | --- | --- |
| Data | UrbanNav HK-Medium-Urban-1, two loops: 02:33:31 GPST + 336 s, 02:39:13 + 422 s | Same drive, 02:33:14–02:46:19 GPST (786 s); their loops are our seconds 17–352 and 359–780 |
| Receiver, constellations, IMU | Not stated ("raw GNSS measurements", "high-rate IMU") | Ordinary F9P, GPS+Galileo+BeiDou, Xsens at the dataset rate |
| Estimator | GTSAM; batch (SFGO-TC) and real-time iSAM2 fixed-lag (RTFGO-TC, 60 s window) | GTSAM batch over the full drive |
| Factors | Pseudorange, Doppler, IMU preintegration, bias and clock random walks | Same factor types; Doppler for all three systems |
| Measurement noise | Symbolic Σ_PR, Σ_Dopp; values not given; no robust loss; no per-satellite weighting | Uniform 10 m code sigma, 1 m/s Doppler, L2 |
| Lever arm | Not modelled (future work) | Dataset front-antenna lever arm |
| Uncertainty evaluation | None: 2D/3D RMSE, availability A(θ), runtime | None yet; check 3 proposed (D35) |
| Scored epochs | Epochs where both their RTKLIB SPP and their loosely coupled solution are valid, after excluding an unspecified "extremely dense urban canyon" segment; GNSS availability 42.0% / 38.9% | All 656 GNSS epochs (13.49 m); full drive 18.0 m |

Their Table II (RMSE 2D / 3D, m): GNSS-only RTKLIB 8.87 / 30.54 (loop 1) and 8.25 / 12.23 (loop 2); SFGO-TC 4.79 / 21.79 and 4.72 / 9.73; RTFGO-TC 6.44 / 29.60 and 7.16 / 22.88. The reported accuracy uses an infinite marginalization window, so it is not the fixed-lag configuration the paper advertises.

## Does it duplicate our question?

No. It is a real-time engineering paper: one fixed noise model, no weighting comparison, no robust or adaptive per-satellite reliability, no covariance-credibility evaluation. It overlaps with our **baseline** (tightly coupled pseudorange + Doppler + IMU FGO in GTSAM on the same drive), not with Stage C. It should be cited as an independent same-sequence tightly coupled result, and its public code is a possible cross-check of our baseline.

## Our baseline on their loops

`compare.py` scores the frozen baseline (`d32_baseline/trajectory.csv`) per loop under candidate subsets, because their exact subset (their SPP validity plus the excluded segment) cannot be reproduced. Horizontal / 3D RMSE in metres:

| Subset | Loop 1 epochs | Loop 1 fused | Loop 2 epochs | Loop 2 fused |
| --- | ---: | --- | ---: | --- |
| All GNSS epochs | 336 | 14.3 / 66.4 | 292 | 12.5 / 32.0 |
| GNSS epochs outside our canyon stretches (D34) | 253 | 6.7 / 51.5 | 172 | 6.5 / 24.0 |
| Where our strict RTKLIB GPS-only is valid (availability 37.5% / 42.9%, close to their 42.0 / 38.9%) | 126 | 9.2 / 48.2 | 181 | 11.5 / 28.8 |
| Same, outside canyons | 117 | 6.8 / 43.1 | 116 | 5.8 / 22.0 |
| Where our strict RTKLIB all-constellation is valid (28.6% / 19.7%) | 96 | 6.5 / 33.8 | 83 | 4.6 / 21.2 |

**Readings.**

1. **Their 4.7–4.8 m is not comparable to our 13.5 m.** They score only the ~40% of epochs where standard SPP survives its outlier tests, minus the hardest canyon. On subsets of that kind our baseline scores 4.6–9.2 m horizontally, the same range as their batch TC (4.7–4.8 m). The gap to our headline number is mostly which epochs are scored, not the estimator. This should be stated when either number is cited.
2. **Their SPP is not identifiable from our runs.** Our strict GPS-only RTKLIB matches their availability but is far less accurate on its own valid epochs (42 / 33 m against their 8.9 / 8.3 m); our strict all-constellation run matches their accuracy (4.9 / 3.9 m) at about half their availability. Their receiver, constellations and masks are not stated, so the subset stays approximate.
3. **Vertical: a lead, not a finding.** On loop 2 their batch TC reaches 9.7 m 3D, and their RTKLIB 12.2 m. On comparable loop 2 subsets our fused 3D is 21–29 m, consistent with our known +38 m height bias (also in our plain WLS). Their loop 1 (21.8 m 3D) is closer to ours. Because their receiver and processing are unknown, this does not establish that our height bias is avoidable, but it is the first external number that suggests it may be. Worth checking against their code before Stage C conclusions on vertical error (a D32 reopening trigger only if a concrete implementation fault is found).

## Command

From the repository root, with the user's checkout providing results and truth (in the cloud, files staged from it):

```sh
uv run python experiments/cioaca_comparison/compare.py \
  results/full_sequence/fused_baseline/d32_baseline/trajectory.csv \
  data/UrbanNav/HK-Medium-Urban-1/raw/ground_truth/UrbanNav_TST_GT_raw.txt \
  --rtklib strict_gps=results/full_sequence/rtklib_reference/strict/f9p_gps.pos \
           strict_all=results/full_sequence/rtklib_reference/strict/f9p_all.pos \
           nochi2_gps=results/full_sequence/rtklib_reference/no_chi2/f9p_gps.pos \
           nochi2_all=results/full_sequence/rtklib_reference/no_chi2/f9p_all.pos
```

Output: JSON on stdout, saved as `results/full_sequence/cioaca_comparison/d32_baseline.json` in the user's checkout. Run by Claude on 22 Oct 2026 in the cloud session on staged copies; reads only the saved trajectory, RTKLIB solutions and truth.
