# State frame of the common estimator (17 Nov 2026)

**Status:** owner-decided 17 Nov 2026, recorded retrospectively as [D61](../decisions.md#d61--nov-17--state-frame-recorded-fixed-local-enu). No code or result changes.

## What is being decided

Which frame the graph states (IMU pose, velocity) are expressed in. The code has long used a fixed local east-north-up (ENU) tangent frame, but no decision entry or brief recorded why. This brief records the reasons after the fact, so the report's Method section (Common GNSS/IMU estimator, "States and priors") can state them and the section review can check them.

## Why it comes up

Report writing, 17 Nov: the draft for "States and priors" needed a reason for the frame. A search of `docs/decisions.md`, `docs/decision-briefs/`, `docs/` and `notes/` found none. What is recorded:

- the origin: the first converged GPS-only WLS fix, because the ordinary F9P RINEX header has no approximate position (all zeros) (`experiments/uncertainty_model_comparison/configs/final_l2.yaml`, header comment l. 18–20; code `full_sequence.py` l. 660–664);
- the consequence for the IMU model: "fixed local gravity and a non-rotating local frame omit Earth rate, Coriolis and gravity variation" ([runtime fusion](../runtime-fusion.md), "States and factors").

## Options

- **A. ECEF states.** The satellites are already in ECEF. The direction of gravity then depends on position and the frame rotates with the Earth, so the IMU model needs Earth-rate and Coriolis terms and position-dependent gravity. Errors are not directly horizontal/vertical.
- **B. Fixed local ENU tangent frame (implemented).** Gravity is a constant vector along "up" and the frame is non-rotating, so the IMU model stays simple. Costs: Earth curvature and Earth rotation are neglected.
- **C. Local-level navigation frame with full mechanisation** (Earth rate, transport rate, position-dependent gravity), as in navigation-grade INS. Most complete; most complex.

Changing the frame is ruled out in practice: every frozen result uses B, and no reruns are allowed after D59/D60.

## Recommendation and why (agent reasoning, accepted by the owner for the record)

Keep B, stated with its costs:

1. **Matches the preintegration setup used.** The code builds GTSAM preintegration with `PreintegrationParams.MakeSharedU(gravity)` (`fusion.py` l. 133): constant gravity along +up in a non-rotating frame. Literature support for this (GTSAM preintegration, `forster2016manifold`) still has to be checked before citing.
2. **Interpretable axes.** ENU separates horizontal from vertical error, which is how accuracy is scored, and the reported position covariance is rotated into ENU (`fusion.py` l. 555).
3. **Proportionate.** Option C adds terms that matter for long, wide-area navigation, not for one urban drive of a few kilometres.

## Costs (agent arithmetic, unverified)

- **Earth curvature:** over about 2 km the local vertical tilts by about 2/6371 ≈ 3 × 10⁻⁴ rad, about 0.003 m/s² of gravity error at the far end, small next to the accelerometer bias prior (0.2 m/s²). The "about 2 km" figure comes from the config's frame comment, which is wrong about the origin; check before quoting.
- **Earth rotation:** about 7.29 × 10⁻⁵ rad/s is omitted. While the vehicle turns little, the estimated gyro bias can absorb most of it (untested). Its effect over the 130 s receiver gap is not quantified; it is an open examiner question (study pack E2), and no new experiment is allowed under D59.

## Where it comes from

- Recorded: the origin reason (config comment), the omitted terms (runtime fusion), the preintegration parameters and the covariance rotation (code at `a103d19`).
- Agent reasoning: the three reasons and the cost estimates above. Sources for the report still to be found and read: GTSAM/preintegration literature for reason 1; a GNSS/INS textbook for the frames.
