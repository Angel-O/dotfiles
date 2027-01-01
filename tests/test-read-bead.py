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
        close_bead_commands = (
            "close-bead synthetic --reason done",
            "/usr/local/bin/close-bead synthetic --reason done",
        )
        for command in close_bead_commands:
            assert decision(rules, command) == "deny", (role, command)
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
        close_bead_denies = [
            rule
            for rule in shell_rules
            if rule[2] == "deny"
            and rule[1] != "*"
            and any(fnmatch.fnmatchcase(command, rule[1]) for command in close_bead_commands)
        ]
        shell_rules = [rule for rule in shell_rules if rule not in close_bead_denies]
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
        assert "--version" not in command_text
        assert re.fullmatch(r"read-bead example(?: --metadata)?(?: --expand-dependencies)? --page [2-9][0-9]*", command_text)
        args = command_text.split()[2:]
        result = invoke(*args)
    assert "".join(pieces) == "Description changed since the prior read.\n" + record["description"]
    assert invoke().stdout.startswith("Unchanged")

    # Hidden description drift while paging unchanged metadata must reject before body output.
    def finish_paged(result, env=None, expected_flags=None):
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
            command_text = next_command.group(1)
            if expected_flags is not None:
                assert "--version" not in command_text
                assert all(flag in command_text for flag in expected_flags)
            result = invoke(*command_text.split()[2:], env=env)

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

    # The incident-sized managed pages reassemble byte-for-byte without token copying.
    record["description"] = "baseline before incident shape\n"
    record_file.write_text(json.dumps(record))
    assert invoke("--force").stdout == record["description"]
    first_incident_description = ("l" * 41 + "\n") * 498 + "l" * 230 + "\n"
    record["description"] = first_incident_description + "\n" + "z" * 15601
    record_file.write_text(json.dumps(record))
    incident_first = invoke("--force")
    first_match = re.match(r"Page 1/(\d+); bytes=(\d+)\n", incident_first.stdout)
    assert first_match and int(first_match.group(2)) == 21189, repr(incident_first.stdout[:100])
    first_body = incident_first.stdout[first_match.end():].encode("utf-8")[:21189].decode("utf-8")
    assert first_body.endswith("\n") and first_body.count("\n") == 500
    incident_command = re.search(r"Continue with: (read-bead .+)\n", incident_first.stdout).group(1)
    assert "--page 2" in incident_command and "--version" not in incident_command
    incident_second = invoke(*incident_command.split()[2:])
    second_match = re.match(r"Page 2/(\d+); bytes=(\d+)\n", incident_second.stdout)
    assert second_match and int(second_match.group(2)) == 15602
    second_body = incident_second.stdout[second_match.end():].encode("utf-8")[:15602].decode("utf-8")
    assert incident_second.stdout.endswith("\nComplete\n")
    incident_stream = first_body + second_body
    assert incident_stream == "Description changed since the prior read.\n" + record["description"]

    # A metadata-only overflow on unchanged text preserves the existing description receipt.
    record["description"] = "m" * 60000
    record_file.write_text(json.dumps(record))
    full = invoke("--force")
    finish_paged(full)
    receipt_before = receipts[0].read_bytes()
    record["title"] = "".join(["field"] * 9000)
    record_file.write_text(json.dumps(record))
    unchanged_page = invoke("--metadata")
    metadata_stream = finish_paged(unchanged_page, expected_flags=("--metadata",))
    expected_metadata_stream = (
        "Metadata (JSON):\n"
        + json.dumps({key: value for key, value in record.items() if key != "description"}, ensure_ascii=False, sort_keys=True)
        + "\n\nUnchanged — reuse only if the full specification is still in context; after compaction or context loss, rerun with --force.\n"
    )
    assert metadata_stream == expected_metadata_stream
    assert receipts[0].read_bytes() == receipt_before

    # A plain unchanged read retires oversized metadata progress but keeps success.
    pending_metadata = invoke("--metadata")
    pending_command = re.search(r"Continue with: (read-bead .+)\n", pending_metadata.stdout).group(1)
    assert "--metadata" in pending_command and "--version" not in pending_command
    assert invoke().stdout.startswith("Unchanged")
    assert json.loads(receipts[0].read_text()) == {"sha256": hashlib.sha256(record["description"].encode()).hexdigest()}
    before_retired = len(calls.read_text().splitlines())
    retired = subprocess.run(
        [sys.executable, str(HELPER), *pending_command.split()[1:]],
        env=base_env, capture_output=True, text=True,
    )
    assert retired.returncode != 0 and not retired.stdout
    assert len(calls.read_text().splitlines()) == before_retired

    # Fresh description-only reuse survives title drift; the old projection continuation does not.
    metadata_pending = invoke("--metadata")
    title_bound_command = re.search(r"Continue with: (read-bead .+)\n", metadata_pending.stdout).group(1)
    record["title"] = "updated title only"
    record_file.write_text(json.dumps(record))
    title_drift = invoke(*title_bound_command.split()[2:])
    assert title_drift.returncode != 0 and not title_drift.stdout and "restart" in title_drift.stderr
    assert invoke().stdout.startswith("Unchanged")
    assert json.loads(receipts[0].read_text()) == {"sha256": hashlib.sha256(record["description"].encode()).hexdigest()}
    record["title"] = "".join(["field"] * 9000)
    record_file.write_text(json.dumps(record))

    # A well-formed but mismatched retained digest cannot become success at completion.
    mismatched_prior = invoke("--metadata")
    mismatched_command = re.search(r"Continue with: (read-bead .+)\n", mismatched_prior.stdout).group(1)
    mismatched_state = json.loads(receipts[0].read_text())
    mismatched_state["progress"]["prior_sha256"] = "0" * 64
    receipts[0].write_text(json.dumps(mismatched_state))
    receipts[0].chmod(0o600)
    completed_without_prior = invoke(*mismatched_command.split()[2:])
    assert completed_without_prior.returncode == 0 and completed_without_prior.stdout.endswith("\nComplete\n")
    assert not receipts[0].exists()
    assert finish_paged(invoke()) == record["description"]

    # Metadata progress from another session cannot confer description reuse.
    foreign_source = invoke("--metadata")
    foreign_progress = json.loads(receipts[0].read_text())["progress"]
    finish_paged(foreign_source)
    foreign_session = {**base_env, "OPENCODE_SESSION_ID": "foreign-session"}
    finish_paged(invoke("--force", env=foreign_session), env=foreign_session)
    foreign_receipt = root / "state/opencode/bead-reads" / hashlib.sha256(b"foreign-session").hexdigest() / (hashlib.sha256(b"example").hexdigest() + ".json")
    foreign_receipt.unlink()
    foreign_receipt.write_text(json.dumps({"progress": foreign_progress}))
    foreign_receipt.chmod(0o600)
    foreign_stream = finish_paged(invoke("--metadata", env=foreign_session), env=foreign_session)
    expected_foreign = (
        "Metadata (JSON):\n"
        + json.dumps({key: value for key, value in record.items() if key != "description"}, ensure_ascii=False, sort_keys=True)
        + "\n\n" + record["description"]
    )
    assert foreign_stream == expected_foreign

    # A prior digest stored under a different record key is not trusted.
    other_id = "other-record"
    other_receipt = root / "state/opencode/bead-reads" / hashlib.sha256(b"fixture-session").hexdigest() / (hashlib.sha256(other_id.encode()).hexdigest() + ".json")
    other_receipt.write_text(json.dumps({"progress": foreign_progress}))
    other_receipt.chmod(0o600)
    record["id"] = other_id
    record_file.write_text(json.dumps(record))
    other_result = subprocess.run([sys.executable, str(HELPER), other_id, "--metadata"], env=base_env, capture_output=True, text=True)
    other_bodies = []
    while True:
        other_match = re.match(r"Page (\d+)/(\d+); bytes=(\d+)\n", other_result.stdout)
        assert other_match, (other_result.stdout[:100], other_result.stderr)
        amount = int(other_match.group(3))
        encoded = other_result.stdout[other_match.end():].encode("utf-8")
        other_bodies.append(encoded[:amount].decode("utf-8"))
        tail = encoded[amount:].decode("utf-8")
        if tail == "\nComplete\n":
            break
        issued = re.fullmatch(r"\nContinue with: (read-bead .+)\n", tail)
        assert issued
        other_result = subprocess.run(
            [sys.executable, str(HELPER), *issued.group(1).split()[1:]],
            env=base_env, capture_output=True, text=True,
        )
    expected_other = (
        "Metadata (JSON):\n"
        + json.dumps({key: value for key, value in record.items() if key != "description"}, ensure_ascii=False, sort_keys=True)
        + "\n\n" + record["description"]
    )
    record["id"] = "example"
    record_file.write_text(json.dumps(record))
    assert "".join(other_bodies) == expected_other

    # An inconsistent retained digest cannot suppress a fresh description delivery.
    inconsistent_progress = dict(foreign_progress)
    inconsistent_progress["prior_sha256"] = "0" * 64
    receipts[0].write_text(json.dumps({"progress": inconsistent_progress}))
    receipts[0].chmod(0o600)
    inconsistent_stream = finish_paged(invoke("--metadata"))
    expected_inconsistent = (
        "Metadata (JSON):\n"
        + json.dumps({key: value for key, value in record.items() if key != "description"}, ensure_ascii=False, sort_keys=True)
        + "\n\n" + record["description"]
    )
    assert inconsistent_stream == expected_inconsistent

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
    wrong_session = subprocess.run(
        [sys.executable, str(HELPER), "example", *continuation_args],
        env={**base_env, "OPENCODE_SESSION_ID": "wrong-session"}, capture_output=True, text=True,
    )
    wrong_record = subprocess.run(
        [sys.executable, str(HELPER), "other-record", *continuation_args],
        env=base_env, capture_output=True, text=True,
    )
    assert wrong_session.returncode != 0 and not wrong_session.stdout
    assert wrong_record.returncode != 0 and not wrong_record.stdout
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
    expanded_stream = finish_paged(expanded, expected_flags=("--metadata", "--expand-dependencies"))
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

    # Replaying a consumed short continuation is rejected before lookup.
    record["description"] = "r" * 60000
    record_file.write_text(json.dumps(record))
    first_page = invoke("--force")
    replay = re.search(r"Continue with: (read-bead .+)\n", first_page.stdout).group(1)
    second = invoke(*replay.split()[2:])
    calls_before_replay = len(calls.read_text().splitlines())
    replayed = subprocess.run(
        [sys.executable, str(HELPER), *replay.split()[1:]],
        env=base_env, capture_output=True, text=True,
    )
    assert second.returncode == 0 and second.stdout.startswith("Page 2/")
    assert replayed.returncode != 0 and not replayed.stdout and "restart" in replayed.stderr
    assert len(calls.read_text().splitlines()) == calls_before_replay
    assert invoke().stdout.startswith("Page 1/")

    # Editing only the expected page cannot skip an undelivered page.
    record["description"] = "s" * 60000
    record_file.write_text(json.dumps(record))
    skip_start = invoke("--force")
    skip_command = re.search(r"Continue with: (read-bead .+)\n", skip_start.stdout).group(1)
    active_state = json.loads(receipts[0].read_text())
    progress = active_state["progress"]
    assert progress["page"] == 2 and progress["pages"] >= 3
    progress["page"] = 3
    receipts[0].write_text(json.dumps(active_state))
    calls_before_skip = len(calls.read_text().splitlines())
    skipped = subprocess.run(
        [sys.executable, str(HELPER), "example", "--page", "3"],
        env=base_env, capture_output=True, text=True,
    )
    assert skipped.returncode != 0 and not skipped.stdout and "restart" in skipped.stderr
    assert len(calls.read_text().splitlines()) == calls_before_skip
    assert invoke("--force").stdout.startswith("Page 1/")

    # Lost progress rejects a short command with actionable restart guidance.
    lost = invoke("--force")
    lost_command = re.search(r"Continue with: (read-bead .+)\n", lost.stdout).group(1)
    receipts[0].unlink()
    before_lost = len(calls.read_text().splitlines())
    lost_result = subprocess.run(
        [sys.executable, str(HELPER), *lost_command.split()[1:]],
        env=base_env, capture_output=True, text=True,
    )
    assert lost_result.returncode != 0 and not lost_result.stdout and "restart" in lost_result.stderr
    assert len(calls.read_text().splitlines()) == before_lost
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

    # Restarting oversized unchanged metadata retires superseded page-three progress on save failure.
    restart_state = root / "metadata-restart-failure"
    restart_env = {**base_env, "XDG_STATE_HOME": str(restart_state)}
    record["description"] = "r" * 60000
    record["title"] = "baseline"
    record_file.write_text(json.dumps(record))
    finish_paged(invoke("--force", env=restart_env), env=restart_env)
    record["title"] = "t" * 60000
    record_file.write_text(json.dumps(record))
    metadata_page1 = invoke("--metadata", env=restart_env)
    metadata_page2 = invoke("--metadata", "--page", "2", env=restart_env)
    page3_command = re.search(r"Continue with: (read-bead .+)\n", metadata_page2.stdout).group(1)
    assert "--page 3" in page3_command and "--version" not in page3_command
    failed_restart = subprocess.run(
        [sys.executable, str(HELPER), "example", "--metadata"],
        env={**restart_env, "PYTHONPATH": str(patch_dir)}, capture_output=True, text=True,
    )
    fallback_restart = re.search(r"Continue with: (read-bead .+)\n", failed_restart.stdout)
    assert failed_restart.returncode == 0 and fallback_restart and "--version" in fallback_restart.group(1)
    before_old_page3 = len(calls.read_text().splitlines())
    old_page3 = subprocess.run(
        [sys.executable, str(HELPER), *page3_command.split()[1:]],
        env=restart_env, capture_output=True, text=True,
    )
    assert old_page3.returncode != 0 and not old_page3.stdout and "restart" in old_page3.stderr
    assert len(calls.read_text().splitlines()) == before_old_page3

    # Failed advancement of a consumed short page retires its stale progress.
    progress_failure_state = root / "progress-failure-state"
    progress_failure_env = {**base_env, "XDG_STATE_HOME": str(progress_failure_state)}
    record["description"] = "p" * 60000
    record_file.write_text(json.dumps(record))
    progress_start = invoke("--force", env=progress_failure_env)
    failed_advance = subprocess.run(
        [sys.executable, str(HELPER), "example", "--page", "2"],
        env={**progress_failure_env, "PYTHONPATH": str(patch_dir)}, capture_output=True, text=True,
    )
    fallback = re.search(r"Continue with: (read-bead .+)\n", failed_advance.stdout)
    assert failed_advance.returncode == 0 and failed_advance.stdout.startswith("Page 2/")
    assert fallback and "--version" in fallback.group(1)
    before_retry = len(calls.read_text().splitlines())
    retry_short = subprocess.run(
        [sys.executable, str(HELPER), "example", "--page", "2"],
        env=progress_failure_env, capture_output=True, text=True,
    )
    assert retry_short.returncode != 0 and not retry_short.stdout and "restart" in retry_short.stderr
    assert len(calls.read_text().splitlines()) == before_retry

    # Failed final receipt replacement also retires the consumed final short page.
    final_failure_state = root / "final-failure-state"
    final_failure_env = {**base_env, "XDG_STATE_HOME": str(final_failure_state)}
    record["description"] = "w" * 30000
    record_file.write_text(json.dumps(record))
    final_start = invoke("--force", env=final_failure_env)
    final_command = re.search(r"Continue with: (read-bead .+)\n", final_start.stdout).group(1)
    final_args = final_command.split()[2:]
    failed_receipt = subprocess.run(
        [sys.executable, str(HELPER), "example", *final_args],
        env={**final_failure_env, "PYTHONPATH": str(patch_dir)}, capture_output=True, text=True,
    )
    assert failed_receipt.returncode == 0 and failed_receipt.stdout.endswith("\nComplete\n")
    before_final_retry = len(calls.read_text().splitlines())
    final_retry = subprocess.run(
        [sys.executable, str(HELPER), "example", *final_args],
        env=final_failure_env, capture_output=True, text=True,
    )
    assert final_retry.returncode != 0 and not final_retry.stdout and "restart" in final_retry.stderr
    assert len(calls.read_text().splitlines()) == before_final_retry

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
    calls_before_unsafe = len(calls.read_text().splitlines())
    blocked = subprocess.run(
        [sys.executable, str(HELPER), "example", "--force"],
        env=unsafe_env, capture_output=True, text=True,
    )
    assert blocked.returncode != 0 and not blocked.stdout
    assert len(calls.read_text().splitlines()) == calls_before_unsafe

    # Stateless pages work but never produce a reusable receipt.
    no_session = {key: value for key, value in base_env.items() if key != "OPENCODE_SESSION_ID"}
    saved_state = receipts[0].read_bytes()
    stateless = invoke("--force", env=no_session)
    next_command = re.search(r"Continue with: (read-bead .+)\n", stateless.stdout).group(1)
    fallback_args = next_command.split()[2:]
    assert "--version" in fallback_args
    corrupted = fallback_args.copy()
    version_index = corrupted.index("--version") + 1
    corrupted[version_index] = corrupted[version_index][:-1] + ("A" if corrupted[version_index][-1] != "A" else "B")
    calls_before_bad_token = len(calls.read_text().splitlines())
    rejected = subprocess.run([sys.executable, str(HELPER), "example", *corrupted], env=no_session, capture_output=True, text=True)
    assert rejected.returncode != 0 and not rejected.stdout
    assert len(calls.read_text().splitlines()) == calls_before_bad_token
    legacy_first = invoke(*fallback_args, env=no_session)
    legacy_replay = invoke(*fallback_args, env=no_session)
    assert legacy_first.returncode == 0 and legacy_first.stdout.startswith("Page 2/")
    assert legacy_replay.returncode == 0 and legacy_replay.stdout.startswith("Page 2/")
    legacy_page = legacy_replay
    while "Complete" not in legacy_page.stdout:
        next_command = re.search(r"Continue with: (read-bead .+)\n", legacy_page.stdout).group(1)
        legacy_page = invoke(*next_command.split()[2:], env=no_session)
    assert receipts[0].read_bytes() == saved_state

    calls_before = len(calls.read_text().splitlines())
    invalid = subprocess.run([sys.executable, str(HELPER), "example", "--metadata", "--metadata"], env=base_env, capture_output=True, text=True)
    help_result = subprocess.run([sys.executable, str(HELPER), "--help"], env=base_env, capture_output=True, text=True)
    assert invalid.returncode == 2 and help_result.returncode == 0
    assert " [--page N [--version TOKEN]]" in help_result.stdout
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
