# Evidence and investigation notes

Use dated descriptive filenames such as `YYYY-MM-DD-topic.md`. Keep notes concise and link them from `docs/status.md` or the relevant decision. This is evidence/history, not a second task tracker. Large outputs stay outside Git; small summaries and necessary reproducibility assets may be versioned.

## Minimum evidence record

- **Question/task and date:** what the investigation or run establishes.
- **Classification:** verified at a named revision, reported historical result, proposal, blocked or superseded. Keep mixed claims individually labelled.
- **Code/config/source:** tested commit (or base commit plus explicit uncommitted diff), config path/revision, external source URL/revision and relevant environment. Do not claim the eventual documentation commit was the tested revision.
- **Inputs/procedure:** dataset identity, hashes, segment, time/frame/units and exact commands/parameters where applicable. Use “not applicable” for a documentation review rather than inventing run data.
- **Outcome/checks:** observations or metrics, pass/fail/unrun checks, limitations and what the evidence does not establish.
- **Artifacts:** stable location, filenames and checksums for required outputs. State access requirements and whether local-only; if missing, mark the claim unreproduced rather than implying availability.
- **Consequence:** next action, decision ID if applicable and any earlier evidence superseded.

A short note is enough for small tasks. Do not store chat transcripts, secrets or large raw/generated files. Summaries without retained artifacts can inform investigation but cannot establish reproducibility.

## Historical evidence index

- [Baseline input audit](baseline-input-audit.md): previously reported data findings; reassess relevance and reproduce if used.
- [Navigation provenance](navigation-data.md): file/source/hash record; confirm availability on the execution machine.
- [GNSS-only reference](gnss-only-reference.md): previously reported RTKLIB protocol/results; not a tightly coupled baseline.
- [Repository alignment review](../docs/repository-review.md): earlier environment/code checks at the inspected revision; not approval of a final implementation foundation.
