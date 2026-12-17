#!/usr/bin/env bash
set -Eeuo pipefail

source_dir=${SOURCE_DIR:-$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)}
root=/tmp/dotfiles-memex-test
rm -rf "$root"
mkdir -p "$root/bin" "$root/home"
cache=${CHEZMOI_TEST_CACHE:-$root/cache}

sha256_file() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{print $1}'
  else
    shasum -a 256 "$1" | awk '{print $1}'
  fi
}

assert_contains() {
  local file=$1 text=$2
  grep -Fq -- "$text" "$file" || {
    printf 'expected %s to contain: %s\n' "$file" "$text" >&2
    exit 1
  }
}

assert_not_contains() {
  local file=$1 text=$2
  if grep -Fq -- "$text" "$file"; then
    printf 'expected %s not to contain: %s\n' "$file" "$text" >&2
    exit 1
  fi
}

render() {
  local fixture=$1 output=$2
  mkdir -p "$output"
  chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/$fixture.toml" \
    <"$source_dir/run_before_10-install-packages.sh.tmpl" >"$output/packages.sh"
  chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/$fixture.toml" \
    <"$source_dir/run_after_19-install-memex-cli.sh.tmpl" >"$output/installer.sh"
  chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/$fixture.toml" \
    <"$source_dir/run_after_20-install-memex-skill.sh.tmpl" >"$output/skill.sh"
  chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/$fixture.toml" \
    <"$source_dir/.chezmoitemplates/Brewfile.tmpl" >"$output/Brewfile"
  chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/$fixture.toml" \
    <"$source_dir/dot_config/opencode/portable.jsonc.tmpl" >"$output/portable.json"
  chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/$fixture.toml" \
    <"$source_dir/dot_config/herdr/config.toml.tmpl" >"$output/herdr.toml"
  chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/$fixture.toml" \
    <"$source_dir/run_after_30-install-herdr-plugins.sh.tmpl" >"$output/herdr.sh"
  sh -n "$output/packages.sh" "$output/installer.sh" "$output/skill.sh" "$output/herdr.sh"
  python3 -c 'import sys,tomllib; tomllib.load(open(sys.argv[1], "rb"))' "$output/herdr.toml"
  jq empty "$output/portable.json"
}

render personal "$root/personal"
skill="$source_dir/dot_config/opencode/skills/memex-quick-search/SKILL.md"
test -f "$skill"
assert_contains "$skill" 'name: memex-quick-search'
assert_contains "$skill" 'allowed-tools: Bash(memex:*)'
assert_contains "$skill" 'memex search "<one query>" --unique-session --limit 1 --fields session_id,ts,role,snippet --format toon --non-interactive'
assert_contains "$skill" 'memex search "<one query>" --unique-session --limit 1 --fields session_id,ts,role,snippet,record_id,machine --format toon --non-interactive'
assert_not_contains "$skill" '--cwd .'
assert_contains "$skill" 'Only when verification or surrounding context is needed'
assert_contains "$skill" 'query with identifiers included:'
assert_contains "$skill" 'Use the returned `record_id` and `machine` for bounded follow-up.'
assert_contains "$skill" 'Stop when the result is direct and unambiguous.'
assert_contains "$skill" 'memex show --record-id <record_id> --machine <machine_id> --non-interactive'
assert_contains "$skill" 'memex context --record-id <record_id> --machine <machine_id> --before 1 --after 1 --max-chars 4000 --non-interactive'
assert_contains "$skill" 'Do not use `memex session` for ordinary lookup or read a full session.'
assert_contains "$skill" 'ambiguous discovery'
assert_contains "$skill" 'multi-session synthesis'
assert_contains "$skill" 'transcript reconstruction'
assert_contains "$skill" 'analogous-work'
assert_contains "$skill" 'investigation'
managed=$(chezmoi managed --source "$source_dir" --config "$source_dir/tests/fixtures/personal.toml" --cache "$cache" --exclude externals --include files)
printf '%s\n' "$managed" | grep -Fxq '.config/opencode/skills/memex-quick-search/SKILL.md'

coexist_home="$root/coexist-home"
mkdir -p "$coexist_home/.agents/skills/memex-search"
printf '%s\n' 'release-managed upstream skill' >"$coexist_home/.agents/skills/memex-search/SKILL.md"
chezmoi apply --source "$source_dir" --destination "$coexist_home" \
  --config "$source_dir/tests/fixtures/personal.toml" \
  --cache "$cache" --persistent-state "$root/coexist-state.boltdb" \
  --exclude scripts,externals --force
test -f "$coexist_home/.agents/skills/memex-search/SKILL.md"
assert_contains "$coexist_home/.agents/skills/memex-search/SKILL.md" 'release-managed upstream skill'
cmp -s "$skill" "$coexist_home/.config/opencode/skills/memex-quick-search/SKILL.md"

assert_contains "$root/personal/installer.sh" 'if [ "$(uname -s)" != Darwin ] || [ "$(uname -m)" != arm64 ]'
case "$(uname -s):$(uname -m)" in
  Darwin:arm64) assert_not_contains "$root/personal/Brewfile" 'brew "memex"' ;;
  *) assert_contains "$root/personal/Brewfile" 'brew "memex"' ;;
esac
assert_contains "$source_dir/.chezmoitemplates/Brewfile.tmpl" 'eq .chezmoi.os "darwin"'
assert_contains "$root/personal/installer.sh" 'memex-${version#v}-macos-arm64.tar.gz'
assert_contains "$root/personal/installer.sh" 'Memex CLI archive checksum mismatch'
assert_contains "$root/personal/installer.sh" 'refusing to overwrite it'
assert_contains "$root/personal/packages.sh" 'brew bundle check'
assert_contains "$root/personal/packages.sh" 'brew bundle install'
assert_contains "$root/personal/packages.sh" 'HOMEBREW_BUNDLE_NO_UPGRADE=1'
assert_contains "$root/personal/skill.sh" '"$memex" skill status --target shared'
assert_contains "$root/personal/skill.sh" '"$memex" skill install --target shared'
assert_contains "$root/personal/skill.sh" '"$memex" skill update --target shared'
assert_not_contains "$root/personal/skill.sh" 'minimum_version'
assert_not_contains "$root/personal/skill.sh" 'memex --version'
grep -Eq '^ensure_github_plugin nicosuave\.memex "nicosuave/memex" "v0\.[0-9]+\.[0-9]+"$' "$root/personal/herdr.sh"
assert_contains "$root/personal/herdr.toml" 'key = "prefix+ctrl+m"'
assert_contains "$root/personal/herdr.toml" 'command = "nicosuave.memex.palette"'
jq -e '(.plugins | all(.[]; (if type == "string" then contains("history") | not else true end))) and (has("mcp") | not) and (has("mcpServers") | not) and (.permission | tostring | contains("memex_") | not)' \
  "$root/personal/portable.json" >/dev/null

python3 - "$source_dir/.chezmoidata.toml" "$source_dir/renovate.json" <<'PY'
import json
import re
import sys
import tomllib
from pathlib import Path

pin_text = Path(sys.argv[1]).read_text()
pin = tomllib.loads(pin_text)["pins"]["memexCli"]
renovate = json.loads(Path(sys.argv[2]).read_text())
managers = [m for m in renovate["customManagers"] if m.get("depTypeTemplate") == "memex-cli"]
assert len(managers) == 1, managers
manager = managers[0]
assert manager["datasourceTemplate"] == "github-release-attachments"
assert manager["versioningTemplate"] == "semver-coerced"
regex = re.compile(manager["matchStrings"][0].replace("(?<", "(?P<"))
match = regex.search(pin_text)
assert match and tuple(match.group(k) for k in ("depName", "currentValue", "currentDigest")) == (
    pin["source"], pin["tag"], pin["archiveSha256"]
)
assert len(pin["archiveSha256"]) == 64
PY

# Exercise installation and reconciliation with a fake release and platform.
mkdir -p "$root/release1" "$root/release2" "$root/install-bin"
printf '#!/bin/sh\nprintf first\n\n' >"$root/release1/memex"
printf '#!/bin/sh\nprintf second\n\n' >"$root/release2/memex"
chmod +x "$root/release1/memex" "$root/release2/memex"
tar -czf "$root/release1.tar.gz" -C "$root/release1" memex
tar -czf "$root/release2.tar.gz" -C "$root/release2" memex
hash1=$(sha256_file "$root/release1.tar.gz")
hash2=$(sha256_file "$root/release2.tar.gz")
pin_version=$(python3 -c 'import sys,tomllib; print(tomllib.load(open(sys.argv[1], "rb"))["pins"]["memexCli"]["tag"])' "$source_dir/.chezmoidata.toml")
next_version=v99.0.0
update_memex_pin() {
  python3 - "$1" "$2" "$3" "$4" "$source_dir/renovate.json" <<'PY'
import hashlib
import json
import re
import sys
import tomllib
from pathlib import Path

source, output, release_tag, archive, renovate_path = sys.argv[1:]
pin_text = Path(source).read_text()
pin = tomllib.loads(pin_text)["pins"]["memexCli"]
manager = next(m for m in json.loads(Path(renovate_path).read_text())["customManagers"] if m.get("depTypeTemplate") == "memex-cli")
pattern = re.compile(manager["matchStrings"][0].replace("(?<", "(?P<"))
match = pattern.search(pin_text)
assert match and match.groupdict() == {
    "depName": pin["source"], "currentValue": pin["tag"], "currentDigest": pin["archiveSha256"]
}
digest = hashlib.sha256(Path(archive).read_bytes()).hexdigest()
asset_name = f'memex-{release_tag.removeprefix("v")}-macos-arm64.tar.gz'
release_assets = [
    {"name": f'memex-{release_tag.removeprefix("v")}-linux-x86_64.tar.gz', "digest": "0" * 64},
    {"name": asset_name, "digest": digest},
]
asset = next(a for a in release_assets if a["name"] == asset_name)
assert asset["digest"] == digest and len(asset["digest"]) == 64
block = re.sub(r'(?m)^tag = "[^"]+"$', f'tag = "{release_tag}"', match.group(0), count=1)
block = re.sub(r'(?m)^archiveSha256 = "[^"]+"$', f'archiveSha256 = "{asset["digest"]}"', block, count=1)
updated = pin_text[:match.start()] + block + pin_text[match.end():]
updated_pin = tomllib.loads(updated)["pins"]["memexCli"]
assert (updated_pin["tag"], updated_pin["archiveSha256"]) == (release_tag, asset["digest"])
Path(output).write_text(updated)
print(release_tag, asset["digest"])
PY
}
update_memex_pin "$source_dir/.chezmoidata.toml" "$root/renovate-v1.toml" "$pin_version" "$root/release1.tar.gz" >"$root/update-v1.txt"
chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/personal.toml" \
  --override-data-file "$root/renovate-v1.toml" <"$source_dir/run_after_19-install-memex-cli.sh.tmpl" >"$root/install-v1.sh"
update_memex_pin "$root/renovate-v1.toml" "$root/renovate-v2.toml" "$next_version" "$root/release2.tar.gz" >"$root/update-v2.txt"
chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/personal.toml" \
  --override-data-file "$root/renovate-v2.toml" <"$source_dir/run_after_19-install-memex-cli.sh.tmpl" >"$root/install-v2.sh"
read -r pin_version hash1 <"$root/update-v1.txt"
read -r next_version hash2 <"$root/update-v2.txt"
cat >"$root/install-bin/uname" <<'EOF'
#!/bin/sh
case $1 in -s) echo "${FAKE_UNAME_SYSTEM:-Darwin}" ;; -m) echo "${FAKE_UNAME_MACHINE:-arm64}" ;; esac
EOF
cat >"$root/install-bin/curl" <<'EOF'
#!/bin/sh
while [ "$#" -gt 0 ]; do
  case $1 in --output) output=$2; shift 2 ;; --retry) shift 2 ;; -*) shift ;; *) url=$1; shift ;; esac
done
printf '%s\n' "$url" >>"$MEMEX_URL_LOG"
cp "$FAKE_MEMEX_ARCHIVE" "$output"
EOF
chmod +x "$root/install-bin/uname" "$root/install-bin/curl"
install_home="$root/cli-home"
MEMEX_URL_LOG="$root/urls" FAKE_MEMEX_ARCHIVE="$root/release1.tar.gz" HOME="$install_home" PATH="$root/install-bin:$PATH" \
  sh "$root/install-v1.sh"
test "$("$install_home/.local/bin/memex")" = first
grep -Fxq "https://github.com/nicosuave/memex/releases/download/$pin_version/memex-${pin_version#v}-macos-arm64.tar.gz" "$root/urls"
: >"$root/urls"
MEMEX_URL_LOG="$root/urls" FAKE_MEMEX_ARCHIVE="$root/release1.tar.gz" HOME="$install_home" PATH="$root/install-bin:$PATH" \
  sh "$root/install-v1.sh"
test ! -s "$root/urls"
MEMEX_URL_LOG="$root/urls" FAKE_MEMEX_ARCHIVE="$root/release2.tar.gz" HOME="$install_home" PATH="$root/install-bin:$PATH" \
  sh "$root/install-v2.sh"
test "$("$install_home/.local/bin/memex")" = second
grep -Fxq "$next_version $hash2" "$install_home/.local/share/memex-cli/version"
grep -Fxq "https://github.com/nicosuave/memex/releases/download/$next_version/memex-${next_version#v}-macos-arm64.tar.gz" "$root/urls"
python3 - "$root/install-v1.sh" "$root/install-bad-checksum.sh" "$hash1" <<'PY'
from pathlib import Path
import sys
text = Path(sys.argv[1]).read_text().replace(sys.argv[3], "0" * 64)
Path(sys.argv[2]).write_text(text)
PY
bad_checksum_home="$root/bad-checksum-home"
if MEMEX_URL_LOG="$root/bad-checksum-urls" FAKE_MEMEX_ARCHIVE="$root/release1.tar.gz" HOME="$bad_checksum_home" PATH="$root/install-bin:$PATH" \
  sh "$root/install-bad-checksum.sh" 2>"$root/bad-checksum.error"; then
  printf 'Memex installer accepted a mismatched archive checksum.\n' >&2
  exit 1
fi
assert_contains "$root/bad-checksum.error" 'archive checksum mismatch'
test ! -e "$bad_checksum_home/.local/bin/memex"
conflict_home="$root/conflict-home"
mkdir -p "$conflict_home/.local/bin"
printf user-managed >"$conflict_home/.local/bin/memex"
if MEMEX_URL_LOG="$root/conflict-urls" FAKE_MEMEX_ARCHIVE="$root/release1.tar.gz" HOME="$conflict_home" PATH="$root/install-bin:$PATH" \
  sh "$root/install-v1.sh" 2>/dev/null; then
  printf 'unmanaged local Memex binary was unexpectedly overwritten.\n' >&2
  exit 1
fi
assert_contains "$conflict_home/.local/bin/memex" 'user-managed'
unsupported_home="$root/unsupported-home"
: >"$root/unsupported-urls"
FAKE_UNAME_MACHINE=x86_64 MEMEX_URL_LOG="$root/unsupported-urls" HOME="$unsupported_home" PATH="$root/install-bin:$PATH" \
  sh "$root/install-v1.sh"
test ! -e "$unsupported_home/.local/bin/memex"
test ! -s "$root/unsupported-urls"

mkdir -p "$root/fake-home/.agents/skills/memex-search" "$root/fake-home/.local/bin" "$root/fake-bin"
cat >"$root/fake-bin/uname" <<'EOF'
#!/bin/sh
case $1 in -s) echo Darwin ;; -m) echo "${MEMEX_TEST_ARCH:-arm64}" ;; esac
EOF
cat >"$root/fake-bin/memex" <<'EOF'
#!/bin/sh
touch "$PATH_MEMEX_CALLED"
if [ "$1" = skill ] && [ "$2" = status ]; then
  printf 'shared: %s (/fake-home/.agents/skills/memex-search/SKILL.md)\n' "${MEMEX_SKILL_STATUS:-not installed}"
  exit 0
fi
printf '%s\n' "$*" >>"$MEMEX_LOG"
EOF
cat >"$root/fake-home/.local/bin/memex" <<'EOF'
#!/bin/sh
if [ "$1" = skill ] && [ "$2" = status ]; then
  printf 'shared: %s (/fake-home/.agents/skills/memex-search/SKILL.md)\n' "${MEMEX_SKILL_STATUS:-not installed}"
  exit 0
fi
printf '%s\n' "$*" >>"$MANAGED_MEMEX_LOG"
EOF
chmod +x "$root/fake-bin/uname" "$root/fake-bin/memex" "$root/fake-home/.local/bin/memex"
PATH_MEMEX_CALLED="$root/path-memex-called"
MANAGED_MEMEX_LOG="$root/missing.log" HOME="$root/fake-home" PATH="$root/fake-bin:$PATH" \
  sh "$root/personal/skill.sh"
grep -Fxq 'skill install --target shared' "$root/missing.log"
test ! -e "$PATH_MEMEX_CALLED"
printf '%s\n' installed >"$root/fake-home/.agents/skills/memex-search/SKILL.md"
MEMEX_SKILL_STATUS='current' MANAGED_MEMEX_LOG="$root/current.log" HOME="$root/fake-home" PATH="$root/fake-bin:$PATH" \
  sh "$root/personal/skill.sh"
test ! -s "$root/current.log"
test ! -e "$PATH_MEMEX_CALLED"
MEMEX_SKILL_STATUS='outdated or locally modified' MANAGED_MEMEX_LOG="$root/stale.log" HOME="$root/fake-home" PATH="$root/fake-bin:$PATH" \
  sh "$root/personal/skill.sh"
grep -Fxq 'skill update --target shared' "$root/stale.log"
test ! -e "$PATH_MEMEX_CALLED"
MEMEX_TEST_ARCH=x86_64 MEMEX_SKILL_STATUS='current' MEMEX_LOG="$root/fallback.log" PATH_MEMEX_CALLED="$PATH_MEMEX_CALLED" \
  HOME="$root/fake-home" PATH="$root/fake-bin:$PATH" sh "$root/personal/skill.sh"
test -e "$PATH_MEMEX_CALLED"

render herdr-disabled-plugins "$root/disabled"
assert_not_contains "$root/disabled/Brewfile" 'brew "memex"'
assert_not_contains "$root/disabled/herdr.toml" 'nicosuave.memex'
grep -Fxq 'exit 0' "$root/disabled/skill.sh"
grep -Fxq 'exit 0' "$root/disabled/installer.sh"

render herdr-missing-memex "$root/missing-memex"
assert_contains "$root/missing-memex/installer.sh" 'memex-${version#v}-macos-arm64.tar.gz'
assert_contains "$source_dir/.chezmoitemplates/Brewfile.tmpl" 'brew "memex"'
assert_contains "$root/missing-memex/herdr.sh" 'nicosuave.memex'
assert_contains "$root/missing-memex/herdr.toml" 'command = "nicosuave.memex.palette"'

printf 'Memex focused contract tests passed.\n'
