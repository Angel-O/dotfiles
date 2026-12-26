#!/usr/bin/env bash
set -Eeuo pipefail

source_dir=${SOURCE_DIR:-$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)}
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
commands_dir="$source_dir/dot_config/opencode/commands"

# Keep the command interface and installation boundaries; instructional prose
# is reviewed for behavior, not frozen as source-text snapshots.
test ! -e "$commands_dir/orchestrate.md"
test ! -e "$commands_dir/orchestrate-bead.md.tmpl"
test -f "$commands_dir/orchestrate-task.md.tmpl"
test -f "$commands_dir/orchestrate-epic.md.tmpl"
test ! -e "$commands_dir/refactoring.md.tmpl"
test -f "$commands_dir/dry-code.md.tmpl"
test ! -e "$source_dir/dot_config/opencode/skills/orchestration-worker-delivery/SKILL.md"
python3 - "$commands_dir/dry-code.md.tmpl" <<'PY'
import re
import sys
from pathlib import Path

text = Path(sys.argv[1]).read_text()
frontmatter, body = text.split("---", 2)[1:]
assert not re.search(r"(?m)^agent:", frontmatter)
assert body.count("$ARGUMENTS") == 1
assert not re.search(r"/orchestrate-(?:task|epic)|\b(?:orchestrator|architect)\b", body)
PY
python3 - "$commands_dir/orchestrate-task.md.tmpl" "$commands_dir/orchestrate-epic.md.tmpl" \
  "$source_dir/dot_config/opencode/agents/worker.md.tmpl" \
  "$source_dir/dot_config/opencode/agents/test-scope-reviewer.md" \
  "$source_dir/dot_config/opencode/agents/reviewer.md" \
  "$source_dir/dot_config/opencode/agents/scope-complexity-reviewer.md" \
  "$source_dir/dot_config/opencode/agents/code-style-reviewer.md" <<'PY'
import re
import sys
from fnmatch import fnmatchcase
from pathlib import Path

fields = ["Work item", "Dedicated worktree and ownership", "Scope and exclusions",
          "Inputs and prerequisites", "Expected outputs or interfaces",
          "Acceptance and compatibility criteria", "Validation expected and owner",
          "Handoff contents", "Stop/report conditions"]
for path in sys.argv[1:3]:
    text = Path(path).read_text()
    positions = [text.index(f"`{field}`") for field in fields]
    assert positions == sorted(positions)

worker = Path(sys.argv[3]).read_text().split("---", 2)[1]
rules = re.findall(
    r'^  - action: (.+)\n    resource: (.+)\n    effect: (.+)$', worker, re.MULTILINE
)
assert ('"*"', '"*"', 'deny') in rules
assert ('subagent', 'test-scope-reviewer', 'allow') in rules
assert not any(action == 'subagent' and effect == 'allow' and resource != 'test-scope-reviewer'
               for action, resource, effect in rules)
scope_rules = re.findall(
    r'^  - action: (.+)\n    resource: (.+)\n    effect: (.+)$',
    Path(sys.argv[4]).read_text().split("---", 2)[1], re.MULTILINE
)
assert scope_rules == [
    ('"*"', '"*"', 'deny'),
    ('skill', 'ponytail', 'allow'),
    ('skill', 'testing-rules', 'allow'),
    ('shell', '"wbd show *"', 'deny'),
    ('shell', '"wbd --json show *"', 'deny'),
    ('shell', '"read-bead *--expand-dependencies*"', 'deny'),
]
assert "mode: subagent" in Path(sys.argv[4]).read_text().split("---", 2)[1]
reviewer_text = Path(sys.argv[5]).read_text()
reviewer_rules = re.findall(
    r'^  - action: (.+)\n    resource: (.+)\n    effect: (.+)$',
    reviewer_text.split("---", 2)[1], re.MULTILINE
)
assert {resource for action, resource, effect in reviewer_rules if action == 'subagent' and effect == 'allow'} == {
    'scope-complexity-reviewer', 'code-style-reviewer'
}
reviewer_body = reviewer_text.split("---", 2)[2]
assert "Invoke `code-style-reviewer` only when the project instructions supplied for the review request code-style review" in reviewer_body
assert "passing the assigned worktree path" in reviewer_body
assert "On subsequent passes, also pass the prior per-rule outcomes" in reviewer_body
assert "Without that instruction, do not invoke it" in reviewer_body
assert "each style rule as its own row in a concise table" in reviewer_body
assert "each rule's changes **bold**" in reviewer_body
assert "`FAIL` results" in reviewer_body
style_text = Path(sys.argv[7]).read_text()
style_frontmatter = style_text.split("---", 2)[1]
assert "mode: subagent" in style_frontmatter
style_rules = re.findall(
    r'^  - action: (.+)\n    resource: (.+)\n    effect: (.+)$', style_frontmatter, re.MULTILINE
)
assert style_rules == [
    ('"*"', '"*"', 'deny'),
    ('read', '"*"', 'allow'),
    ('glob', '"*"', 'allow'),
    ('grep', '"*"', 'allow'),
    ('external_directory', '"*"', 'allow'),
    ('skill', 'ponytail', 'allow'),
    ('shell', '"git -C * status --short --branch"', 'allow'),
    ('shell', '"git -C * diff --"', 'allow'),
    ('shell', '"git -C * diff --cached --"', 'allow'),
    ('shell', '"wbd show *"', 'deny'),
    ('shell', '"wbd --json show *"', 'deny'),
    ('shell', '"read-bead *--expand-dependencies*"', 'deny'),
]
def allowed(action, resource):
    decision = "ask"
    for rule_action, pattern, effect in style_rules:
        if rule_action in {"*", action} and fnmatchcase(resource, pattern.strip('"')):
            decision = effect
    return decision == "allow"

worktree = "/workspace/task"
assert allowed("external_directory", worktree)
assert allowed("read", worktree + "/docs/STYLE_RULES.md")
assert allowed("skill", "ponytail")
assert not allowed("skill", "some-project-skill")
for command in (
    f"git -C {worktree} status --short --branch",
    f"git -C {worktree} diff --",
    f"git -C {worktree} diff --cached --",
):
    assert allowed("shell", command), command
for command in (
    f"git -C {worktree} diff --output=/tmp/diff",
    f"git -C {worktree} reset --hard",
    "rm -rf /workspace/task",
):
    assert not allowed("shell", command), command
style_body = " ".join(style_text.split("---", 2)[2].split())
for phrase in ("Load `ponytail` before reviewing", "assigned worktree path supplied in the invocation",
               "read-only Git status and diff commands", "project style guidance",
               "Do not assume any particular style-rule file", "do not modify the worktree",
               "`PASS`, `FAIL`, or `NOT APPLICABLE`", "**bold**",
               "subsequent review pass", "prior per-rule outcomes", "for each rule"):
    assert phrase in style_body, phrase
gate_text = Path(sys.argv[6]).read_text()
gate_rules = re.findall(
    r'^  - action: (.+)\n    resource: (.+)\n    effect: (.+)$',
    gate_text.split("---", 2)[1], re.MULTILINE
)
assert gate_rules == [
    ('"*"', '"*"', 'deny'),
    ('skill', 'ponytail', 'allow'),
    ('skill', 'beads-hub', 'allow'),
    ('skill', 'scope-complexity-rules', 'allow'),
    ('skill', 'read-bead', 'allow'),
    ('shell', '"read-bead *"', 'allow'),
    ('read', '"$HOME/.local/share/opencode/tool-output/tool_*"', 'allow'),
    ('external_directory', '"$HOME/.local/share/opencode/tool-output/tool_*"', 'allow'),
    ('shell', '"wbd show *"', 'deny'),
    ('shell', '"wbd --json show *"', 'deny'),
    ('shell', '"read-bead *--expand-dependencies*"', 'deny'),
]
assert not any(action in {'glob', 'grep', 'edit', 'subagent'}
               and effect == 'allow' for action, _, effect in gate_rules)
PY
python3 - "$source_dir/dot_config/opencode/agents/orchestrator.md.tmpl" \
  "$commands_dir/orchestrate-task.md.tmpl" "$commands_dir/orchestrate-epic.md.tmpl" <<'PY'
import sys
from pathlib import Path

orchestrator, task, epic = (Path(path).read_text() for path in sys.argv[1:])
for text in (orchestrator, task, epic):
    assert "background: true" in text
    assert any(phrase in text for phrase in ("not delivery", "not that work was delivered", "not be treated as delivery"))
    assert "read_session" in text
    assert "blocked" in text and "command failure" in text
    assert "overlap" in text.lower()
assert "herdr agent prompt <architect-name>" in epic
assert "recorded session ID" in orchestrator
assert "repeat the active wait" not in orchestrator + task + epic
assert "actively wait" not in orchestrator + task + epic
PY

apply_fixture() {
  local fixture=$1
  local home="$root/$fixture/home"
  mkdir -p "$home/.config/opencode/skills"
  chezmoi apply --source "$source_dir" --destination "$home" \
    --config "$source_dir/tests/fixtures/$fixture.toml" --cache "$root/cache/$fixture" \
    --persistent-state "$root/$fixture/state.boltdb" --exclude scripts,externals --force
}

mkdir -p "$root/personal/home/.config/opencode/agents"
printf '%s\n' 'obsolete installed planner' >"$root/personal/home/.config/opencode/agents/planner.md"
apply_fixture personal
python3 - "$root/personal/home/.config/opencode/agents/reviewer.md" <<'PY'
import re
import sys
from pathlib import Path

reviewer = Path(sys.argv[1]).read_text().split("---", 2)[1]
reviewer_permissions = re.findall(
    r'^  - action: (.+)\n    resource: (.+)\n    effect: (.+)$', reviewer, re.MULTILINE
)
assert {resource for action, resource, effect in reviewer_permissions
        if action == "subagent" and effect == "allow"} == {
    "scope-complexity-reviewer", "code-style-reviewer"
}
PY
test -f "$root/personal/home/.config/opencode/commands/orchestrate-task.md"
test -f "$root/personal/home/.config/opencode/commands/dry-code.md"
test ! -e "$root/personal/home/.config/opencode/commands/refactoring.md"
! grep -Eq '^agent:' "$root/personal/home/.config/opencode/commands/dry-code.md"
test -f "$root/personal/home/.config/opencode/agents/test-scope-reviewer.md"
test -f "$root/personal/home/.config/opencode/agents/scope-complexity-reviewer.md"
test -f "$root/personal/home/.config/opencode/agents/code-style-reviewer.md"
test ! -e "$root/personal/home/.config/opencode/commands/orchestrate-epic.md"
test ! -e "$root/personal/home/.config/opencode/agents/planner.md"
test ! -e "$root/personal/home/.config/opencode/skills/orchestration-worker-delivery/SKILL.md"
cmp -s "$source_dir/dot_config/opencode/skills/decomposition-rules/SKILL.md" \
  "$root/personal/home/.config/opencode/skills/decomposition-rules/SKILL.md"
cmp -s "$source_dir/dot_config/opencode/skills/testing-rules/SKILL.md" \
  "$root/personal/home/.config/opencode/skills/testing-rules/SKILL.md"
cmp -s "$source_dir/dot_config/opencode/skills/scope-complexity-rules/SKILL.md" \
  "$root/personal/home/.config/opencode/skills/scope-complexity-rules/SKILL.md"

apply_fixture external-opencode-beads
test ! -e "$root/external-opencode-beads/home/.config/opencode/commands/orchestrate-task.md"
test ! -e "$root/external-opencode-beads/home/.config/opencode/commands/dry-code.md"
test ! -e "$root/external-opencode-beads/home/.config/opencode/commands/refactoring.md"
test -f "$root/external-opencode-beads/home/.config/opencode/commands/orchestrate-epic.md"
test -x "$root/external-opencode-beads/home/.local/bin/read-bead"
test -f "$root/external-opencode-beads/home/.config/opencode/skills/read-bead/SKILL.md"
test ! -e "$root/external-opencode-beads/home/.config/opencode/skills/orchestration-worker-delivery/SKILL.md"
cmp -s "$source_dir/dot_config/opencode/skills/testing-rules/SKILL.md" \
  "$root/external-opencode-beads/home/.config/opencode/skills/testing-rules/SKILL.md"

for fixture in beads-integration-disabled ghostty-only; do
  apply_fixture "$fixture"
  test ! -e "$root/$fixture/home/.config/opencode/commands/orchestrate-task.md"
  test ! -e "$root/$fixture/home/.config/opencode/commands/orchestrate-epic.md"
  if [[ $fixture == beads-integration-disabled ]]; then
    test -f "$root/$fixture/home/.config/opencode/commands/dry-code.md"
  else
    test ! -e "$root/$fixture/home/.config/opencode/commands/dry-code.md"
  fi
  test ! -e "$root/$fixture/home/.config/opencode/skills/orchestration-worker-delivery/SKILL.md"
done
cmp -s "$source_dir/dot_config/opencode/skills/testing-rules/SKILL.md" \
  "$root/beads-integration-disabled/home/.config/opencode/skills/testing-rules/SKILL.md"
test ! -e "$root/ghostty-only/home/.config/opencode/skills/testing-rules/SKILL.md"

for fixture in personal-with-beads external-opencode-beads; do
  home="$root/$fixture/home"
  mkdir -p "$home/.config/opencode/command" "$home/.config/opencode/commands" \
    "$home/.config/opencode/skills/work-beads"
  printf '%s\n' legacy >"$home/.config/opencode/command/orchestrate-bead.md"
  printf '%s\n' legacy >"$home/.config/opencode/commands/orchestrate-bead.md"
  printf '%s\n' legacy >"$home/.config/opencode/skills/work-beads/SKILL.md"
  printf '%s\n' unrelated >"$home/.config/opencode/commands/unrelated.md"
  chezmoi apply --source "$source_dir" --destination "$home" \
    --config "$source_dir/tests/fixtures/$fixture.toml" --cache "$root/cache/$fixture" \
    --persistent-state "$root/$fixture/state.boltdb" --exclude scripts,externals --force
  test ! -e "$home/.config/opencode/command/orchestrate-bead.md"
  test ! -e "$home/.config/opencode/commands/orchestrate-bead.md"
  test ! -e "$home/.config/opencode/skills/work-beads/SKILL.md"
  if [[ $fixture == personal-with-beads ]]; then
    test -f "$home/.config/opencode/commands/dry-code.md"
  else
    test ! -e "$home/.config/opencode/commands/dry-code.md"
  fi
  test "$(cat "$home/.config/opencode/commands/unrelated.md")" = unrelated
  test ! -e "$home/.config/opencode/skills/orchestration-worker-delivery/SKILL.md"
done

managed=$(chezmoi managed --source "$source_dir" \
  --config "$source_dir/tests/fixtures/personal-with-beads.toml" \
  --cache "$root/cache/managed" --exclude externals --include files)
printf '%s\n' "$managed" | grep -Fxq '.config/opencode/commands/dry-code.md'
managed=$(chezmoi managed --source "$source_dir" \
  --config "$source_dir/tests/fixtures/personal.toml" \
  --cache "$root/cache/unmanaged" --exclude externals --include files)
printf '%s\n' "$managed" | grep -Fxq '.config/opencode/commands/dry-code.md'
remove_list=$(chezmoi execute-template --source "$source_dir" \
  --config "$source_dir/tests/fixtures/external-opencode-beads.toml" \
  <"$source_dir/.chezmoiremove.tmpl")
printf '%s\n' "$remove_list" | grep -Fxq '.config/opencode/commands/dry-code.md'

# Isolated stand-ins exercise the personal-only ignore gate without editing
# the separately owned approved command or skill.
adr_source="$root/adr-source"
mkdir -p "$adr_source/dot_config/opencode/commands" \
  "$adr_source/dot_config/opencode/skills/consult-adr" \
  "$adr_source/dot_config/opencode/skills/write-adr"
cp "$source_dir/.chezmoiignore" "$adr_source/.chezmoiignore"
printf '%s\n' 'fixture command' >"$adr_source/dot_config/opencode/commands/write-adr.md"
printf '%s\n' 'fixture skill' >"$adr_source/dot_config/opencode/skills/consult-adr/SKILL.md"
printf '%s\n' 'fixture skill' >"$adr_source/dot_config/opencode/skills/write-adr/SKILL.md"
for fixture in personal work beads-integration-disabled external-opencode-beads; do
  home="$root/adr-$fixture/home"
  mkdir -p "$home"
  chezmoi apply --source "$adr_source" --destination "$home" \
    --config "$source_dir/tests/fixtures/$fixture.toml" --cache "$root/cache/adr-$fixture" \
    --persistent-state "$root/adr-$fixture/state.boltdb" --force
  if [ "$fixture" = personal ]; then
    test -f "$home/.config/opencode/commands/write-adr.md"
    test -f "$home/.config/opencode/skills/consult-adr/SKILL.md"
    test -f "$home/.config/opencode/skills/write-adr/SKILL.md"
  else
    test ! -e "$home/.config/opencode/commands/write-adr.md"
    test ! -e "$home/.config/opencode/skills/consult-adr/SKILL.md"
    test ! -e "$home/.config/opencode/skills/write-adr/SKILL.md"
  fi
done
# Derive a personal-role config with only the OpenCode module disabled, so the
# role and module gates are exercised independently of the work profile.
personal_no_opencode="$root/personal-opencode-disabled.toml"
sed 's/^opencode = true$/opencode = false/' \
  "$source_dir/tests/fixtures/personal.toml" >"$personal_no_opencode"
home="$root/adr-personal-opencode-disabled/home"
mkdir -p "$home"
chezmoi apply --source "$adr_source" --destination "$home" \
  --config "$personal_no_opencode" --cache "$root/cache/adr-personal-opencode-disabled" \
  --persistent-state "$root/adr-personal-opencode-disabled/state.boltdb" --force
test ! -e "$home/.config/opencode/commands/write-adr.md"
test ! -e "$home/.config/opencode/skills/consult-adr/SKILL.md"
test ! -e "$home/.config/opencode/skills/write-adr/SKILL.md"
# The external-OpenCode Beads-only profile still retains its existing Beads
# command/skill behavior while excluding the personal ADR artifacts.
test -f "$root/external-opencode-beads/home/.config/opencode/commands/orchestrate-epic.md"
test -f "$root/external-opencode-beads/home/.config/opencode/skills/testing-rules/SKILL.md"

render_identity() {
  local profile=$1 identity=$2 config=$3
  chezmoi execute-template --source "$source_dir" --config "$config" \
    <"$source_dir/dot_config/opencode/agents/$identity.md.tmpl" >"$root/$profile-$identity.md"
}
for identity in orchestrator architect; do
  render_identity personal "$identity" "$source_dir/tests/fixtures/personal.toml"
  render_identity work "$identity" "$source_dir/tests/fixtures/work.toml"
  render_identity personal-opencode-disabled "$identity" "$personal_no_opencode"
  grep -Fq 'consult-adr' "$root/personal-$identity.md"
  grep -Fq 'docs/adr/index.md' "$root/personal-$identity.md"
  grep -Fq 'consult-adr' "$root/personal/home/.config/opencode/agents/$identity.md"
  ! grep -Fq 'consult-adr' "$root/work-$identity.md"
  ! grep -Fq 'consult-adr' "$root/personal-opencode-disabled-$identity.md"
done
python3 - "$root/personal-architect.md" <<'PY'
import re
import sys
from pathlib import Path

text = Path(sys.argv[1]).read_text()
permissions = text.split("---", 2)[1].split("permissions:", 1)[1]
rules = re.findall(
    r'^  - action: (.+)\n    resource: (.+)\n    effect: (.+)$',
    permissions,
    re.MULTILINE,
)
assert ("shell", '"*"', "deny") in rules
assert ("shell", '"wbd list *"', "allow") in rules
assert ("shell", '"read-bead *"', "allow") in rules
assert ("shell", '"wbd scope show *"', "allow") in rules
assert ("shell", '"wbd scope active --json"', "allow") in rules
assert ("shell", '"wbd scope add *"', "allow") in rules
PY
grep -Fq 'Act as the primary delivery controller.' "$root/personal-orchestrator.md"
grep -Fq 'Design large cross-service or cross-area initiatives without implementing them.' \
  "$root/personal-architect.md"
python3 - "$root/personal-orchestrator.md" <<'PY'
import sys
from pathlib import Path

text = Path(sys.argv[1]).read_text()
lines = text.splitlines()

def has_line(*fragments):
    return any(all(fragment.lower() in line.lower() for fragment in fragments) for line in lines)

assert has_line("prefer a fresh worker", "self-contained assignments", "regardless of assignment size", "context pressure")
assert has_line("continuity-sensitive follow-ups", "size the upcoming assignment", "small/medium/large", "consequential unknowns")
assert has_line("opencode api get /api/experimental/session/{sessionid}/context/usage")
assert has_line("use", ".data.window.measured", ".data.window.limit")
assert ".data.window.used" not in text and "compactiontrigger" in text.lower()
assert has_line("at or below 55%", "prefer reuse", "any size")
assert has_line("above 55%", "reuse only for small", "fresh for medium or large")
assert has_line("55%", "only context-pressure policy threshold")
assert has_line("usage is unavailable", "not treat that as evidence of capacity")
assert has_line("leave compaction to opencode")
assert has_line("binding agreements", "active worktree ownership", "non-overlap", "paired correction/review cycle")
assert has_line("never authorizes a competing replacement worker")
assert has_line("for non-worker delegates", "reuse existing suitable delegates", "corrections", "closely related same-scope follow-ups")
PY
echo 'orchestration interfaces and installation boundaries: PASS'
