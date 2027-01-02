# Distinguish freshness checks from context recovery

## Version 1 — 2027-01-02

### Decision

Every required pickup needs an authoritative freshness check. Not every pickup needs another copy of the specification. The orchestrator asks delegates to “check for changes” rather than “reread” and never prescribes `--force`. The receiving agent decides whether it still holds the complete text. After compaction or known context loss, it recovers each required record, completing all pages. Only successful recovery restores normal conditional reads for that record.

### Rationale

A worker recovered a task and its parent after compaction, then retrieved 50,257 bytes of identical output during a correction six minutes later. No intervening compaction was recorded. The wording makes clear that a new assignment is not evidence of lost context. A receipt proves delivery, not retention, so the receiving agent must still be able to recover missing text.

### Alternatives discarded

| Alternative | Why it was discarded |
| --- | --- |
| Skip the check when the orchestrator made no amendment | Another author may have changed the record. |
| Force a full read on every correction | Repeats unchanged text and pagination even when the agent still has the complete specification. |
| Block repeated recovery with a cooldown | Elapsed time cannot establish whether the agent still has the text. |
