# Audit saved Medium GNSS and initialization

The multi-interval batch completed ten jobs and retained two initialization failures in the three-satellite weak-reception window. Successful runs show substantial differences between intervals; manufacturer white-noise changes barely alter position discrepancies. This follow-up inspects saved development windows without rerunning fusion or changing any settings.

## Local command

The existing `medium_gnss_audit_01` is already completed and reviewed; **do not rerun it**. The command below applies to newly produced, source-compatible runs with original artifact manifests. The old run remains historical evidence under its original revision; current source guards also reject silently mixing the repaired model with it.

From the repository root, with the existing raw/component variables:

```sh
uv run python -m gnss_imu_fgo.evaluation.batch_audit \
  --workflow results/medium_workflow_01 \
  --raw "$MEDIUM_RAW" --component "$COMPONENT" \
  --output results/medium_gnss_audit_01
```

Use a fresh output directory outside the original workflow, raw data, component and synced sources. The script verifies the frozen plan/batch link, raw hashes, saved job-summary/config/source/index provenance and compatibility of the current GNSS/reference/helper code. A changed model is refused rather than silently compared. For new completed cases, graph/preparation hashes must match `artifact_sha256` already bound in the original job summary. Graphs must retain `code_admission_schema: 1` and per-epoch admission. Legacy unbound artifacts are refused for a new complete replay; they are never retroactively pinned.

The script reuses the frozen development windows only. It does not select new intervals, score reserved windows, run an optimizer, fit a new position, adjust clocks in the saved graph, tune parameters or exclude satellites. Original failed/pending jobs remain visible separately from audit success. The original diagnostic configuration is audited; manufacturer job outcomes are retained and their saved provenance checked, but their trajectories are not independently audited by this command.

## What it checks

- **Reference-point residuals and corrections:** evaluate the existing GPS C1C model at the interpolated raw reference position. Retain satellite states, transmit/toe times, health, clock/group-delay seconds, correction terms, ephemeris age, elevation and CN0. Remove one equal-weight common receiver clock per epoch to show differential residuals. At a supplied position this requires at least one usable code; it does not make three satellites sufficient for runtime position/clock initialization. Clock centering couples satellite residuals and cannot independently identify the faulty satellite.
- **Geometry:** report rank of the position/clock design, unweighted geometric PDOP/VDOP and condition number. Include the existing first-order Earth-rotation derivative. These geometric diagnostics do not include atmospheric derivative terms and are not validated position covariance. Rank-deficient geometry has no PDOP/VDOP reported; no pseudoinverse is used to manufacture a position solution.
- **Saved fused residual replay:** re-evaluate the existing correction model at each saved antenna position and optimized clock. Compare the original admitted satellite set with the saved residual dictionary and count expected versus actual replays, including legitimate code-free epochs. Differences above 1e-5 m, missing admissions, timestamp/index disagreement or reference gaps mark the audit as failed. Reproduction shows consistency with the current implementation, not independent physical correctness of that implementation.
- **Code/carrier continuity:** retain raw C1C/L1C code, carrier cycles, Doppler, CN0 and LLI. Report adjacent one-second changes in `P - (c/1575.42 MHz)*L` only with available values and clear adjacent LLI flags. Reset comparisons at window boundaries, epoch gaps or flagged tracking. The changes include tracking noise, ionosphere and ambiguity effects; a clear flag does not prove absence of cycle slips. This is neither a multipath detector nor a reason to discard a measurement.
- **Initialization:** compare the saved GNSS-displacement velocity seed with reference-position displacement over the same original five-second interval, in the saved ENU frame. Retain signed vertical position discrepancies for saved fused estimates and converged GNSS initialization. This can expose a seed contaminated by changing GNSS error. The reference comparison is post-run diagnosis only; it never enters runtime initialization. Interval-average displacement is not instantaneous velocity truth, and antenna/export-point differences remain unresolved.

## Review outputs

- **`review.md`**: a small table of original job outcomes, rank-deficient epoch counts, signed vertical discrepancy and vertical velocity-seed mismatch.
- **`review.json`**: compact per-window/satellite statistics, seed/reference displacement comparison, residual replay checks, original failure counts and provenance. Provide this file first for review.
- `epochs.json`: detailed raw channels, correction terms, reference/fused positions and epoch-level diagnostics. Keep locally unless needed to investigate a specific result.
- `failure.json`: a provenance, input or audit-stage error. Per-window failures remain in the review and result in a nonzero exit after the attempted audits.

An audit can succeed for the original three-satellite failure window because it evaluates residuals at a supplied reference point. It does **not** change the original failed job into a successful baseline. Missing reference matches and failed replay checks are counted explicitly. Reference quality/export-point, signed geometry, actual sensor calibration and uncertainty gates remain open.

`--smoke` processes only the first selected window and its first two epochs. It marks the audit incomplete. The original agent smoke and user full-audit results below refer to their tested revision. Repair verification uses synthetic fixtures; no fresh real fusion/batch/audit run is requested.

## Reviewed user results

The user completed `results/medium_gnss_audit_01`: all six development windows were audited, all 60 epochs matched reference, raw inputs were unchanged and 16 reserved windows stayed unscored. Original batch outcomes remain ten completed jobs and two failed three-code initializations. Saved fused residuals replay within 1.87e-9 m; agreement with the runtime implementation does not independently validate the physical correction model.

The five-second GNSS-displacement vertical seeds are -8.111, +117.996, -4.729, -5.893 and -29.763 m/s in windows 0100, 0540, 0080, 0300 and 0480. Corresponding reference displacement averages are +0.008, +0.003, -0.028, +0.005 and -0.007 m/s. This exposes contamination of initialization by changing GNSS position errors; it does not establish the fraction of final error attributable to the seed. Ground truth remains evaluation-only. Differential satellite residuals above 100 m remain in some windows; code/carrier evidence is restricted by missing/flagged observations.

The three-code window has small clock-centered differential residuals but rank-three position/clock geometry. Its failure is insufficient observability, not proof that its surviving signals are poor. More generally, the reception labels cannot be read as confirmed occlusion classes. Physical point and reference uncertainty qualifications remain.

Doppler inventory and isolated velocity diagnostics have since been completed by the user; neither supplies an accepted replacement seed. The foundational repairs now precede any frozen initialization comparison. No replacement initializer has been implemented. The present displacement initializer remains the control; reference velocity and assumed zero velocity are not substitutes. See [status](../../../docs/status.md#planned-steps-for-the-next-conversation) for the compact continuation task and user execution preference.
