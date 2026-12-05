---
name: delivery-closeout-router
description: Coordinate verified delivery closeout, reference synchronization, and environment cleanup.
---

# Delivery Closeout Router

For merge-bound closeout operations, verify the PR before acting and never
merge automatically. Require its full URL:

```sh
gh pr view <full-pr-url> --json state,mergedAt,mergeCommit,baseRefName
```

Require merged state, non-empty merge time, a valid 40-hex merge SHA, and a
valid actual base branch. If the PR is open, closed-but-unmerged, the URL is
missing, or verification fails, report **closeout pending** (or the exact
verification failure) and do not correlate, synchronize, or offer cleanup.
Record the verified PR URL, repository, merge SHA, and base for this run.

```mermaid
flowchart TD
  R["Delivery completion indicated"] --> V["Verify PR state and actual base"]
  V -->|not merged / invalid| P["Report closeout pending"]
  V -->|merged| T{"Tracking context sufficient?"}
  T -->|Bead-backed; IDs known or recoverable| H["beads-hub-closeout for each verified relevant concrete Bead<br/>verify, correlate, close"]
  T -->|verified non-Bead| S["delivery-sync-and-cleanup once per repository/PR"]
  T -->|classification or association unresolved| Q["Report blocker; stop before sync or cleanup"]
  H -->|all required operations succeed| S
  S -->|sync succeeds| C{"Check every recorded environment separately"}
  C -->|eligible; exact prior consent| X["Remove exact worktree and Herdr workspace"]
  C -->|eligible; no prior consent| O["Offer exact-target cleanup and ask consent"]
  C -->|workspace-less; exact authorized fallback| G["Run delivery-sync-and-cleanup exact Git-only checks"]
  C -->|ineligible or fallback unauthorized/unsafe| K["Retain and report"]
  G -->|checks pass| W["Remove exact workspace-less worktree"]
  G -->|check fails| K
  O -->|yes| X
  O -->|no / unclear| K
  X --> F["Report all phases; closeout complete only when each is resolved"]
  W --> F
```

Use existing orchestration context and authoritative Hub data to establish
whether tracking is Bead-backed or verified non-Bead; absence of a Bead ID alone
does not prove non-Bead work. Before interrupting the user for missing IDs,
perform bounded authoritative discovery in the relevant selected item/epic and
its directly relevant Hub context using approved `wbv --hub --robot-*` reads and
`wbd show <candidate-id> --json`. Verify each candidate's association with this
delivery from authoritative delivery/link data and the private runtime ledger
(repository, PR, and merge); do not infer association from shared context alone.
For a shared PR, include only concrete children individually verified as part of
this delivery—not every child of the epic. If classification, candidate
association, or the complete relevant set remains ambiguous after that bounded
search, report the unresolved blocker and stop before syncing or cleanup. Do not
ask the user for information already recoverable authoritatively. Once verified,
route automatically without a routine mode question.

## Bead operations

For a single concrete Bead, use the existing `beads-hub-closeout` operation
with exactly its two established inputs: the exact private item ID and full PR
URL. From that repository's registered context, run:

```sh
skills/beads-hub-closeout/closeout.sh <private-work-item-id> <full-pr-url>
```

It owns Bead verification, merge correlation, and closure; do not supply a mode
or add reference synchronization, disposal, or questionnaire behavior to that
operation. A failed operation is reported as a Bead-phase failure and blocks
later phases for that PR.

For an epic PR shared by multiple concrete children, use known IDs plus any
missing IDs recovered by the bounded authoritative discovery above. Run the same
operation once for each concrete child individually verified as associated with
this PR and not already recorded as successfully closed. Do not invoke concrete
closeout against the epic, treat every child as delivered, or infer children or
SHAs. Report per-child results; proceed only when every verified relevant child
operation succeeded or has recorded successful evidence. If the relevant child
set or an association remains ambiguous, stop and report that blocker. Keep
epic-level links and closure in the existing epic closeout flow; this adds no
epic-link-before-sync prerequisite. Proceed to synchronization after required
verified concrete-child operations succeed.

## Shared repository/PR closeout

After all required Bead operations succeed (or immediately for non-Bead work),
run `delivery-sync-and-cleanup` once for this repository and PR, passing the
verified merge details and only runtime-recorded reference checkout and delivery
environments. A shared epic PR still gets one synchronization, not one per
child. Reuse a recorded successful synchronization for the same repository/PR;
never repeat a successful pull. The shared skill owns synchronization and
consent-based environment cleanup.

Continue through Hub operations, synchronization, eligibility checks, and each
authorized cleanup action or explicit consent request; a successful merge or
completed Bead phase is not whole-closeout completion. A Bead failure blocks
synchronization; synchronization failure blocks cleanup. Report Bead,
synchronization, eligibility, and each cleanup result distinctly. Closeout is
complete only after every recorded environment has an explicit disposition
(removed, declined/withheld, ineligible and retained, or otherwise blocked and
reported). Do not retry or undo completed phases, force-remove Herdr workspaces or Git
worktrees, guess missing identities or associations, or claim a later phase
succeeded when it did not. Exact local `git branch -D` is permitted only under
the user authorization and preservation checks in `delivery-sync-and-cleanup`.
Before merge or at any pre-merge delivery endpoint, report closeout as pending.