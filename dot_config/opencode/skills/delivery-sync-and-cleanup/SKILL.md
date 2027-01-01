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
For a verified native GitHub stack, use the stack target and all verified
member result SHAs supplied by the router; the ordinary per-PR base may be an
intermediate branch and is not the synchronization target.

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

For a native stack, synchronization is stack-specific:

1. Require the router's verified REST stack identity, membership, repository,
   target, and full result SHA for every relevant merged PR. The PR endpoint is
   `GET /repos/{owner}/{repo}/pulls/{pull_number}`; its `.stack` object supplies
   `.id`, `.number`, `.size`, `.position`, and `.base.ref`. Use `.stack.number`
   for `GET /repos/{owner}/{repo}/stacks/{stack_number}`. Cross-check stack
   `.id`, `.number`, and `.base.ref` against the PR `.stack` values, and use
   stack `.pull_requests[].number` only for membership. Do not treat the
   member-array order as stack order: order by the individually fetched full
   PRs' one-based `.stack.position`, checked against `.stack.size`; position 1
   is the bottom. A null PR `.stack.base.sha` does not invalidate the verified
   `.stack.base.ref`. Do not take an individual merge result from a stack
   summary member.
   2. Verify each relevant individual full PR's `.merged`, `.merged_at`, and
   full 40-hex `.merge_commit_sha`, along with its stack identity and position.
   The bottom PR's ordinary `.base.ref` must equal the stack `.base.ref`. Pass
   that bottom PR's full URL to the existing helper. Preserve each relevant
   PR's own exact `.merge_commit_sha` for its later correlation.
   3. Confirm the recorded reference checkout is clean and on the stack target.
   Fetch the target from `origin` and require each relevant full PR result SHA
   to be an ancestor of the fetched target commit. Any missing/unreachable
   result, unsafe checkout, or fetch failure blocks synchronization and all new
   correlations. Do not use an intermediate base, PR head, stack tip, or guessed
   SHA in place of the target or a reported result.
   4. If no successful synchronization is recorded for this repository and stack,
   invoke `sync-reference` exactly once with the verified bottom PR URL and
   recorded reference checkout. Its existing contract revalidates that PR,
   fetches its base, verifies its merge result and current checkout ancestry,
   and performs one fast-forward-only pull. Do not replace, wrap, or modify the
   helper for stack handling. If synchronization is already confirmed, do not
   invoke it again.
   5. Before correlation, require every relevant result locally reachable from
   the recorded checkout after the successful sync (or confirmed prior sync).
   The router then invokes the existing `mutate-bead close <item> --commit <full-PR-
   result-SHA> <stack-target>` interface only for outstanding, verified
   concrete associations. That helper checks local ancestry and does not fetch.
   A result or correlation failure leaves prior successes intact, reports
   completed and pending phases, and blocks cleanup.

An already-up-to-date target is not a reason to repeat a recorded successful
sync. On resumption, reuse verified completed member correlations and local
reachability, and process only outstanding members; closed Bead status alone
does not establish that its correlation succeeded. Do not offer cleanup until
every required stack correlation succeeds. Once they do, retain the usual
eligibility, exact-target consent, and disposal safeguards below. Ordinary PR
and local-integration synchronization and cleanup behavior is unchanged.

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
