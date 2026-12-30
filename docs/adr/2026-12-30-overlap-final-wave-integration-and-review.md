# Overlap final-wave integration and review

## Version 1 — 2026-12-30

### Decision

For a standalone multi-wave Bead, start warranted integration at final handoff on the last worker’s cumulative branch and worktree, alongside review. Keep earlier waves unchanged. For epics, run warranted integration once per wave after review and corrections, including the final wave. Delivery requires both review and applicable integration checks to pass. Rerun checks affected by corrections.

### Rationale

Long integration tests can run during review when the last worker’s worktree contains the full result. Epic workers may hand off in separate worktrees. Testing once per wave rather than once per child already saves time and lets integration check the combined work.

### Alternatives discarded

| Alternative | Why it was discarded |
| --- | --- |
| Wait for final review on standalone multi-wave Beads. | This delays integration even when the full result is ready to test. |
| Start integration on the last epic worker’s branch during review. | That branch may lack other workers’ changes. |
