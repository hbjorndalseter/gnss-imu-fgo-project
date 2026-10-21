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

## Adding BeiDou (21 Oct 2026, D31 default noise)

BeiDou B1I is added with `gnss/beidou.py` (the pinned RTKLIB-py has BeiDou disabled). Verification before use:

- **Orbits and clocks** match C RTKLIB 2.4.3 b34 `eph2pos` to under 1 micrometre and 1e-19 s on 40 states, 28 of them GEO (harness: `eph2pos` linked from the pinned C build, values embedded in `tests/test_beidou.py`).
- **Transmit-time satellite states** match the C RTKLIB `rnx2rtkp` trace on our F9P data within print resolution (1.3 mm, 0.5 ps; trace time printed to 1 microsecond) for 54 states. The F9P tracks no GEO satellites, so all real-data states are IGSO/MEO.
- Code model as RTKLIB single-frequency: code - c*TGD1, GPS Klobuchar scaled to B1I by (fL1/fB1I)^2, separate per-epoch BeiDou-GPS clock offset.

Run: `config/medium_full_sequence.yaml` (now GPS+Galileo+BeiDou, dataset IMU noise) and `configs/noise_manufacturer_beidou.yaml`. 3,786 GPS, 2,475 Galileo and 3,936 BeiDou code factors; no epoch lacked a GPS anchor.

| Constellations | IMU noise | Iterations | Covariance | GNSS epochs (656) H RMSE | Gap (130) H RMSE | Full sequence (786) H RMSE / mean / max | Full V RMSE / mean Up |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: |
| GPS+Galileo | dataset | 29 | ok | 17.96 | 20.79 | 18.46 / 14.19 / 44.8 | 55.29 / +40.7 |
| **GPS+Galileo+BeiDou** | **dataset (default)** | 20 | ok | **14.55** | 23.42 | **16.36** / 12.75 / 46.5 | 48.63 / +37.7 |
| GPS+Galileo+BeiDou | manufacturer | 6 | failed | 13.86 | 12.55 | 13.65 / 10.92 / 29.3 | 48.96 / +40.5 |

All-constellation RTKLIB on the same 656 epochs: 17.38 m. GPS+Galileo+BeiDou RTKLIB on all its epochs: 19.63 m.

**Reading:** BeiDou cuts the GNSS-epoch error by about a fifth (18.0 → 14.6 m) and the fused solution now beats our all-constellation RTKLIB on the same epochs, which meets the second half of criterion 3. The 10 m threshold is still not met. The remaining error sits in the deepest street-canyon stretches and in a large upward height bias, both present in plain WLS too: systematic GNSS measurement errors (multipath/NLOS) rather than a fusion fault.

## Frozen Stage B baseline (D32, 21 Oct 2026)

D32 (option B) adds Galileo/BeiDou Doppler and the dataset's front-antenna lever arm (`ANTENNA_T_IMU` `[0, 0.86, -0.31]` m, UrbanNav `extrinsic.yaml`, direction from issue #89), then freezes `config/medium_full_sequence.yaml` for all Stage C/D comparisons, whatever the result. Two attribution cases were declared before the run: `configs/d32_zero_lever.yaml` and `configs/d32_gps_doppler.yaml`. Run in the cloud session at commit `0bc707c` (clean tree), one at a time.

| Case | Doppler | Lever (m) | Iterations | GNSS epochs (656) H RMSE | Gap (130) H RMSE | Full (786) H RMSE / mean / median | Full V RMSE / mean Up |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Previous default (BeiDou PR) | GPS | 0 | 20 | 14.55 | 23.42 | 16.36 / 12.75 / – | 48.6 / +37.7 |
| d32_gps_doppler | GPS | front | 21 | 14.56 | 23.81 | 16.45 | 48.6 |
| d32_zero_lever | GPS+GAL+BDS | 0 | 33 | 13.49 | 31.46 | 17.76 | 48.6 |
| **Frozen baseline** | **GPS+GAL+BDS** | **front** | 19 | **13.49** | **32.33** | **18.02 / 12.53 / 7.16** | **48.6 / +38.2** |

GNSS-epoch detail for the frozen baseline: mean 10.43, median 6.52, p95 26.74, max 32.0 m. Covariance recovered. 3,786 GPS, 2,475 Galileo and 3,936 BeiDou code factors, and the same number of Doppler factors. Scoring the IMU point instead of the antenna changes the full-sequence RMSE by 0.05 m.

**Doppler check.** Post-fit Doppler residuals are centred for every system (mean GPS −0.005, Galileo +0.034, BeiDou −0.016 m/s; std 1.8, 0.9, 1.1 m/s), so wavelengths and signs are right.

**Criterion 3 (amended by D32).** (a) Paired moving-block bootstrap against all-constellation RTKLIB on the same 656 epochs (`python -m gnss_imu_fgo.evaluation.block_bootstrap trajectory.csv`, 4,000 draws, seed 0): difference −3.89 m, 95% interval [−6.79, −1.06] m with 30 s blocks and [−7.31, −0.40] m with 60 s blocks; fused better in 99.6% / 98.5% of resamples. Fused RMSE interval [9.7, 16.8] / [8.0, 17.4] m. **Met.** (b) 13.49 m against 13.8 m for least-squares tightly coupled FGO on UrbanNav deep urban (Ahmadi et al. 2025). **Met.**

**Attribution.** The Galileo/BeiDou Doppler factors cause both effects: they cut the GNSS-epoch error by about 1 m and raise the gap error by about 8 m. The lever arm changes either by under 1 m.

**Why the gap got worse (simplest explanation, not proven).** The gap is a two-minute IMU-only bridge anchored at both ends (entry and exit errors are about 5 m in all cases); the mid-gap bulge is set by the effective horizontal acceleration error. With both ends fixed, a constant error δa gives a peak deviation of about δa·T²/8 ≈ 2,100 s² × δa, so the 49 m and 72 m peaks correspond to only 0.023 and 0.034 m/s². The estimated x-accelerometer bias at gap entry is −0.25 to −0.32 m/s² in every case, about a 1.5–2° tilt equivalent; it most likely absorbs attitude/mounting error (the AHRS seed differs from the truth attitude by a median of 4°, calibration contract). Small changes to the GNSS constraints shift this estimate enough to move the gap error by several metres. The gap is a single sample and is fragile; it is reported, but GNSS-epoch and paired metrics are the primary Stage C comparison. Not pursued further under D32 (no new diagnosis before Stage C).

## Interpretation (GPS+Galileo runs)

1. **Fusion works.** With the same constellations, the graph cuts horizontal RMSE from 26.7 m (WLS) to 18.3 m, and removes WLS spikes (max 51 m vs 152 m).
2. **The IMU noise model decided the gap.** Realistic values bring the 2-minute IMU-only stretch from 148 m to 13–21 m RMSE and the full-sequence RMSE from 62 m to 17–18 m.
3. **At GNSS epochs the error is now set by the GNSS measurements.** Noise choice changes it by about 1 m. The fused height still follows the GNSS height bias (mean Up about +46 m), which is also present in plain WLS.
4. **Criterion 3 is not met yet.** Best full-sequence horizontal RMSE is 16.6 m against the 10 m target. The manufacturer case is marginally better than all-constellation RTKLIB on the same epochs (17.18 vs 17.38 m); the dataset case is marginally worse (17.96 m).
5. **Next lever: more satellites.** In RTKLIB, adding BeiDou to GPS+Galileo cut horizontal RMSE from 26.7 to 19.6 m. Our graph has no BeiDou yet.

## Limits

- Runs before D32 used a zero lever arm; the frozen baseline uses the dataset's front-antenna vector (±0.1 m per the dataset).
- The accelerometer bias estimate (about −0.3 m/s² on x) likely absorbs attitude/mounting error; the IMU-only gap is sensitive to it.
- IMU noise semantics are unverified for both sources (calibration contract). The manufacturer case's covariance recovery failed (GTSAM reported an indeterminate system); its positions are kept and the failure is recorded.
- The noise cases were compared on the development data with truth. Choosing a default from them is a user decision (D31) and must be justified by provenance, not by which scored best.
- Runs were made in the cloud session on the branch working tree; code changes after the placeholder and dataset runs only affect the covariance-failure path.
