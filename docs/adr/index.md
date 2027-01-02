# Architecture decision records

| Latest date | ADR | Description |
| --- | --- | --- |
| 2027-01-02 | [Distinguish freshness checks from context recovery](2027-01-02-distinguish-freshness-from-recovery.md) | Ask delegates to check for changes and return to conditional reads after recovery. |
| 2027-01-02 | [Prototype adaptive waiting for nested reviewer delegations](2027-01-02-adaptive-reviewer-waiting.md) | Limit waiting within a review while keeping independent reviewer lanes parallel. |
| 2027-01-02 | [Keep implementation readiness with the orchestrator](2027-01-02-orchestrator-readiness-self-assessment.md) | Check agreement fidelity with full context, then assess execution from the specification alone. |
| 2026-12-30 | [Overlap final-wave integration and review](2026-12-30-overlap-final-wave-integration-and-review.md) | Overlap final review and integration for standalone multi-wave Beads; keep epic integration once per reviewed wave. |
| 2026-11-16 | [Use catalog context limits in the portable OpenCode environment](2026-11-16-use-catalog-context-limits.md) | Use catalog context limits while retaining automatic compaction. |
| 2026-11-16 | [Prefer semantic-version tracking](2026-11-16-prefer-semantic-version-tracking.md) | Prefer semantic versions for dependency updates, falling back to pinned commits. |
