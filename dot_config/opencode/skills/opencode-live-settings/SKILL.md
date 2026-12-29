---
name: opencode-live-settings
description: Change a live OpenCode setting or experimental flag, including requests like “change the side_threads expermintal flag in my live config.” Do not use for custom-agent changes such as “change my custom reviewer agent.”
---

# OpenCode Live Settings

Use this skill only for changes to live OpenCode settings, not custom-agent edits.

Identify the exact setting, its owning configuration, and the requested value before writing. Route by setting ownership, not by a shared prefix such as `experimental`:

- Server setting `experimental.side_threads` belongs in `~/.config/opencode/portable.jsonc`.
- CLI/TUI setting `experimental.new-designs` belongs in `~/.config/opencode/cli.json`.

If the setting, its destination, or the requested value is unclear, ask the user before writing. In particular, a request to change `side_threads` does not say whether to enable or disable it; do not guess.

Edit only the requested value in the relevant managed live file, preserving unrelated content. Do not read or edit `~/.config/opencode/opencode.jsonc`, secrets, authentication, provider-local data, or repository templates. Do not make custom-agent changes.
