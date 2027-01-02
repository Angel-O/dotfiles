# Prototype adaptive waiting for nested reviewer delegations

## Version 1 — 2027-01-02

### Decision

Prototype a removable OpenCode plugin only for `reviewer` delegations to
`code-style-reviewer` and `scope-complexity-reviewer`. The reviewer can
wait explicitly. By default, the plugin allows one independent model turn
after delegation, then waits for the child’s report to reach the reviewer’s
inbox before the next turn. This decision does not authorize deployment.

### Rationale

In OpenCode 2.7.0, a completed child report can remain queued behind an
active model request ([upstream issue #70356](https://github.com/anomalyco/opencode/issues/70356)).
Limiting overlap within a review reduces the opportunity for unattended
stalls without serializing independent reviewer lanes. The plugin cannot
interrupt a request that has already started.

Remove the plugin once the same isolated comparison demonstrates that
OpenCode can deliver the queued report without manual intervention or
the plugin. No orchestration framework changes need to be undone.

### Alternatives discarded

| Alternative | Why it was discarded |
| --- | --- |
| Prompt instructions alone | The model may keep generating instead of yielding. |
| Always wait immediately | Prevents useful overlap even when the reviewer has independent work. |
| Automatically interrupt and resume | Can report cancellation to the orchestrator without reliably resuming the reviewer. |
| Provider-wide timeout | Can terminate unrelated work and trigger retries without delivering the report. |
| Rewrite provider streams | Couples the workaround to transport and protocol details. |
| Patch OpenCode | Requires maintaining a local modification across upgrades. |
