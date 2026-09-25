# Medium Urban GNSS-only reference

This is an **independent check**, not the tightly coupled FGO baseline. It uses the continuous `ublox.f9p.splitter` RINEX observations and the broadcast navigation file already listed in `config/medium_baseline.yaml`. RTKLIB solves each epoch separately with GPS L1 code, a 10° elevation mask, broadcast ionosphere correction, and Saastamoinen troposphere correction. The versioned processing options are in `config/medium_rtklib_gps_single.conf`.

## Reproduce

The reference was run with [official RTKLIB](https://github.com/tomojitakasu/RTKLIB) commit `71db0ffa0d9735697c6adfd06fdf766d0e5ce807` (reported program version 2.4.2), compiled on macOS. Its source required changing `_POSIX_C_SOURCE 199309` to `200809L` in `src/rtkcmn.c` for `strtok_r`, and linking with `-lm` instead of Linux's `-lm -lrt`. This temporary build change is not part of the project. From the repository root, after making the `rnx2rtkp` binary available:

```sh
mkdir -p results/medium_baseline
rnx2rtkp -k config/medium_rtklib_gps_single.conf \
  -o results/medium_baseline/rtklib_gps_single.pos \
  data/UrbanNav/HK-Medium-Urban-1/raw/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs \
  data/UrbanNav/HK-Medium-Urban-1/raw/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx
uv run python -m gnss_imu_fgo.evaluation.rtklib_reference \
  results/medium_baseline/rtklib_gps_single.pos \
  --output results/medium_baseline/rtklib_gps_single_summary.json
```

The evaluator interprets the RTKLIB calendar stamps as **GPS time**, matches them to the ground-truth GPS week and seconds-of-week within 0.5 s, converts ground-truth geodetic coordinates to WGS84 ECEF, and computes horizontal and 3D distances. Ground truth does not enter the position solver.

## Measured result

| Quantity | GPS-only single-point reference |
| --- | ---: |
| Valid positions matched to ground truth | 406 / 787 epochs (51.6%) |
| Median satellites used | 5 |
| Median / 95th percentile horizontal error | 7.31 / 38.02 m |
| Median / 95th percentile 3D error | 17.81 / 136.19 m |
| Maximum horizontal / 3D error | 125.28 / 227.70 m |

The first solution is at GPS time 02:33:24 and the last at 02:46:13. The observation audit found 753 epochs with at least four GPS C1C values; the lower solution count reflects RTKLIB's additional validity and geometry checks. The large vertical tail and gaps mean this solution is a reference and a useful initialization candidate, not a reliable baseline trajectory. Antenna to IMU and SPAN reference-point offsets are not applied, so errors include those offsets. The results should be compared on the same epochs and reference point when the graph is implemented.

A trial with all constellations under the same settings yielded only 235 solutions. It has not been used as the reference; navigation and constellation-specific handling require investigation before multi-GNSS factors are added.

## Next implementation gate

Implement GPS broadcast satellite position and clock prediction, transmit-time iteration, Earth rotation correction, and code pseudorange residuals. Validate predictions against RTKLIB at selected epochs before adding IMU preintegration. Then build a short, continuous factor graph segment with explicit position, velocity, orientation, receiver clock, and IMU bias states. Check it against this independent solution and the ground truth before running the full drive.
