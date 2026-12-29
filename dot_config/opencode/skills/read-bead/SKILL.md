---
name: read-bead
description: Check and conditionally deliver a canonical Bead specification.
---

For every required specification check, run `read-bead <exact-canonical-id>`.
Use `read-bead <exact-canonical-id> --force` after compaction or when any part
of the full specification is no longer in context. Never rely on a hash,
summary, inherited copy, or another session's read.

The command checks the live authoritative Bead and returns its complete current
description on the first check, after a description change, and when forced.
An unchanged response means only that the live description matches what this
session previously delivered; it is safe to reuse only while the full
specification remains in context.

If the command reports a truncated result, recover the missing text from the
complete saved tool output for that invocation in sections as needed. Do not
accept an incomplete description on an unchanged notice. If the saved complete
output is unavailable, rerun with `--force`. Stop and report if complete
recovery remains impossible. A failed or unusable read is not a successful
specification check; do not proceed using stale content.
