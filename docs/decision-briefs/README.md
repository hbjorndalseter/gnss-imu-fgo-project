# Decision briefs

When the owner has to make a scientific or design decision, the agent writes a brief here before asking for it, and keeps it updated through the discussion ([D45](../decisions.md#d45--nov-5--decision-briefs-for-owner-decisions)). A brief explains; it does not decide. The decision itself is recorded in [decisions](../decisions.md) only when the owner states it in conversation.

One file per decision round, named `YYYY-MM-DD-<topic>.md`. For **each** decision:

1. **What is being decided**, in plain words, and which part of the study it touches (which cells, datasets, claims).
2. **Why it comes up**: the finding or constraint that forces the choice, with a link to the evidence (results log entry, derivation section, output path).
3. **Options**, each with its consequences for the research question, comparability of the matrix, report claims, computational cost (including the real-time aspect) and what it rules out later.
4. **Recommendation and why**, stating which owner goal or evidence drives it. If the recommendation changes during discussion, keep the old one, mark it superseded and say what changed it.
5. **Where it comes from**: sources (papers, dataset/maintainer documents), measured evidence, or agent reasoning, each labelled as such. Unverified reasoning is labelled as unverified.
6. **Status**: open, owner-decided (with date and a link to the decision entry), or deferred, plus what the owner still needs before deciding.

Keep briefs short enough to read in one sitting; put derivations in the experiment folder and link them.
