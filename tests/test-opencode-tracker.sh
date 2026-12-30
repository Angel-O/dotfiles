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

python3 - "$config" "$personal_config" "$source_dir/.chezmoidata.toml" "$source_dir/renovate.json" <<'PY'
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
tracker = [entry for entry in plugins if "orchestration-tracking" in str(entry)]
assert len(tracker) == 1, plugins
assert plugins[-1] is tracker[0], plugins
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
]
assert personal["plugins"] == plugins[:-1] + [f"@warp-dot-dev/opencode-warp@{plugin_pins['warp']}", plugins[-1]]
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

launcher="$source_dir/dot_local/bin/executable_herdr-agent-launch"
grep -Fq -- '--arg session "$session_id"' "$launcher"
grep -Fq 'session_id:$session' "$launcher"
grep -Fq 'orchestration-tracking.launch' "$launcher"
if grep -Fq -e 'wbd claim' -e 'mutate-bead claim' "$launcher"; then
  printf 'generic Herdr launcher must not perform Hub claims.\n' >&2
  exit 1
fi
grep -Fq 'tracking_bead_select({ beadID })' "$source_dir/dot_config/opencode/commands/orchestrate-epic.md.tmpl"
grep -Fq 'tracking_bead_select({ beadID })' "$source_dir/dot_config/opencode/commands/orchestrate-task.md.tmpl"
if grep -Fq 'tracking_run_start' "$source_dir/dot_config/opencode/commands/orchestrate-epic.md.tmpl"; then
  printf 'managed orchestration must not use the removed run-start call.\n' >&2
  exit 1
fi
if grep -R -Fq 'tracking_lane_attach' "$source_dir/dot_config/opencode" "$source_dir/docs" "$source_dir/README.md"; then
  printf 'managed guidance must not use the removed lane-attach call.\n' >&2
  exit 1
fi
grep -Fq -- '--tracking-bead <bead-id>' "$source_dir/dot_config/opencode/commands/orchestrate-epic.md.tmpl"
grep -Fq -- 'worker worktree <worker-name> <absolute-delivery-worktree-path>' "$source_dir/dot_config/opencode/commands/orchestrate-task.md.tmpl"
if grep -Fq 'After each primary architect or worker launch' "$source_dir/dot_config/opencode/commands/orchestrate-epic.md.tmpl"; then
  printf 'normal orchestration must not require post-launch lane attachment.\n' >&2
  exit 1
fi
grep -Fq 'tracking_report' "$source_dir/dot_config/opencode/commands/tracking-report.md"
grep -Fq 'tracking_report({ bead?, sessions?, from?, to? })' "$source_dir/dot_config/opencode/commands/tracking-report.md"
python3 - "$source_dir/dot_config/opencode/agents/orchestrator.md.tmpl" \
  "$source_dir/dot_config/opencode/agents/architect.md.tmpl" \
  "$rendered_epic" \
  "$rendered_task" \
  "$source_dir/dot_config/opencode/commands/tracking-report.md" \
  "$source_dir/dot_config/opencode/modify_AGENTS.md.tmpl" \
  "$source_dir/docs/opencode-agent-orchestration.md" <<'PY'
from pathlib import Path
import sys

orchestrator, architect, command, task_command, report, agents, docs = (
    Path(path).read_text() for path in sys.argv[1:]
)
claim_invariant = "Before every Bead-backed primary launch's first work prompt, use `mutate-bead claim <id>` for the exact Bead being started and require its confirmation first."
assert claim_invariant in orchestrator
assert "Tracker selection and `--tracking-bead` provide local session attribution only; they do not claim a Bead or change Hub status." in orchestrator
assert "Do not claim reviewer or integration lanes." in orchestrator

def branch(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]

mutation_rules = branch(orchestrator, "## Bead Mutations", "## Bead Claim Invariant")
for operation in ("claim", "unclaim", "update", "close", "reopen"):
    assert operation in mutation_rules
assert "`mutate-bead <operation> <exact-id> [options]`" in mutation_rules
assert "`mutate-bead --help`" in mutation_rules
assert "Confirmed <operation> <id>" in mutation_rules
assert "the write may already have taken effect" in mutation_rules
assert "do not retry, reroute or fall back to `wbd`" in mutation_rules
assert "For correlated delivery closure use `delivery-closeout-router`" in mutation_rules
assert "no other mutation-helper operation is authorized" in architect
assert "pass the complete description as one argument" in architect
assert "### Canonical reads, filing and mutations" in docs
assert "The pinned `beads-hub` skill describes provider usage; it does not grant managed permission." in docs
assert "not a second close" in docs

assert "exactly one concrete task, bug, feature, or chore" in task_command
new_task_dispatch = branch(task_command, "If normal discussion created", "Do not treat the shell notification")
assert "mutate-bead claim <bead-id>" in new_task_dispatch
assert new_task_dispatch.index("mutate-bead claim <bead-id>") < new_task_dispatch.index('herdr agent prompt <worker-name> "<contract>" --wait')
assert "that exact Bead" in new_task_dispatch
assert "worker worktree <worker-name> <absolute-delivery-worktree-path>" in task_command
task_bead_dispatch = branch(task_command, "For an explicitly supplied concrete Bead", "After worker handoff")
assert "mutate-bead claim <bead-id>" in task_bead_dispatch
assert task_bead_dispatch.index("mutate-bead claim <bead-id>") < task_bead_dispatch.index('herdr agent prompt <worker-name> "<contract>" --wait')
assert "For an epic, treat the epic as a coordination container and never assign its implementation directly to a worker." in command
architect_dispatch = branch(command, "If the user selects architecture", "Follow the architect identity")
assert "mutate-bead claim <bead-id>" in architect_dispatch
assert architect_dispatch.index("mutate-bead claim <bead-id>") < architect_dispatch.index('herdr agent prompt <architect-name> "<design-prompt>" --wait')
child_dispatch = branch(command, "For each concrete Bead selected", "Do not treat notification")
assert "mutate-bead claim <bead-id>" in child_dispatch
assert child_dispatch.index("mutate-bead claim <bead-id>") < child_dispatch.index('herdr agent prompt <worker-name> "<contract>" --wait')
assert "wbd claim <bead-id> --json" not in task_command + command
assert "never bulk-claim children" in command
assert "selected concrete Bead" in command
assert "mutate-bead claim <id>" in docs
assert "tracking_bead_select({ beadID })` and the launcher's `--tracking-bead` option are local session attribution" in docs
assert "generic Herdr launcher remains responsible for lane, worktree, and tracker plumbing only; it does not perform Hub claims" in docs
assert "tracking_bead_created({ beadID })" in orchestrator
assert orchestrator.index("After successful top-level scoping") < orchestrator.index("tracking_bead_created({ beadID })")
assert "tracking_bead_created({ beadID })" in architect
assert architect.index("After successful scope and parent-link receipts") < architect.index("tracking_bead_created({ beadID })")
assert "creating child scoping" in architect
assert command.index("tracking_bead_select({ beadID })") < command.index("--tracking-bead <bead-id>")
assert "tracking_run_start" not in command
assert "tracking_lane_attach" not in command
assert "tracking_report({ bead?, sessions?, from?, to? })" in report
assert "default run" not in report
assert "closeout complete" not in agents
PY

managed=$(chezmoi managed --source "$source_dir" \
  --config "$source_dir/tests/fixtures/personal.toml" --cache "$root/cache" \
  --exclude externals --include files)
printf '%s\n' "$managed" | grep -Fxq '.config/opencode/commands/tracking-report.md'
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

grep -Fq 'https://github.com/$repo/releases/download/$wanted_tag/$wanted_archive' "$installer"
grep -Fq 'curl -fsSL' "$installer"
grep -Fq 'mv -Tf "$link_tmp" "$current"' "$installer"
grep -Fq 'os.replace(sys.argv[1], sys.argv[2])' "$installer"
if grep -Fq '/archive/' "$installer"; then
  printf 'tracker installer must use the verified release asset, not a source archive.\n' >&2
  exit 1
fi
if grep -Eq '(^|[[:space:]])(gh|wget)([[:space:]]|$)' "$installer"; then
  printf 'tracker installer must use the public archive URL, not GitHub CLI or wget.\n' >&2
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
grep -Fq 'not the managed tracker symlink' "$root/unmanaged.error"

if HOME="$root/no-curl-home" PATH="$root/empty-bin" FAKE_CURL_ARCHIVE="$root/tracker.tar.gz" \
  FAKE_CURL_URL="$root/curl.url" /bin/sh "$installer" 2>"$root/no-curl.error"; then
  printf 'tracker installer unexpectedly succeeded without curl.\n' >&2
  exit 1
fi
grep -Fq 'requires curl' "$root/no-curl.error"
