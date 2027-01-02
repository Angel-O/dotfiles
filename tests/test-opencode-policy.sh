#!/usr/bin/env bash
set -Eeuo pipefail

source_dir=${SOURCE_DIR:-$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)}

python3 - "$source_dir/dot_config/opencode/agents/orchestrator.md.tmpl" <<'PY'
import re
import sys
from pathlib import Path

text = Path(sys.argv[1]).read_text()
frontmatter = text.split("---", 2)[1]
permissions = frontmatter.split("permissions:", 1)[1]
actual = [
    match.groups()
    for match in re.finditer(
        r'^  - action: (.+)\n    resource: (.+)\n    effect: (.+)$',
        permissions,
        re.MULTILINE,
    )
]
assert actual == [
    ('"*"', '"*"', "deny"),
    ("external_directory", '"*"', "allow"),
    ("question", '"*"', "allow"),
    ("shell", '"*"', "allow"),
    ("orchestration_tracking", '"*"', "allow"),
    ("read", '"*"', "allow"),
    ("glob", '"*"', "allow"),
    ("grep", '"*"', "allow"),
    ("subagent", '"*"', "deny"),
    ("subagent", "integration", "allow"),
    ("subagent", "investigator", "allow"),
    ("subagent", "reviewer", "allow"),
    ("subagent", "implementation-readiness-reviewer", "allow"),
    ("webfetch", '"*"', "allow"),
    ("todowrite", '"*"', "allow"),
    ("skill", '"*"', "allow"),
    ("quota_status", '"*"', "allow"),
    ("handoff_session", '"*"', "allow"),
    ("read_session", '"*"', "allow"),
    ("shell", '"wbd create *"', "deny"),
    ("shell", '"wbd --json create *"', "deny"),
    ("shell", '"wbd new *"', "deny"),
    ("shell", '"wbd --json new *"', "deny"),
    ("shell", '"wbd show *"', "deny"),
    ("shell", '"wbd --json show *"', "deny"),
    ("shell", '"read-bead *--expand-dependencies*"', "deny"),
    ("shell", '"wbd claim *"', "deny"),
    ("shell", '"wbd --json claim *"', "deny"),
    ("shell", '"wbd unclaim *"', "deny"),
    ("shell", '"wbd --json unclaim *"', "deny"),
    ("shell", '"wbd update *"', "deny"),
    ("shell", '"wbd --json update *"', "deny"),
    ("shell", '"wbd close *"', "deny"),
    ("shell", '"wbd --json close *"', "deny"),
    ("shell", '"wbd reopen *"', "deny"),
    ("shell", '"wbd --json reopen *"', "deny"),
    ("shell", '"*/wbd claim *"', "deny"),
    ("shell", '"*/wbd --json claim *"', "deny"),
    ("shell", '"*/wbd unclaim *"', "deny"),
    ("shell", '"*/wbd --json unclaim *"', "deny"),
    ("shell", '"*/wbd update *"', "deny"),
    ("shell", '"*/wbd --json update *"', "deny"),
    ("shell", '"*/wbd close *"', "deny"),
    ("shell", '"*/wbd --json close *"', "deny"),
    ("shell", '"*/wbd reopen *"', "deny"),
    ("shell", '"*/wbd --json reopen *"', "deny"),
]
assert text.count("  - action: orchestration_tracking\n    resource: \"*\"\n    effect: allow") == 1
assert "  - action: tool\n" not in frontmatter
PY

python3 - "$source_dir/dot_config/opencode/agents/implementation-readiness-reviewer.md" <<'PY'
import re
import sys
from pathlib import Path

text = Path(sys.argv[1]).read_text()
frontmatter = text.split("---", 2)[1]
rules = re.findall(
    r'^  - action: (.+)\n    resource: (.+)\n    effect: (.+)$',
    frontmatter.split("permissions:", 1)[1],
    re.MULTILINE,
)
assert rules == [('"*"', '"*"', "deny")]
PY

python3 - "$source_dir/dot_config/opencode/agents" <<'PY'
import fnmatch
import re
import sys
from pathlib import Path

agents = Path(sys.argv[1])
for path in agents.glob("*.md*"):
    text = path.read_text()
    frontmatter = text.split("---", 2)[1]
    rules = [
        tuple(value.strip('"') for value in match.groups())
        for match in re.finditer(
            r'^  - action: (.+)\n    resource: (.+)\n    effect: (.+)$',
            frontmatter.split("permissions:", 1)[1],
            re.MULTILINE,
        )
    ]
    matches = [
        effect
        for action, resource, effect in rules
        if fnmatch.fnmatchcase("skill", action)
        and fnmatch.fnmatchcase("write-adr", resource)
    ]
    allowed = matches[-1] == "allow" if matches else False
    assert allowed == (path.name == "orchestrator.md.tmpl"), (path.name, matches)
PY

python3 - "$source_dir/dot_config/opencode/agents/architect.md.tmpl" <<'PY'
import re
import sys
from fnmatch import fnmatchcase
from pathlib import Path

text = Path(sys.argv[1]).read_text()
frontmatter = text.split("---", 2)[1]
permissions = [
    match.groups()
    for match in re.finditer(
        r'^  - action: (.+)\n    resource: (.+)\n    effect: (.+)$',
        frontmatter.split("permissions:", 1)[1],
        re.MULTILINE,
    )
]
rules = [
    (action.strip('"'), resource.strip('"'), effect)
    for action, resource, effect in permissions
]
assert ("*", "*", "deny") in rules
assert ("shell", "*", "deny") in rules
assert ("shell", "wbd list *", "allow") in rules
assert ("shell", "wbd scope show *", "allow") in rules
assert ("shell", "mutate-bead description * *", "allow") in rules

def allowed(command):
    decision = "ask"
    for action, pattern, effect in rules:
        if action == "shell" and fnmatchcase(command, pattern):
            decision = effect
    return decision == "allow"

allowed_reads = (
    "wbd list --paginate --limit 50 --sort updated_at:desc --brief --json",
    "wbd list --brief --json --paginate --limit 50 --sort updated_at:desc",
    "wbd list --paginate --limit 50 --sort updated_at:desc --cursor opaque-cursor --brief --json",
    "wbd list --paginate --limit 50 --sort updated_at:desc --brief",
    "wbd list --brief --paginate --limit 50 --sort updated_at:desc",
    "wbd list --json",
    "wbd list --json --paginate --limit 50 --sort updated_at:desc --brief",
    "wbd list --json --paginate --limit 50 --sort updated_at:desc --cursor opaque-cursor --brief",
    "wbd scope show active --json",
    "wbd scope show active",
    "wbd scope show example-scope --json --paginate --limit 50",
    "wbd scope show example-scope --json --paginate --limit 50 --cursor opaque-cursor",
    "wbd scope show example-scope --paginate --limit 50",
)
for command in allowed_reads:
    assert allowed(command), command

for command in (
    "wbd scope active --json",
    "wbd scope add bead-123 --json",
    "write-bead example --type task --json",
    "wbd dep add child parent --type parent-child --json",
    "mutate-bead description epic text",
):
    assert allowed(command), command

for command in (
    "wbd create 'example' --type task --json",
    "wbd create --help",
    "wbd --json create example --type task --json",
    "wbd --json create --help",
    "wbd new example --type task --json",
    "wbd new --help",
    "wbd --json new example --type task --json",
    "wbd --json new --help",
    "wbd create example --type task --json | cat",
    "wbd --json create example --type task --json | cat",
    "wbd new example --type task --json | cat",
    "wbd --json new example --type task --json | cat",
    "wbd scope activate viewer-harmony --json",
    "wbd scope remove bead-123 --json",
    "wbd claim bead-123 --json",
    "wbd --json claim bead-123",
    "git status",
    "echo unrelated",
):
    assert not allowed(command), command
for operation in ("claim", "unclaim", "update", "close", "reopen"):
    assert not allowed(f"wbd {operation} bead-123 --json")
    assert not allowed(f"wbd --json {operation} bead-123")
    assert not allowed(f"wbd {operation} --help")
    assert not allowed(f"wbd --json {operation} --help")
    assert not allowed(f"/usr/local/bin/wbd {operation} bead-123 --json")
    assert not allowed(f"/usr/local/bin/wbd --json {operation} bead-123")
    assert not allowed(f"/usr/local/bin/wbd {operation} --help")
    assert not allowed(f"/usr/local/bin/wbd --json {operation} --help")
assert not allowed("mutate-bead --help")
assert not allowed("wbd update epic --description text --json")

# Existing publication permissions remain explicit and unchanged.
assert ("shell", "wbd scope add *", "allow") in rules
assert ("shell", "wbd dep add *", "allow") in rules
PY
