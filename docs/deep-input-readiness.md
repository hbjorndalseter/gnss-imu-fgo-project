# Deep Urban inputs: acquisition and readiness

Checked 5 Nov 2026, without candidate solves or position-error scoring. Local root: `data/UrbanNav/HK-Deep-Urban-1`. [Full inventory, hashes and checks](../data/UrbanNav-HK-Deep-Urban-1.manifest.json).

## Acquisition verdict

The owner's downloads contain the ordinary F9P observations, Xsens raw CSV and reference export needed for this study, plus other receivers and a skymask. The initially missing broadcast navigation and two calibration files were downloaded from official sources and added locally without overwriting any input. Core acquisition is now sufficient to begin adapter work; this is not a validated runnable Deep pipeline. No ROS bag, cameras, LiDAR or skymask use is required by the accepted GNSS/IMU scope.

| Input | Verified content | Status |
| --- | --- | --- |
| `raw/gnss/UrbanNav-HK-Deep-Urban-1.ublox.f9p.obs` | RINEX 3.03; 1,534 epochs; GPST 21 May 2021 06:29:06.004–06:54:39.005; GPS C1C/D1C/S1C, Galileo C1C/D1C/S1C, BeiDou C2I/D2I/S2I present in header | Owner download; hashes recorded; pinned GPS/Galileo/BeiDou loader succeeds |
| `raw/imu/xsense_imu_deep_urban1.csv` | 614,782 samples; header-stamp UTC 06:28:44.125611–06:54:21.058732; all GNSS epochs within IMU support after UTC→GPST conversion | Owner download; raw ROS CSV needs deterministic adapter/conversion |
| `raw/ground_truth/UrbanNav_whampoa_raw.txt` | 1,539 rows; week 2158, SOW 455342–456880; existing truth parser succeeds | Owner download; reference point/uncertainty still unresolved |
| `raw/gnss/BRDM00DLR_S_20211410000_01D_MN.rnx` | RINEX 3.04 mixed broadcast navigation; 21 May / day 141; gzip integrity and pinned loader checked | Acquired from BKG; local bytes/hash pinned |
| `raw/calibration/extrinsic.yaml`, `xsens_imu_param.yaml` | Official Deep files pinned to UrbanNav revision `e53717a40c94803cd479a140433f6d803b1a0876` | Acquired; local hashes and URLs recorded |

Hashes identify the local files; no provider checksum was available to independently authenticate the owner's original downloads. Parsing, expected names and time overlap support compatibility, not measurement accuracy.

## Verified problems and remaining work

1. **Current time grid rejects Deep.** The F9P epoch fractional second changes from .004 to .005. Maximum deviation from the first epoch's 1 s phase is 0.001000165939 s in floating point, just beyond the current 0.001 s tolerance. `epoch_grid` raises “GNSS epochs are not on a regular grid” both on directly parsed epochs and on the pinned loader's timestamps. This includes a real 1 ms phase change and floating-point boundary effects. Define faithful actual-epoch handling with a targeted test; do not silently round timestamps or merely widen a tolerance without documenting its consequences.
2. **Medium-specific paths and format.** `full_sequence.py` hardcodes Medium observation/navigation/truth names; `load_xsens` expects a two-header whitespace export, not the downloaded ROS CSV. Parameterize the dataset and add a deterministic CSV reader or derived conversion while preserving the original file. Use `field.header.stamp` rather than `%time` unless source evidence justifies another choice; the two differ by up to 11.24 ms. Validate time conventions and units, not only column names.
3. **Reference quality/point.** The truth export has quality codes 1–5 (counts 525/796/103/87/28); this check does not interpret them as accuracy classes. No per-epoch reference SD file is in the downloads. Establish a sourced reference-quality/point treatment before scoring; do not reuse Medium SDs or quality masks. Deep extrinsics publish antenna translation [0, 0.86, -0.31] m and body-to-SPAN translation [0, 0, 0.14] m, but transform labels alone do not prove the truth export point. Preserve the uncertainty in that interpretation.
4. **Ephemeris availability versus parsing.** The combined observation/navigation loader passed; per-observation usable ephemeris age, constellation support and admission still require a truth-blind readiness report. No WLS/FGO solve was run.
5. **Held-out status.** This audit inspected headers, hashes, timestamps, finite values and reference quality metadata only. It did not compare a candidate trajectory to truth. Repository records inspected did not show a completed Deep comparison, but prior owner/other-agent exposure outside those records remains to be confirmed before calling it untouched held-out data.

IMU checks passed: strictly increasing header timestamps, no gaps above 20 ms, maximum gap 9.376 ms, median interval 2.497 ms, finite quaternion/gyro/acceleration columns, quaternion norms within approximately 7e-13 of one. Reference UTC/GPST fields agree with GPS−UTC = 18 s for this date. These are data-integrity checks, not physical calibration validation.

## Adapter status (7 Nov, D56)

Problems 1 and 2 are addressed on branch `claude/deep-adapter` ([D56](decisions.md#d56--nov-7--the-deep-adapter-and-the-deep-protocol-gate-1)); problem 3 is split into R1 (decided: as Medium) and R2 (reference SDs, open); problem 5 is the exposure record of the Deep protocol PR. Truth-blind measurements at the branch (`deep_readiness.py`, owner's VM; [results log](../notes/results.md)):

- 1,534 epochs, all inside IMU support, no slot without data; one phase change at epoch 640 (0-based 639), +1.000166 ms; states keep the recorded times.
- IMU via `io/ros_imu.py`: 614,782 samples, interval median 2.497 ms, maximum 9.376 ms (none above the 20 ms policy), quaternion norm error ≤ 7e-13.
- Records per epoch (min/median/max): GPS 3/6/9, Galileo 2/4/7, BeiDou 4/8/10; records without satellite state (missing ephemeris or unusable code): GPS 270 of 8,911, Galileo 284 of 5,985, BeiDou 753 of 11,533.
- Truth-free smokes of the G-L2 cell: 40 epochs optimized in 10 s; 150 epochs with both VCE specs converged, after a report-only repair (null instead of NaN for a merged component's start value).

## Reproduce

From the repository root:

```sh
.venv/bin/python experiments/uncertainty_model_comparison/audit_deep_inputs.py data/UrbanNav/HK-Deep-Urban-1 > /tmp/deep-input-audit.json
```

The script reads files and writes JSON only to stdout; it does not modify data or run positioning. The manifest additionally records provider acquisition provenance and the separate pinned-loader check. Do not overwrite the historical manifest with a later run without recording what changed.

## Sources and acquisition guidance

- [Official UrbanNav dataset table](https://github.com/IPNL-POLYU/UrbanNavDataset#urbannav-hk-deep-urban-1): separate GNSS, IMU and ground-truth downloads. The much larger ROS archive is unnecessary for this scope.
- [Official GNSS download](https://www.dropbox.com/sh/7ox7718bzcjqtlf/AABH_Kjm65gHQ09K3antBRdua?dl=0) and [ground-truth export](https://www.dropbox.com/s/ej2mkue2w3r36s2/UrbanNav_whampoa_raw.txt?dl=0), linked by UrbanNav. Dropbox did not expose a complete remote file listing through the web tool; local inventory was checked directly.
- [BKG day-141 mixed navigation](https://igs.bkg.bund.de/root_ftp/IGS/BRDC/2021/141/BRDM00DLR_S_20211410000_01D_MN.rnx.gz): verified archive listing, downloaded and decompressed successfully. Medium's day-137 file is not the correct replacement.
- [Pinned Deep extrinsics](https://github.com/IPNL-POLYU/UrbanNavDataset/blob/e53717a40c94803cd479a140433f6d803b1a0876/UrbanNav-HK-Deep-Urban-1/extrinsic.yaml) and [IMU parameters](https://github.com/IPNL-POLYU/UrbanNavDataset/blob/e53717a40c94803cd479a140433f6d803b1a0876/UrbanNav-HK-Deep-Urban-1/xsens_imu_param.yaml). Units/noise semantics still need the same care as the existing calibration contract.

No further large download is indicated by this audit. Remaining work is data adaptation, source-backed reference interpretation and truth-blind pipeline validation.
