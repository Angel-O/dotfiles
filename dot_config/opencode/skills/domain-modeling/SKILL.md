---
name: domain-modeling
description: Assess and maintain domain terminology and relationships against a project's glossary, architecture, ADRs, and implementation. Use when explicitly requested for an independent terminology assessment or when selected by the eligible grill-with-docs route.
---

Use this skill to make the project's domain language an active input to design, not to impose new domain structure. It can inform an interview already being conducted by `grilling` or be invoked independently for a focused terminology assessment. It does not itself initiate or replace a grilling interview.

## Establish project evidence

When used as part of `grill-with-docs`, the router has already established that root `GLOSSARY.md` and `docs/adr/index.md` both exist. Read the glossary and relevant architecture material, then invoke `consult-adr` for progressive ADR consultation. Follow that skill's index-first and relevance rules; do not read every ADR by default.

When invoked independently, inspect the current project root for `GLOSSARY.md` and `docs/adr/index.md`. Consult the existing glossary when present. If an ADR index is present, use `consult-adr`. Missing files are not permission to create documents, invent conventions, or introduce new infrastructure. Respect the project's existing terminology, documentation format, and bounded-context evidence.

Verify discoverable claims about current behavior against the implementation. Treat glossary, architecture, ADRs, user intent, and code as evidence with different responsibilities, not as automatically interchangeable sources of truth. Surface contradictions between them and ask the user to resolve the conflict; do not silently choose which is correct.

## Apply domain discipline during discussion

- Challenge terms that conflict with an existing glossary definition as they arise. Explain the established distinction and ask which concept is intended rather than silently translating the user's language.
- For fuzzy or overloaded language, offer a precise canonical alternative and clarify which meaning is in scope.
- Qualify a generic noun by its owning concept when it is ambiguous within the same bounded context. Different contexts may use the same word differently; do not impose globally unique names. If the relevant context is uncertain, clarify it rather than assuming that a vertical is a bounded context.
- Probe relationships and definitions with concrete, realistic scenarios. Use scenarios to expose ambiguity or inconsistency, not to turn hypothetical cases into requirements or expand the requested scope.
- Preserve the existing interview interaction. When `grilling` is active, follow it exactly: use its structured `question` tool with one question and a recommendation per turn, or its one-question plain-text fallback when that tool is unavailable; keep the rest of the design tree internal, recalculate dependencies after each answer, find discoverable facts (including through delegated investigation when useful), and confirm shared understanding before action. Domain modeling informs that same interview; it does not batch questions or create a second interview.
- When independently assessing terminology, stay focused on that assessment rather than silently converting it into a feature interview or implementation plan.

## Keep vocabulary, decisions, and work agreements distinct

Glossary entries describe what domain concepts are. Prefer concise one- or two-sentence definitions. Semantically cross-reference related canonical terms in definitions, using bold term names where compatible with the project's format. Identify discouraged synonyms with `_Avoid_` where appropriate and compatible with local conventions.

Do not put implementation plans, acceptance criteria, feature specifications, scratch notes, general programming concepts, or specification prose in the glossary. Do not assume new domain entities, glossary maps, indexing engines, mandatory link graphs, or other infrastructure.

As terminology settles, capture proposed glossary changes in the conversation and keep them revisable. Distinguish consultation, proposal, user agreement, and publication. Present proposed changes for confirmation; never write or publish them during the discussion without authorization through the existing project workflow.

Offer an ADR only when all three conditions hold: the decision is hard to reverse at meaningful cost, surprising without its rationale, and a genuine trade-off among credible alternatives. Zero ADR proposals is valid. If an ADR is warranted, use the project's existing `consult-adr` and `write-adr` workflows, index, versioning, and history. Do not adopt another ADR format or lifecycle, write an ADR, or delete or rewrite existing ADRs from this skill.

Keep agreed feature behavior, exclusions, constraints, and validation available for the canonical Bead workflow. The glossary owns vocabulary; ADRs own significant architectural rationale; the Bead owns agreed work and acceptance; code shows actual behavior; tests provide verification evidence. None substitutes for another, and this skill does not automatically file or publish anything.
