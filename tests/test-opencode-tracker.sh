#!/usr/bin/env bash
set -Eeuo pipefail

source_dir=${SOURCE_DIR:-$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)}
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT

config="$root/config-home/.config/opencode/portable.jsonc"
personal_config="$root/personal-home/.config/opencode/portable.jsonc"
mkdir -p "$(dirname "$config")"
mkdir -p "$(dirname "$personal_config")"
installer="$root/installer.sh"
rendered_task="$root/orchestrate-task.md"
rendered_epic="$root/orchestrate-epic.md"
chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/work.toml" \
  <"$source_dir/dot_config/opencode/portable.jsonc.tmpl" >"$config"
chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/personal.toml" \
  <"$source_dir/dot_config/opencode/portable.jsonc.tmpl" >"$personal_config"
chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/work.toml" \
  <"$source_dir/run_before_07-install-opencode-tracker.sh.tmpl" >"$installer"
chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/work.toml" \
  <"$source_dir/dot_config/opencode/commands/orchestrate-task.md.tmpl" >"$rendered_task"
chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/work.toml" \
  <"$source_dir/dot_config/opencode/commands/orchestrate-epic.md.tmpl" >"$rendered_epic"
sh -n "$installer"

work_home="$root/installed-work-home"
personal_home="$root/installed-personal-home"
mkdir -p "$work_home/.config/opencode/skills" "$personal_home/.config/opencode/skills"
chezmoi apply --source "$source_dir" --destination "$work_home" \
  --config "$source_dir/tests/fixtures/work.toml" --cache "$root/work-cache" \
  --persistent-state "$root/work-state.boltdb" --exclude scripts,externals --force
chezmoi apply --source "$source_dir" --destination "$personal_home" \
  --config "$source_dir/tests/fixtures/personal.toml" --cache "$root/personal-cache" \
  --persistent-state "$root/personal-state.boltdb" --exclude scripts,externals --force

python3 - "$config" "$personal_config" "$source_dir/.chezmoidata.toml" "$source_dir/renovate.json" "$work_home" "$personal_home" <<'PY'
import json
import re
import sys
import tomllib
from pathlib import Path

portable = json.load(open(sys.argv[1]))
personal = json.load(open(sys.argv[2]))
pin_text = Path(sys.argv[3]).read_text()
pins = tomllib.loads(pin_text)["pins"]["openCodeTracker"]
plugin_pins = tomllib.loads(pin_text)["pins"]["openCodePlugins"]
quota_version = plugin_pins["quota"]
renovate = json.load(open(sys.argv[4]))
assert "plugin" not in portable
assert portable["experimental"] == {
    "side_threads": True,
    "todo": True,
    "subagent_depth": 2,
    "background_compaction": True,
}
plugins = portable["plugins"]
assert "../../.local/share/opencode/opencode-todo/src" not in plugins
reviewer_wait = "../../.local/share/opencode/reviewer-wait"
assert plugins.count(reviewer_wait) == 1, plugins
tracker = [entry for entry in plugins if "orchestration-tracking" in str(entry)]
assert len(tracker) == 1, plugins
assert plugins[-2] is tracker[0], plugins
assert tracker[0] == "../../.local/share/opencode/orchestration-tracking/src"
assert isinstance(tracker[0], str), tracker
assert plugins.count(tracker[0]) == 1, plugins
assert tracker[0] != "../../.local/share/opencode/orchestration-tracking"
assert all("qa" not in str(entry).lower() for entry in plugins)
assert all(not (isinstance(entry, dict) and "orchestration-tracking" in str(entry)) for entry in plugins)
assert plugins == [
    f"@slkiser/opencode-quota@{quota_version}",
    {
        "package": f"@plannotator/opencode@{plugin_pins['plannotator']}",
        "options": {"planningAgents": ["plan", "architect"]},
    },
    f"opencode-handoff@{plugin_pins['handoff']}",
    "../../.local/share/opencode/orchestration-tracking/src",
    reviewer_wait,
]
assert personal["plugins"] == plugins[:3] + [f"@warp-dot-dev/opencode-warp@{plugin_pins['warp']}"] + plugins[3:]
assert personal["plugins"].count(f"opencode-handoff@{plugin_pins['handoff']}") == 1
assert plugins.count(f"opencode-handoff@{plugin_pins['handoff']}") == 1
plannotator = [entry for entry in plugins if isinstance(entry, dict) and entry.get("package") == f"@plannotator/opencode@{plugin_pins['plannotator']}"]
assert len(plannotator) == 1
architect = Path(sys.argv[3]).parent / "dot_config/opencode/agents/architect.md.tmpl"
architect_text = architect.read_text()
assert "  - action: submit_plan\n    resource: \"*\"\n    effect: allow" in architect_text
config_dir = Path(sys.argv[1]).parent
managed_src = config_dir.parent.parent / ".local/share/opencode/orchestration-tracking/src"
managed_src.mkdir(parents=True)
(managed_src / "index.ts").write_text("export default {};\n")
assert (config_dir / tracker[0]).resolve() == managed_src.resolve()
assert (config_dir / tracker[0] / "index.ts").is_file()
source_runtime = Path(sys.argv[3]).parent / "dot_local/share/opencode/reviewer-wait/index.js"
for home, expected in ((Path(sys.argv[5]), portable), (Path(sys.argv[6]), personal)):
    installed_config_path = home / ".config/opencode/portable.jsonc"
    installed = json.loads(installed_config_path.read_text())
    assert installed["plugins"] == expected["plugins"]
    assert installed["plugins"].count(reviewer_wait) == 1
    installed_runtime = (installed_config_path.parent / reviewer_wait).resolve()
    expected_runtime = (home / ".local/share/opencode/reviewer-wait").resolve()
    assert installed_runtime == expected_runtime, (installed_runtime, expected_runtime)
    assert (installed_runtime / "index.js").read_bytes() == source_runtime.read_bytes()
assert set(pins) == {"source", "tag", "archiveSha256"}
assert pins["source"] == "Angel-O/orchestration-tracking"
def supports_tracker_tag(tag):
    match = re.fullmatch(r"v(\d+)\.\d+\.\d+", tag)
    return bool(match and match.group(1) == "0")

# Renovate may update patch/minor releases within major version 0.
assert supports_tracker_tag(pins["tag"])
assert supports_tracker_tag("v0.4.0")
assert supports_tracker_tag("v0.3.1")
assert not supports_tracker_tag("v1.0.0")
assert re.fullmatch(r"[0-9a-f]{64}", pins["archiveSha256"])
quota_managers = [manager for manager in renovate["customManagers"] if manager.get("packageNameTemplate") == "@slkiser/opencode-quota"]
assert len(quota_managers) == 1, quota_managers
quota_manager = quota_managers[0]
assert quota_manager["datasourceTemplate"] == "npm"
assert quota_manager["versioningTemplate"] == "semver"
assert quota_manager["managerFilePatterns"] == [r"/^\.chezmoidata\.toml$/"]
quota_pattern = quota_manager["matchStrings"][0].replace("(?<", "(?P<")
for candidate, expected in ((pin_text, quota_version), (pin_text.replace(f'quota = "{quota_version}"', 'quota = "6.1.0"'), "6.1.0")):
    quota_match = re.search(quota_pattern, candidate)
    assert quota_match and quota_match.group("currentValue") == expected
for key, package in (("plannotator", "@plannotator/opencode"), ("handoff", "opencode-handoff"), ("warp", "@warp-dot-dev/opencode-warp")):
    matches = [item for item in renovate["customManagers"] if item.get("packageNameTemplate") == package]
    assert len(matches) == 1, matches
    manager = matches[0]
    assert manager["datasourceTemplate"] == "npm"
    assert manager["versioningTemplate"] == "semver"
    assert manager["managerFilePatterns"] == [r"/^\.chezmoidata\.toml$/"]
    pattern = manager["matchStrings"][0].replace("(?<", "(?P<")
    for candidate, expected in ((pin_text, plugin_pins[key]), (pin_text.replace(f'{key} = "{plugin_pins[key]}"', f'{key} = "1.2.3"'), "1.2.3")):
        match = re.search(pattern, candidate)
        assert match and match.group("currentValue") == expected, (key, candidate)
managers = [manager for manager in renovate["customManagers"] if manager.get("depTypeTemplate") == "opencode-tracker"]
assert len(managers) == 1, managers
manager = managers[0]
assert manager["datasourceTemplate"] == "github-release-attachments"
assert manager["versioningTemplate"] == "semver-coerced"
assert manager["managerFilePatterns"] == [r"/^\.chezmoidata\.toml$/"]
pattern = manager["matchStrings"][0].replace("(?<", "(?P<")
match = re.search(pattern, pin_text)
assert match and match.groupdict() == {
    "depName": pins["source"],
    "currentValue": pins["tag"],
    "currentDigest": pins["archiveSha256"],
}
PY

managed=$(chezmoi managed --source "$source_dir" \
  --config "$source_dir/tests/fixtures/personal.toml" --cache "$root/cache" \
  --exclude externals --include files)
printf '%s\n' "$managed" | grep -Fxq '.config/opencode/commands/tracking-report.md'
printf '%s\n' "$managed" | grep -Fxq '.local/share/opencode/reviewer-wait/index.js'
if printf '%s\n' "$managed" | grep -Fq 'prototypes/reviewer-wait/'; then
  printf 'reviewer-wait test harnesses must remain unmanaged.\n' >&2
  exit 1
fi
work_managed=$(chezmoi managed --source "$source_dir" \
  --config "$source_dir/tests/fixtures/work.toml" --cache "$root/work-cache" \
  --exclude externals --include files)
printf '%s\n' "$work_managed" | grep -Fxq '.local/share/opencode/reviewer-wait/index.js'
if printf '%s\n' "$work_managed" | grep -Fq 'prototypes/reviewer-wait/'; then
  printf 'reviewer-wait test harnesses must remain unmanaged.\n' >&2
  exit 1
fi
disabled_managed=$(chezmoi managed --source "$source_dir" \
  --config "$source_dir/tests/fixtures/helix-only.toml" --cache "$root/disabled-cache" \
  --exclude externals --include files)
if printf '%s\n' "$disabled_managed" | grep -Fxq '.config/opencode/commands/tracking-report.md'; then
  printf 'tracking-report must not be managed when OpenCode is disabled.\n' >&2
  exit 1
fi
if printf '%s\n' "$disabled_managed" | grep -Fxq '.config/opencode/portable.jsonc'; then
  printf 'portable OpenCode config must not be managed when OpenCode is disabled.\n' >&2
  exit 1
fi
if printf '%s\n' "$disabled_managed" | grep -Fxq '.local/share/opencode/reviewer-wait/index.js'; then
  printf 'reviewer-wait runtime must not be managed when OpenCode is disabled.\n' >&2
  exit 1
fi
if printf '%s\n' "$disabled_managed" | grep -Fq 'prototypes/reviewer-wait/'; then
  printf 'reviewer-wait test harnesses must never be managed.\n' >&2
  exit 1
fi

archive_root="$root/archive/orchestration-tracking-fixture"
mkdir -p "$archive_root/src"
printf '%s\n' 'export default {};' >"$archive_root/src/plugin.ts"
printf '%s\n' '{"name":"orchestration-tracking"}' >"$archive_root/package.json"
tar -czf "$root/tracker.tar.gz" -C "$root/archive" orchestration-tracking-fixture
if command -v sha256sum >/dev/null 2>&1; then
  archive_sha=$(sha256sum "$root/tracker.tar.gz" | awk '{print $1}')
else
  archive_sha=$(shasum -a 256 "$root/tracker.tar.gz" | awk '{print $1}')
fi
read -r tracker_source tracker_tag tracker_sha < <(python3 - "$source_dir/.chezmoidata.toml" <<'PY'
import sys
import tomllib

pins = tomllib.load(open(sys.argv[1], "rb"))["pins"]["openCodeTracker"]
print(pins["source"], pins["tag"], pins["archiveSha256"])
PY
)
tracker_archive="orchestration-tracking-${tracker_tag#v}.tar.gz"
python3 - "$installer" "$tracker_sha" "$archive_sha" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
text = path.read_text()
path.write_text(text.replace(sys.argv[2], sys.argv[3]))
PY

fake_bin="$root/bin"
mkdir -p "$fake_bin"
cat >"$fake_bin/curl" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
output=
url=
while (($#)); do
  case $1 in
    --output|-o) output=$2; shift 2 ;;
    --retry) shift 2 ;;
    --) shift; url=$1; shift ;;
    -*) shift ;;
    *) url=$1; shift ;;
  esac
done
printf '%s\n' "$url" >"$FAKE_CURL_URL"
cat "$FAKE_CURL_ARCHIVE" >"$output"
EOF
chmod +x "$fake_bin/curl"

home="$root/home"
mkdir -p "$home"
HOME="$home" PATH="$fake_bin:$PATH" FAKE_CURL_ARCHIVE="$root/tracker.tar.gz" \
  FAKE_CURL_URL="$root/curl.url" \
  sh "$installer"
current="$home/.local/share/opencode/orchestration-tracking"
test -L "$current"
test "$(readlink "$current")" = "orchestration-tracking-$archive_sha"
test -f "$current/src/plugin.ts"
grep -Fxq "https://github.com/$tracker_source/releases/download/$tracker_tag/$tracker_archive" "$root/curl.url"

old_ref=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
mkdir -p "$home/.local/share/opencode/orchestration-tracking-$old_ref/src"
printf '%s\n' 'old managed release' >"$home/.local/share/opencode/orchestration-tracking-$old_ref/src/plugin.ts"
rm "$current"
rm -rf "$home/.local/share/opencode/orchestration-tracking-$archive_sha"
ln -s "orchestration-tracking-$old_ref" "$current"
HOME="$home" PATH="$fake_bin:$PATH" FAKE_CURL_ARCHIVE="$root/tracker.tar.gz" \
  FAKE_CURL_URL="$root/curl.url" \
  sh "$installer"
test "$(readlink "$current")" = "orchestration-tracking-$archive_sha"
test -f "$home/.local/share/opencode/orchestration-tracking-$old_ref/src/plugin.ts"

HOME="$home" PATH="$fake_bin:$PATH" FAKE_CURL_ARCHIVE="$root/tracker.tar.gz" \
  FAKE_CURL_URL="$root/curl.url" \
  sh "$installer"
test -f "$current/src/plugin.ts"

rm "$current"
ln -s unmanaged-target "$current"
if HOME="$home" PATH="$fake_bin:$PATH" FAKE_CURL_ARCHIVE="$root/tracker.tar.gz" \
  FAKE_CURL_URL="$root/curl.url" sh "$installer" 2>"$root/unmanaged.error"; then
  printf 'tracker installer unexpectedly replaced an unmanaged symlink.\n' >&2
  exit 1
fi
test -L "$current"
test "$(readlink "$current")" = unmanaged-target

if HOME="$root/no-curl-home" PATH="$root/empty-bin" FAKE_CURL_ARCHIVE="$root/tracker.tar.gz" \
  FAKE_CURL_URL="$root/curl.url" /bin/sh "$installer" 2>"$root/no-curl.error"; then
  printf 'tracker installer unexpectedly succeeded without curl.\n' >&2
  exit 1
fi
