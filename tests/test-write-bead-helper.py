#!/usr/bin/env python3
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
HELPER = SOURCE / "dot_local/bin/executable_write-bead"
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
raise SystemExit(99)
"""
        )
        stub.chmod(0o755)

        def invoke(arguments, **options):
            log.unlink(missing_ok=True)
            env = os.environ.copy()
            env.update({"PATH": f"{stub_dir}:{env['PATH']}", "WBD_LOG": str(log)})
            env.update(options)
            result = subprocess.run([str(HELPER), *arguments], text=True, capture_output=True, env=env)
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

        result, calls = invoke(args, ACTIVE="{}")
        assert result.returncode != 0 and calls == [["scope", "active", "--json"]], calls
        result, calls = invoke(args, ACTIVE_STATUS="7", ACTIVE_STDERR="active-scope-sentinel")
        assert result.returncode == 1 and calls == [["scope", "active", "--json"]], calls
        assert "active scope verification failed" in result.stderr
        assert "child exit status 7" in result.stderr and "active-scope-sentinel" in result.stderr
        assert description not in result.stderr
        result, calls = invoke(args, CREATE_STATUS="17", CREATE_STDERR="create-sentinel")
        assert result.returncode == 1 and [call[0] for call in calls] == ["scope", "create"], calls
        assert "create failed" in result.stderr and "child exit status 17" in result.stderr
        assert "create-sentinel" in result.stderr and description not in result.stderr
        oversized_detail = "x" * 700
        result, calls = invoke(args, CREATE_STATUS="18", CREATE_STDERR=oversized_detail)
        assert result.returncode == 1 and "child exit status 18" in result.stderr
        assert len(result.stderr) < 600 and "..." in result.stderr
        result, calls = invoke(args, CREATE_STATUS="19", CREATE_STDOUT="create-stdout-fallback")
        assert result.returncode == 1 and "child exit status 19" in result.stderr
        assert "create-stdout-fallback" in result.stderr
        for receipt in ("not-json", "{}", '{"id":""}', '{"id":"bad id"}',
                        '{"id":"--label=urgent"}'):
            result, calls = invoke(args, CREATE_RECEIPT=receipt)
            assert result.returncode != 0 and [call[0] for call in calls] == ["scope", "create"], calls

        result, calls = invoke(args, ADD_STATUS="22", ADD_STDERR="scope-add-sentinel")
        assert result.returncode == 1 and CREATED_ID in result.stderr
        assert "scope addition failed" in result.stderr and "child exit status 22" in result.stderr
        assert "scope-add-sentinel" in result.stderr and description not in result.stderr
        assert [call[0] for call in calls] == ["scope", "create", "scope"], calls

        result, calls = invoke(args, ADD_STATUS="23", ADD_STDOUT="scope-add-fallback")
        assert result.returncode == 1 and CREATED_ID in result.stderr
        assert "scope addition failed" in result.stderr and "child exit status 23" in result.stderr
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

        managed = subprocess.run(
            ["chezmoi", "managed", "--source", str(SOURCE), "--config",
             str(SOURCE / "tests/fixtures/work.toml"), "--cache", str(root / "cache"),
             "--exclude", "externals", "--include", "files"],
            check=True, text=True, capture_output=True,
        ).stdout.splitlines()
        assert ".local/bin/write-bead" in managed
        rendered = subprocess.run(
            ["chezmoi", "execute-template", "--source", str(SOURCE), "--config",
             str(SOURCE / "tests/fixtures/work.toml")],
            input=(SOURCE / "dot_config/opencode/skills/write-bead/SKILL.md.tmpl").read_text(),
            check=True, text=True, capture_output=True,
        ).stdout
        assert re.search(
            r"(?im)^For filing a Bead, use `write-bead` .*supported `wbd create` arguments",
            rendered,
        ), "rendered filing instructions must route through the helper"
    print("write-bead isolated filing and installation checks: PASS")


if __name__ == "__main__":
    main()
