---
name: opencode-live-settings
description: Change a live OpenCode setting or experimental flag, including requests like “change the side_threads expermintal flag in my live config.” Do not use for custom-agent changes such as “change my custom reviewer agent.”
---

# OpenCode Live Settings

Use this skill only for changes to live OpenCode settings, not custom-agent edits.

Identify the exact key and requested value. Check the current OpenCode server schema and CLI/TUI documentation to determine which surface owns the key. Don’t infer ownership from `experimental` or from which file already contains the key.

Use `~/.config/opencode/portable.jsonc` for server settings and `~/.config/opencode/cli.json` for CLI/TUI settings. **Examples:** `experimental.side_threads` is a server setting; `experimental.new-designs` is a CLI/TUI setting.

If the ownership evidence is missing or conflicting, or the requested value is unclear, ask the user before writing. In particular, a request to change `side_threads` does not say whether to enable or disable it; do not guess.

Edit only the requested value in the relevant managed live file, preserving unrelated content. Do not read or edit `~/.config/opencode/opencode.jsonc`, secrets, authentication, provider-local data, or repository templates. Do not make custom-agent changes.
