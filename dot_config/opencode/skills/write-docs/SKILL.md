---
name: write-docs
description: Use before creating, revising, appending to or authorizing edits to documentation, including during other work. Judge relevance, clarity and flow across the whole document.
---

# Writing documentation

Documentation exists to answer a reader's questions. It is not a record of everything you know, everything you changed, or everything you discovered.

**Accuracy is necessary. It is not sufficient for inclusion.**

## Before writing

Read the entire document. Establish:

- **Audience:** Who is reading this, and what can they reasonably be expected to know?
- **Purpose:** What is this document supposed to help them understand or accomplish?
- **Relevance:** What question does the proposed content answer for that reader?

For a new document, establish these before choosing its structure. For an existing document, preserve its purpose even when previous edits have already diluted it.

If you cannot explain why the reader needs the proposed content here, leave it out.

## Respect the document's purpose

Different documents answer different questions.

| Document | Reader's question |
|---|---|
| README | What is this, and how do I get started? |
| Architecture | What are the major components, how do they interact, and why are the boundaries drawn this way? |
| Guide | How do I accomplish this task? |
| Reference | What exactly is supported, and how does it behave? |
| Decision record | What was decided, why, and what trade-offs were accepted? |
| Troubleshooting | How do I recognize and resolve this problem? |

These are examples, not mandatory templates. Judge the actual document.

An architecture overview can explain why a component owns transaction boundaries without enumerating every operation, method, acquisition sequence and cleanup path. That inventory belongs in a reference if readers actually need it.

## Edit rather than accumulate

- Update the existing explanation instead of appending another one.
- Replace obsolete information rather than narrating how it changed.
- Explain the current design rather than the work performed to reach it.
- Link to an existing authoritative reference instead of reproducing its contents.
- Remove repetition introduced by the edit.

Do not turn documentation into a delivery report, implementation inventory, agent diary or collection of unrelated notes.

Sometimes the correct documentation change is no change.

## Build cohesive sections that flow naturally

Give each section one clear purpose. Its heading should tell readers what to expect, and every paragraph should contribute to that promise. Keep related explanations together.

Order sections around the reader's next logical question. Introduce concepts before relying on them, and make it clear how each section follows from the last. If readers have to jump ahead for context or backtrack to piece together an explanation, revise the structure.

## Write for people

Aim for a coherent one-page explanation. Treat the reader's attention as a limited resource, not a word-count target.

- Keep paragraphs short. Give each one a single job.
- Use short lists for distinct items, tables for comparisons and clear diagrams for relationships.
- Prefer concrete language and direct explanations. Cut filler, unnecessary introductions and summaries that merely repeat the preceding text.
- Preserve technical precision. Concision is not an excuse to omit information the reader needs.

Choose the simplest presentation that communicates the idea. A document does not need every available format.

## Decide before adding

| Decision | When |
|---|---|
| **Include** | The content answers a relevant question clearly and improves the document as a whole. |
| **Revise** | The information belongs here, but its wording, detail, structure or placement does not. |
| **Link** | The reader benefits from knowing where to find the detail, but does not need it here. |
| **Omit** | The content is irrelevant, redundant, or primarily records the author's work. |

A revision must pass the same standard before inclusion.

## Read the result

Read the proposed document as a whole, not just the diff.

Would someone encountering it for the first time understand its subject more easily? Can they follow the explanation from one section to the next without losing their place or wondering why a topic appeared? Can they still find the important information? Does the document still deserve its title?

A small addition can make an entire document worse. If it does, do not make that addition.
