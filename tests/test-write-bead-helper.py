#!/usr/bin/env python3
import json
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
HELPER = SOURCE / "dot_local/bin/executable_write-bead"
READ_HELPER = SOURCE / "dot_local/bin/executable_read-bead"
CREATED_ID = "sample-123"


def main():
    assert HELPER.stat().st_mode & 0o111, "helper must install executable"
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        stub_dir = root / "bin"
        stub_dir.mkdir()
        log = root / "calls.jsonl"
        stub = stub_dir / "wbd"
        stub.write_text(
            """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
with open(os.environ["WBD_LOG"], "a") as log:
    log.write(json.dumps(args) + "\\n")
if args[:3] == ["scope", "active", "--json"]:
    print(os.environ.get("ACTIVE", '{"id":"scope"}'))
    if os.environ.get("ACTIVE_STDERR"):
        print(os.environ["ACTIVE_STDERR"], file=sys.stderr)
    raise SystemExit(int(os.environ.get("ACTIVE_STATUS", "0")))
if args[:2] == ["create", "--help"]:
    raise SystemExit(0)
if args[0] == "create":
    if os.environ.get("CREATE_STDOUT"):
        print(os.environ["CREATE_STDOUT"])
    else:
        print(os.environ.get("CREATE_RECEIPT", '{"id":"sample-123"}'))
    if os.environ.get("CREATE_STDERR"):
        print(os.environ["CREATE_STDERR"], file=sys.stderr)
    raise SystemExit(int(os.environ.get("CREATE_STATUS", "0")))
if args[:3] == ["scope", "add", "sample-123"]:
    if os.environ.get("ADD_STDOUT"):
        print(os.environ["ADD_STDOUT"])
    else:
        print(os.environ.get("ADD_RECEIPT", '{"operation":"add","matched":1,"changed":1}'))
    if os.environ.get("ADD_STDERR"):
        print(os.environ["ADD_STDERR"], file=sys.stderr)
    raise SystemExit(int(os.environ.get("ADD_STATUS", "0")))
if args[:2] == ["show", "sample-123"]:
    print(json.dumps({
        "id": "sample-123", "description": os.environ.get("SHOW_DESCRIPTION", ""),
        "title": os.environ.get("SHOW_TITLE", "current title"),
    }))
    raise SystemExit(0)
raise SystemExit(99)
"""
        )
        stub.chmod(0o755)

        def invoke(arguments, **options):
            log.unlink(missing_ok=True)
            env = os.environ.copy()
            env.update({
                "PATH": f"{stub_dir}:{env['PATH']}", "WBD_LOG": str(log),
                "HOME": str(root / "home"), "XDG_STATE_HOME": str(root / "state"),
                "OPENCODE_SESSION_ID": "write-fixture-session",
            })
            env.update(options)
            result = subprocess.run([str(HELPER), *arguments], cwd=root, text=True,
                                    capture_output=True, env=env)
            calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
            return result, calls

        description = "first line\nsecond line"
        args = ["sample", "--type", "task", "--description", description, "--priority", "2"]
        result, calls = invoke(args)
        assert result.returncode == 0, result.stderr
        assert calls == [
            ["scope", "active", "--json"],
            ["create", *args, "--json"],
            ["scope", "add", CREATED_ID, "--json"],
        ], calls
        assert f"Filed Bead {CREATED_ID}" in result.stdout
        session_hash = hashlib.sha256(b"write-fixture-session").hexdigest()
        record_hash = hashlib.sha256(CREATED_ID.encode()).hexdigest()
        saved = root / "state/opencode/bead-reads" / session_hash / f"{record_hash}.json"
        assert json.loads(saved.read_text()) == {
            "sha256": hashlib.sha256(description.encode()).hexdigest()
        }
        read_env = os.environ.copy()
        read_env.update({
            "PATH": f"{stub_dir}:{read_env['PATH']}", "WBD_LOG": str(log),
            "HOME": str(root / "home"), "XDG_STATE_HOME": str(root / "state"),
            "OPENCODE_SESSION_ID": "write-fixture-session",
            "SHOW_DESCRIPTION": description,
        })
        log.unlink(missing_ok=True)
        read = subprocess.run([sys.executable, str(READ_HELPER), CREATED_ID], text=True,
                              capture_output=True, env=read_env)
        assert read.returncode == 0 and read.stdout.startswith("Unchanged"), (read.stdout, read.stderr)
        assert [json.loads(line)[0] for line in log.read_text().splitlines()] == ["show"]
        read_env["SHOW_TITLE"] = "metadata is live"
        read = subprocess.run([sys.executable, str(READ_HELPER), CREATED_ID, "--metadata"],
                              text=True, capture_output=True, env=read_env)
        assert read.returncode == 0 and "metadata is live" in read.stdout
        assert description not in read.stdout
        large_description = "L" * 30000
        large_result, _ = invoke(["item", "--description", large_description])
        assert large_result.returncode == 0, large_result.stderr
        read_env["SHOW_DESCRIPTION"] = large_description
        read_env.pop("SHOW_TITLE", None)
        log.unlink(missing_ok=True)
        read = subprocess.run([sys.executable, str(READ_HELPER), CREATED_ID], text=True,
                              capture_output=True, env=read_env)
        assert read.returncode == 0 and read.stdout.startswith("Unchanged"), (read.stdout[:100], read.stderr)
        assert [json.loads(line)[0] for line in log.read_text().splitlines()] == ["show"]
        read_env["SHOW_DESCRIPTION"] = "changed elsewhere"
        read = subprocess.run([sys.executable, str(READ_HELPER), CREATED_ID], text=True,
                              capture_output=True, env=read_env)
        assert read.returncode == 0 and read.stdout.endswith("changed elsewhere"), (read.stdout, read.stderr)

        cases = [
            (["item", "--type", "todo", "--context", "one", "--context", "two"],
             ["scope", "add", CREATED_ID, "--context", "one", "--context", "two", "--json"]),
            (["item", "--type", "todo", "--contextless"],
             ["scope", "add", CREATED_ID, "--contextless", "--json"]),
            (["item", "--type", "task", "--from-todo", "source"],
             ["scope", "add", CREATED_ID, "--json"]),
            (["item", "--type", "epic"],
             ["scope", "add", CREATED_ID, "--json"]),
        ]
        for create_args, expected_add in cases:
            result, calls = invoke(create_args)
            assert result.returncode == 0, result.stderr
            assert calls[1] == ["create", *create_args, "--json"] and calls[2] == expected_add, calls

        for create_args, expected_text in (
            (["item", "--description=  exact ☃  "], "  exact ☃  "),
            (["item", "--description", "--contextless"], "--contextless"),
        ):
            result, _ = invoke(create_args)
            assert result.returncode == 0, result.stderr
            assert json.loads(saved.read_text()) == {
                "sha256": hashlib.sha256(expected_text.encode()).hexdigest()
            }

        blocked_state = root / "not-a-directory"
        blocked_state.write_text("fixture")
        result, calls = invoke(
            ["item", "--description", "still filed"],
            XDG_STATE_HOME=str(blocked_state),
        )
        assert result.returncode == 0 and "Filed Bead" in result.stdout, result.stderr
        assert [call[0] for call in calls] == ["scope", "create", "scope"], calls

        for create_args in (
            ["item", "--description", "one", "--description", "two"],
            ["item", "--description", "-"],
        ):
            saved.unlink(missing_ok=True)
            result, _ = invoke(create_args)
            assert result.returncode == 0, result.stderr
            assert not saved.exists(), "ambiguous or unresolved description must not seed"

        for create_args, expected_add in (
            (["item", "--type", "todo", "--context", "one", "--description", "--contextless"],
             ["scope", "add", CREATED_ID, "--context", "one", "--json"]),
            (["item", "--type", "todo", "--description", "--json"],
             ["scope", "add", CREATED_ID, "--json"]),
        ):
            result, calls = invoke(create_args)
            assert result.returncode == 0, result.stderr
            assert calls == [
                ["scope", "active", "--json"],
                ["create", *create_args, "--json"],
                expected_add,
            ], calls

        saved.unlink(missing_ok=True)
        result, calls = invoke(args, ACTIVE="{}")
        assert result.returncode != 0 and calls == [["scope", "active", "--json"]], calls
        result, calls = invoke(args, ACTIVE_STATUS="7", ACTIVE_STDERR="active-scope-sentinel")
        assert result.returncode == 1 and calls == [["scope", "active", "--json"]], calls
        assert "active-scope-sentinel" in result.stderr
        assert description not in result.stderr
        result, calls = invoke(args, CREATE_STATUS="17", CREATE_STDERR="create-sentinel")
        assert result.returncode == 1 and [call[0] for call in calls] == ["scope", "create"], calls
        assert not saved.exists()
        assert "create-sentinel" in result.stderr and description not in result.stderr
        oversized_detail = "x" * 700
        result, calls = invoke(args, CREATE_STATUS="18", CREATE_STDERR=oversized_detail)
        assert result.returncode == 1
        assert len(result.stderr) < 600
        result, calls = invoke(args, CREATE_STATUS="19", CREATE_STDOUT="create-stdout-fallback")
        assert result.returncode == 1
        assert "create-stdout-fallback" in result.stderr
        for receipt in ("not-json", "{}", '{"id":""}', '{"id":"bad id"}',
                        '{"id":"--label=urgent"}'):
            result, calls = invoke(args, CREATE_RECEIPT=receipt)
            assert result.returncode != 0 and [call[0] for call in calls] == ["scope", "create"], calls

        result, calls = invoke(args, ADD_STATUS="22", ADD_STDERR="scope-add-sentinel")
        assert result.returncode == 1 and CREATED_ID in result.stderr
        assert "scope-add-sentinel" in result.stderr and description not in result.stderr
        assert [call[0] for call in calls] == ["scope", "create", "scope"], calls

        result, calls = invoke(args, ADD_STATUS="23", ADD_STDOUT="scope-add-fallback")
        assert result.returncode == 1 and CREATED_ID in result.stderr
        assert "scope-add-fallback" in result.stderr and description not in result.stderr
        assert [call[0] for call in calls] == ["scope", "create", "scope"], calls

        for options in (
            {"ADD_STATUS": "1", "ADD_STDERR": "scope-add-sentinel"},
            {"ADD_RECEIPT": '{"operation":"add","matched":0,"changed":1}'},
            {"ADD_RECEIPT": '{"operation":"add","matched":1,"changed":0}'},
            {"ADD_RECEIPT": '{"operation":"add","matched":true,"changed":1}'},
            {"ADD_RECEIPT": "not-json"},
        ):
            result, calls = invoke(args, **options)
            assert result.returncode != 0 and CREATED_ID in result.stderr, result.stderr
            assert [call[0] for call in calls] == ["scope", "create", "scope"], calls
            assert not saved.exists()

        managed = subprocess.run(
            ["chezmoi", "managed", "--source", str(SOURCE), "--config",
             str(SOURCE / "tests/fixtures/work.toml"), "--cache", str(root / "cache"),
             "--exclude", "externals", "--include", "files"],
            check=True, text=True, capture_output=True,
        ).stdout.splitlines()
        assert ".local/bin/write-bead" in managed
        assert ".local/bin/_bead_receipts.py" in managed
        installed_bin = root / "installed/.local/bin"
        installed_bin.mkdir(parents=True)
        installed_write = installed_bin / "write-bead"
        installed_read = installed_bin / "read-bead"
        for source, destination in (
            (HELPER, installed_write),
            (READ_HELPER, installed_read),
            (SOURCE / "dot_local/bin/_bead_receipts.py", installed_bin / "_bead_receipts.py"),
        ):
            shutil.copyfile(source, destination)
        installed_write.chmod(0o755)
        install_env = os.environ.copy()
        install_env.update({
            "PATH": f"{stub_dir}:{install_env['PATH']}", "WBD_LOG": str(log),
            "HOME": str(root / "installed-home"), "XDG_STATE_HOME": str(root / "installed-state"),
            "OPENCODE_SESSION_ID": "installed-fixture-session",
        })
        installed_result = subprocess.run(
            [str(installed_write), "item", "--description", "installed text"],
            cwd=root, text=True, capture_output=True, env=install_env,
        )
        assert installed_result.returncode == 0, installed_result.stderr
        install_env["SHOW_DESCRIPTION"] = "installed text"
        installed_read_result = subprocess.run(
            [sys.executable, str(installed_read), CREATED_ID],
            cwd=root, text=True, capture_output=True, env=install_env,
        )
        assert installed_read_result.returncode == 0
        assert installed_read_result.stdout.startswith("Unchanged"), installed_read_result.stdout
    print("write-bead isolated filing and installation checks: PASS")


if __name__ == "__main__":
    main()
