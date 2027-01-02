---
name: read-bead
description: Check a live canonical Bead and conditionally deliver its specification.
---

`read-bead <exact-canonical-id>` is the normal check, including corrections,
follow-ups, and known amendments; changed text is delivered automatically.
Add `--metadata` when current operational fields are needed; the same live
lookup returns present non-description fields and compact relationships.
Missing fields are unknown, not empty.

Every required pickup needs an authoritative freshness check. Not every pickup needs another copy of the specification.

`read-bead` is stateful within a session. A successful full read records the description hash. Subsequent reads of an unchanged description return a notice instead of the description, even when piped into another command. When programmatic extraction is required, capture and reuse the output of the initial read rather than invoking the helper again.

Follow each exact `Continue with:` command, one standalone call at a time,
until `Complete`; concatenate page bodies in order and exclude framing. On a
version mismatch, discard the partial assembly and restart the initial call.
Do not act on partial output. Use `--force` only when this session actually lacks complete specification text. After context compaction, recover each required specification using `read-bead <id> --force`, completing all pages. Successful recovery restores normal conditional-read behavior for that record. A previous compaction does not justify subsequent forced reads unless the complete specification has again been lost. No preliminary normal check is needed for
known context loss; `--force` is not a freshness check or continuation.
Reuse an unchanged result only while the complete specification remains in
this session's context; never rely on another session.

A receipt or flush does not prove model consumption. If a bounded page is
itself incomplete, use only permitted exact-output recovery; otherwise stop.
For identities that permit it, local helper failure alone may use their
fallback; failed or unverifiable Hub reads never permit stale content. Managed
identity access and failure policy belong to that identity.
