# Persistent agent workflow — 13 October 2026

**Question:** Can a new agent resume work without relying on earlier chat context or assuming the old implementation is authoritative?

**Classification:** Documentation/process update proposed on `codex/persistent-agent-workflow`; accepted workflow direction comes from the user's review agreement and “start implementation” instruction. This note adds no scientific result.

**Revision and scope:** Base main `9d34cebd9d2a5d8a713c2a08ec690888c8ea7f54` plus the documentation diff on this branch. Updated AGENTS.md, README, project reference, overview, architecture, decision log, Sprint 01 and notes guidance; added status and this evidence note. D01/D04 record authority; D03 explicitly supersedes the premature preservation commitment.

**Procedure/checks:** Read the revised entry points as a fresh-session handoff: AGENTS → status → sprint gate 1 → decision authority → evidence format. Checked relative Markdown file targets with a local script, ran `git diff --check`, and verified the diff contains only Markdown files. Both documentation checks passed. Code, tests, configs, dependencies, raw data and prior result notes are unchanged. Setup, unit tests and scientific/data runs were not repeated for this documentation-only change.

**Artifacts:** Versioned Markdown and [PR #2](https://github.com/hbjorndalseter/gnss-imu-fgo-project/pull/2) contain the reviewable change. No external/generated artifacts or dataset inputs are needed for this process update. No Miro/Notion writes were performed.

**Outcome and limits:** A new session has one authoritative state record, explicit start/checkpoint/finish rules, traceable decision authority, and a next task with deliverable and scope boundary. This is a document consistency check, not a live experiment proving every future agent follows the protocol. Maintaining status at checkpoints remains necessary.

**Next action:** Sprint gate 1 implementation-foundation comparison, with code-level evidence and a recommendation for discussion. Code deletion, dependency replacement and restructuring remain outside this PR.
