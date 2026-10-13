# Targeted calibration resolution and proposed policy — 13 October 2026

**Follow-up:** [Parameter recovery](2026-10-13-parameter-findings.md) partially supersedes this search outcome: original-paper calibration method, source conflicts, likely noise-export formulas and manufacturer Q definitions are now documented. Its evidence limits still apply; sensitivity options below are proposals, not calibrated defaults.

**Bounded source review complete; physical/exporter-specific gaps remain open.** This is a proposed way to proceed, not new calibration evidence or authorization to claim a validated baseline. The user's instruction authorizes adapter work and targeted investigation while keeping progress persistent.

Re-read pinned Medium extrinsic/noise sources and public source searches for splitter/lever-arm mapping, noise-density definitions and truth-quality export semantics. No further primary source was found that closes these questions. [Issue #11](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/11) establishes splitter geodetic antenna use; [#89](https://github.com/IPNL-POLYU/UrbanNavDataset/issues/89) clarifies u-blox front/below direction in a Deep Urban question. Neither identifies the Medium splitter's physical antenna with a signed offset. Generic gyro coefficient naming in third-party estimators is not proof of this export's units. No author contact, data-bag download or extra dependency was initiated.

## Clarifications needed, with acceptance evidence

| Question | Evidence needed to close it | Work possible meanwhile |
| --- | --- | --- |
| Which physical antenna feeds Medium splitter and original F9P, and are offsets from IMU origin to antenna phase center in RFU? | Dataset-specific wiring/mounting diagram or acquisition clarification explicitly identifying both filenames and signed vector | GNSS-only adapter/debugging; keep geodetic splitter labelled as such |
| At what point is raw IE/SPAN truth exported, and what is the signed IMU-to-that-point vector? | Export/reference-point settings or authoritative dataset clarification | Uncorrected point-to-point exploratory errors labelled offset-contaminated; no sub-metre accuracy claims |
| Are `_n` coefficients density or sample sigma; what stochastic model/dimensions define `_w`? | Calibration method/sample-rate/PSD convention, not only rad/s and m/s² labels | Synthetic preintegration tests and dimensional conversion interfaces; no calibrated real covariance defaults |
| What are Q=1..4 and the truth's uncertainty per epoch? | Exporter's quality definitions and covariance/error metadata or justified uncertainty bounds | Preserve and stratify all Q values; no invented quality filtering or covariance-credibility acceptance |

## Proposed bounded sensitivity policy

If direct clarification is unavailable, present these assumptions explicitly for user review before real fusion acceptance. Sensitivity analysis can assess consequences; it cannot identify a physical antenna or certify noise units.

- **Receiver choice:** preserve splitter for diagnostic continuity. Propose a continuous original-F9P segment outside its known outage for a low-cost-antenna baseline only after its mounting is identified. Compare receiver setups separately; never switch files midrun to conceal outages. The main receiver has not been changed by this PR.
- **Lever arms:** an exploratory grid could compare no correction and both signs of the published [0,0.86,-0.31] m vector, with ±0.1 m component perturbations. Treat this as a bound on plausible interpretation effects, not calibrated candidate estimates. Do not choose a vector by minimizing held-out truth error. SPAN's 0.14 m vertical offset needs an independently documented sign/reference interpretation, not automatic composition with the separate LiDAR 0.42 m value.
- **IMU noise:** distinguish the hypothesis “coefficient is continuous density” (PSD = coefficient²) from “coefficient is sample sigma” (PSD = coefficient² * actual nominal dt under the assumed discrete white-noise model). At ~400 Hz these differ by roughly 400 in PSD. Bias random-walk assumptions require their own dimensional definition; do not apply that conversion blindly to `_w`. Any trial needs explicit units/model and a fixed calibration segment; moving/vibrating first-five-second variability is not a noise-density estimator.
- **Reference quality:** retain Q categories and report all-epoch coverage plus stratified errors while semantics are unknown. Do not pick a favorable Q mask from held-out method results. Absolute NEES/coverage credibility remains unaccepted without a reference-error model; nominal manufacturer accuracy is not a per-epoch covariance.
- **Initialization:** prefer a separately validated GNSS/acceleration-based initialization with observability checks. Xsens AHRS orientation is not perfect truth; if used provisionally, disclose its dependence on the inertial stream. Any truth-assisted initialization must be labelled diagnostic, restricted to an initial interval and excluded from claims of an independent estimator.

## Stop/go boundary

GO for the small GNSS measurement boundary and independent synthetic tests. NOT READY for a claimed calibrated real GNSS/IMU baseline. Do not expand into new frameworks or force source guesses into runtime values. Next should be explicit calibration-policy/receiver resolution, then provider wiring and a short real-data baseline. If the user has acquisition/author notes, the four precise questions above identify what is useful; otherwise document a justified exploratory policy before running it.
