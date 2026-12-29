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

If a read reports a truncated result, recover the missing text from the
complete saved tool output for that invocation in sections as needed. Do not
accept an incomplete description on an unchanged notice. If the saved complete
output is unavailable, rerun with `--force`. Stop and report if complete
recovery remains impossible. If the helper is unavailable or fails locally before completing a Hub read,
use `wbd show <exact-canonical-id> --json` directly and verify the returned
record. If the authoritative Hub read fails or cannot be verified, stop; do not
proceed using stale content.
