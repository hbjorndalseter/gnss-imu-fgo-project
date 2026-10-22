# GNSS measurement boundary

`gnss_imu_fgo.gnss.code_measurement` is the measurement boundary shared by the provider, initializer and factor graph. GNSS primitives come from the pinned external RTKLIB-py checkout, loaded explicitly and not vendored; BeiDou is in-repo (`gnss/beidou.py`). Validation history (adapter comparison with 377 C RTKLIB records, provider validation, selection-impact diagnostic) is kept at [commit 1f25d85](https://github.com/hbjorndalseter/gnss-imu-fgo-project/blob/1f25d855ba8f94f9ff8b505088049c5532f74f73/docs/gnss-adapter.md).

## Contract

- **Inputs.** `GpsCode` (and the Galileo/BeiDou equivalents) carry satellite identity; continuous GPS receive/transmit/TOE seconds (never bare SOW or UTC); raw code in metres; optional C/N0; health; unrotated transmit-time satellite ECEF position; satellite clock and group delay; RINEX accuracy; atmosphere and elevation at the given receiver position; provenance.
- **Receiver position is antenna ECEF**, not IMU position. Receiver clock is in metres. Earth rotation is applied exactly once, here; satellite positions must not include it already.
- **Freshness.** Atmosphere and elevation are recomputed whenever the receiver position changes (provider responsibility); stale corrections are never presented as fresh.
- **Rejections are explicit results**, not silent drops: missing or stale (> 7200 s) ephemeris, unhealthy satellite, unsupported accuracy, missing code or provenance, non-finite values, elevation below the 10° mask. Invalid settings raise errors. The mask and age are diagnostic policies, not tuned thresholds.
- **`CodeResult`** keeps raw and corrected code, geometric range, Earth-rotation, satellite-clock and group-delay corrections, atmosphere, prediction, residual (corrected observation minus prediction), variance, ephemeris age and elevation. "Usable" does not mean line-of-sight or accurate.
- **Variance.** The reference variance reproduces the pinned C RTKLIB convention; a positive `constant_variance_m2` replaces it. Neither is calibrated uncertainty. Per-observation variance models for Stage C are in `gnss/quality.py`.

## Provider, selection and initializer

- `gnss.load.load_gps` / `load_gps_galileo` load the pinned component in a fresh process. `gnss.provider.GpsProvider` selects one ephemeris per observation and refreshes position-dependent terms at the requested antenna position. Satellite orbit/clock state is cached per (epoch, satellite, raw code), verified bit-identical to the uncached path over all 30,028 F9P records.
- **Deterministic selection.** The pinned nearest-TOE selector runs from a zero cursor on a private navigation view, so repeated and out-of-order evaluations give identical results; the original navigation data are unchanged. Code and Doppler share `satellite_state`, so both use the same ephemeris record.
- **Galileo E1:** I/NAV messages with an unambiguous E1/E5b clock source; full nonzero health masks rejected; GPS Klobuchar scaled to E1 as a declared approximation; independent per-epoch Galileo–GPS clock offset.
- **BeiDou B1I:** orbits and clocks match C RTKLIB 2.4.3 `eph2pos` to under 1 µm (tests embed the reference values); code minus c·TGD1, Klobuchar scaled by (fL1/fB1I)², independent per-epoch BeiDou–GPS offset. The F9P tracks no GEO satellites.
- `estimation.initialize.initialize_position` estimates antenna position and clock from a records callback and an approximate seed, with explicit numerical status. It does not initialize velocity, attitude or biases, and does not certify position quality.
