# Decision log

Status labels: **accepted** = adopted by the user; **proposed** = agent recommendation awaiting decision; **open** = unresolved; **superseded** = historical choice no longer governing work. Record date, authority/source, rationale and consequences. Never infer user acceptance from the existence of code or an agent-written note.

| ID / date | Decision | Status / authority | Rationale and consequence |
| --- | --- | --- | --- |
| D01 / 2026-10-13 | Repo owns execution state; Notion owns literature notes; Miro is visual roadmap | Accepted — user agreed in the workflow review and authorized implementation | Maintain `status.md`, sprint and evidence in Git; external summaries link back |
| D02 / 2026-10-13 | Low-cost GNSS + MEMS IMU; UrbanNav Medium baseline before weighting; accuracy and covariance credibility; GSDC later | Accepted — user's project scope | These outcomes govern the implementation assessment; no novelty, gain or transfer claimed |
| D03 / 2026-10-13 | Mandatory preservation of Python/uv/GTSAM and existing audit/reference workflow | Superseded — earlier agent recommendation was incorrectly labelled adopted; user reopened existing implementation | Stack, code, configs and tests are reassessment candidates; no deletion authorized by this documentation task |
| D04 / 2026-10-13 | Compare adapting existing fusion code, assembling components, and building the pipeline | Accepted workflow — user approved the review plan and requested implementation | Sprint starts with a recommendation and keep/replace/remove assessment; substantial changes discussed separately |
| D05 / 2026-10-13 | F9P splitter + Xsens first pair | Proposed — prior config/audit evidence | Confirm pair, mounting, timing and calibration; existing config does not make it final |
| D06 / 2026-10-13 | GPS L1 first, custom satellite model, short batch graph, later sliding window | Proposed — prior architecture suggestion | Assess reuse and solver capabilities first; independent GNSS validation is required but custom propagation is not mandated |
| D07 / 2026-10-13 | Uniform/elevation/C/N0, controlled robust loss, adaptive per-satellite comparisons | Planned under accepted research scope | Freeze protocol after baseline; exact formulas, bounds, diagnostics and tuning splits remain open |
| D08 / 2026-10-13 | HK-Deep held-out environment; learned/context-aware extensions | Proposed/deferred — project planning recommendation | Revisit after baseline and feasibility evidence; no unconditional ML requirement |
| D09 / 2026-10-13 | Established GNSS components + small Python/GTSAM fusion graph; RTKLIB-py first feasibility candidate | Accepted for bounded feasibility only — user explicitly authorized proceeding; production dependency choice remains open | See [assessment](../notes/2026-10-13-implementation-foundation.md); no code deletion, dependency adoption or migration approved |

| D10 / 2026-10-13 | Component direction conditionally feasible; stock RTKLIB-py SPP not accepted | Proposed conclusion from [feasibility evidence](../notes/2026-10-13-foundation-feasibility.md) | Adapted primitive checks and synthetic graph pass; real-data fusion, calibration and controlled standalone model remain open |

| D11 / 2026-10-13 | Avoid native pntpos/fork patching; explicit GPS measurement/validity contract over checked primitives, C offline reference | Proposed from [resolved discrepancy](../notes/2026-10-13-gnss-discrepancy.md); user authorized bounded diagnosis and simplest-solution assessment | Two-segment solution/acceptance agreement achieved; no new dependencies. Calibration and minimal production adapter remain next, not full stack migration |

When resolving an open choice, append or update an entry with evidence link, explicit authority and consequences. Preserve the former rationale and point to the replacing entry when superseded. Update `status.md` for execution impact; do not duplicate the full decision there.
