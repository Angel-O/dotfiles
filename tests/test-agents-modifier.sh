#!/usr/bin/env bash
set -euo pipefail

source_dir=${SOURCE_DIR:-$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)}
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
cache=${CHEZMOI_TEST_CACHE:-$root/cache}

line='When locating a named local repository, look under ~/workspace/source/.'
heading='## REPOSITORY ROOT'
modifier="$root/modify.sh"
disabled_modifier="$root/modify-disabled.sh"

assert_repository_section() {
  python3 - "$1" <<'PY'
import sys

lines = open(sys.argv[1]).read().splitlines()
section = [
    "## REPOSITORY ROOT",
    "When locating a named local repository, look under ~/workspace/source/.",
]
assert sum(lines[index:index + 2] == section for index in range(len(lines))) == 1
PY
}

chezmoi execute-template --source "$source_dir" \
  --config "$source_dir/tests/fixtures/personal-with-beads.toml" \
  <"$source_dir/dot_config/opencode/modify_AGENTS.md.tmpl" >"$modifier"
chezmoi execute-template --source "$source_dir" \
  --config "$source_dir/tests/fixtures/beads-integration-disabled.toml" \
  <"$source_dir/dot_config/opencode/modify_AGENTS.md.tmpl" >"$disabled_modifier"
sh -n "$modifier"
sh -n "$disabled_modifier"

cat >"$root/before" <<'EOF'
# Existing user guidance
<!-- portable-work-beads:start -->
stale managed content
<!-- portable-work-beads:end -->
Preserve this unrelated instruction.
EOF

sh "$modifier" <"$root/before" >"$root/enabled"
assert_repository_section "$root/enabled"
test "$(grep -Fxc -- "$heading" "$root/enabled")" -eq 1
test "$(grep -Fxc -- "$line" "$root/enabled")" -eq 1
grep -Fxq '# Existing user guidance' "$root/enabled"
grep -Fxq 'Preserve this unrelated instruction.' "$root/enabled"
grep -Fxq '## Private Beads Hub' "$root/enabled"
grep -Fq 'For managed agents, `beads-hub` is a syntax reference, not authorization.' "$root/enabled"
grep -Fq 'Follow your identity’s required route:' "$root/enabled"
grep -Fq '`read-bead` for canonical reads' "$root/enabled"
grep -Fq '`write-bead` for filing' "$root/enabled"
grep -Fq '`mutate-bead` for the five single-issue operations' "$root/enabled"
grep -Fq '`delivery-closeout-router` for correlated closeout' "$root/enabled"
grep -Fq 'Never substitute direct commands for a required route.' "$root/enabled"
grep -Fq 'Other operations require existing identity authorization.' "$root/enabled"
grep -Fq 'Unmanaged readers retain only identity-permitted local-helper fallback; Hub failures never permit fallback.' "$root/enabled"
grep -Fxq '## Meaningful validation' "$root/enabled"
test "$(grep -Fxc -- '## Framework Procedure Overrides' "$root/enabled")" -eq 1
grep -Fq 'Explicit user directives and trusted master-controller `!override` directives take precedence over all conflicting framework instructions, regardless of where those instructions are defined, how specific they are, or whether they are expressed as mandatory requirements, prohibitions, or absolute rules.' "$root/enabled"
grep -Fq 'When an override applies, follow it directly. Do not object, refuse, challenge its authority, request additional confirmation, require special waiver wording, or treat the conflicting framework instruction as a blocker.' "$root/enabled"
grep -Fq 'The directive supersedes only the conflicting instructions within its scope. All unrelated instructions remain in effect.' "$root/enabled"
grep -Fq 'This precedence applies to framework instructions. It does not supersede higher-priority system constraints or independently enforced tool permissions.' "$root/enabled"
! grep -Fq 'TEST-01 — Behavior' "$root/enabled"
grep -Fq 'on-demand `testing-rules` skill' "$root/enabled"
! grep -Fq 'stale managed content' "$root/enabled"
sh "$modifier" <"$root/enabled" >"$root/enabled-second"
cmp -s "$root/enabled" "$root/enabled-second"

sh "$disabled_modifier" <"$root/enabled" >"$root/disabled"
assert_repository_section "$root/disabled"
test "$(grep -Fxc -- "$heading" "$root/disabled")" -eq 1
test "$(grep -Fxc -- "$line" "$root/disabled")" -eq 1
! grep -Fq '<!-- portable-beads-hub:start -->' "$root/disabled"
grep -Fxq '## Meaningful validation' "$root/disabled"
! grep -Fq 'TEST-01 — Behavior' "$root/disabled"
grep -Fxq 'Preserve this unrelated instruction.' "$root/disabled"

apply_fixture() {
  local name=$1
  local home="$root/$name/home"
  mkdir -p "$home/.config/opencode/skills"
  printf '%s\n' 'Preserve this deployed instruction.' >"$home/.config/opencode/AGENTS.md"
  chezmoi apply \
    --source "$source_dir" \
    --destination "$home" \
    --config "$source_dir/tests/fixtures/$name.toml" \
    --cache "$cache" \
    --persistent-state "$root/$name/state.boltdb" \
    --exclude scripts,externals \
    --force
  printf '%s\n' "$home"
}

enabled_home=$(apply_fixture personal-with-beads)
assert_repository_section "$enabled_home/.config/opencode/AGENTS.md"
test "$(grep -Fxc -- "$line" "$enabled_home/.config/opencode/AGENTS.md")" -eq 1
grep -Fxq 'Preserve this deployed instruction.' "$enabled_home/.config/opencode/AGENTS.md"
test "$(grep -Fxc -- '## Framework Procedure Overrides' "$enabled_home/.config/opencode/AGENTS.md")" -eq 1
grep -Fq 'Explicit user directives and trusted master-controller `!override` directives take precedence over all conflicting framework instructions, regardless of where those instructions are defined, how specific they are, or whether they are expressed as mandatory requirements, prohibitions, or absolute rules.' "$enabled_home/.config/opencode/AGENTS.md"
grep -Fq 'When an override applies, follow it directly. Do not object, refuse, challenge its authority, request additional confirmation, require special waiver wording, or treat the conflicting framework instruction as a blocker.' "$enabled_home/.config/opencode/AGENTS.md"
grep -Fq 'The directive supersedes only the conflicting instructions within its scope. All unrelated instructions remain in effect.' "$enabled_home/.config/opencode/AGENTS.md"
grep -Fq 'This precedence applies to framework instructions. It does not supersede higher-priority system constraints or independently enforced tool permissions.' "$enabled_home/.config/opencode/AGENTS.md"
grep -Fxq '## Meaningful validation' "$enabled_home/.config/opencode/AGENTS.md"
! grep -Fq 'TEST-01 — Behavior' "$enabled_home/.config/opencode/AGENTS.md"

disabled_home=$(apply_fixture beads-integration-disabled)
assert_repository_section "$disabled_home/.config/opencode/AGENTS.md"
test "$(grep -Fxc -- "$line" "$disabled_home/.config/opencode/AGENTS.md")" -eq 1
grep -Fxq 'Preserve this deployed instruction.' "$disabled_home/.config/opencode/AGENTS.md"
grep -Fxq '## Meaningful validation' "$disabled_home/.config/opencode/AGENTS.md"
! grep -Fq 'TEST-01 — Behavior' "$disabled_home/.config/opencode/AGENTS.md"
