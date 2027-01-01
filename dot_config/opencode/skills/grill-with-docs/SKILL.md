---
name: grill-with-docs
description: Opt in to a grilling interview informed by the current project's glossary and ADR index when both exist. Use when the user explicitly asks to grill with docs or uses this skill by name.
---

Route this explicit opt-in request using evidence at the current project root:

1. Check for both `GLOSSARY.md` and `docs/adr/index.md`.
2. If both exist, load the existing `grilling` skill and the `domain-modeling` skill together for this same interview.
3. If either file is absent, load only the existing `grilling` skill. Do not create either file, load `domain-modeling`, or add documentation requirements to the fallback interview.

Do not route by project name, by an ADR directory alone, or by files elsewhere in the project. Do not recurse through this router or create a separate interview. Direct use of `grilling` remains unchanged.

When both skills are loaded, `grilling` owns the interview and its interaction: preserve its design tree, one recommended frontier question per turn, internal remaining questions, dependency-aware recalculation, fact-finding, and confirmation of shared understanding before action. `domain-modeling` informs that same interview; it must not start a second interview or replace any `grilling` behavior.
