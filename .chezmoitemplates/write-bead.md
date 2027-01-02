---
name: write-bead
description: Use ONLY when creating or materially updating a Bead description; defines capture/readiness gates and authoring requirements for epics and concrete implementation Beads.
---

# Write Bead

## Beads as authoritative memory

The Bead description is the persistent, authoritative source of truth throughout the work, and must remain current. Successful updates alone do not establish fidelity to the conversation: delegates may not have the original conversation, and omissions or weakened agreements compound through delegation, corrections, recovery and compaction. Keep established facts, agreements, acceptance criteria, implementation decisions and constraints current. Prevent delegation drift by keeping the complete applicable contract recoverable from the Bead and its parent without reconstructing intent from history or rewritten briefs. Fidelity takes precedence over concision.

Write concise worker contracts, not conversation summaries. Follow `beads-hub` for record operations and context policy.

For filing a Bead, use `write-bead` with the supported `wbd create` arguments (without the `wbd create` prefix): `--description`, `--type`, `--priority`, `--labels`, `--context`, `--contextless`, `--from-todo`, and `--json`. `--parent` is not supported; parent-child linkage is a separate authorized operation after filing is confirmed. It checks that an active scope is verifiable, creates once, then confirms the exact returned ID was added to that scope. It accepts ID-only create receipts and reports an incomplete filing with the created ID if scope addition fails; do not retry creation in that case. Continue to author the description before invoking the helper; it does not compose descriptions. If authorized, after `Filed Bead <id>` confirms filing, add a parent-child relationship separately using the authorized linkage route, for example `wbd dep add <child-id> <parent-id> --type parent-child --json`. For an approved description amendment, follow your identity's update command. Do not file a new Bead. Managed orchestrator updates use `mutate-bead update <id> --description <text>`; the managed architect uses `mutate-bead description <epic-id> <text>`.

## Choose the record

- **Epic:** may begin as a shell for architect refinement. Capture known goals and boundaries; identify unresolved decisions without inventing answers. A shell is not an implementation-ready plan.
- **Bug, task, feature or chore:** create only when the problem, outcome, implementation scope and necessary decisions are sufficiently defined for a worker to implement without substantive investigation or deciding what a new or changed contract means.

  **Readiness check:** Every concrete Bead, including a fix with no new contract, must state the agreed solution clearly enough to execute without inferring intent, resolving ambiguity about what to do, substantive investigation, or design decisions. A Bead is not implementation-ready while any of those are needed, or when reasonable implementations could meet the criteria but disagree about required behavior, compatibility, or required interfaces. Resolve and record the agreement under existing authority; keep unresolved decisions explicit and never invent them. Workers execute the agreed solution, may do limited local search needed to implement it, and choose only local implementation details.
- For the managed OpenCode orchestrator only, concrete Beads require the two-pass implementation-readiness self-assessment before filing or certification and a valid `Implementation readiness: signed off` line under `## Decisions and constraints`. Apply the orchestrator's agreement-fidelity, fresh-worker execution, correction, pickup, and invalidation rules. This rule does not change other consumers of this authoring skill.
- **Undefined concrete work:** propose a **todo**, even if the user requests a bug or task. Explain what needs refinement; do not silently substitute record types. Ask a focused question first when it can resolve the gap immediately.
- When a todo becomes concrete work, file the implementation Bead with `write-bead <title> --from-todo <todo-id>` using the normal creation arguments. A todo is capture, not an implementation assignment.

Workers may choose local coding details. They must not have to rediscover the root cause, determine the intended outcome, choose the fundamental scope, or define or infer acceptance criteria. For a potentially Large outcome, use the canonical evidence-backed sizing and execution-wave guidance in `decomposition-rules`; record its sizing evidence and manageable wave plan in `Implementation approach` without splitting one logical outcome artificially.

## Required structures

Use the template for the record type below. Headings are exact and ordered; the text beside each heading defines its content. Keep entries brief and prefer bullets. Never invent facts or approval. Label established facts distinctly as `Facts`; keep observable outcomes in `Acceptance criteria`; record binding implementation choices as sequential `D1`, `D2`, … entries when any exist; and identify applicable restrictions, prerequisites and approvals separately as `Constraints`. Proposals and unresolved choices must be labeled as such, not presented as facts or decisions.

Reference shared epic context and approved architecture rather than copying them, while keeping each concrete child independently actionable. Preserve material examples, qualifications, rationale and rejected alternatives when needed to retain meaning; keep proposals and unresolved choices distinct from facts and decisions. Record actual deferrals and known ownership; never infer an assignment or owner from a deferral. Carry established findings and binding decisions into the contract, but do not invent design work. At initial scoping, ask once whether the user wants implementation decisions frozen into this Bead. Surface already-discussed candidate decisions for confirmation; do not make the user reconstruct them. Record the answer. If the user leaves implementation open, leave only local implementation details open; unresolved decisions about the necessary solution block readiness. Do not invent decisions. Amendments, corrections, decomposition and recovery preserve that recorded choice without repeating the question; a later explicit user direction is honored.

### Task / feature / chore

1. `## Problem and desired outcome` — distinct `Facts` and desired result; identify proposals or open choices as such.
2. `## User stories` — write stories as “As a [user], I want [capability], so that [benefit],” not separate answers about who, what and why.
3. `## Scope and non-goals` — included changes and explicit exclusions.
4. `## Implementation approach` — state the established cause, agreed solution, scope bounds, known constraints and affected areas sufficiently for execution. Only local implementation details remain open; unresolved necessary solution decisions block readiness. Do not invent decisions. A simple outcome-only change may need only one bullet.
5. `## Acceptance criteria` — explicit completion conditions using the AC rules below.
6. `## Decisions and constraints` — numbered binding decisions (`D1`, `D2`, …) when present, plus separately labeled `Constraints` for restrictions, prerequisites and actual approval requirements/status. Keep open choices distinct.
7. `## Validation` — how the ACs will be established, using the validation rules below.

### Bug

1. `## Problem and desired outcome` — distinct `Facts` with labelled **Expected behavior**, **Actual behavior** and **Root cause**. Add reproduction details or evidence references only where useful; a source-code-based root-cause explanation can be sufficient.
2. `## User stories` — write stories as “As a [user], I want [restored behavior], so that [benefit],” not separate answers about who, what and why.
3. `## Scope and non-goals` — included fixes and explicit exclusions.
4. `## Implementation approach` — identify the established cause, agreed fix, bounded scope, affected paths and relevant invalidation/compatibility requirements sufficiently for execution. Only local implementation details remain open; unresolved necessary solution decisions block readiness. Do not invent decisions.
5. `## Acceptance criteria` — explicit completion conditions for the fix and relevant preserved behavior, using the AC rules below.
6. `## Decisions and constraints` — numbered binding decisions (`D1`, `D2`, …) when present, plus separately labeled `Constraints` for restrictions, prerequisites and actual approval requirements/status. Keep open choices distinct.
7. `## Validation` — regression checks and, where relevant, comparable before/after measurements, using the validation rules below.

Do not hand a completed investigation back to the worker as an open diagnostic task. If root cause or fix scope remains unresolved, use the todo gate.

### Epic

1. `## Problem` — distinct `Facts` about the current situation, who is affected and why it needs attention. Do not list future goals here.
2. `## High level goals` — bullet-list intended initiative outcomes, not implementation activities or a child-task list. Record each outcome once, here.
3. `## Scope and boundaries` — use labelled bullet groups: **In scope** (included capabilities/areas), **Out of scope** (explicit exclusions), and **Boundaries** (where responsibility starts/stops and interfaces with adjacent work). Do not repeat goals or technical/product restrictions.
4. `## High level approach` — intended strategy, not detailed implementation instructions. Shell epics may leave this for architect refinement.
5. `## Acceptance criteria` — explicit, independently assessable epic outcomes using the AC rules below.
6. `## Decisions and constraints` — numbered binding decisions (`D1`, `D2`, …) when present, plus separately labeled `Constraints` for restrictions, prerequisites and actual approval requirements/status. Keep proposals and open choices distinct.

Shell epics may explicitly mark unknown information for refinement. Epics do not require a `Validation` section and do not prescribe children's testing methodologies.

## Acceptance criteria

Use a bullet list with sequential identifiers: `- AC1: …`, `- AC2: …`. Never use a prose paragraph.

- Each AC states an explicit, independently assessable completion condition; workers must not define or infer it.
- Cover the intended outcome, required implementation constraints and relevant compatibility behavior.
- Be specific: name the behavior and conditions; avoid “works correctly,” “meaningful improvement” or similar claims without a pass condition.
- Include quantitative thresholds when needed to judge success; agree missing targets rather than inventing them.
- Do not use investigation activities, implementation steps or test commands as acceptance criteria. Put verification procedures in `Validation`.

## Validation

Acceptance criteria state **what must be true**; validation states **how it will be established**.

- For each concrete Bead, agree its testing methodology and validation plan with the user before implementation. Consult `testing-rules` when detailed methodology selection is needed, not routinely.
- Record work type, behavior at risk, selected methodology, checks, owner/environment, observable pass conditions and limitations. Identify any remaining validation agreement and the stage it blocks; do not confuse it with unresolved implementation scope.
- Use task-specific checks rather than repeating a full generic manifest. Documentation-only work needs accuracy/consistency review, not artificial tests or test-scope review. Preserve behavioral checks for executable workflows/templates.
- Agents run safe, reasonably available programmatic checks. Human QA is for judgment or access/environment limits, not complexity; record steps, expected results, owner and blocking stage. Replacing promised automation with human QA requires user agreement.
- The user may change or drop validation requirements without special waiver wording. Update the strategy and affected workers/reviewers; report actual checks and limitations. Unrelated authorization, safety and delivery gates remain unchanged.

## Rewriting existing beads and adding architecture notes

- Preserve existing content by default. Present proposed rewrites and obtain explicit user approval before changing it; architecture approval alone does not authorize rewriting.
- Preserve content outside the approved rewrite scope. Use the applicable heading structure for new Beads; do not migrate existing headings without rewrite approval.
- `## Architect notes` is an epic-only appendix added after explicit architecture approval, not a mandatory section.
- Description approval does not authorize child publication, status changes or implementation.
