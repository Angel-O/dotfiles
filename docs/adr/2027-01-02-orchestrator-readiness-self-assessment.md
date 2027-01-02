# Keep implementation readiness with the orchestrator

## Version 1 — 2027-01-02

### Decision

The orchestrator assesses implementation readiness in two passes. First, it checks the specification against user agreements and investigation findings. Then it considers only the task and applicable parent and asks what a fresh worker would still have to decide. It resolves consequential gaps before signing off.

### Rationale

A specification can be internally consistent while omitting an agreement or a constraint discovered during investigation. The orchestrator can compare the specification with that evidence. The second pass prevents it from relying on context the worker will not have.

### Alternatives discarded

| Alternative | Why it was discarded |
| --- | --- |
| Delegate readiness to a separate reviewer | A reviewer given only the specification cannot reliably detect what was lost when the conversation and investigation reports were condensed into it. |
