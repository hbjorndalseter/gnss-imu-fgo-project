# Dataset feasibility: UrbanNav and GSDC

## Recommendation

Retain UrbanNav Medium for the current baseline. Keep GSDC 2023–2024 as a later
smartphone/cross-device candidate. This is a bounded feasibility assessment,
not a migration decision, full-drive benchmark or claim that either dataset is
inherently easier. Current inputs, frozen windows and results are unchanged.

The latest [reference comparison](../reference_comparison/report.md) found agreement in
GNSS mechanics on 60 selected epochs, but many native quality rejections.
Those deliberately selected windows cannot establish whole-drive suitability.
A dataset change would not itself repair initialization or quality handling.
UrbanNav's splitter/geodetic-antenna scope and physical reference uncertainties
remain explicit in the [calibration contract](../../../docs/calibration-contract.md).

## Public GSDC sample actually inspected

The sample is the `2023-09-07-18-59-us-ca/pixel7pro` **unit-test fixture** from
[Stanford gnss_lib_py](https://github.com/Stanford-NavLab/gnss_lib_py/tree/3a5c43cdf9121b68414ec87cd3666b761f0faf8d/data/unit_test/google_decimeter_2023).
It was selected by public availability, before computing any errors. Its three
files and ten reference-source files total 212,489 bytes. No full Kaggle drive
or multi-gigabyte preprocessed archive was acquired.

- Five one-second GNSS epochs spanning four seconds, with 180 observation rows.
- GPS L1/L5, GLONASS and Galileo labels; 11 rows have no signal label. There are
  169 finite positive pseudoranges and satellite-position rows. These are field
  populations, not accepted-measurement counts.
- Five reference rows at the same timestamps. Horizontal accuracy fields are
  populated; vertical accuracy and reference elapsed-realtime fields are empty.
  Presence of a horizontal accuracy field does not supply a full covariance.
- No `device_imu.csv` and no acceleration/gyro logger samples. The logger has
  180 raw GNSS records and one magnetometer record. Fusion feasibility cannot be
  evaluated from this fixture.

The Android schema exposes receiver clock/discontinuity fields, pseudorange
rates, multiple signals and derived satellite/correction/WLS fields. Our current
GPS C1C RINEX reader is not a drop-in reader. Using provided derived fields would
also require documenting which preprocessing/corrections are being trusted.
None of these sample counts estimates full GSDC drive quality or failure rate.

## Published implementation: useful ideas, additional assumptions

Inspected [Suzuki's GSDC source](https://github.com/taroz/gsdc2023/tree/29923f9f370f09ebc00f96d8cca375007a18e7d5),
with exact files/hashes retained locally:

- `run_fgo.m` stages GNSS position/velocity, initial fused attitude, then final
  fusion. This is useful inspiration for our initialization sequence.
- `preprocessing.m` uses baseline WLS fields, handles clock behavior by device,
  repairs/interpolates baseline positions and loads reference-station data.
- `functions/imuprocessing.m` maps elapsed-realtime to GNSS UTC timestamps or
  uses configured offsets, then interpolates accelerometer/gyro streams.
- `parameters.m` supplies mounting/noise/timing assumptions. These are published
  implementation choices, not automatically verified device calibration.
- `functions/add_position_offset.m` applies phone-specific offsets. The fused
  graph also contains TDCP, stop constraints, base-assisted code corrections
  and optional external height information. Its reported performance is not a
  prediction for our standalone pseudorange/IMU graph.

No MATLAB executable was found on PATH in this assessment; the published
estimator was not executed. A full run would need the documented MATLAB/GTSAM
wrappers, MatRTKLIB, complete drive inputs, configuration and reference-station
coverage. Their public availability does not make the current Python pipeline
immediately compatible. No source was executed, vendored, or copied into our
runtime package.

## Reproduce the bounded assessment

```sh
uv run python experiments/completed/dataset_feasibility/fetch.py \
  --output results/dataset_feasibility/new-inputs
uv run python experiments/completed/dataset_feasibility/audit.py \
  --inputs results/dataset_feasibility/new-inputs \
  --output results/dataset_feasibility/new-assessment
```

Fetching needs network access. Both outputs must be fresh; fetch URLs are an
explicit allowlist at pinned revisions and each file is bounded to 2 MB. The
manifest records exact URLs, revisions, sizes and hashes. The auditor verifies
those hashes, records missing data, and does no GNSS conversion, fit, truth-error
scoring, window selection or fusion. `complete` means this limited assessment
completed, not full-drive/fusion readiness. Even an IMU file's presence cannot
establish readiness without actual stream checks.

The reviewed final report is `results/dataset_feasibility/final/review.json`;
initial exploratory output remains in `assessment/`. Download/source snapshots,
command/test logs and exact artifact checksums are retained under
`results/dataset_feasibility/` and `records.gsdc-dataset-feasibility` in
[evidence](../../../notes/evidence.json).

## Next work and migration criterion

Proceed with a truth-independent GNSS position/velocity bootstrap and explicit
quality/coverage accounting on the existing UrbanNav development windows before
another fused comparison. Borrow the staged approach; do not copy smartphone
clock repairs, offsets or tuned thresholds into UrbanNav.

Revisit GSDC if smartphone generalization becomes the main question or a complete
training-drive pilot demonstrates a clearer reproducible baseline. Such a pilot
must verify actual GNSS/IMU overlap, clock handling, mounting/reference points,
reference uncertainty and a truth-independent initialization path. Reserve
separate drives/devices before any performance-based tuning. This small fixture
cannot satisfy that criterion and is not evidence against the full dataset.
