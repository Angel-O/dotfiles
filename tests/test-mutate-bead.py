#!/usr/bin/env python3
import json
import os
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
raise SystemExit(int(os.environ.get("STATUS", "0")))
""")
        stub.chmod(0o755)

        def invoke(*args, receipt, status="0"):
            log.unlink(missing_ok=True)
            env = os.environ.copy()
            env.update(PATH=f"{stub_dir}:{env['PATH']}", WBD_LOG=str(log), RECEIPT=receipt, STATUS=status)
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
            (("update", "sample-1", "--title", "new", "--priority", "P2",
              "--add-label", "one,two", "--add-label", "three"),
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
        assert result.returncode == 0 and result.stdout.strip() == "Confirmed update sample-1", (result.stdout, result.stderr)
        assert calls == [["update", "sample-1", "--description", "line one\nline two", "--json"]]
        result, calls = invoke("description", "sample-1", "text", "--oops",
                               receipt='[{"id":"sample-1","description":"text"}]')
        assert result.returncode != 0 and not calls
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

        for receipt in ("", "not-json", "{}", "[]",
                        '[{"id":"sample-1"},{"id":"sample-1"}]',
                        '[{"id":"wrong","status":"in_progress","assignee":"agent"}]',
                        '[{"id":"sample-1","status":"open","assignee":"agent"}]'):
            result, calls = invoke("claim", "sample-1", receipt=receipt)
            assert result.returncode != 0 and "Confirmed" not in result.stdout
            assert len(calls) == 1 and calls[0][:2] == ["claim", "sample-1"], calls
        for operation, receipt in (
            ("unclaim", '[{"id":"sample-1","status":"open","assignee":"agent"}]'),
            ("close", '[{"id":"sample-1","status":"open"}]'),
            ("reopen", '[{"id":"sample-1","status":"closed"}]'),
        ):
            result, calls = invoke(operation, "sample-1", receipt=receipt)
            assert result.returncode != 0 and "Confirmed" not in result.stdout
            assert len(calls) == 1 and calls[0][:2] == [operation, "sample-1"], calls
        result, calls = invoke("close", "sample-1", receipt='[{"id":"sample-1","status":"closed"}]', status="1")
        assert result.returncode != 0 and "Confirmed" not in result.stdout
        assert len(calls) == 1 and calls[0][:2] == ["close", "sample-1"], calls
        result, calls = invoke("update", "sample-1", "--add-label", "needed",
                               receipt='[{"id":"sample-1","labels":["other"]}]')
        assert result.returncode != 0 and "Confirmed" not in result.stdout
        assert len(calls) == 1 and calls[0][:2] == ["update", "sample-1"], calls
        result, calls = invoke("update", "sample-1", "--context", "ctx:scope-a", "--context", "ctx:scope-b",
                               receipt='[{"id":"sample-1","labels":["ctx:scope-a","ordinary"]}]')
        assert result.returncode != 0 and len(calls) == 1
        result, calls = invoke("update", "sample-1", "--title", "new",
                           receipt='[{"id":"sample-1","title":"old"}]')
        assert result.returncode != 0 and "Confirmed" not in result.stdout
        assert len(calls) == 1 and calls[0][:2] == ["update", "sample-1"], calls
        result, calls = invoke("reopen", "sample-1", receipt="")
        assert result.returncode != 0 and "possible no-op" in result.stderr
        assert calls == [["reopen", "sample-1", "--json"]], calls
        for args in (("claim", "--bad-id"), ("unsupported", "sample-1")):
            result, calls = invoke(*args, receipt="[]")
            assert result.returncode != 0 and not calls
    print("mutate-bead isolated receipt checks: PASS")


if __name__ == "__main__":
    main()
