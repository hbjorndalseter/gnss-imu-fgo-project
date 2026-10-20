# Evidence storage

Read [current status](../docs/status.md) to resume work. Read [evidence](evidence.md) only for the relevant finding; consult [exact metrics and provenance](evidence.json) selectively by `records` key. Do not load the entire history by default.

Keep a compact evidence row/section when a result changes: tested revision, method/inputs, checks, limits and artifact location. Preserve exact hashes/metrics in JSON, separating historical records from new runs. Keep large outputs in ignored `results/`, raw inputs immutable, and current tasks in status rather than creating another dated handoff note. Decisions belong in [the decision log](../docs/decisions.md).

The consolidated JSON retains all seven original summary objects without modifying their contents. `original_notes` links the former prose files to their immutable Git revision and SHA-256; historical source paths inside records are provenance, not current file links.
