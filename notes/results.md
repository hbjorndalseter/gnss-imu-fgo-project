# Results log (full sequence)

One short entry per meaningful result: date, tested commit, command, inputs, outcome, limits, and output location under `results/full_sequence/`. Newest first.

## 2026-10-21 · Frozen Stage B baseline (D32): criterion 3 met as amended

- **Code:** branch `claude/stage-b-freeze` at `0bc707c`: Galileo/BeiDou Doppler (`collect_multi_rates`), lever-arm antenna velocity in the Doppler factor, dataset front-antenna lever arm, `evaluation/block_bootstrap.py`. 121 tests pass.
- **Command:** `experiments/full_sequence_baseline/run.sh` with the frozen `config/medium_full_sequence.yaml`; attribution cases `configs/d32_zero_lever.yaml` and `configs/d32_gps_doppler.yaml` (declared before the run); `python -m gnss_imu_fgo.evaluation.block_bootstrap trajectory.csv`.
- **Inputs:** as the previous entries; lever arm from UrbanNav `extrinsic.yaml` at revision `e53717a4`.
- **Outcome:** horizontal RMSE at the 656 GNSS epochs 13.49 m (mean 10.4, median 6.5) vs 17.38 m for all-constellation RTKLIB; paired difference −3.89 m, 95% interval [−6.8, −1.1] (30 s blocks) / [−7.3, −0.4] m (60 s); comparable to 13.8 m for published least-squares tightly coupled FGO. Criterion 3 (a) and (b) met. Gap (IMU only) 32.3 m and full sequence 18.0 m, both worse than before (23.4 / 16.4 m); attribution: the Galileo/BeiDou Doppler factors, not the lever arm. Doppler residuals centred for all systems.
- **Limits:** the IMU-only gap is one fragile sample; its error tracks an accelerometer-bias estimate (about −0.3 m/s²) that likely absorbs attitude/mounting error. Vertical RMSE 48.6 m (mean Up +38 m) unchanged. No GLONASS. Runs in the cloud session.
- **Outputs:** `results/full_sequence/fused_baseline/d32_{baseline,zero_lever,gps_doppler}/` in the user's checkout.

## 2026-10-21 · BeiDou added to the full-sequence baseline: beats RTKLIB, 10 m not met

- **Code:** branch `claude/beidou-factors`: `gnss/beidou.py` (in-repo BeiDou B1I, verified against C RTKLIB 2.4.3 b34), BeiDou clock offset in `solve_batch`, `constellations` config option. 114 tests pass.
- **Command:** `experiments/full_sequence_baseline/run.sh` with the default config (GPS+Galileo+BeiDou, dataset IMU noise, D31) and `configs/noise_manufacturer_beidou.yaml`.
- **Inputs:** as the previous entry.
- **Outcome:** horizontal RMSE at the 656 GNSS epochs 14.55 m (was 17.96 m without BeiDou), all-constellation RTKLIB on the same epochs 17.38 m; full sequence 16.36 m (gap 23.4 m). Manufacturer noise sensitivity: 13.86 / 13.65 m. Mean Up error still about +38 m.
- **Limits:** as before; BeiDou Doppler not used; no GLONASS; the F9P tracks no BeiDou GEO satellites.
- **Outputs:** `results/full_sequence/fused_baseline/beidou_default/` and `.../beidou_manufacturer/`.

## 2026-10-21 · Full-sequence tightly coupled baseline (exit criterion 3): not met yet

- **Code:** branch `claude/full-sequence-runner`: `gnss_imu_fgo.full_sequence`, exact provider cache, optional marginals in `solve_batch`. 107 tests pass.
- **Command:** `experiments/full_sequence_baseline/run.sh` (and `configs/noise_*.yaml`), ordinary F9P, GPS+Galileo code, GPS Doppler, IMU, 786 epochs at 1 Hz. Details: [experiment README](../experiments/full_sequence_baseline/README.md).
- **Inputs (SHA-256):** `ublox.f9p.obs` `49712e51…31eb`, nav `5bb4e5ee…e915`, IMU `5c329bca…802d`, truth `9d48bb49…92bf`; RTKLIB comparison `no_chi2/f9p_all.pos`.
- **Outcome:** full-sequence horizontal RMSE 62.4 m with placeholder IMU noise, 18.5 m with the UrbanNav dataset values, 16.6 m with manufacturer white noise. In the 130 s GNSS gap: 148 → 21 → 13 m. At the 656 GNSS epochs: 18.3 / 18.0 / 17.2 m, versus 26.7 m for GPS+Galileo RTKLIB and 17.4 m for all-constellation RTKLIB. Fused height still carries the GNSS bias (mean Up about +46 m).
- **Limits:** zero lever arm; IMU noise semantics unverified; manufacturer case covariance recovery failed (positions kept); noise cases compared with truth on development data, so the default is a user decision (D31).
- **Outputs:** `results/full_sequence/fused_baseline/{placeholder,noise_dataset,noise_manufacturer}/` in the user's checkout.

## 2026-10-21 · RTKLIB single-point reference (exit criterion 2): met

- **Code:** branch `claude/rtklib-all-constellation` (scorer extended with RMSE/mean/STD, vertical and availability; 5 new tests).
- **Command:** `experiments/rtklib_reference/run.sh` with C RTKLIB 2.4.3 b34 (`180043ee`), strict and chi-square-disabled builds. Details and full table: [experiment README](../experiments/rtklib_reference/README.md).
- **Inputs (SHA-256):** nav `5bb4e5ee…e915`, truth `9d48bb49…92bf`, `ublox.f9p.obs` `49712e51…31eb`, `ublox.f9p.splitter.obs` `919e7bbf…a40f`. Binaries: strict `6caae827…233c`, no-chi2 `c935db1a…bb224`.
- **Outcome:** all-constellation WLS on the ordinary F9P, without chi-square rejection, gives availability 83.5%, horizontal RMSE 17.39 m, mean 13.01 m, max 76.4 m. The paper reports 83.61%, 16.67 m, 10.86 m, 75.59 m. GPS-only gives 36.9 m. Mean Up error is +39.6 m even in plain WLS. By constellation (F9P, horizontal RMSE): GPS 36.9, +Galileo 26.7, +BeiDou 19.6, all five 17.4 m.
- **Limits:** no reference-point correction; one elevation mask; run by Claude in the cloud session on files staged from the user's checkout.
- **Outputs:** `results/full_sequence/rtklib_reference/strict/` and `.../no_chi2/` in the user's checkout.
