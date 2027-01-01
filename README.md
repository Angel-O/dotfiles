# Portable Development Environment

This repository makes a customized macOS terminal and AI-assisted development environment reproducible with chezmoi.

The source state is modular: Ghostty, Helix, Warp, Herdr, OpenCode, Starship, Zsh, Git, and Beads can be enabled independently. Personal/work role data and module choices live only in each machine's local chezmoi configuration.

## Documents

| Document | Purpose |
| --- | --- |
| [INVENTORY.md](INVENTORY.md) | Verified inventory and approved treatment of each artifact |
| [REQUIREMENTS.md](REQUIREMENTS.md) | Consolidated requirements and constraints |
| [DECISIONS.md](DECISIONS.md) | Decisions made so far and their rationale |
| [DESIGN.md](DESIGN.md) | Implemented repository and machine-profile design |
| [WORKFLOW.md](WORKFLOW.md) | Adoption, restoration, and synchronization workflow |
| [OPEN-QUESTIONS.md](OPEN-QUESTIONS.md) | Remaining rollout and validation questions |
| [docs/opencode-agent-orchestration.md](docs/opencode-agent-orchestration.md) | Custom OpenCode agent roles and lifecycle |

## Current Phase

The modular chezmoi source and Docker integration harness are implemented, published, and validated on real source and target machines.

The inventory uses these classifications:

| Classification | Meaning |
| --- | --- |
| Track | Store the portable file directly in chezmoi |
| Template | Render machine-specific content from chezmoi data |
| Regenerate | Recreate with a package manager or native installer |
| Local | Preserve independently on each machine |
| Ignore | Do not synchronize generated or runtime state |
| Remove | Obsolete or unsafe configuration to remove separately |
| Decide | Requires an explicit decision; no reviewed inventory item should remain here |

## Modules

| Module | Scope |
| --- | --- |
| `ghostty` | XDG config, Ghostty cask, Hack, and JetBrains Mono |
| `helix` | Authored XDG configuration with the shared `dracula_at_night` theme |
| `warp` | Option/Meta policy and opt-in OpenCode V2 integration; does not install Warp |
| `herdr` | Herdr core, shared config, and machine-selected plugins |
| `opencode` | Portable config layer, launcher, local plugins, commands, and skills; does not install the OpenCode executable |
| `starship` | Starship, themes, selector, and `stheme` support |
| `shell` | Zsh fragments, Oh My Zsh, FZF, Zoxide, and cross-tool hooks |
| `git` | Non-destructive portable include, worktree aliases, and ignore rules |
| `beads` | Optional private global task store and Viewer-owned `wbd`/`wbv` commands on either role |

The `opencode` module installs the V2-native environment-protection plugin plus the repository-managed `grilling` skill and pinned `ponytail` and `explain-this` skills. Explain-this is managed at `~/.config/opencode/skills/explain-this` from five raw files at an immutable upstream commit, adopting an existing installation at those paths. Its builder requires Node.js 18 or newer when generating a review; Node is not installed by this module. It also installs the additive custom agent set described in [the orchestration specification](docs/opencode-agent-orchestration.md) and the thin manual orchestration commands. These agents do not alter built-in agent definitions. OpenCode V2 renders Mermaid natively; the unrestricted `terminal-mermaid` skill provides reusable diagram selection, syntax, and viewport guidance. The pinned Plannotator plugin provides browser-based plan review to built-in `plan` and custom `architect`, while Quota uses its V2-compatible release. The architect's browser review does not replace its mandatory question-based final approval or authorize implementation. The pinned `opencode-handoff` plugin adds `/handoff` prompts using upstream review and file-attachment defaults; it requires OpenCode v2.1.2 or newer. The approved `orchestration-tracking` release asset is downloaded from a public GitHub URL, checksum-verified, and switched into place atomically; one native V2 string entry in plural `plugins` targets `../../.local/share/opencode/orchestration-tracking/src`, the managed loader-entrypoint directory containing `index.ts`, rather than the package root. Configured local plugin directories must contain their loader-discoverable `index.ts`; local plugin directories use strings by default, while object form is reserved for genuinely required non-default options. OpenCode history uses the Memex CLI and the managed `memex-quick-search` skill for simple unrestricted lookups, with `memex-search` available for explicit advanced escalation. Both use only `Bash(memex:*)`, not MCP. When selected with Herdr, the Plannotator Herdr plugin binds `prefix+ctrl+p` to `annotate.last-newest`, and the Memex plugin binds `prefix+ctrl+m` to its session palette. Published plugins are declared once in the managed portable configuration.

When OpenCode or the Herdr Memex plugin is selected, setup installs the Renovate-pinned Memex CLI release to `~/.local/bin` on macOS arm64, verifies its release checksum, and reconciles it on apply. The existing shell PATH puts that binary ahead of Homebrew, so a previously installed Homebrew copy is left in place but no longer owns the command. Other platforms retain the Homebrew-managed CLI; upstream currently publishes no macOS x86_64 CLI asset, so those installs do not receive Renovate-driven CLI upgrades. A pre-existing unmanaged `~/.local/bin/memex` is preserved and causes setup to stop rather than overwrite it.

OpenCode uses the managed dark-only native V2 `tokyonight-mauve` theme. Its rendered dark surfaces are pinned to OpenCode V2.0.28's bundled `packages/tui/src/theme/assets/tokyonight.json` Tokyo Night baseline, materialized as a complete native V2 document using OpenCode's V2 `migrateV1` derivation. Only shared primary interactive states move from Azure to mauve `#C099FF`, including focused/selected actions and hovered/focused/pressed/selected form fields. Non-interactive informational feedback, syntax functions, and Markdown links, list items, and images explicitly retain the baseline Azure reference `#82AAFF`; backgrounds, foregrounds, diffs, borders, and other syntax/Markdown colors remain pinned baseline values. Keep the full artifact in sync with the upstream theme schema when updating OpenCode; do not replace it with a V1 compatibility file or runtime override. Normal composer rails follow the active agent color: `orchestrator` `#C099FF`, `build` `#82AAFF`, built-in `plan` `#FF966C`, `architect` `#C3E88D`, and `worker` `#FF757F`. Built-in `plan` is overridden independently of the custom architect role.

The portable OpenCode configuration starts new sessions with the custom `orchestrator` agent. For architecture-backed decomposition, the architect owns the proposal; the canonical DEC-01–DEC-05 rules are installed as the managed `decomposition-rules` skill, with independent reviewer assessment before publication or launch. The architect owns decomposition and publication after independent review. Paired implementation reviewers also use a dedicated scope/complexity child to assess candidate corrections against task and epic goals, including cumulative drift; it does not inspect repository code, and the orchestrator retains final correction authorization. When project instructions request it, the reviewer can invoke a code-style child to assess supplied changes against supplied style rules; style review is not a universal gate.

### Per-machine agent model selectors

The managed launcher supplies these defaults only when the corresponding environment variable is absent:

| Agent | Variable | Default selector |
| --- | --- | --- |
| `orchestrator` | `OPENCODE_AGENT_MODEL_ORCHESTRATOR` | `openai/gpt-5.6-terra#high` |
| `integration` | `OPENCODE_AGENT_MODEL_INTEGRATION` | `openai/gpt-5.6-luna#medium` |
| `investigator` | `OPENCODE_AGENT_MODEL_INVESTIGATOR` | `openai/gpt-5.6-sol#medium` |
| `reviewer` | `OPENCODE_AGENT_MODEL_REVIEWER` | `openai/gpt-6-astra#medium` |
| `scope-complexity-reviewer` | inherits `reviewer` | `openai/gpt-6-astra#medium` |
| `code-style-reviewer` | `OPENCODE_AGENT_MODEL_CODE_STYLE_REVIEWER` | `openai/gpt-6.1-sol#medium` |
| `test-scope-reviewer` | `OPENCODE_AGENT_MODEL_TEST_SCOPE_REVIEWER` | `openai/gpt-5.6-luna#medium` |
| `worker` | `OPENCODE_AGENT_MODEL_WORKER` | `openai/gpt-5.6-luna#high` |
| `architect` | `OPENCODE_AGENT_MODEL_ARCHITECT` | `openai/gpt-5.6-sol#high` |

To customize one target without editing managed files, use an unmanaged launcher that exports the complete OpenCode selector before calling the repository launcher:

```zsh
#!/usr/bin/env zsh
export OPENCODE_AGENT_MODEL_WORKER='openai/gpt-5.6-luna#medium'
exec "$HOME/.local/bin/opencode-env" "$@"
```

The selector is one scalar `provider/model#variant`; the variant must be supported by the selected model. Other agents keep their managed defaults, ordinary launcher use still sets `OPENCODE_CONFIG` to the managed portable configuration, and `~/.config/opencode/env.local` remains optional. After changing an override, invoke `/restart-opencode-env`; after interruption, check its status receipt before retrying. Confirm activation only when the restart succeeded and the shared-server API reports the requested selector. Existing session selections remain unchanged.

The repository-local `.opencode/commands/align-portable-config.md` command is intentionally excluded from chezmoi. It compares only the managed `portable.jsonc` and `cli.json` surfaces, and delegates confirmed live-to-portable selections without becoming part of the portable setup.

When the `warp` module is enabled, `~/.warp/settings.toml` is modified rather than tracked in full: left Option sends Alt/Meta for terminal keybindings, while right Option remains available for macOS character entry. Enabling it also opts the portable OpenCode V2 configuration into the pinned official Warp plugin when the OpenCode module is managed. The module does not install Warp. When disabled, chezmoi does not manage, alter, or delete existing Warp settings. Warp hot-reloads `settings.toml`; smoke-test the enabled policy by confirming `Alt+T` reaches the shell or application instead of producing `†`.

The `beads` module is optional for both personal and work roles. It installs Go and `jq`, then builds exact, compatible commits from the `Angel-O/beads` and `Angel-O/beads_viewer` forks and atomically installs `bd`, `bv`, `wbd`, and `wbv` under `~/.local/bin`. All four builds complete before any live binary is replaced; each file is then replaced by a same-filesystem rename, and the joint revision stamp is written last so an interrupted update is retried. The Beads build uses the fork's required CGO and pure-Go regex settings and is ad-hoc signed on macOS. The Viewer checkout also supplies migration scripts installed under `~/.local/libexec/beads-viewer`, so they remain available after the temporary clones are removed. The managed `~/.config/bv/config.yaml` starts interactive boards with empty columns hidden; pressing `e` still changes visibility only for the current session. Run `wbd bootstrap` explicitly once, optionally with `--prefix <prefix>`, to create the private Hub store and Viewer configuration. `wbd` is always Hub-only; bare `wbv` is for humans, while agents use the fork-owned `beads-hub` policy and `beads-hub-closeout` workflow from the same pinned Viewer commit and explicitly select Hub mode. No `.beads`, hooks, team files, or project agent guidance are added to source repositories. Disabling the module stops future installation and management without deleting installed commands, the private store, configuration, ledger, or migration backups. Removing the Homebrew Beads declaration does not uninstall an existing formula; managed shells resolve the pinned `~/.local/bin/bd` first.

Migrations are explicit operator actions and are never run by chezmoi. For an existing Hub store, run:

```sh
~/.local/libexec/beads-viewer/migrate-beads-hub-prefix.sh
```

For the one-time migration from the legacy `~/.local/share/beads/work` layout, run:

```sh
~/.local/libexec/beads-viewer/migrate-beads-work-to-hub.sh
```

## Integrations

| Integration | Scope |
| --- | --- |
| `opencodeBeads` | OpenCode installation of the repo-managed `write-bead` authoring skill, pinned fork-owned `beads-hub` and `beads-hub-closeout` skills, marker-managed user `~/.config/opencode/AGENTS.md` guidance, and the Herdr-backed `orchestrate-task` and `orchestrate-epic` commands |

When both the `herdr` and `opencode` modules are enabled on the work role, `/add-linear-id <ISSUE-ID>` is managed there and excluded from personal-role rendering. It sets the current Herdr tab base and prefixes the current OpenCode session title without Linear access; the tab base remains independent of the OpenCode process. Exclusion is not cleanup: copies installed during the initial shared rollout remain local and require explicit removal if desired. Generic Herdr Labels availability is unchanged on both roles.

The `opencodeBeads` integration is offered after enabling `beads` on either role and defaults to enabled. It assumes the OpenCode executable is already available, whether installed externally or accompanied by the separate `opencode` configuration module. Enabling both is supported: the integration installs the repo-managed `write-bead` authoring contract and the Viewer-owned `beads-hub` and `beads-hub-closeout` skills, including the closeout validation helper, at the same commit as the binaries and owns its `portable-beads-hub` marked user guidance. The Viewer `skills/` tree is fetched as one pinned archive into the existing OpenCode skills directory, preserving upstream relative paths so compatible new files arrive with the next pin update. The external Hub pin and source remain independent of `write-bead`. When Herdr is also enabled, the integration manages exactly `orchestrate-task` and `orchestrate-epic` under `commands/`; managed creation and child publication invoke the approved tracker creation call only after their validated Hub success points, explicit existing-work selection invokes the select call after validation, and primary architect/worker launchers write exact-session descriptors before startup. Metadata-write failure is non-blocking. Managed guidance invokes tracker closeout only after successful Hub closeout, never for failed or partial closeout. Applying this transition removes the former `orchestrate` and `orchestrate-bead` commands, replaces the former `work-beads` skill and marker block, and leaves unrelated files untouched. With an external OpenCode installation, no general OpenCode configuration or launcher is managed. Disabling the integration removes the installed skills, the managed commands, and only its own current or legacy AGENTS marker block; unrelated OpenCode files and user guidance remain untouched. Future agent adapters, such as `codexBeads`, should follow the same independent integration pattern rather than becoming Beads module or package-installation concerns.

## Safe Validation

The primary integration test runs entirely inside Docker:

```sh
bash tests/run-docker.sh
```

It renders synthetic personal, work, Ghostty-only, Helix-only, Warp-only, plugin-disabled Herdr, externally managed OpenCode with `opencodeBeads`, disabled-adapter, and legacy pre-integrations homes; verifies work-owned superset files survive; validates templates and syntax; applies twice; checks the paired Beads/Viewer installer and pinned skill deployment; and scans public source for known private identifiers. It does not test macOS GUI behavior, execute network package/plugin/fork installers, initialize a real Beads store, or duplicate fork-owned product tests.

The environment-protection plugin behavior check is standalone and uses the host Node.js runtime; run it with:

```sh
bash tests/test-env-protection.sh
```

Tests should assert observable behavior rather than source spelling or instructional copy. For example, run a hook through a fake host and check registration, rejection, permitted inputs, and disposal instead of grepping its implementation; omit assertions for prose-only diagnostics. Keep exact comparisons when the data itself must be preserved, such as reassembled page bytes. Before adding an assertion, ask: what regression would it catch, and would a harmless wording or refactor change still pass? If there is no meaningful behavioral or data contract, omit the assertion.

Pull requests and pushes to `main` run `bash tests/run-docker.sh` on GitHub's standard hosted `ubuntu-24.04` x64 runner. Docker supplies the matching `TARGETARCH` to the Alpine test image, so CI downloads chezmoi's amd64 musl build while local Apple Silicon runs continue to use arm64. Standard GitHub-hosted runners require no additional service and are free for public repositories; private repositories consume the owner's plan allowance and may be billed after its included Actions minutes are exhausted. See GitHub's [hosted runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) and [Actions billing documentation](https://docs.github.com/en/billing/managing-billing-for-your-products/managing-billing-for-github-actions/about-billing-for-github-actions).

## Dependency Updates

The hosted [Mend Renovate GitHub App](https://github.com/apps/renovate) manages GitHub-sourced Herdr plugin refs, both Beads runtime fork pins, and the tracker and Memex CLI release tags and asset checksums in `.chezmoidata.toml`. The tracker asset filename is derived from its tag and fetched from GitHub without authenticated API or CLI access. The local Elio and Hub Viewer plugins are vendored and are not Renovate dependencies. If the app is not enabled, install it for this GitHub account and grant it access to this repository; no self-hosted workflow is required.

Renovate opens one grouped `Herdr plugins` PR for GitHub-sourced plugin updates. Release-tag pins follow newer GitHub tags, while plugin commit pins follow their configured branches; tracker updates also refresh the matching release-asset checksum. The exact Beads and Viewer commits follow their configured feature branches and share one `Beads runtime` update group because they form a compatibility pair. Review the resulting pair, including an unchanged companion pin when only one branch advances, and merge only after Docker validation passes. Renovate PRs are not automerged. `INVENTORY.md` intentionally records pin policy rather than duplicating exact refs.

## Machine Workflows

Homebrew and chezmoi are prerequisites. Select one or more modules and offered integrations when prompted. When Herdr is enabled, select each managed plugin independently. Disabling a module, integration, or Herdr plugin selection stops future management and installation; it does not uninstall packages or live plugins.

`chezmoi init --source <path> --prompt` both regenerates the machine-local configuration and persists that checkout as the source. Run it on first setup, when changing module selections, or when chezmoi reports that the config template changed. It is not required for routine updates.

Existing personal installations must run this command once after receiving cross-role Beads support and answer the Beads prompt. During prompted initialization, both roles are always asked about Beads and, when it is enabled, the OpenCode integration; current canonical values are the prompt defaults rather than suppressing either prompt.

### Source Machine

The source machine uses the canonical checkout at `~/workspace/source/dotfiles`. For first setup or a configuration-schema change:

```sh
source_dir="$HOME/workspace/source/dotfiles"

git -C "$source_dir" pull --ff-only
bash "$source_dir/tests/run-docker.sh"

chezmoi init --source "$source_dir" --prompt
chezmoi source-path
chezmoi cat-config

"$source_dir/scripts/backup-home-paths.sh"

chezmoi diff
chezmoi apply --dry-run --verbose --no-tty --no-pager
chezmoi apply --verbose --no-tty --no-pager
chezmoi diff --exclude scripts
```

For routine source-machine updates, use the persisted source and omit `init`:

```sh
source_dir="$(chezmoi source-path)"

git -C "$source_dir" pull --ff-only
bash "$source_dir/tests/run-docker.sh"
"$source_dir/scripts/backup-home-paths.sh"

chezmoi cat-config
chezmoi diff
chezmoi apply --dry-run --verbose --no-tty --no-pager
chezmoi apply --verbose --no-tty --no-pager
chezmoi diff --exclude scripts
```

### Target Machine

On an already initialized target machine, pull the configured checkout before rendering or applying changes:

```sh
source_dir="$(chezmoi source-path)"

git -C "$source_dir" pull --ff-only
"$source_dir/scripts/backup-home-paths.sh"

chezmoi cat-config
chezmoi diff
chezmoi apply --dry-run --verbose --no-tty --no-pager
chezmoi apply --verbose --no-tty --no-pager
chezmoi diff --exclude scripts
```

If the pull introduces a changed chezmoi config template, regenerate the target's local selections after pulling and before `cat-config` or `diff`:

```sh
chezmoi init --source "$source_dir" --prompt
```

Do not pass `--no-tty` to `init --prompt`, which intentionally requires user input. Use `--no-tty` for the dry run and final apply to prevent chezmoi from acquiring an interactive terminal unexpectedly, and `--no-pager` so verbose output cannot pause invisibly in `less` waiting for input. Plain `chezmoi diff` includes recurring `run_before_*` and `run_after_*` scripts as virtual additions because they run on every apply. The final `chezmoi diff --exclude scripts` checks managed-file drift and should produce no output; run focused smoke tests afterward for affected applications, packages, and plugins. See [WORKFLOW.md](WORKFLOW.md) for backup, adoption, and reconciliation details.

## Privacy

The source is intended to be safe for a future public repository. It omits personal identities, usernames, credentials, API keys, internal endpoints, account data, and machine identifiers. OpenCode authentication, private work configuration, Herdr/OpenCode histories, caches, logs, and sessions remain unmanaged.
