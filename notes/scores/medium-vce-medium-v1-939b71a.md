# Frozen scores (D53), 655 GNSS epochs with interpolated truth

## Cells (antenna point, horizontal)

| cell | RMSE m | mean | median | p95 | canyon | open | summary-scorer RMSE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| U-L2 | 13.50 | 10.44 | 6.50 | 26.74 | 21.39 | 6.58 | 13.49 |
| U-C | 7.55 | 6.25 | 5.16 | 15.41 | 10.74 | 5.25 | 7.55 |
| G-L2 | 8.67 | 6.94 | 5.08 | 17.83 | 13.07 | 5.18 | 8.67 |
| G-C | 6.48 | 5.42 | 4.58 | 11.73 | 9.29 | 4.43 | 6.48 |
| A-L2 | 5.04 | 4.18 | 3.23 | 9.75 | 6.48 | 4.13 | 5.06 |
| A-C | 4.83 | 4.03 | 3.18 | 9.45 | 6.25 | 3.91 | 4.84 |
| A-L2-norm | 5.91 | 4.82 | 3.75 | 11.20 | 7.96 | 4.53 | 5.91 |
| A-C-norm | 5.98 | 4.81 | 3.65 | 11.44 | 8.15 | 4.50 | 5.98 |
| A-L2-r10 | 5.07 | 4.14 | 3.12 | 9.94 | 6.12 | 4.44 | 5.09 |
| A-C-r10 | 4.85 | 3.97 | 2.96 | 9.87 | 5.64 | 4.40 | 4.87 |
| A-L2-ustart | 5.01 | 4.27 | 3.58 | 8.68 | 6.66 | 3.93 | 5.02 |
| A-C-ustart | 4.79 | 4.13 | 3.62 | 8.55 | 6.17 | 3.91 | 4.80 |
| A-L2-ablate | 5.38 | 4.38 | 3.20 | 10.56 | 6.93 | 4.39 | 5.39 |

## Contrasts (first minus second; horizontal RMSE, antenna point)

| id | family | contrast | Δ m | 95% CI 30 s | 95% CI 60 s | class | cross-check | T2 raw | T2 scaled |
| --- | --- | --- | ---: | --- | --- | --- | --- | --- | --- |
| P1 | primary | A-L2 − G-L2 | -3.63 | [-5.94, -1.86] | [-6.26, -1.88] | better | ok | not_more_credible | not_more_credible |
| P2 | primary | A-C − G-C | -1.66 | [-2.95, -0.56] | [-2.97, -0.61] | better | ok | not_more_credible | not_more_credible |
| P3 | primary | U-C − U-L2 | -5.95 | [-8.22, -3.70] | [-8.69, -2.86] | better | ok | more_credible | more_credible |
| P4 | primary | G-C − G-L2 | -2.19 | [-3.35, -1.28] | [-3.46, -1.15] | better | ok | more_credible | more_credible |
| P5 | primary | A-C − A-L2 | -0.22 | [-0.95, +0.38] | [-0.74, +0.46] | not_resolved | ok | more_credible | undetermined |
| E1 | exploratory | A-L2-norm − G-L2 | -2.77 | [-5.15, -0.91] | [-5.40, -0.94] | better | ok | not_more_credible | not_more_credible |
| E2 | exploratory | A-C-norm − G-C | -0.50 | [-2.22, +0.86] | [-2.33, +0.88] | not_resolved | ok | not_more_credible | not_more_credible |
| E3 | exploratory | A-L2-r10 − G-L2 | -3.61 | [-6.18, -2.09] | [-6.61, -2.02] | better | ok | not_more_credible | not_more_credible |
| E4 | exploratory | A-C-r10 − G-C | -1.63 | [-3.15, -0.87] | [-3.34, -0.89] | better | ok | not_more_credible | not_more_credible |
| S1 | exploratory | A-L2-ustart − G-L2 | -3.66 | [-5.52, -2.13] | [-5.83, -2.04] | better | ok | not_more_credible | not_more_credible |
| S2 | exploratory | A-C-ustart − G-C | -1.69 | [-2.64, -1.00] | [-2.74, -0.92] | better | ok | not_more_credible | not_more_credible |
| S3 | exploratory | A-L2-ustart − A-L2 | -0.03 | [-0.46, +0.57] | [-0.37, +0.59] | not_resolved | ok | not_more_credible | not_more_credible |
| S4 | exploratory | A-C-ustart − A-C | -0.04 | [-0.75, +0.58] | [-0.69, +0.54] | not_resolved | ok | not_more_credible | not_more_credible |
| U1 | exploratory | G-L2 − U-L2 | -4.83 | [-7.16, -2.51] | [-7.35, -1.94] | better | ok | more_credible | not_more_credible |
| U2 | exploratory | G-C − U-C | -1.07 | [-2.02, -0.13] | [-2.02, +0.11] | not_resolved | ok | more_credible | not_more_credible |
| U3 | exploratory | A-L2 − U-L2 | -8.46 | [-11.53, -5.51] | [-12.25, -4.65] | better | ok | not_more_credible | not_more_credible |
| U4 | exploratory | A-C − U-C | -2.73 | [-4.39, -1.25] | [-4.50, -1.01] | better | ok | not_more_credible | not_more_credible |
| D1 | exploratory | A-L2-ablate − G-L2 | -3.29 | [-5.57, -1.60] | [-5.82, -1.60] | better | ok | not_more_credible | not_more_credible |
| D2 | exploratory | A-L2-ablate − A-L2 | +0.34 | [+0.10, +0.60] | [+0.07, +0.65] | worse | ok | more_credible | not_more_credible |

Start reading (D53 G2-5): **robust_to_start**.
Ablation reading (D54): **gain_not_only_dominant_tracks**.
