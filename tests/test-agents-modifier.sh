#!/usr/bin/env bash
set -euo pipefail

source_dir=${SOURCE_DIR:-$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)}
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
cache=${CHEZMOI_TEST_CACHE:-$root/cache}

modifier="$root/modify.sh"
disabled_modifier="$root/modify-disabled.sh"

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
grep -Fxq '# Existing user guidance' "$root/enabled"
grep -Fxq 'Preserve this unrelated instruction.' "$root/enabled"
! grep -Fq 'stale managed content' "$root/enabled"
sh "$modifier" <"$root/enabled" >"$root/enabled-second"
cmp -s "$root/enabled" "$root/enabled-second"

sh "$disabled_modifier" <"$root/enabled" >"$root/disabled"
! grep -Fq '<!-- portable-beads-hub:start -->' "$root/disabled"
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
grep -Fxq 'Preserve this deployed instruction.' "$enabled_home/.config/opencode/AGENTS.md"

disabled_home=$(apply_fixture beads-integration-disabled)
grep -Fxq 'Preserve this deployed instruction.' "$disabled_home/.config/opencode/AGENTS.md"
