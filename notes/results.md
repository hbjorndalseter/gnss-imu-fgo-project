# Results log (full sequence)

One short entry per meaningful result: date, tested commit, command, inputs, outcome, limits, and output location under `results/full_sequence/`. Newest first.

## 2026-10-22 · Same-sequence comparison with Cioacă et al. 2026: no duplication; their 4.7 m is a subset score

- **Code:** branch `claude/stage-c-checks-5-3`, `experiments/cioaca_comparison/compare.py` (reads saved outputs only).
- **Command and inputs:** see the [experiment README](../experiments/cioaca_comparison/README.md); frozen `d32_baseline/trajectory.csv`, strict and no-chi2 RTKLIB `f9p_{gps,all}.pos`, raw truth.
- **Outcome:** [Cioacă et al. (arXiv 2603.03556)](https://arxiv.org/html/2603.03556v1) run real-time and batch tightly coupled GTSAM FGO on HK-Medium-Urban-1 with one fixed noise model, no per-satellite weighting and no uncertainty evaluation, so they do not duplicate our question. Their batch TC 2D RMSE (4.79 / 4.72 m per loop) is scored only where their SPP is valid (~40% of epochs) minus a dense-canyon segment; on comparable subsets our frozen baseline scores 4.6–9.2 m, against 12.5–14.3 m on all GNSS epochs of each loop. Their loop 2 3D RMSE (9.7 m) is well below ours on comparable epochs (21–29 m): a lead on the height bias, not a finding.
- **Limits:** their receiver, constellations, masks and excluded segment are not stated; subsets are approximations. Run by Claude in the cloud session on staged copies.
- **Outputs:** `results/full_sequence/cioaca_comparison/d32_baseline.json` in the user's checkout.

## 2026-10-22 · Stage C check 5 (bounded literature check): gap open, but narrow and contested

- **Question (D33 check 5):** has tightly coupled GNSS/INS with per-satellite adaptive weighting **and** an evaluation of uncertainty credibility already been published?
- **How searched:** Claude's web search tool (general web index; hits came from arXiv, IEEE Xplore, MDPI, ScienceDirect, Springer/GPS Solutions, ION/NAVIGATION, PolyU and RWTH repositories). Scopus, Web of Science and IEEE Xplore were not queried directly. 14 queries on 22 Oct 2026: `tightly coupled GNSS/INS factor graph per-satellite adaptive weighting covariance consistency NEES`; `tightly coupled GNSS IMU adaptive pseudorange covariance estimation uncertainty credibility urban UrbanNav 2025`; `arXiv 2026 GNSS/INS factor graph learned satellite weighting calibrated uncertainty negative log-likelihood coverage`; `variational Bayesian adaptive measurement noise GNSS/INS tightly coupled per-satellite consistency urban canyon`; `GNSS/INS factor graph integrity protection level tightly coupled per-satellite weighting urban`; `self-tuning adaptive mixture model factor graph GNSS covariance estimation consistency Pfeifer Protzel`; `"uncertainty" "consistency" learned pseudorange covariance GNSS INS integration smartphone OR low-cost evaluation NEES 2025 2026`; `differentiable factor graph GNSS IMU learned measurement covariance tightly coupled end-to-end`; `GNSS/INS integration predicted covariance calibration "energy score" OR "negative log-likelihood" OR "NEES" urban dataset per-satellite noise`; plus follow-ups on specific papers (Cioacă et al.; Zhang & Hsu 2021; Penggao Yan's publication list). Inclusion test for "already done": all three of (a) tightly coupled GNSS/INS, (b) satellite-level adaptive or learned weighting, (c) a covariance-credibility evaluation (NEES, coverage, NLL, energy score or protection levels against truth).
- **Closest papers (none meets all three):**

  | Paper | (a) TC GNSS/INS | (b) per-satellite adaptive | (c) credibility evaluated |
  | --- | --- | --- | --- |
  | [Qian et al. 2026, CredibleDFGO](https://arxiv.org/html/2605.06100v2) | No, GNSS-only pseudorange FGO | Yes, learned | Yes: EN NLL, energy score, axis-wise 1σ/3σ coverage. States TC GNSS/INS is "a necessary next step" |
  | [Liu, Wang & Abel 2023, GPS Solutions 27](https://link.springer.com/article/10.1007/s10291-023-01447-z) | Yes (extended H∞ filter, not FGO) | C/N0 sigma-ε per satellite, fixed model, not adaptive | Yes: zonotope protection levels, Stanford–ESA integrity diagram |
  | [Ahmadi et al. 2025](https://arxiv.org/html/2511.23017v1) | Yes, FGO, UrbanNav | No: one global Barron shape/scale chosen by grid search | No, accuracy only |
  | [Wang 2025, Robust FGO for TC GNSS/INS](https://ieeexplore.ieee.org/abstract/document/11063666) (user's reading notes) | Yes, FGO | Yes, Mahalanobis-based | No, RMSE and max error only |
  | [Wang & Liu 2026, Information 17(3)](https://www.mdpi.com/2078-2489/17/3/294) | Yes, EKF | Learned R (per-satellite indexing not stated) | No, position error only |
  | [Tanimura & Tsujii 2026, Sensors 26(7)](https://www.mdpi.com/1424-8220/26/7/2264) | Yes, FGO | Yes, NLOS classifier inflates variance | No |
  | [Cioacă et al. 2026 (arXiv 2603.03556)](https://arxiv.org/html/2603.03556v1) | Yes, real-time FGO on HK-Medium-Urban-1 | No | No, RMSE and availability |
  | [Zhang 2025 (arXiv 2503.04933)](https://arxiv.org/html/2503.04933v1) | No, GNSS + lidar | Yes, VB Gaussian mixture per satellite | No, 2D error only |

- **Outcome:** the D33 gap is **open**: no paper found combines (a), (b) and (c). Two qualifications. It is **narrow**: each pair of the three already exists (CredibleDFGO covers b+c, Liu et al. a+c with integrity rather than calibration, Wang 2025 and Tanimura & Tsujii a+b). And it is **contested**: the CredibleDFGO authors announce the TC extension as their next step, so a preprint may appear before 16 December. The contribution should therefore rest on the evaluation (check 3 on the frozen TC graph, check 4 held-out) rather than on being first with a method. Not reframed. The user clarified on 22 Oct 2026 that novelty is not required for the project assignment; the requirement is not to repeat work that has explicitly been published. On that test the planned Stage C does not duplicate any paper found; the nearest overlap is CredibleDFGO's credibility metrics, which we adopt and cite rather than claim.
- **Also found, for check 3 and comparison:** CredibleDFGO reports on TST (the HK-Medium-Urban-1 route, 558 test epochs, GNSS-only) goGPS weighting at 7.73 m mean, NLL 9.90, ES 6.17, and CredibleDFGO at 4.71–5.08 m mean, NLL 3.67–4.40. Covariance is Hessian-inverse, NLL is the 2D EN Gaussian with the ½ and log 2π terms. [Yan et al. (arXiv 2509.03311)](https://arxiv.org/abs/2509.03311) recommend combining NCI, NLL and energy score. Cioacă et al. evaluate two loops of our sequence (loop 1 336 s, loop 2 422 s) with 3D RMSE; their loosely coupled companion paper ([arXiv 2603.03546](https://arxiv.org/html/2603.03546v1)) reports 9.89 m for batch FGO on loop 2. Their tightly coupled numbers were not extracted; worth reading as a same-sequence TC comparison.
- **Limits:** bounded search, one engine, English only; paywalled papers judged from abstract/visible text (Wang & Liu 2026 results section not visible; Zhang & Hsu 2021 GPS Solutions "pseudorange error prediction for adaptive TC GNSS/IMU" not retrieved). Absence of evidence is not proof of absence.
- **Outputs:** this entry; no runs.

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
