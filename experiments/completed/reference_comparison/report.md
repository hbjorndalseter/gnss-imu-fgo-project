# Reference comparison before another fused baseline

The user authorized complete agent-run testing for this investigation, with all
outputs retained. This command implements a bounded comparison on the original
six development windows. It does not fork a project, replace our estimator,
change runtime seeds, select new windows, or score reserved data.

## Research sources and choices

- [GVINS factor](https://github.com/HKUST-Aerial-Robotics/GVINS/blob/d2cf40b49c6eb0e6ad3caa4f613713983be3fd74/estimator/src/factor/gnss_psr_dopp_factor.cpp): inspect transmit-time correction, pseudorange/TGD and Doppler signs. Our equations agree with its unweighted ECEF observation equations. Its visual information, alignment and weighting are not imported.
- [C RTKLIB point positioning](https://github.com/tomojitakasu/RTKLIB/blob/71db0ffa0d9735697c6adfd06fdf766d0e5ce807/src/pntpos.c): run its decoder, satellite states, code corrections, residuals, native weighted position solve and quality decisions. A separate controlled solve uses its residual/least-squares primitives with equal weights. It is explicitly not native RTKLIB acceptance.
- [GraphGNSSLib](https://github.com/weisongwen/GraphGNSSLib/tree/d861802ce69de420b7d99f4becac44ed85be4c42): its public pseudorange/Doppler workflow supports checking GNSS separately before integration. The whole ROS/Ceres stack is not executed here.
- [GTSAM GNSS/IMU RTK implementation](https://github.com/inuex35/tightly-coupled-gnss-imu-fgo/tree/31d71c0c8f23504d57fb3ab68ea695fe38d7de14): its documented measurement, integrity and recovery stages motivate keeping solution quality separate from optimizer completion. Its base-station/carrier-phase constraints and reported RTK performance are not comparable to our standalone code setup.

Exact downloaded source snapshots, revisions and SHA256 values are retained in
`results/reference_comparison/research/sources.json`. Only the C reference is
compiled; no GPL source is copied into the package. The existing C build helper
uses a disposable build copy and leaves the pinned checkout unchanged.

## Reproduce

Use clean checkouts at RTKLIB-py `5d8968d85902b94e29e5b221e5f7ba35b22ca8a4`
and C RTKLIB `71db0ffa0d9735697c6adfd06fdf766d0e5ce807`, a C compiler and make.
From the repository root:

```sh
uv run python -m gnss_imu_fgo.evaluation.reference_comparison \
  --workflow /absolute/path/to/results/medium_workflow_01 \
  --component /absolute/path/to/RTKLIB-py \
  --rtklib /absolute/path/to/RTKLIB \
  --observations "$MEDIUM_RAW/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs" \
  --navigation "$MEDIUM_RAW/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx" \
  --output results/reference_comparison/new-run
```

Outputs must be fresh and outside protected inputs. The original plan/batch link,
raw hashes, frozen loader/code model, window membership and C/Python epoch times
are checked. Both decoders may read earlier/unselected data to reach selected
epochs; only the 60 development epochs receive measurement/solution comparisons.
Original reports and graphs are never rewritten.

`review.json` retains per-window and overall counts, source/input hashes,
commands, environment, and hash-bound `epochs.json`, `imu.json`,
`rate-oracle.json`, raw C CSVs and executable. Command JSONs, logs and the build
remain in the same directory. All native failures remain visible. `failure.json`
records a failed run. Completion means diagnostic execution, not navigation
quality or baseline acceptance.

## What the comparisons establish

Code measurements use the same RINEX header receiver position and zero receiver
clock. Record satellite states, raw/TGD-corrected code, geometric/Sagnac range,
ionosphere, troposphere and residual differences. Report mask mismatches rather
than silently equating different supports.

Both equal-weight position solves start independently at that header point,
refresh atmosphere/elevation, and use a 1 mm increment stopping tolerance.
Native RTKLIB instead uses its inherited variance model, residual test and GDOP
gate; its result is separately labelled. Default native noise assumptions are a
reference behavior, not an endorsed calibration. Rejected native states are not
scored as accepted solutions. Its residual count includes three absent-system
clock constraints, so `ns=6` in a failure message can still mean three GPS codes.

Standalone Doppler uses the common header position and code mask. The pinned C
`resdop` Earth-rotation term has the opposite sign from GVINS and our derivative
of the code range. Comparing our solver on the C states/drifts isolates that
rate-equation difference; comparing the same rate model on C/Python inputs
isolates upstream-state differences. This is not evidence that one whole stack
is correct or that a numerical velocity is trustworthy. A separate oracle
numerically differentiates exact Earth rotation with implicit travel time for
linearly evolving transmit states; it checks the first-order approximation
without generating observations through our code formula.

The IMU oracle has simultaneous constant yaw rate and body-forward force, a
nonzero initial velocity/yaw and known accelerometer/gyro biases. Compare runtime
preintegration to closed-form position, velocity and attitude at three sample
steps. Errors must decrease with refinement. This tests frame/gravity/bias and
integration mechanics; it does not calibrate actual UrbanNav timing or mounting.

## Reviewed full run

The final committed-source diagnostic (`2ed9a13`) covered all 60 epochs. All measurement masks matched;
322 paired code residuals differed by at most 1.17e-8 m. Both equal-weight
position implementations solved the same 50 epochs, with a maximum position
difference of 0.285 mm. The three-code window remained ten explicit failures.

Native RTKLIB accepted 25 epochs: 23 additional epochs failed its residual test
and two failed GDOP. Its accepted weighted positions differed from our
unweighted positions by up to 4.45 m. This is evidence that weighting and quality
acceptance matter; these tests do not establish which positions are accurate.
Header-position velocities differed by at most 0.091 m/s, largely reproduced
with the same C inputs and differing rate equations. This does not establish
Doppler quality at code-fitted positions.

The 2 s turning/accelerating IMU check reduced position error from 6.67 mm at
10 ms steps to 1.67 mm at 2.5 ms; velocity error fell from 6.62 to 1.66 mm/s.
The exact-rotation rate oracle recovers velocity within 7.61e-8 m/s; applying the
same rate equation to C/Python inputs gives a maximum real-data velocity
difference of 0.000397 m/s. All 168 tests, Ruff and prepared/synthetic graph CLIs
pass. Exact final hashes, rate-oracle results and validation logs are in
`records.research-reference-comparison` in [evidence](../../../notes/evidence.json).

The next baseline change should address initialization and observation-quality
handling explicitly, retaining failures and separating coverage from accuracy.
Do not infer physical calibration or copy RTK gates as calibrated thresholds.
A simple reproducible baseline with declared assumptions remains the immediate
target; a fully calibrated system is a later acceptance level.
