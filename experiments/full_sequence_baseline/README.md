# Full-sequence tightly coupled baseline (Stage B)

**Goal:** the tightly coupled GNSS/IMU solution over the whole UrbanNav Medium drive on the ordinary F9P (D28/D30), scored against truth and against our RTKLIB reference on the same epochs. Its frozen configuration (D32) is the reference for every Stage C/D comparison. **Step:** 1, baseline.

## What runs

`gnss_imu_fgo.full_sequence` with `config/medium_full_sequence.yaml` builds one batch factor graph at 1 Hz from 95594.005 to 96379.005 s GPS (786 epochs; the first F9P epoch precedes IMU support). Model details: [runtime fusion](../../docs/runtime-fusion.md).

- GPS C1C, Galileo E1 and BeiDou B1I code factors, uniform 10 m sigma, L2; independent receiver clock per epoch and independent Galileo–GPS and BeiDou–GPS offsets.
- GPS, Galileo and BeiDou Doppler factors, 1 m/s sigma, one clock-rate state per epoch; antenna velocity through the lever arm.
- IMU preintegration with bias random walk (dataset noise, D31); dataset front-antenna lever arm `[0, 0.86, -0.31]` m.
- 656 epochs have F9P data; the 130 epochs of the receiver's gap have IMU-only states. The gap is a receiver malfunction and is excluded from evaluation (D38); its error is an outage-bridging diagnostic only.
- Seeds (starting values only): GPS WLS position per epoch, interpolated where no fix converged; Xsens AHRS attitude; median-filtered velocity from seed positions; zero bias. The F9P header has no approximate position, so a 1 km-rounded Hong Kong position starts the first WLS; the local origin is the first converged fix.
- Truth is read only after optimization; scoring uses the RTKLIB reference's `score()` (nearest truth epoch, antenna point).

```sh
MEDIUM_RAW=/path/to/HK-Medium-Urban-1/raw COMPONENT=/path/to/RTKLIB-py \
RTKLIB_POS=results/full_sequence/rtklib_reference/no_chi2/f9p_all.pos \
  experiments/full_sequence_baseline/run.sh results/full_sequence/fused_baseline/<case>
```

For a sensitivity case: `python -m gnss_imu_fgo.full_sequence --config experiments/full_sequence_baseline/configs/<case>.yaml ...`. One run takes about 45 minutes on the 2-core cloud machine.

### Speed

A naive full-sequence solve would take hours: each code factor's numerical Jacobian re-evaluated every satellite's orbit. Two exact caches make it about 5–25 minutes:

1. **Satellite state per (epoch, satellite, raw code)** in the GNSS provider. It does not depend on the receiver position. Verified identical to `main` over all 30,028 records of the F9P file at two receiver positions (same SHA-256).
2. **Each epoch's records per exact antenna position** in the runner. All factors of one epoch share a pose, so they reuse each other's evaluations.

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

## Earlier cases (21 Oct 2026, before the freeze)

Horizontal RMSE in metres; each case's details and reading are in the [results log](../../notes/results.md) and the [previous version of this README](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/experiments/full_sequence_baseline/README.md). Configs stay in `configs/` for reproduction.

| Case | Constellations / Doppler | IMU noise | GNSS epochs (656) | Gap (130) | Full (786) |
| --- | --- | --- | ---: | ---: | ---: |
| `placeholder` | GPS+GAL / GPS | windowed-era placeholder | 18.27 | 147.84 | 62.40 |
| `noise_dataset` | GPS+GAL / GPS | dataset | 17.96 | 20.79 | 18.46 |
| `noise_manufacturer` (covariance failed) | GPS+GAL / GPS | manufacturer | 17.18 | 13.24 | 16.59 |
| BeiDou default | GPS+GAL+BDS / GPS | dataset | 14.55 | 23.42 | 16.36 |
| `noise_manufacturer_beidou` (covariance failed) | GPS+GAL+BDS / GPS | manufacturer | 13.86 | 12.55 | 13.65 |

All-constellation RTKLIB on the same 656 epochs: 17.38 m. BeiDou verification against C RTKLIB: [`beidou_check/`](https://github.com/hbjorndalseter/gnss-imu-fgo-project/tree/evaluation-frozen/experiments/full_sequence_baseline/beidou_check) (retired from main under D60; kept at the tag `evaluation-frozen`).

## Limits

- The accelerometer bias estimate (about −0.3 m/s² on x) likely absorbs attitude/mounting error; the IMU-only gap is sensitive to it.
- IMU noise semantics are unverified for both sources ([calibration contract](../../docs/calibration-contract.md#imu-noise-d31)). The manufacturer cases' covariance recovery failed (GTSAM indeterminate system); positions kept, failure recorded.
- Noise cases were compared with truth on development data; the default is a user decision (D31) justified by provenance, not by score.
- Height: mean Up about +38 m, also present in plain WLS.
