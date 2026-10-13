# Decision log

Adopted 13 October 2026 from the user request, current repository and project planning sources. Implementation choices below remain provisional where indicated.

| Decision | Status and reason | Revisit when |
| --- | --- | --- |
| Preserve Python/uv/GTSAM scaffold and existing audit/reference work | Adopted; useful working foundation, no restructuring needed | A reproducible solver/platform failure requires a narrow change |
| UrbanNav Medium first; F9P splitter + Xsens input configuration | Provisional pair supported by prior continuous-coverage audit; mounting and calibration still open | Calibration or synchronization checks fail |
| GPS L1 pseudorange model before IMU fusion | Adopted next gate from GNSS-only reference note | Satellite predictions agree with independent reference |
| Validate tightly coupled baseline before weight experiments | Adopted; isolates implementation errors from methodological effects | Baseline acceptance evidence exists |
| Uniform/elevation/C/N0, robust and adaptive comparisons | Planned; no improvements claimed | Frozen experimental protocol and baseline ready |
| Accuracy and covariance credibility both matter | Adopted evaluation objective; exact statistically valid tests open | Covariance extraction and truth uncertainty understood |
| HK-Deep held-out, GSDC later cross-device validation | Planned; no transfer claims | Medium baseline and compatible data verified |
| ML, new frameworks and sliding windows | Deferred; avoid premature complexity | Classical comparisons or runtime demonstrate need |

Open: antenna assignment and transform direction; IMU units/noise semantics; truth height datum, quality codes and reference point; initialization and priors; ephemeris selection/corrections; robust/adaptive covariance interpretation. Log resolutions with source, command/evidence, date and consequences; do not silently turn assumptions into facts.
