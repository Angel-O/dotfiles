---
name: delivery-closeout-router
description: Coordinate verified delivery closeout, reference synchronization, and environment cleanup.
---

# Delivery Closeout Router

There are two closeout routes. For an accepted local integration commit, use
`beads-hub-closeout`'s commit variant with the exact integration SHA and
recorded integration branch; do not require a PR or synchronize a reference
checkout. Require the commit to be present on that branch and retain the
successful closeout result in runtime state.

For merge-bound closeout, verify the PR before acting and never merge
automatically. Require its full URL:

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
  R["Accepted delivery"] --> M{"Local integration commit or merged PR?"}
  M -->|local commit| L["beads-hub-closeout --commit exact SHA and recorded branch"]
  M -->|merged PR| V["Verify PR state and actual base"]
  V -->|not merged / invalid| P["Report closeout pending"]
  V -->|merged| T{"Tracking context sufficient?"}
  T -->|Bead-backed| H["Close each verified child not already successfully closed locally"]
  T -->|verified non-Bead| S["Synchronize once per repository/PR"]
  T -->|unresolved| Q["Report blocker; stop"]
  H -->|required operations succeed| S
  L -->|success| C{"Check each recorded environment"}
  L -->|failure| K
  S -->|sync succeeds| C
  C -->|eligible; exact consent| X["Remove exact worktree and Herdr workspace"]
  C -->|eligible; no prior consent| O["Offer exact-target cleanup and ask consent"]
  C -->|workspace-less; exact authorization| G["Run exact Git-only checks"]
  C -->|ineligible or unsafe| K["Retain and report"]
  G -->|checks pass| W["Remove exact workspace-less worktree"]
  G -->|check fails| K
  O -->|yes| X
  O -->|no / unclear| K
  X --> F["Report every phase"]
  W --> F
```

Use existing orchestration context and authoritative Hub data to establish
whether tracking is Bead-backed or verified non-Bead; absence of a Bead ID alone
does not prove non-Bead work. Before interrupting the user for missing IDs,
perform bounded authoritative discovery in the relevant selected item/epic and
its directly relevant Hub context using approved `wbv --hub --robot-*` reads and
`read-bead <candidate-id> --metadata`. Verify each candidate's association with this
delivery from authoritative delivery/link data and the private runtime ledger
(repository, PR, and merge); do not infer association from shared context alone.
For a shared PR, include only concrete children individually verified as part of
this delivery—not every child of the epic. If classification, candidate
association, or the complete relevant set remains ambiguous after that bounded
search, report the unresolved blocker and stop before syncing or cleanup. Do not
ask the user for information already recoverable authoritatively. Once verified,
route automatically without a routine mode question.

## Bead operations

For a single concrete Bead, use the existing `beads-hub-closeout` operation.
For a successfully accepted child commit accumulated on the recorded integration
branch, run its commit variant from the repository checkout on that branch:

```sh
skills/beads-hub-closeout/closeout.sh <private-work-item-id> --commit <full-integration-sha> <recorded-reference-branch>
```

The script verifies that exact commit is available on the named branch before
correlating and closing the Bead. Do not synchronize a reference checkout for
this local route. A failed operation blocks cleanup; record success with its
commit SHA in runtime state.

For merge-bound work, use the PR variant with exactly the private item ID and
full PR URL:

```sh
skills/beads-hub-closeout/closeout.sh <private-work-item-id> <full-pr-url>
```

It owns Bead verification, merge correlation, and closure; do not add reference
synchronization, disposal, or questionnaire behavior to that operation. A
failed operation is reported as a Bead-phase failure and blocks later phases.

For an epic PR shared by multiple concrete children, use known IDs plus any
missing IDs recovered by the bounded authoritative discovery above. Run the PR
operation only for concrete children individually verified as associated with
this PR and not already recorded as successfully closed by the local-commit
route. Verify that local closeout from runtime evidence and authoritative Bead
state; a closed status alone is not proof of successful closeout. Never relink a
locally closed child to the PR merge commit. Do not invoke concrete closeout
against the epic, treat every child as delivered, or infer children or SHAs.
Report per-child results; proceed only when every verified relevant child
operation succeeded or has recorded successful evidence. If the relevant child
set or an association remains ambiguous, stop and report that blocker. Keep
epic-level links and closure in the existing epic closeout flow; this adds no
epic-link-before-sync prerequisite. Proceed to synchronization after required
verified concrete-child operations succeed.

## Shared repository/environment closeout

After successful local-commit closeout, proceed directly to the recorded
worker-environment eligibility and consent flow in `delivery-sync-and-cleanup`;
do not run PR verification or reference synchronization. After merged-PR
closeout, run `delivery-sync-and-cleanup` once per repository/PR with the
verified merge details and only runtime-recorded reference checkout and delivery
environments. A shared epic PR gets one synchronization, not one per child.
Reuse a recorded successful synchronization; never repeat the pull. The shared
skill owns synchronization and consent-based cleanup.

Continue through required Hub operations, applicable synchronization,
eligibility checks, and each authorized cleanup action or explicit consent
request; a successful Bead phase is not whole-closeout completion. A Bead
failure blocks later phases; synchronization failure blocks cleanup. Report
Bead, synchronization, eligibility, and each cleanup result distinctly.
Closeout is complete only after every recorded environment has an explicit
disposition (removed, declined/withheld, ineligible and retained, or otherwise
blocked and reported). Do not retry or undo completed phases, force-remove
Herdr workspaces or Git worktrees, guess missing identities or associations, or
claim a later phase succeeded when it did not. Exact local `git branch -D` is
permitted only under the user authorization and preservation checks in
`delivery-sync-and-cleanup`. Before merge or at any pre-merge delivery endpoint,
report merge-bound closeout as pending.
