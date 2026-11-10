# Frozen scores (D53), 1534 GNSS epochs with interpolated truth

## Cells (antenna point, horizontal)

| cell | RMSE m | mean | median | p95 | canyon | open | summary-scorer RMSE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| U-L2 | 14.14 | 12.68 | 12.59 | 22.75 | – | – | 14.14 |
| U-C | 9.45 | 8.16 | 7.62 | 17.93 | – | – | 9.45 |
| G-L2 | 7.79 | 6.68 | 6.10 | 13.85 | – | – | 7.79 |
| G-C | 7.33 | 6.13 | 5.26 | 14.31 | – | – | 7.33 |
| A-L2 | 8.92 | 6.91 | 4.97 | 17.97 | – | – | 8.92 |
| A-C | 8.09 | 6.20 | 4.30 | 15.95 | – | – | 8.09 |
| A-L2-norm | 8.51 | 6.61 | 4.85 | 18.17 | – | – | 8.51 |
| A-C-norm | 8.21 | 6.32 | 4.43 | 17.87 | – | – | 8.21 |
| A-L2-r10 | 8.49 | 5.90 | 3.63 | 19.16 | – | – | 8.49 |
| A-C-r10 | 8.51 | 5.82 | 3.50 | 19.72 | – | – | 8.51 |

## Contrasts (first minus second; horizontal RMSE, antenna point)

| id | family | contrast | Δ m | 95% CI 30 s | 95% CI 60 s | class | cross-check | T2 raw | T2 scaled |
| --- | --- | --- | ---: | --- | --- | --- | --- | --- | --- |
| P1 | primary | A-L2 − G-L2 | +1.13 | [-0.20, +2.48] | [-0.48, +2.71] | not_resolved | ok | not_more_credible | not_more_credible |
| P2 | primary | A-C − G-C | +0.76 | [-0.54, +2.03] | [-0.81, +2.28] | not_resolved | ok | not_more_credible | not_more_credible |
| P3 | primary | U-C − U-L2 | -4.70 | [-6.12, -3.38] | [-6.38, -3.03] | better | ok | more_credible | more_credible |
| P4 | primary | G-C − G-L2 | -0.45 | [-0.77, -0.20] | [-0.85, -0.16] | better | ok | more_credible | more_credible |
| P5 | primary | A-C − A-L2 | -0.83 | [-1.31, -0.44] | [-1.37, -0.40] | better | ok | more_credible | more_credible |
| E1 | exploratory | A-L2-norm − G-L2 | +0.73 | [-0.76, +2.19] | [-1.14, +2.52] | not_resolved | ok | not_more_credible | not_more_credible |
| E2 | exploratory | A-C-norm − G-C | +0.88 | [-0.60, +2.31] | [-0.97, +2.66] | not_resolved | ok | not_more_credible | not_more_credible |
| E3 | exploratory | A-L2-r10 − G-L2 | +0.70 | [-1.47, +2.80] | [-1.99, +3.39] | not_resolved | ok | not_more_credible | not_more_credible |
| E4 | exploratory | A-C-r10 − G-C | +1.18 | [-0.97, +3.25] | [-1.51, +3.81] | not_resolved | ok | not_more_credible | not_more_credible |
| U1 | exploratory | G-L2 − U-L2 | -6.36 | [-7.84, -5.00] | [-8.10, -4.64] | better | ok | more_credible | not_more_credible |
| U2 | exploratory | G-C − U-C | -2.12 | [-2.77, -1.44] | [-2.96, -1.31] | better | ok | more_credible | not_more_credible |
| U3 | exploratory | A-L2 − U-L2 | -5.23 | [-7.32, -3.21] | [-7.73, -2.69] | better | ok | more_credible | not_more_credible |
| U4 | exploratory | A-C − U-C | -1.36 | [-3.00, +0.34] | [-3.39, +0.67] | not_resolved | ok | not_more_credible | not_more_credible |

