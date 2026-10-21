# Saved 0480 code/Doppler consistency

**Status: completed bounded diagnostic.** [Current status](../../../docs/status.md) assigns subsequent work. No optimizer, raw truth, new trajectory scoring, satellite deletion, weighting or runtime change was involved. All completed fits and prior reports remain unchanged.

## Question and method

Do the changing GPS code patterns found in the [foundations review](README.md) originate in common clock increments, model correction changes or inconsistent stored observables?

Use all 66 originally admitted GPS codes at epochs 480–489 and their frozen Doppler records. Report every endpoint, including missing/shared-support accounting. Compute temporal closure only for satellites admitted with rate data at both adjacent endpoints: 54 satellite-interval links across nine one-second intervals. No gaps are bridged and no observation is newly admitted or removed from a fit.

For satellite `s`, with `z = −(c/f_L1) D1C` in m/s, define:

```text
q_s = P_s(t1) − P_s(t0) − dt [z_s(t0) + z_s(t1)] / 2
Q_s = q_s − q_G07
```

The second difference removes common GPS code-clock increments and common Doppler clock-rate contributions separately; it does not require the two clock states to be coupled. G07 is an existing comparison observation, not assumed fault-free. Raw `Q` uses no receiver trajectory, truth, ephemeris or atmosphere model. Galileo's independent code-clock offsets are untouched; no Galileo rate factors are introduced.

Separately decompose the model closure at the *saved* mixed positions/velocities into geometric/Sagnac quadrature, satellite-clock changes versus clock-rate integration, ionosphere, troposphere and group-delay changes. Verify the identity between raw-minus-model closure and code-residual change minus integrated Doppler residual. All original code and Doppler residuals reproduce before interpretation. This is a diagnostic identity, not a new solve.

## Results

| Interval | Satellite relative to G07 | Raw code−Doppler disagreement (m) | Model contribution (m) | Remaining difference (m) |
| --- | --- | ---: | ---: | ---: |
| 480→481 | G09 | −90.6311 | +0.0891 | −90.7202 |
| 484→485 | G16 | −43.7718 | +0.0951 | −43.8669 |
| 485→486 | G16 | −23.9621 | −0.0319 | −23.9302 |
| 488→489 | G09 | −23.2556 | −0.0079 | −23.2477 |

These are consistency discrepancies, not position errors or measured code-bias estimates. Every satellite/interval remains visible in the JSON. For comparison, G30 relative to G07 is −0.10 m over 480→481, and G21 is +0.12 m. Not all disagreements are large, and the comparison observation is not certified correct.

Across all satellite-relative links:

- Maximum absolute **total model closure is 0.155863 m**. The geometric part alone reaches 0.156420 m before the small other terms are combined.
- Maximum differential satellite-clock closure is 9.55e-9 m, ionosphere change 0.001339 m, and troposphere change 0.002913 m. Group-delay change is zero.
- No selected GPS TOE changes between shared adjacent endpoints. This is a TOE consistency check, not a claim to have independently validated every navigation field.
- An independent fixed-field RINEX reader matches C1C, D1C and S1C for **all 66 admitted records**, including GPS calendar timestamps and the Doppler sign/unit conversion. It shares neither the external decoder nor its signal-column indexing. The input file hash also matches the historical fit.

The initial run and final lint-clean run have identical epoch/interval numeric outputs; both remain preserved. Independent raw checks pass on both. The final bound report is `results/code_doppler_0480/run02/review.json`; raw verification is `results/code_doppler_0480/raw02.json`.

## What this establishes—and what remains open

Large differential disagreement is present in the stored receiver-observable stream and survives independent parsing. A common GPS clock increment cannot explain `Q`. The implemented satellite/atmosphere/group-delay corrections and modeled short-interval motion closure are much smaller than the largest disagreements. This is stronger evidence for an observable-consistency limitation than the earlier reference-based residual comparison, and does not depend on the reference export point.

It does **not** prove that code alone is wrong or Doppler is an error-free standard. Doppler is an endpoint trapezoid approximation to carrier range change, not exact integrated carrier phase. Observable-dependent filtering, different effective timing, tracking disturbance, unmodelled rapid changes and phase/code behavior remain possible. The geometric bound is evaluated on the saved states; it is not a global bound on all possible actual motion. Raw timestamps agree, but hardware/observable latency remains unverified. Multipath/NLOS and a particular receiver defect are not established.

The initial working hypothesis that inconsistent code is over-trusted is strengthened, but acceptance requires understanding which measurement/receiver behavior causes the conflict and defining a defensible treatment. The 10 m uniform code sigma and 1 m/s Doppler sigma remain diagnostic assumptions. Do not turn these reference-development discrepancies into a tuned threshold or reference-selected exclusion.

**Next bounded task:** inspect the existing admitted endpoints' L1C phase availability, loss-of-lock/strength indicators, code/Doppler field continuity and available receiver smoothing/time metadata. Determine whether existing phase supports an independent change check before proposing any correction. Retain every observation and all old results; no fits or new scoring. If receiver metadata is unavailable, state the missing evidence explicitly rather than labeling the cause as proven NLOS.

## Reproduce this diagnostic only

Use fresh output paths. These exact commands ran; hashes and original command arguments are retained in `records.code-doppler-0480` in [evidence](../../../notes/evidence.json).

```sh
.venv/bin/python experiments/active/baseline_foundations/code_doppler.py \
  --fit results/galileo_protocol/fit01 \
  --preflight results/galileo_protocol/preflight-final \
  --component /Users/hjalmarbjorndalseter/Programmering/RTKLIB-py \
  --output results/code_doppler_0480/run02

.venv/bin/python experiments/active/baseline_foundations/verify_raw.py \
  --review results/code_doppler_0480/run02/review.json \
  --expected-review-sha256 REPLACE_WITH_REVIEW_SHA256 \
  --observations /Users/hjalmarbjorndalseter/Programmering/gnss-imu-fgo-project/data/UrbanNav/HK-Medium-Urban-1/raw/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs \
  --output results/code_doppler_0480/raw02.json
```

The diagnostic retains the exact path-only source bridge from the foundations review. Historical plans and source-hash guards are unchanged. Three new independent tests exercise known bias/correction decomposition, arbitrary common-clock cancellation and raw fixed-field signal/time selection. Full validation: **278 tests and Ruff pass**. This changes neither estimator behavior nor scientific acceptance.
