---
name: delivery-sync-and-cleanup
description: Synchronize merged PRs and consent-dispose of eligible recorded Herdr delivery environments.
---

# Delivery Sync and Cleanup

This procedure is independent of tracking. For merged-PR closeout, run it
after the router verifies the PR and provides its full URL and runtime-recorded
reference checkout and delivery environments. For successful local-commit
closeout, use only the cleanup section; do not run reference synchronization.
Do not infer missing identities or reconstruct the helpers' shell sequencing.

## Synchronization

Run the bundled executable once per repository and PR:

```sh
"$HOME/.config/opencode/skills/delivery-sync-and-cleanup/scripts/sync-reference" \
  <full-pr-url> <recorded-reference-checkout>
```

The helper revalidates the merged PR and actual base, then verifies the recorded
checkout is clean, already on that base, and contains both its current `HEAD`
and the merge result in the fetched base history before the single
fast-forward-only pull. Reuse a recorded successful sync for the same
repository/PR; never repeat the pull. Report a nonzero result as a synchronization
failure and do not offer cleanup.

## Consent-based Herdr cleanup

After successful synchronization for a PR, or successful local-commit
closeout without synchronization, assess every runtime-recorded delivery
environment separately; do not defer merely because removal might be
convenient later. Consider only its recorded Herdr workspace ID, worktree path,
actual branch, and the recorded reference checkout and branch. The normal path
requires a Herdr workspace: run the helper's non-mutating check before offering
cleanup or acting:

```sh
"$HOME/.config/opencode/skills/delivery-sync-and-cleanup/scripts/dispose-environment" \
  --check <herdr-workspace-id> <recorded-worktree-path> <recorded-branch> \
  <recorded-reference-checkout>
```

If eligible, offer cleanup by stating the exact branch, path, and workspace ID,
and explain that Yes removes that Herdr worktree and workspace, then attempts
safe local branch deletion. If there is no already-recorded explicit informed
consent naming this exact target and action, ask for explicit Yes/No consent;
without Yes, leave it intact. Reuse prior consent only when target identities
and removal action match exactly; after the eligibility check, invoke the helper
with those same four recorded identities and without `--check`. It repeats all
identity and dirty-state checks immediately before mutation. Never infer consent
from general cleanup authorization or a different target's consent.

A missing Herdr workspace is not eligible for automatic cleanup. As a narrow
manual fallback, remove a workspace-less worktree only when the user explicitly
authorizes that exact absolute path and action. Verify the named reference
checkout/repository, confirm `git worktree list --porcelain` identifies exactly
that worktree at that path and on the recorded branch, verify its Git root and
that it is not the reference checkout, and confirm it is clean. Inspect commits
not reachable from the recorded reference branch; ensure valuable commits remain
reachable from another retained local branch before removal, and stop to clarify
if their value or identity is uncertain. Then use
`git -C <recorded-reference-checkout> worktree remove <exact-worktree-path>`
without `--force`. If any identity check fails, the worktree is dirty, or normal
removal refuses, retain and report it; do not bypass Git's safeguards.

The normal helper path never uses force: it removes the recorded Herdr target
before attempting `git branch -d`; a Herdr removal failure prevents branch
deletion, and a later branch-deletion failure is reported as partial success
with the worktree/workspace removed and branch retained. `git branch -D` is not
a routine fallback. It is allowed only after explicit informed user
authorization naming the exact local branch and repository. Verify that exact
branch exists in that repository, is not checked out in any worktree, and
inspect commits not reachable from its recorded base. Ensure valuable commits
remain reachable from another retained local branch; stop and obtain
clarification if their value or identity is uncertain. Then delete only
that local ref with `git -C <recorded-reference-checkout> branch -D --
<exact-branch>`. Never force-remove a Herdr workspace or Git worktree, delete a
remote branch, use a wildcard, or substitute another target. Report sync,
eligibility, and each cleanup outcome separately.