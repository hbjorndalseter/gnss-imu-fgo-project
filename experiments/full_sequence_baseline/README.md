# Full-sequence tightly coupled baseline (exit criterion 3)

**Goal:** the first tightly coupled GNSS/IMU solution over the whole UrbanNav Medium drive on the ordinary F9P (D28/D30), scored against truth and against our RTKLIB reference on the same epochs. **Step:** 1, baseline (Stage B).

## What runs

`gnss_imu_fgo.full_sequence` builds one batch factor graph at 1 Hz from 95594.005 to 96379.005 s GPS (786 epochs; the first F9P epoch precedes IMU support):

- GPS C1C and Galileo E1 code factors, uniform 10 m sigma, L2 loss; independent receiver clock per epoch and an independent Galileo–GPS offset.
- GPS Doppler factors, 1 m/s sigma, independent clock-rate state per epoch.
- IMU preintegration between every pair of epochs, with bias random walk.
- 656 epochs have F9P data; the 130 epochs of the receiver's documented gap have IMU-only states.
- Seeds (initial values only): GPS WLS position per epoch, interpolated where no fix converged; Xsens AHRS attitude; median-filtered velocity from seed positions; zero bias. The ordinary F9P header has no approximate position, so a 1 km-rounded Hong Kong position starts the first WLS solve; the local frame origin is the first converged fix.
- Truth is read only after optimization. Scoring uses the same `score()` as the RTKLIB reference (nearest truth epoch, no reference-point correction).

```sh
MEDIUM_RAW=/path/to/HK-Medium-Urban-1/raw COMPONENT=/path/to/RTKLIB-py \
RTKLIB_POS=results/full_sequence/rtklib_reference/no_chi2/f9p_all.pos \
  experiments/full_sequence_baseline/run.sh results/full_sequence/fused_baseline/<case>
```

For a sensitivity case, call `python -m gnss_imu_fgo.full_sequence --config experiments/full_sequence_baseline/configs/<case>.yaml ...`.

### Speed

A naive full-sequence solve would take hours: each code factor's numerical Jacobian re-evaluated every satellite's orbit. Two exact caches make it about 5–25 minutes:

1. **Satellite state per (epoch, satellite, raw code)** in the GNSS provider. It does not depend on the receiver position. Verified identical to `main` over all 30,028 records of the F9P file at two receiver positions (same SHA-256).
2. **Each epoch's records per exact antenna position** in the runner. All factors of one epoch share a pose, so they reuse each other's evaluations.

## Results (21 Oct 2026)

Three IMU noise cases, all declared before any outcome was seen. Only the IMU noise differs.

| IMU noise case | Source | Iterations | Covariance | GNSS epochs (656) H RMSE | Gap (130, IMU only) H RMSE | Full sequence (786) H RMSE / mean / max | Full V RMSE |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: |
| placeholder | `config/medium_full_sequence.yaml` (copied from the windowed config) | 19 | ok | 18.27 | 147.84 | 62.40 / 30.42 / 284.3 | 62.98 |
| dataset | UrbanNav `xsens_imu_param.yaml` | 29 | ok | 17.96 | 20.79 | **18.46** / 14.19 / 44.8 | 55.29 |
| manufacturer | Xsens MTi 10-series brochure white noise, dataset bias walk | 6 | failed | 17.18 | 13.24 | **16.59** / 12.49 / 43.1 | 55.28 |

The placeholder accelerometer noise is about 9× the dataset value and 170× the datasheet value; its bias random walk is 10–85× the dataset value. With it, the graph barely trusts the IMU.

### Against RTKLIB on the same 656 epochs (placeholder case shown; fused GNSS-epoch values per case above)

| RTKLIB constellations | RTKLIB H RMSE | Fused (GPS+Galileo) H RMSE |
| --- | ---: | ---: |
| GPS only (624 common epochs) | 36.96 | 18.53 |
| GPS+Galileo (same as the graph) | 26.65 | 18.27 |
| All five | 17.38 | 18.27 |

## Interpretation

1. **Fusion works.** With the same constellations, the graph cuts horizontal RMSE from 26.7 m (WLS) to 18.3 m, and removes WLS spikes (max 51 m vs 152 m).
2. **The IMU noise model decided the gap.** Realistic values bring the 2-minute IMU-only stretch from 148 m to 13–21 m RMSE and the full-sequence RMSE from 62 m to 17–18 m.
3. **At GNSS epochs the error is now set by the GNSS measurements.** Noise choice changes it by about 1 m. The fused height still follows the GNSS height bias (mean Up about +46 m), which is also present in plain WLS.
4. **Criterion 3 is not met yet.** Best full-sequence horizontal RMSE is 16.6 m against the 10 m target. The manufacturer case is marginally better than all-constellation RTKLIB on the same epochs (17.18 vs 17.38 m); the dataset case is marginally worse (17.96 m).
5. **Next lever: more satellites.** In RTKLIB, adding BeiDou to GPS+Galileo cut horizontal RMSE from 26.7 to 19.6 m. Our graph has no BeiDou yet.

## Limits

- Zero lever arm (required by the Doppler factor); the published front-antenna lever is about 0.9 m.
- IMU noise semantics are unverified for both sources (calibration contract). The manufacturer case's covariance recovery failed (GTSAM reported an indeterminate system); its positions are kept and the failure is recorded.
- The noise cases were compared on the development data with truth. Choosing a default from them is a user decision (D31) and must be justified by provenance, not by which scored best.
- Runs were made in the cloud session on the branch working tree; code changes after the placeholder and dataset runs only affect the covariance-failure path.
