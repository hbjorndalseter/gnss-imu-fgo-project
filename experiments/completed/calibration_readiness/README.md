# Calibration and full-recording readiness audit

**Status: completed bounded work.** Follow [current status](../../../docs/status.md) before running any real-data command.

Read-only evidence collection, not sensor calibration or a production adapter. Uses existing locked dependencies and the pinned upstream/component checkouts. Raw files are hashed before/after. The original calibration files are snapshotted unchanged into ignored output; immutable URLs/hashes remain in the versioned summary.

```sh
uv run python experiments/completed/calibration_readiness/audit.py \
  --raw /path/to/HK-Medium-Urban-1/raw \
  --upstream /path/to/UrbanNavDataset-at-b9d4b9c0e0c2d4ccdb6411e0a36f9955d25483f4 \
  --component /path/to/RTKLIB-py-at-5d8968d85902b94e29e5b221e5f7ba35b22ca8a4 \
  --output results/calibration_readiness/audit.json
uv run pytest
uv run ruff check .
```

Checks all selected GPS code observations for ephemeris availability, health and <=7200 s TOE age at component-estimated transmit time; this is coverage, not independent propagation validation or solution availability. The audit does not require new downloads of large sensor bags or modify source checkouts.

Timing: compare original CSV message-header and receive timestamps with text UTC and GPS pairs, report cadences/gaps/overlap. Compare one-second reference attitude increments with averaged gyro z over the same interval, scanning -1..1 s in 0.05 s steps. This is a descriptive consistency diagnostic, not a time-calibration estimator or correction. Reference is 1 Hz; broad agreement cannot prove zero hardware latency.

Frames: implement the dataset converter's RFU-to-ENU attitude convention, tested on physical north/east/positive-pitch cases. Quaternion interpolation uses Slerp. Compare Xsens AHRS attitude to the reference convention and check gravity direction in the first-five-second low-speed interval. Do not treat AHRS orientation as ground truth or fuse it automatically. Quiet-window statistics include vibration/motion and are not Allan noise density or calibrated bias estimates.

Read [the contract](../../../docs/calibration-contract.md) before using the results. Antenna assignment, SPAN reference-point direction, noise dimensional conventions and truth quality/covariance are intentionally unresolved gates; no executable lever arm/noise default is manufactured from ambiguous metadata.

Choose a fresh output file outside raw data and both checkouts. Source snapshots now use `<output-without-extension>/upstream/`, a new directory, rather than replacing a shared sibling `upstream/` directory. Existing files/directories are preserved.
