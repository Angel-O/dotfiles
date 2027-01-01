#!/usr/bin/env python3
import json
import os
import runpy
from pathlib import Path
import subprocess
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
HELPER = SOURCE / "dot_local/bin/executable_mutate-bead"


def main():
    assert HELPER.stat().st_mode & 0o111
    baseline = json.loads('[{"id":"sample-1","status":"in_progress","assignee":"agent"}]')
    try:
        baseline["id"]
        raise AssertionError("singleton array baseline unexpectedly behaved like an object")
    except TypeError:
        pass
    # Synthetic parser-only coverage; the provider rejects empty CSV members.
    requested_fields = runpy.run_path(str(HELPER))["requested_fields"]
    assert requested_fields(["--add-label", "one,,two"])["add_labels"] == ["one", "two"]
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        stub_dir = root / "bin"
        stub_dir.mkdir()
        log = root / "calls.jsonl"
        stub = stub_dir / "wbd"
        stub.write_text("""#!/usr/bin/env python3
import json, os, sys
with open(os.environ["WBD_LOG"], "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
print(os.environ.get("RECEIPT", '[]'))
sys.stderr.write(os.environ.get("DIAGNOSTIC", ""))
raise SystemExit(int(os.environ.get("STATUS", "0")))
""")
        stub.chmod(0o755)

        def invoke(*args, receipt, status="0", diagnostic=""):
            log.unlink(missing_ok=True)
            env = os.environ.copy()
            env.update(PATH=f"{stub_dir}:{env['PATH']}", WBD_LOG=str(log), RECEIPT=receipt,
                       STATUS=status, DIAGNOSTIC=diagnostic)
            result = subprocess.run([str(HELPER), *args], text=True, capture_output=True, env=env)
            calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
            return result, calls

        cases = (
            (("claim", "sample-1"), [{"id": "sample-1", "status": "in_progress", "assignee": "agent"}]),
            (("unclaim", "sample-1", "--force", "--reason", "release\nlater"),
             [{"id": "sample-1", "status": "open"}]),
            (("unclaim", "sample-1", "--reason", "release"),
             [{"id": "sample-1", "status": "open", "assignee": ""}]),
            (("close", "sample-1", "--reason", "done"),
             [{"id": "sample-1", "status": "closed"}]),
            (("reopen", "sample-1"), [{"id": "sample-1", "status": "open"}]),
            (("update", "sample-1", "--title", " new ", "--priority", "P2",
              "--add-label", " one, two, one ", "--add-label", " two, three "),
             [{"id": "sample-1", "title": "new", "priority": 2,
                "labels": ["one", "two", "three"]}]),
            (("update", "sample-1", "--context", "ctx:scope-a", "--context", "ctx:scope-b"),
             [{"id": "sample-1", "labels": ["ctx:scope-a", "ctx:scope-b", "ordinary"]}]),
            (("update", "sample-1", "--description", "", "--contextless"),
             [{"id": "sample-1"}]),
        )
        for args, issue in cases:
            result, calls = invoke(*args, receipt=json.dumps(issue))
            assert result.returncode == 0, result.stderr
            assert result.stdout.strip() == f"Confirmed {args[0]} sample-1"
            assert calls == [[args[0], "sample-1", *args[2:], "--json"]], calls
        result, calls = invoke("description", "sample-1", "line one\nline two",
                               receipt='[{"id":"sample-1","description":"line one\\nline two"}]')
        assert result.returncode == 0
        assert result.stdout.strip() == "Confirmed update sample-1"
        assert calls == [["update", "sample-1", "--description", "line one\nline two", "--json"]]
        result, calls = invoke("description", "sample-1", "text", "--oops",
                               receipt='[{"id":"sample-1","description":"text"}]')
        assert result.returncode != 0 and not calls
        assert "Confirmed" not in result.stdout
        result, calls = invoke("update", "sample-1", "--priority", "4", "--json",
                               receipt='[{"id":"sample-1","priority":"P4"}]')
        assert result.returncode == 0 and calls == [["update", "sample-1", "--priority", "4", "--json"]]
        result, calls = invoke("description", "sample-1", "--json",
                               receipt='[{"id":"sample-1","description":"--json"}]')
        assert result.returncode == 0 and calls == [
            ["update", "sample-1", "--description", "--json", "--json"]
        ], (result.stdout, calls)
        result, calls = invoke("update", "sample-1", "--description", "--json",
                               receipt='[{"id":"sample-1","description":"--json"}]')
        assert result.returncode == 0 and calls == [
            ["update", "sample-1", "--description", "--json", "--json"]
        ], (result.stdout, calls)
        for args in (
            ("--help",),
            ("-h",),
            ("update", "--help"),
            ("update", "sample-1", "--help"),
            ("close", "sample-1", "--help"),
            ("unclaim", "sample-1", "--force", "--help"),
            ("update", "sample-1", "--title", "text", "--help"),
        ):
            result, calls = invoke(*args, receipt="[]")
            assert result.returncode == 0 and "mutate-bead" in result.stdout and not calls, (args, result.stderr, calls)
        for value in ("--help", "-h"):
            result, calls = invoke("update", "sample-1", "--title", value,
                                   receipt=json.dumps([{"id": "sample-1", "title": value}]))
            assert result.returncode == 0 and calls == [
                ["update", "sample-1", f"--title={value}", "--json"]
            ], (value, result.stdout, calls)
            result, calls = invoke("description", "sample-1", value,
                                   receipt=json.dumps([{"id": "sample-1", "description": value}]))
            assert result.returncode == 0 and calls == [
                ["update", "sample-1", f"--description={value}", "--json"]
            ], (value, result.stdout, calls)
        result, calls = invoke("unclaim", "sample-1", "--reason", "--help",
                               receipt='[{"id":"sample-1","status":"open"}]')
        assert result.returncode == 0 and calls == [
            ["unclaim", "sample-1", "--reason=--help", "--json"]
        ]
        for args in (
            ("description", "sample-1", "-"),
            ("update", "sample-1", "--description", "-"),
            ("update", "sample-1", "--assignee", "agent"),
            ("update", "sample-1", "--labels", "wrong-option"),
        ):
            result, calls = invoke(*args, receipt="[]")
            assert result.returncode != 0 and not calls, (args, result.stderr, calls)
            assert "Confirmed" not in result.stdout
        result, calls = invoke("claim", "sample-1",
                               receipt='[{"id":"sample-1","status":"in_progress","assignee":"agent"}]',
                               diagnostic="provider warning\n")
        assert result.returncode == 0 and result.stderr == "provider warning\n" and len(calls) == 1
        result, calls = invoke("close", "sample-1",
                               receipt='{"error":"provider rejected close","issue":{"description":"private payload"}}',
                               status="1", diagnostic="stderr detail\n")
        assert result.returncode != 0 and "provider rejected close" in result.stderr
        assert "Confirmed" not in result.stdout
        assert "stderr detail" in result.stderr
        assert "private payload" not in result.stderr
        assert len(calls) == 1 and calls[0][:2] == ["close", "sample-1"]

        for receipt in ("", "not-json", "{}", "[]",
                        '[{"id":"sample-1"},{"id":"sample-1"}]',
                        '[{"id":"wrong","status":"in_progress","assignee":"agent"}]',
                        '[{"id":"sample-1","status":"open","assignee":"agent"}]'):
            result, calls = invoke("claim", "sample-1", receipt=receipt)
            assert result.returncode != 0
            assert "Confirmed" not in result.stdout
            assert len(calls) == 1 and calls[0][:2] == ["claim", "sample-1"], calls
        for operation, receipt in (
            ("unclaim", '[{"id":"sample-1","status":"open","assignee":"agent"}]'),
            ("close", '[{"id":"sample-1","status":"open"}]'),
            ("reopen", '[{"id":"sample-1","status":"closed"}]'),
        ):
            result, calls = invoke(operation, "sample-1", receipt=receipt)
            assert result.returncode != 0
            assert "Confirmed" not in result.stdout
            assert len(calls) == 1 and calls[0][:2] == [operation, "sample-1"], calls
        result, calls = invoke("close", "sample-1", receipt='[{"id":"sample-1","status":"closed"}]', status="1")
        assert result.returncode != 0
        assert "Confirmed" not in result.stdout
        assert len(calls) == 1 and calls[0][:2] == ["close", "sample-1"], calls
        result, calls = invoke("update", "sample-1", "--add-label", "needed",
                               receipt='[{"id":"sample-1","labels":["other"]}]')
        assert result.returncode != 0
        assert "Confirmed" not in result.stdout
        assert len(calls) == 1 and calls[0][:2] == ["update", "sample-1"], calls
        result, calls = invoke("update", "sample-1", "--context", "ctx:scope-a", "--context", "ctx:scope-b",
                               receipt='[{"id":"sample-1","labels":["ctx:scope-a","ordinary"]}]')
        assert result.returncode != 0 and len(calls) == 1
        assert "Confirmed" not in result.stdout
        result, calls = invoke("update", "sample-1", "--title", "new",
                           receipt='[{"id":"sample-1","title":"old"}]')
        assert result.returncode != 0
        assert "Confirmed" not in result.stdout
        assert len(calls) == 1 and calls[0][:2] == ["update", "sample-1"], calls
        result, calls = invoke("reopen", "sample-1", receipt="")
        assert result.returncode != 0
        assert "Confirmed" not in result.stdout
        assert calls == [["reopen", "sample-1", "--json"]], calls
        for args in (("claim", "--bad-id"), ("unsupported", "sample-1")):
            result, calls = invoke(*args, receipt="[]")
            assert result.returncode != 0 and not calls
            assert "Confirmed" not in result.stdout
    print("mutate-bead isolated receipt checks: PASS")


if __name__ == "__main__":
    main()
