#!/usr/bin/env python3
"""Focused isolated checks for conditional metadata and paged delivery."""

import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
HELPER = SOURCE / "dot_local/bin/executable_read-bead"


# Ordered shell rules preserve the managed deny boundary across every role.
roles = {
    "architect": ("architect.md.tmpl", True),
    "orchestrator": ("orchestrator.md.tmpl", False),
    "worker": ("worker.md.tmpl", False),
    "reviewer": ("reviewer.md", False),
    "investigator": ("investigator.md", False),
    "integration": ("integration.md", False),
    "scope-complexity-reviewer": ("scope-complexity-reviewer.md", False),
    "test-scope-reviewer": ("test-scope-reviewer.md", False),
    "code-style-reviewer": ("code-style-reviewer.md", False),
}

def ordered_rules(name):
    text = (SOURCE / "dot_config/opencode/agents" / roles[name][0]).read_text()
    frontmatter = text.split("---", 2)[1]
    return [(action.strip('"'), resource.strip('"'), effect) for action, resource, effect in re.findall(
        r"^  - action: (.+)\n    resource: (.+)\n    effect: (.+)$", frontmatter, re.M
    )]

def decision(rules, resource):
    result = "ask"
    for action, pattern, effect in rules:
        if action in {"*", "shell"} and (fnmatch.fnmatchcase(resource, pattern) or (pattern.endswith(" *") and resource == pattern[:-2])):
            result = effect
    return result

def action_decision(rules, action, resource):
    result = "ask"
    for rule_action, pattern, effect in rules:
        if rule_action in {"*", action} and (fnmatch.fnmatchcase(resource, pattern) or (pattern.endswith(" *") and resource == pattern[:-2])):
            result = effect
    return result

for role, (filename, architect) in roles.items():
    rules = ordered_rules(role)
    if role in {"worker", "reviewer", "investigator", "integration"}:
        for skill_name in ("ponytail", "beads-hub", "beads-hub-closeout", "delivery-closeout-router"):
            assert action_decision(rules, "skill", skill_name) == "deny", (role, skill_name)
        expected_shell = [
            ("shell", "write-bead", "deny"), ("shell", "write-bead *", "deny"),
            ("shell", "wbd", "deny"), ("shell", "wbd *", "deny"),
            ("shell", "wbv", "deny"), ("shell", "wbv *", "deny"),
            ("shell", "bd", "deny"), ("shell", "bd *", "deny"),
            ("shell", "bv", "deny"), ("shell", "bv *", "deny"),
            ("shell", "br", "deny"), ("shell", "br *", "deny"),
            ("shell", "mutate-bead *", "deny"), ("shell", "*/mutate-bead *", "deny"),
        ]
        expected_shell += [
            rule
            for operation in ("claim", "unclaim", "update", "close", "reopen")
            for rule in (
                ("shell", f"*/wbd {operation} *", "deny"),
                ("shell", f"*/wbd --json {operation} *", "deny"),
            )
        ]
        expected_shell += (
            [("shell", "read-bead", "deny"), ("shell", "read-bead *", "deny")]
            if role == "integration"
            else [("shell", "read-bead *--expand-dependencies*", "deny")]
        )
        shell_rules = [rule for rule in rules if rule[0] == "shell"]
        start = shell_rules.index(("shell", "write-bead", "deny"))
        assert shell_rules[start:] == expected_shell, role
    else:
        if role in {"architect", "orchestrator"}:
            expected_tail = [
                ("shell", "wbd create *", "deny"), ("shell", "wbd --json create *", "deny"),
                ("shell", "wbd new *", "deny"), ("shell", "wbd --json new *", "deny"),
                ("shell", "wbd show *", "deny"), ("shell", "wbd --json show *", "deny"),
            ]
            if role == "orchestrator":
                expected_tail.append(("shell", "read-bead *--expand-dependencies*", "deny"))
            expected_tail.extend(
                rule
                for operation in ("claim", "unclaim", "update", "close", "reopen")
                for rule in (
                    ("shell", f"wbd {operation} *", "deny"),
                    ("shell", f"wbd --json {operation} *", "deny"),
                )
            )
            if role in {"architect", "orchestrator"}:
                expected_tail.extend(
                    rule
                    for operation in ("claim", "unclaim", "update", "close", "reopen")
                    for rule in (
                        ("shell", f"*/wbd {operation} *", "deny"),
                        ("shell", f"*/wbd --json {operation} *", "deny"),
                    )
                )
        else:
            expected_tail = [
                ("shell", "wbd show *", "deny"), ("shell", "wbd --json show *", "deny"),
                ("shell", "read-bead *--expand-dependencies*", "deny"),
            ]
        assert rules[-len(expected_tail):] == expected_tail, role
    filing_access = role in {"architect", "orchestrator"}
    assert action_decision(rules, "skill", "write-bead") == ("allow" if filing_access else "deny"), role
    assert action_decision(rules, "skill", "beads-hub") == ("allow" if filing_access else "deny"), role
    read_skill_access = role in {"architect", "orchestrator", "worker", "reviewer", "scope-complexity-reviewer", "investigator"}
    assert action_decision(rules, "skill", "read-bead") == ("allow" if read_skill_access else "deny"), role
    assert decision(rules, "read-bead example") == ("allow" if read_skill_access else "deny"), role
    assert decision(rules, "write-bead example --type task") == ("allow" if filing_access else "deny"), role
    if not filing_access:
        for command in ("write-bead", "wbd", "wbv", "bd", "bv", "br"):
            for resource in (command, f"{command} example"):
                assert decision(rules, resource) == "deny", (role, resource)
    for resource in (
        "wbd create example --type task --json", "wbd create --help",
        "wbd --json create example --type task --json", "wbd --json create --help",
        "wbd new example --type task --json", "wbd new --help",
        "wbd --json new example --type task --json", "wbd --json new --help",
    ):
        assert decision(rules, resource) == "deny", (role, resource)
    for resource in (
        "wbd show example", "wbd show example --json", "wbd show --json example",
        "wbd show example --brief --json", "wbd show --help", "wbd --json show example",
        "wbd --json show --help",
    ):
        assert decision(rules, resource) == "deny", (role, resource)
    assert decision(rules, "wbd scope show active --json") == ("allow" if role in {"architect", "orchestrator"} else "deny"), role
    assert decision(rules, "wbd comments example --json") == ("allow" if role in {"architect", "orchestrator"} else "deny"), role
    expansion = decision(rules, "read-bead example --metadata --expand-dependencies")
    assert expansion == ("allow" if architect else "deny"), role
    assert decision(rules, "read-bead example --page 2 --version opaque") == (
        "allow" if role in {"architect", "orchestrator", "worker", "reviewer", "scope-complexity-reviewer", "investigator"}
        else "deny"
    ), role
    unknown_shell = role in {"orchestrator", "worker", "reviewer", "integration", "investigator"}
    assert decision(rules, "unknown command") == ("allow" if unknown_shell else "deny"), role
    # Model compound scanner resources; this is configuration matching, not host enforcement.
    assert decision(rules, "wbd --json show example") == "deny", role
    assert decision(rules, "read-bead example") == ("allow" if read_skill_access else "deny"), role
    for resource in (
        "wbd create example --type task",
        "wbd --json create example --type task",
        "wbd new example --type task",
        "wbd --json new example --type task",
    ):
        assert decision(rules, resource) == "deny", (role, resource)
    for operation in ("claim", "unclaim", "update", "close", "reopen"):
        for resource in (
            *(f"{executable} {operation} example --json" for executable in ("wbd", "/usr/local/bin/wbd", "$HOME/.local/bin/wbd", "~/bin/wbd")),
            *(f"{executable} --json {operation} example" for executable in ("wbd", "/usr/local/bin/wbd", "$HOME/.local/bin/wbd", "~/bin/wbd")),
            *(f"{executable} {operation} --help" for executable in ("wbd", "/usr/local/bin/wbd", "$HOME/.local/bin/wbd", "~/bin/wbd")),
            *(f"{executable} --json {operation} --help" for executable in ("wbd", "/usr/local/bin/wbd", "$HOME/.local/bin/wbd", "~/bin/wbd")),
        ):
            assert decision(rules, resource) == "deny", (role, resource)
    for helper_path in ("mutate-bead claim example", "/usr/local/bin/mutate-bead claim example", "$HOME/.local/bin/mutate-bead claim example", "~/bin/mutate-bead claim example"):
        assert decision(rules, helper_path) == ("allow" if role == "orchestrator" else "deny"), role
    assert decision(rules, "mutate-bead --help") == ("allow" if role == "orchestrator" else "deny"), role
    assert decision(rules, "mutate-bead update example") == ("allow" if role == "orchestrator" else "deny"), role
    if role == "architect":
        assert decision(rules, "mutate-bead description example text") == "allow"
        assert decision(rules, "mutate-bead update example --status closed") == "deny"
    if role in {"worker", "investigator", "reviewer", "integration"}:
        assert decision(rules, "mutate-bead claim example") == "deny", role
    path_unrelated = role in {"orchestrator", "worker", "reviewer", "integration", "investigator"}
    for executable in ("/usr/local/bin/wbd", "$HOME/.local/bin/wbd", "~/bin/wbd"):
        assert decision(rules, f"{executable} list --json") == ("allow" if path_unrelated else "deny"), (role, executable)
    if role == "worker":
        assert action_decision(rules, "skill", "read-bead") == "allow"
        assert action_decision(rules, "skill", "beads-hub") == "deny"
        assert action_decision(rules, "skill", "write-adr") == "deny"
        assert action_decision(rules, "subagent", "test-scope-reviewer") == "allow"
        assert decision(rules, "git show HEAD") == "allow"

with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    fake = root / "wbd"
    record_file = root / "record.json"
    calls = root / "calls"
    fake.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, pathlib, sys\n"
        "with pathlib.Path(os.environ['CALLS']).open('a') as f: f.write(json.dumps(sys.argv[1:])+'\\n')\n"
        "sys.stdout.write(pathlib.Path(os.environ['RECORD']).read_text())\n"
        "sys.exit(int(os.environ.get('FAIL_LOOKUP', '0')))\n"
    )
    fake.chmod(0o700)
    base_env = {
        **os.environ, "PATH": str(root) + os.pathsep + os.environ["PATH"],
        "RECORD": str(record_file), "CALLS": str(calls),
        "XDG_STATE_HOME": str(root / "state"), "OPENCODE_SESSION_ID": "fixture-session",
    }
    record = {
        "id": "example", "description": "## Scope\nRead only.\n",
        "title": "Read example", "status": "open", "issue_type": "task",
        "dependencies": [],
    }
    record_file.write_text(json.dumps(record))

    def invoke(*flags, env=None):
        previous = len(calls.read_text().splitlines()) if calls.exists() else 0
        result = subprocess.run(
            [sys.executable, str(HELPER), "example", *flags],
            env=env or base_env, capture_output=True, text=True,
        )
        current = len(calls.read_text().splitlines()) if calls.exists() else 0
        assert current == previous + 1, (flags, result.stderr)
        return result

    first = invoke()
    assert first.returncode == 0 and first.stdout == record["description"]
    assert invoke().stdout.startswith("Unchanged")
    meta = invoke("--metadata")
    assert meta.returncode == 0
    projection = json.loads(meta.stdout.splitlines()[1])
    assert projection == {key: value for key, value in record.items() if key != "description"}
    assert meta.stdout.endswith("Unchanged — reuse only if the full specification is still in context; after compaction or context loss, rerun with --force.\n")
    record["title"] = "Current metadata"
    record.pop("dependencies")
    record_file.write_text(json.dumps(record))
    fresh = invoke("--metadata")
    assert '"title": "Current metadata"' in fresh.stdout and "dependencies" not in fresh.stdout
    assert "Unchanged" in fresh.stdout
    assert invoke("--force").stdout == record["description"]
    record["description"] = "Revised\n"
    record_file.write_text(json.dumps(record))
    assert invoke().stdout == "Description changed since the prior read.\nRevised\n"
    receipts = list((root / "state/opencode/bead-reads").glob("*/*.json"))
    assert len(receipts) == 1 and set(json.loads(receipts[0].read_text())) == {"sha256"}
    assert receipts[0].stat().st_mode & 0o077 == 0
    second_session = {**base_env, "OPENCODE_SESSION_ID": "another-session"}
    assert invoke(env=second_session).stdout == record["description"]
    assert invoke(env=second_session).stdout.startswith("Unchanged")

    # Huge single-line text exercises byte paging and exact concatenation.
    record["description"] = ("x🦄y" * 14805) + " end\n"
    record_file.write_text(json.dumps(record, ensure_ascii=False))
    pieces = []
    result = invoke("--force")
    while True:
        match = re.match(r"Page (\d+)/(\d+); bytes=(\d+)\n", result.stdout)
        assert match, (result.stdout[:100], result.stderr)
        n, total, byte_count = map(int, match.groups())
        assert n == len(pieces) + 1 and total >= n
        encoded = result.stdout[match.end():].encode("utf-8")
        body = encoded[:byte_count].decode("utf-8")
        framing = encoded[byte_count:].decode("utf-8")
        assert framing.startswith("\n")
        assert len(body.encode("utf-8")) == byte_count
        assert byte_count <= 24000 and body.count("\n") <= 500
        pieces.append(body)
        if framing == "\nComplete\n":
            break
        next_command = re.fullmatch(r"\nContinue with: (read-bead .+)\n", framing)
        assert next_command, framing[:100]
        command_text = next_command.group(1)
        args = command_text.split()[2:]
        result = invoke(*args)
    assert "".join(pieces) == "Description changed since the prior read.\n" + record["description"]
    assert invoke().stdout.startswith("Unchanged")

    # Hidden description drift while paging unchanged metadata must reject before body output.
    def finish_paged(result, env=None):
        bodies = []
        while True:
            match = re.match(r"Page (\d+)/(\d+); bytes=(\d+)\n", result.stdout)
            assert match, (result.stdout[:100], result.stderr)
            amount = int(match.group(3))
            encoded = result.stdout[match.end():].encode("utf-8")
            bodies.append(encoded[:amount].decode("utf-8"))
            framing = encoded[amount:].decode("utf-8")
            if framing == "\nComplete\n":
                return "".join(bodies)
            next_command = re.fullmatch(r"\nContinue with: (read-bead .+)\n", framing)
            assert next_command
            result = invoke(*next_command.group(1).split()[2:], env=env)

    def closed_pipe(*flags):
        read_fd, write_fd = os.pipe()
        os.close(read_fd)
        try:
            return subprocess.run(
                [sys.executable, str(HELPER), "example", *flags],
                env=base_env, stdout=write_fd, stderr=subprocess.PIPE,
            )
        finally:
            os.close(write_fd)

    # First-page flush failure leaves no reusable receipt.
    record["description"] = "small revised body\n"
    record_file.write_text(json.dumps(record))
    failed_first = closed_pipe("--force")
    assert failed_first.returncode != 0
    assert invoke().stdout == "small revised body\n"

    # Final-page flush failure leaves progress, not success; next initial call restarts.
    record["description"] = "z" * 60000
    record_file.write_text(json.dumps(record))
    page = invoke("--force")
    while True:
        match = re.match(r"Page (\d+)/(\d+); bytes=(\d+)\n", page.stdout)
        total = int(match.group(2))
        framing = page.stdout.encode("utf-8")[match.end():]
        byte_count = int(match.group(3))
        tail = framing[byte_count:].decode("utf-8")
        if tail == "\nComplete\n":
            break
        command_text = re.fullmatch(r"\nContinue with: (read-bead .+)\n", tail).group(1)
        command_args = command_text.split()[2:]
        if int(match.group(1)) + 1 == total:
            failed_final = closed_pipe(*command_args)
            assert failed_final.returncode != 0
            break
        page = invoke(*command_args)
    assert invoke().stdout.startswith("Page 1/")

    # The incident-sized multiline baseline reassembles byte-for-byte.
    record["description"] = ("l" * 568 + "\n") * 103 + "z" * 613
    assert len(record["description"].encode("utf-8")) == 59220
    record_file.write_text(json.dumps(record))
    incident_stream = finish_paged(invoke("--force"))
    assert incident_stream.endswith(record["description"])

    # A metadata-only overflow on unchanged text preserves the existing description receipt.
    record["description"] = "m" * 60000
    record_file.write_text(json.dumps(record))
    full = invoke("--force")
    finish_paged(full)
    receipt_before = receipts[0].read_bytes()
    record["title"] = "".join(["field"] * 9000)
    record_file.write_text(json.dumps(record))
    unchanged_page = invoke("--metadata")
    assert finish_paged(unchanged_page).startswith("Metadata (JSON):\n")
    assert receipts[0].read_bytes() == receipt_before

    # Projection drift and hidden description drift reject before page body.
    unchanged_page = invoke("--metadata")
    continuation_args = re.search(r"Continue with: (read-bead .+)\n", unchanged_page.stdout).group(1).split()[2:]
    without_projection = [arg for arg in continuation_args if arg != "--metadata"]
    calls_before_mode_change = len(calls.read_text().splitlines())
    changed_mode = subprocess.run(
        [sys.executable, str(HELPER), "example", *without_projection],
        env=base_env, capture_output=True, text=True,
    )
    assert changed_mode.returncode != 0 and not changed_mode.stdout
    assert len(calls.read_text().splitlines()) == calls_before_mode_change
    command = continuation_args
    record["title"] = "".join(["other"] * 9000)
    record_file.write_text(json.dumps(record))
    projected_drift = invoke(*command)
    assert projected_drift.returncode != 0 and not projected_drift.stdout

    record["title"] = "".join(["field"] * 9000)
    record_file.write_text(json.dumps(record))
    unchanged_page = invoke("--metadata")
    command_text = re.search(r"Continue with: (read-bead .+)\n", unchanged_page.stdout).group(1)
    command = command_text.split()[2:]
    record["description"] = "n" * 60000
    record_file.write_text(json.dumps(record))
    stale = invoke(*command)
    assert stale.returncode != 0 and "Page 2/" not in stale.stdout and "restart" in stale.stderr

    # Expanded mode survives every independently fetched continuation.
    record["description"] = "e" * 60000
    record["dependencies"] = [
        {
            "id": "dep-1", "title": "Prerequisite", "dependency_type": "blocks",
            "dependencies": [
                {"id": "dep-2", "title": "Nested prerequisite", "dependency_type": "parent-child"}
            ],
        }
    ]
    record_file.write_text(json.dumps(record))
    before_expanded = len(calls.read_text().splitlines())
    expanded = invoke("--metadata", "--expand-dependencies", "--force")
    assert "--expand-dependencies" in re.search(r"Continue with: (read-bead .+)\n", expanded.stdout).group(1)
    expanded_stream = finish_paged(expanded)
    projection = {key: value for key, value in record.items() if key != "description"}
    expected_expanded = (
        "Metadata (JSON):\n"
        + json.dumps(projection, ensure_ascii=False, sort_keys=True)
        + "\n\nDescription changed since the prior read.\n"
        + record["description"]
    )
    assert expanded_stream == expected_expanded
    assert '"title": "Nested prerequisite"' in expanded_stream
    expanded_calls = [json.loads(line) for line in calls.read_text().splitlines()[before_expanded:]]
    assert expanded_calls and all(call == ["show", "example", "--json", "--expand-dependencies"] for call in expanded_calls)

    # Replaying a consumed continuation cannot emit its body or advance success.
    record["description"] = "r" * 60000
    record_file.write_text(json.dumps(record))
    first_page = invoke("--force")
    replay = re.search(r"Continue with: (read-bead .+)\n", first_page.stdout).group(1)
    second = invoke(*replay.split()[2:])
    replayed = invoke(*replay.split()[2:])
    assert replayed.returncode == 0 and replayed.stdout.startswith("Page 2/")
    assert invoke().stdout.startswith("Page 1/")

    # A forced delivery of the same description clears prior success before failure.
    record["description"] = "q" * 60000
    record_file.write_text(json.dumps(record))
    finish_paged(invoke("--force"))
    assert receipts[0].exists()
    abandoned = invoke("--force")
    assert abandoned.stdout.startswith("Page 1/")
    restarted_same_text = invoke()
    assert restarted_same_text.stdout.startswith("Page 1/")
    finish_paged(restarted_same_text)
    assert invoke().stdout.startswith("Unchanged")
    assert closed_pipe("--force").returncode != 0
    assert invoke().stdout.startswith("Page 1/")

    # A failed page flush cannot promote an interrupted full delivery to reusable success.
    record["description"] = "f" * 60000
    record_file.write_text(json.dumps(record))
    started = invoke("--force")
    command_text = re.search(r"Continue with: (read-bead .+)\n", started.stdout).group(1)
    read_fd, write_fd = os.pipe()
    os.close(read_fd)
    try:
        failed_page = subprocess.run(
            [sys.executable, str(HELPER), "example", *command_text.split()[2:]],
            env=base_env, stdout=write_fd, stderr=subprocess.PIPE,
        )
    finally:
        os.close(write_fd)
    assert failed_page.returncode != 0
    restarted = invoke()
    assert restarted.stdout.startswith("Page 1/")

    # Persistence unavailable at the state root still permits version-checked stateless pages.
    blocked_state = root / "blocked-state"
    blocked_state.write_text("not a directory")
    blocked_env = {**base_env, "XDG_STATE_HOME": str(blocked_state)}
    record["description"] = "u" * 60000
    record_file.write_text(json.dumps(record))
    stateless = invoke("--force", env=blocked_env)
    assert finish_paged(stateless, env=blocked_env).endswith(record["description"])
    assert invoke(env=blocked_env).stdout.startswith("Page 1/")

    # Deterministically fail tempfile creation even when tests run as root.
    failing_state = root / "failing-state"
    session_key = hashlib.sha256(base_env["OPENCODE_SESSION_ID"].encode()).hexdigest()
    session_dir = failing_state / "opencode/bead-reads" / session_key
    patch_dir = root / "fail-save"
    patch_dir.mkdir()
    (patch_dir / "sitecustomize.py").write_text(
        "import tempfile\n"
        "def fail_mkstemp(*args, **kwargs): raise PermissionError('injected receipt failure')\n"
        "tempfile.mkstemp = fail_mkstemp\n"
    )
    failing_env = {
        **base_env, "XDG_STATE_HOME": str(failing_state),
        "PYTHONPATH": str(patch_dir) + os.pathsep + os.environ.get("PYTHONPATH", ""),
    }
    record["description"] = "v" * 60000
    record_file.write_text(json.dumps(record))
    failed_save_pages = invoke("--force", env=failing_env)
    assert finish_paged(failed_save_pages, env=failing_env).endswith(record["description"])
    assert invoke(env=failing_env).stdout.startswith("Page 1/")
    assert not list(session_dir.glob("*.json"))

    # Existing success that cannot be inspected privately blocks forced delivery.
    unsafe_state = root / "unsafe-state"
    unsafe_session_dir = unsafe_state / "opencode/bead-reads" / session_key
    unsafe_session_dir.mkdir(parents=True, mode=0o700)
    (unsafe_state / "opencode").chmod(0o700)
    (unsafe_state / "opencode/bead-reads").chmod(0o700)
    unsafe_receipt = unsafe_session_dir / (hashlib.sha256(b"example").hexdigest() + ".json")
    unsafe_receipt.write_text(json.dumps({"sha256": "0" * 64}))
    unsafe_receipt.chmod(0o644)
    unsafe_env = {**base_env, "XDG_STATE_HOME": str(unsafe_state)}
    blocked = invoke("--force", env=unsafe_env)
    assert blocked.returncode != 0 and not blocked.stdout

    # Stateless pages work but never produce a reusable receipt.
    no_session = {key: value for key, value in base_env.items() if key != "OPENCODE_SESSION_ID"}
    saved_state = receipts[0].read_bytes()
    stateless = invoke("--force", env=no_session)
    next_command = re.search(r"Continue with: (read-bead .+)\n", stateless.stdout).group(1)
    while "Complete" not in (result := invoke(*next_command.split()[2:], env=no_session)).stdout:
        next_command = re.search(r"Continue with: (read-bead .+)\n", result.stdout).group(1)
    assert receipts[0].read_bytes() == saved_state

    calls_before = len(calls.read_text().splitlines())
    invalid = subprocess.run([sys.executable, str(HELPER), "example", "--metadata", "--metadata"], env=base_env, capture_output=True, text=True)
    help_result = subprocess.run([sys.executable, str(HELPER), "--help"], env=base_env, capture_output=True, text=True)
    assert invalid.returncode == 2 and help_result.returncode == 0
    assert len(calls.read_text().splitlines()) == calls_before
    record["id"] = "wrong-record"
    record_file.write_text(json.dumps(record))
    assert invoke().returncode != 0
    record["id"] = "example"
    record_file.write_text("not valid JSON")
    assert invoke().returncode != 0
    record_file.write_text(json.dumps(record))
    assert invoke(env={**base_env, "FAIL_LOOKUP": "1"}).returncode != 0
    print("canonical helper conditional and paging checks: PASS")
