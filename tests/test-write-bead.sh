#!/usr/bin/env bash
set -euo pipefail

source_dir=${SOURCE_DIR:-$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)}
cache=${CHEZMOI_TEST_CACHE:-/tmp/dotfiles-write-bead-cache}

python3 - "$source_dir/.chezmoitemplates/write-bead.md" <<'PY'
from pathlib import Path
import re
import sys

text = Path(sys.argv[1]).read_text()
sections = ["### Task / feature / chore", "### Bug", "### Epic"]
positions = [text.index(section) for section in sections]
assert positions == sorted(positions)
assert re.search(r"`- AC1: [^`]+`", text)
assert re.search(r"`- AC2: [^`]+`", text)
epic_start = text.index("### Epic")
epic = text[epic_start:]
epic_headings = ["`## Problem`", "`## High level goals`", "`## Scope and boundaries`",
                 "`## High level approach`", "`## Acceptance criteria`", "`## Decisions and constraints`"]
epic_positions = [epic.index(heading) for heading in epic_headings]
assert epic_positions == sorted(epic_positions)
PY

python3 - "$source_dir/dot_config/opencode/agents/architect.md.tmpl" \
  "$source_dir/dot_config/opencode/agents/planner.md" \
  "$source_dir/dot_config/opencode/skills/decomposition-rules/SKILL.md" \
  "$source_dir/dot_config/opencode/agents/worker.md.tmpl" \
  "$source_dir/dot_local/bin/executable_opencode-env.tmpl" <<'PY'
from pathlib import Path
import re
import sys

architect_path, removed_planner, manifest_path, worker_path, launcher_path = map(Path, sys.argv[1:])
assert not removed_planner.exists(), "planner role must be removed"
manifest = manifest_path.read_text()
for rule in ("DEC-01", "DEC-02", "DEC-03", "DEC-04", "DEC-05"):
    assert f"| {rule} " in manifest, rule

architect = architect_path.read_text()
worker = worker_path.read_text()
launcher = launcher_path.read_text()
write_bead = Path(sys.argv[1]).parents[3] / ".chezmoitemplates/write-bead.md"
plan_resource = '$HOME/.local/share/plannotator/plans/*'
for text in (architect, worker):
    assert "/" + "Users/" not in text and "/" + "home/" not in text
    assert not re.search(r'^\s+"/[^"\n]+":\s+(?:allow|deny)\s*$', text, re.MULTILINE)
assert plan_resource in architect
assert '"$HOME/workspace/source/*"' in architect
frontmatter = architect.split("---", 2)[1]
rules = [
    tuple(match)
    for match in re.findall(
        r'^  - action: (.+)\n    resource: (.+)\n    effect: (.+)$',
        frontmatter,
        re.MULTILINE,
    )
]
allowed = {
    ("shell", '"wbd context"'),
    ("shell", '"read-bead *"'),
    ("shell", '"wbd epic child-closure * --json"'),
    ("shell", '"wbd comments * --json"'),
    ("shell", '"wbd --json comments add * -- *"'),
    ("shell", '"wbd --json comments edit * * -- *"'),
    ("shell", '"wbd --json comments delete * *"'),
    ("shell", '"wbd --help"'),
    ("shell", '"wbd * --help"'),
    ("shell", '"mutate-bead description * *"'),
    ("shell", '"wbd list *"'),
    ("shell", '"wbd scope show *"'),
    ("shell", '"wbd scope active --json"'),
    ("shell", '"write-bead *"'),
    ("shell", '"wbd scope add *"'),
    ("shell", '"wbd dep add *"'),
}
assert all((action, resource) in allowed for action, resource, effect in rules if action == "shell" and effect == "allow")
assert allowed == {(action, resource) for action, resource, effect in rules if action == "shell" and effect == "allow"}
authoring = write_bead.read_text()
assert "For an approved description amendment, follow your identity's update command. Do not file a new Bead." in authoring
assert "`mutate-bead update <id> --description <text>`" in authoring
assert "`mutate-bead description <epic-id> <text>`" in authoring
assert ('orchestration_tracking', '"*"', 'allow') in rules
assert {resource for action, resource, effect in rules if action == "subagent" and effect == "allow"} == {"reviewer"}
worker_frontmatter = worker.split("---", 2)[1]
worker_rules = [tuple(match) for match in re.findall(
    r'^  - action: (.+)\n    resource: (.+)\n    effect: (.+)$', worker_frontmatter, re.MULTILINE
)]
git_deny = worker_rules.index(("shell", '"git *"', "deny"))
assert worker_rules[git_deny + 1:git_deny + 3] == [
    ("shell", '"git rev-parse HEAD"', "allow"),
    ("shell", '"git branch --show-current"', "allow"),
]

def matches(pattern, resource):
    pattern = pattern.strip('"')
    return re.fullmatch(re.escape(pattern).replace(r"\*", ".*"), resource, re.DOTALL) is not None

def authorized(command, action="shell"):
    decision = "ask"
    for rule_action, pattern, effect in rules:
        if rule_action in {"*", '"*"', action} and matches(pattern, command):
            decision = effect
    return decision == "allow"

assert authorized("reviewer", action="subagent")
for agent in ("worker", "architect", "planner", "integration", "investigator", "general", "explore"):
    assert not authorized(agent, action="subagent"), agent

for command in (
    "wbd context",
    "read-bead epic",
    "read-bead epic --force",
    "wbd epic child-closure epic --json",
    "wbd comments epic --json",
    "wbd --json comments add epic -- 'handoff brief'",
    "wbd --json comments edit epic 1 -- 'corrected handoff brief'",
    "wbd --json comments delete epic 1",
    "wbd --help",
    "wbd comments --help",
    "wbd list --ready --json",
    "wbd list --ready",
    "wbd list --paginate --limit 50 --sort updated_at:desc --brief",
    "wbd list --json --paginate --limit 50 --sort updated_at:desc --brief",
    "wbd scope show active",
    "wbd scope show active --json",
    "wbd scope active --json",
    "write-bead child --type task --context registered --description detail --priority 2 --json",
    "wbd scope add child --context registered --json",
    "wbd scope add child --json --context registered",
    "wbd dep add child epic --type parent-child --json",
    "wbd dep add child prerequisite --json --type blocks",
    "wbd dep add child prerequisite --type blocks --json",
    "mutate-bead description epic text",
):
    assert authorized(command), command
for command in (
    "wbd show epic --json",
    "wbd create child --type task --json",
    "wbd create --help",
    "wbd --json create child --type task --json",
    "wbd --json create --help",
    "wbd new child --type task --json",
    "wbd new --help",
    "wbd --json new child --type task --json",
    "wbd --json new --help",
    "wbd create child --type task --json | cat",
    "wbd --json create child --type task --json | cat",
    "wbd new child --type task --json | cat",
    "wbd --json new child --type task --json | cat",
    "env wbd create child --type task --json",
    "$(wbd new child --type task --json)",
    "wbd show epic --brief --json",
    "wbd show epic --json --expand-dependencies",
    "wbd --json show epic",
    "wbd --json show epic --brief",
    "wbd show --help",
    "wbd context --json",
    "env read-bead epic",
    "wbd epic child-closure epic",
    "wbd epic child-closure epic --json | cat",
    "env wbd epic child-closure epic --json",
    "wbd epic reconcile-contexts epic --json",
    "wbd comments epic",
    "wbd comments add epic -- text",
    "wbd comments edit epic 1 -- text",
    "wbd comments delete epic 1",
    "wbd --json comments add epic text",
    "wbd --json comments edit epic 1 text",
    "wbd comments epic --json | cat",
    "env wbd comments epic --json",
    "wbd bootstrap",
    "wbd claim epic --json",
    "wbd unclaim epic --reason done --json",
    "wbd scope activate viewer-harmony --json",
    "wbd scope remove child --json",
    "wbv --hub --robot-plan",
    "wbd close epic --reason done --json",
    "wbd link epic HEAD",
    "wbd update epic --context registered --json",
    "wbd update epic --status closed --json",
    "wbd update epic --description text --json",
    "wbd --json update epic --description text",
    "mutate-bead update epic --description text",
    "mutate-bead --help",
    "/usr/local/bin/mutate-bead description epic text",
    "echo unrelated",
    "cat /etc/hosts",
    "rm unrelated",
    "$(wbd context)",
    "RESULT=ok wbd context",
    "env wbd context",
):
    assert authorized(command) == False, command
for operation in ("claim", "unclaim", "update", "close", "reopen"):
    for command in (
        f"wbd {operation} item --json", f"wbd --json {operation} item",
        f"wbd {operation} --help", f"wbd --json {operation} --help",
        f"/usr/local/bin/wbd {operation} item --json",
        f"/usr/local/bin/wbd --json {operation} item",
        f"/usr/local/bin/wbd {operation} --help",
        f"/usr/local/bin/wbd --json {operation} --help",
    ):
        assert not authorized(command), command
assert not authorized("/usr/local/bin/mutate-bead description epic text")

assert launcher.index('source "$local_env"') < launcher.index('export PLANNOTATOR_DATA_DIR=')
PY

for fixture in work external-opencode-beads; do
  managed=$(chezmoi managed --source "$source_dir" --config "$source_dir/tests/fixtures/$fixture.toml" --cache "$cache" --exclude externals --include files)
  printf '%s\n' "$managed" | grep -Fxq '.config/opencode/skills/decomposition-rules/SKILL.md'
done

managed=$(chezmoi managed --source "$source_dir" --config "$source_dir/tests/fixtures/personal.toml" --cache "$cache" --exclude externals --include files)
printf '%s\n' "$managed" | grep -Fxq '.config/opencode/skills/decomposition-rules/SKILL.md'

echo 'architect publication contract and managed decomposition manifest: PASS'
python3 "$source_dir/tests/test-write-bead-helper.py"
python3 "$source_dir/tests/test-mutate-bead.py"
python3 "$source_dir/tests/test-close-bead.py"

test ! -e "$source_dir/dot_config/opencode/commands/materialize-epic.md.tmpl"
grep -Fq '.config/opencode/commands/materialize-epic.md' "$source_dir/.chezmoiremove.tmpl"

for fixture in work external-opencode-beads; do
  managed=$(chezmoi managed --source "$source_dir" --config "$source_dir/tests/fixtures/$fixture.toml" --cache "$cache" --exclude externals --include files)
  printf '%s\n' "$managed" | grep -Fxq '.config/opencode/skills/write-bead/SKILL.md'
  printf '%s\n' "$managed" | grep -Fxq '.config/opencode/skills/read-bead/SKILL.md'
  printf '%s\n' "$managed" | grep -Fxq '.local/bin/read-bead'
  printf '%s\n' "$managed" | grep -Fxq '.local/bin/mutate-bead'
  printf '%s\n' "$managed" | grep -Fxq '.local/bin/close-bead'
done

managed=$(chezmoi managed --source "$source_dir" --config "$source_dir/tests/fixtures/personal.toml" --cache "$cache" --exclude externals --include files)
! printf '%s\n' "$managed" | grep -Fxq '.config/opencode/skills/write-bead/SKILL.md'
! printf '%s\n' "$managed" | grep -Fxq '.config/opencode/skills/read-bead/SKILL.md'
! printf '%s\n' "$managed" | grep -Fxq '.local/bin/read-bead'
! printf '%s\n' "$managed" | grep -Fxq '.local/bin/mutate-bead'
! printf '%s\n' "$managed" | grep -Fxq '.local/bin/close-bead'

remove_list=$(chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/external-opencode-beads.toml" <"$source_dir/.chezmoiremove.tmpl")
printf '%s\n' "$remove_list" | grep -Fxq '.config/opencode/commands/materialize-epic.md'

cleanup=$(mktemp)
home=$(mktemp -d)
trap 'rm -f "$cleanup"; rm -rf "$home"' EXIT
chezmoi execute-template --source "$source_dir" --config "$source_dir/tests/fixtures/beads-integration-disabled.toml" \
  <"$source_dir/run_before_04-remove-disabled-write-bead.sh.tmpl" >"$cleanup"
sh -n "$cleanup"
mkdir -p "$home/.config/opencode/skills/write-bead"
cp "$source_dir/.chezmoitemplates/write-bead.md" "$home/.config/opencode/skills/write-bead/SKILL.md"
HOME=$home sh "$cleanup"
test ! -e "$home/.config/opencode/skills/write-bead/SKILL.md"
mkdir -p "$home/.config/opencode/skills/write-bead"
printf '%s\n' 'unrelated user content' >"$home/.config/opencode/skills/write-bead/SKILL.md"
HOME=$home sh "$cleanup"
grep -Fq 'unrelated user content' "$home/.config/opencode/skills/write-bead/SKILL.md"
