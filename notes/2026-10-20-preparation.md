# Timestamp slicing and explicit seed policy — 20 October 2026

**Verified engineering implementation; broader documentation alignment deferred at user's request.** User requested completing planned points first. Base main `dae94d8` (PR #10 merged), branch `codex/imu-slicing-initialization`. Source hashes and measured outputs are in the [compact summary](2026-10-20-preparation-summary.json). Existing locked Python/GTSAM environment; no raw/dependency/calibration/default/receiver change or author contact.

`io/imu.py` validates finite, strictly increasing unique timestamps, converts recorded GPS week/SOW without using UTC/receipt/AHRS, and slices left-held sample support [t_i,t_i+1). It splits at exact requested boundaries, rejects extrapolation and checks original gaps before clipping. Returned source indices and maximum source gap make clipping auditable. GPS rollover, split-integral conservation, exact boundary ownership, duplicate/order/nonfinite times, missing support and hidden original gaps are tested. This is an explicit discretization policy, not proof of hardware synchronization or latency.

`estimation/prepare.py` requires an approximate antenna position, supplied ENU/body rotation, ENU velocity, accel/gyro bias, seed clock and explicit provenance strings. It requires first GNSS numerical position initialization, converts antenna position to IMU position using the rotated signed lever arm, preintegrates subsequent actual intervals and updates position/clock seeds from GNSS. Later insufficient-satellite cases use inertial prediction and carry only a clock starting guess (no clock temporal prior); rank/exhaustion failures stop. No automatic gravity alignment, GNSS-course heading, zero-bias assumption, AHRS factor or truth access. Requiring supplied initial values is not validation of their real-data provenance/uncertainty. Epoch mismatch and prepared-slice mismatch are rejected.

**Full Medium boundary diagnostic:** original manifest IMU/obs/navigation files were read only. 314194 IMU rows, 786 GNSS epochs; 784 valid edges and one explicit failure at first edge (1305253993.006–1305253994.006 GPS s), because IMU starts at 1305253993.548635. No extrapolation or silent epoch dropping. Valid edges total 314388 clipped pieces; maximum duration error zero. Maximum original gap 0.010217905 s; explicit diagnostic gap policy 0.02 s, not sensor calibration or synchronization acceptance. Input hashes match prior evidence. This did not run real fusion or load truth.

**Synthetic preparation-to-fusion:** off-grid IMU timestamps force boundary splits in the analytic accelerating/outage scenario. GNSS starts from a perturbed antenna seed; attitude/velocity/bias are known synthetic values and disclosed. Full report repeats exactly. Max position error 5.087e-9 m against a predeclared 0.001 m criterion. Outage clock remains null in final graph output; seed fallback is recorded. This is an ideal mechanics test, not real initialization/bias-identification evidence.

**Checks:** 53 pytest tests, Ruff and diff checks pass. Only the existing synthetic experiment was refactored to expose its input builder; its scenario API remains compatible. Reports are ignored local-only `results/prepared_fusion/synthetic.json` and `medium_slicing.json`, with hashes in summary.

Reproduction from repo root:

```sh
uv run python experiments/prepared_fusion/run.py --output results/prepared_fusion/synthetic.json
uv run python experiments/prepared_fusion/check_medium_slicing.py \
 --component /path/to/RTKLIB-py-at-5d8968d85902b94e29e5b221e5f7ba35b22ca8a4 \
 --imu /path/to/xsense_imu_medium_urban1_update.txt \
 --observations /path/to/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs \
 --navigation /path/to/BRDM00DLR_S_20211370000_01D_MN.rnx \
 --max-gap-s .02 --output results/prepared_fusion/medium_slicing.json
uv run pytest
uv run ruff check .
```

Local raw root remains the manifest's `/Users/hjalmarbjorndalseter/Programmering/gnss-imu-fgo-project/data/UrbanNav/HK-Medium-Urban-1/raw/`. Temporary clean component `/private/tmp/gnss-provider-component` is external and pinned; no install/vendor change. Real assumptions still need justification/bounds and a frozen short segment. Planned engineering points are complete; consolidated testing handoff and documentation alignment are the next phase.
