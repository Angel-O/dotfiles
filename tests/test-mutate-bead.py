#!/usr/bin/env python3
import json
import hashlib
import os
import runpy
import shutil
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
        cwd_log = root / "cwd.txt"
        closeout_log = root / "closeout-calls.jsonl"
        home = root / "home"
        state = root / "state"
        caller = root / "caller"
        home.mkdir()
        caller.mkdir()
        caller = caller.resolve()
        stub = stub_dir / "wbd"
        stub.write_text("""#!/usr/bin/env python3
import json, os, sys
with open(os.environ["WBD_LOG"], "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
with open(os.environ["WBD_CWD_LOG"], "a") as output:
    output.write(os.getcwd() + "\\n")
print(os.environ.get("RECEIPT", '[]'))
sys.stderr.write(os.environ.get("DIAGNOSTIC", ""))
raise SystemExit(int(os.environ.get("STATUS", "0")))
        """)
        stub.chmod(0o755)
        closeout = home / ".config/opencode/skills/beads-hub-closeout/closeout.sh"
        closeout.parent.mkdir(parents=True)
        closeout.write_text("""#!/usr/bin/env python3
import json, os, sys
with open(os.environ["CLOSEOUT_LOG"], "a") as output:
    output.write(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd()}) + "\\n")
sys.stdout.write(os.environ.get("CLOSEOUT_STDOUT", ""))
sys.stderr.write(os.environ.get("CLOSEOUT_DIAGNOSTIC", ""))
raise SystemExit(int(os.environ.get("CLOSEOUT_STATUS", "0")))
""")
        closeout.chmod(0o755)

        def invoke(*args, receipt, status="0", diagnostic="", closeout_stdout="",
                   closeout_status="0", closeout_diagnostic="", cwd=None,
                   helper_path=HELPER, xdg_state_home=None):
            log.unlink(missing_ok=True)
            cwd_log.unlink(missing_ok=True)
            closeout_log.unlink(missing_ok=True)
            env = os.environ.copy()
            env.update(PATH=f"{stub_dir}:{env['PATH']}", WBD_LOG=str(log),
                       WBD_CWD_LOG=str(cwd_log), RECEIPT=receipt,
                       STATUS=status, DIAGNOSTIC=diagnostic, HOME=str(home),
                       XDG_STATE_HOME=str(xdg_state_home or state), CLOSEOUT_LOG=str(closeout_log),
                       OPENCODE_SESSION_ID="mutate-fixture-session",
                       CLOSEOUT_STDOUT=closeout_stdout, CLOSEOUT_STATUS=closeout_status,
                       CLOSEOUT_DIAGNOSTIC=closeout_diagnostic)
            result = subprocess.run(
                [str(helper_path), *args], cwd=cwd, text=True, capture_output=True, env=env
            )
            calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
            return result, calls

        def closeout_calls():
            return [json.loads(line) for line in closeout_log.read_text().splitlines()] if closeout_log.exists() else []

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
            if args[0] == "update" and "--description" in args:
                session_key = hashlib.sha256(b"mutate-fixture-session").hexdigest()
                record_key = hashlib.sha256(b"sample-1").hexdigest()
                path = state / "opencode/bead-reads" / session_key / f"{record_key}.json"
                assert json.loads(path.read_text()) == {
                    "sha256": hashlib.sha256(b"").hexdigest()
                }
        result, calls = invoke("description", "sample-1", "line one\nline two",
                               receipt='[{"id":"sample-1","description":"line one\\nline two"}]')
        assert result.returncode == 0
        assert result.stdout.strip() == "Confirmed update sample-1"
        assert calls == [["update", "sample-1", "--description", "line one\nline two", "--json"]]
        session_key = hashlib.sha256(b"mutate-fixture-session").hexdigest()
        record_key = hashlib.sha256(b"sample-1").hexdigest()
        authored_receipt = state / "opencode/bead-reads" / session_key / f"{record_key}.json"
        assert json.loads(authored_receipt.read_text()) == {
            "sha256": hashlib.sha256(b"line one\nline two").hexdigest()
        }
        previous_receipt = authored_receipt.read_text()
        result, _ = invoke("update", "sample-1", "--priority", "P2",
                           receipt='[{"id":"sample-1","priority":2}]')
        assert result.returncode == 0
        assert authored_receipt.read_text() == previous_receipt
        authored_receipt.write_text('{"progress":{"session":"old","id":"sample-1"}}\n')
        installed_bin = root / "installed/.local/bin"
        installed_bin.mkdir(parents=True)
        installed_mutate = installed_bin / "mutate-bead"
        shutil.copyfile(HELPER, installed_mutate)
        shutil.copyfile(SOURCE / "dot_local/bin/_bead_receipts.py",
                        installed_bin / "_bead_receipts.py")
        installed_mutate.chmod(0o755)
        result, _ = invoke(
            "description", "sample-1", "installed amendment",
            receipt='[{"id":"sample-1","description":"installed amendment"}]',
            cwd=root, helper_path=installed_mutate,
        )
        assert result.returncode == 0, result.stderr
        assert json.loads(authored_receipt.read_text()) == {
            "sha256": hashlib.sha256(b"installed amendment").hexdigest()
        }
        previous_receipt = authored_receipt.read_text()
        result, _ = invoke("update", "sample-1", "--description", "unconfirmed",
                           receipt='[{"id":"sample-1","description":"different"}]')
        assert result.returncode != 0
        assert authored_receipt.read_text() == previous_receipt
        blocked_state = root / "blocked-state"
        blocked_state.write_text("fixture")
        result, calls = invoke(
            "description", "sample-1", "storage unavailable",
            receipt='[{"id":"sample-1","description":"storage unavailable"}]',
            xdg_state_home=blocked_state,
        )
        assert result.returncode == 0 and len(calls) == 1, result.stderr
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

        record_hash = hashlib.sha256(b"sample-1").hexdigest() + ".json"
        state_root = state / "opencode/bead-reads"
        state_root.mkdir(parents=True, exist_ok=True)
        state_root.chmod(0o700)

        def make_receipt(session_name, name=record_hash, contents="receipt"):
            session = state_root / session_name
            session.mkdir(mode=0o700, parents=True, exist_ok=True)
            path = session / name
            path.write_text(contents)
            path.chmod(0o600)
            return path

        first = "a" * 64
        second = "b" * 64
        completed = make_receipt(first, contents="completed")
        interrupted = make_receipt(second, contents="interrupted")
        unrelated_id = make_receipt(first, "c" * 64 + ".json")
        unrelated_file = make_receipt(first, "unrelated.json")
        non_session = state_root / "not-a-session"
        non_session.mkdir(mode=0o700)
        result, calls = invoke(
            "close", "sample-1", "--reason", " literal reason ",
            receipt='[{"id":"sample-1","status":"closed"}]',
            diagnostic="provider note\n", cwd=caller,
        )
        assert result.returncode == 0 and result.stdout == "Confirmed close sample-1\n"
        assert result.stderr == "provider note\n"
        assert calls == [["close", "sample-1", "--reason", " literal reason ", "--json"]]
        assert cwd_log.read_text().splitlines() == [str(caller)]
        assert not closeout_calls()
        assert not completed.exists() and not interrupted.exists()
        assert (state_root / first).is_dir()
        assert unrelated_id.exists() and unrelated_file.exists()
        assert not (state_root / second).exists()
        assert non_session.is_dir()
        result, calls = invoke(
            "close", "sample-1", "--reason", "done",
            receipt='[{"id":"sample-1","status":"closed"}]',
        )
        assert result.returncode == 0 and result.stdout == "Confirmed close sample-1\n"
        assert result.stderr == ""
        assert calls == [["close", "sample-1", "--reason", "done", "--json"]]
        assert not closeout_calls()
        assert (state_root / first).is_dir()
        assert unrelated_id.exists() and unrelated_file.exists()
        assert (state_root / "not-a-session").is_dir()

        for literal_reason in ("--pr", "--commit"):
            target = make_receipt("d" * 64)
            result, calls = invoke(
                "close", "sample-1", "--reason", literal_reason,
                receipt='[{"id":"sample-1","status":"closed"}]',
            )
            assert result.returncode == 0
            assert calls == [["close", "sample-1", "--reason", literal_reason, "--json"]]
            assert not closeout_calls() and not target.exists()
        direct_json_target = make_receipt("8" * 64)
        result, calls = invoke(
            "close", "sample-1", "--reason", "done", "--json",
            receipt='[{"id":"sample-1","status":"closed"}]',
        )
        assert result.returncode == 0
        assert calls == [["close", "sample-1", "--reason", "done", "--json"]]
        assert not closeout_calls() and not direct_json_target.exists()

        pr_url = "https://example.invalid/pull/1"
        pr_output = (
            "closeout complete: merge " + "a" * 40
            + " on base branch main; item closed.\n"
        )
        pr_target = make_receipt("e" * 64)
        result, calls = invoke(
            "close", "sample-1", "--pr", pr_url,
            receipt="[]", closeout_stdout=pr_output,
            closeout_diagnostic="viewer note\n", cwd=caller,
        )
        assert result.returncode == 0 and result.stdout == pr_output
        assert result.stderr == "viewer note\n" and not calls
        assert closeout_calls() == [
            {"argv": ["sample-1", pr_url], "cwd": str(caller)}
        ]
        assert not pr_target.exists()

        commit_sha = "B" * 40
        commit_branch = "integration"
        commit_output = (
            "closeout complete: commit " + commit_sha.lower()
            + " on reference branch integration; item already closed.\n"
        )
        commit_target = make_receipt("f" * 64)
        result, calls = invoke(
            "close", "sample-1", "--commit", commit_sha, commit_branch,
            receipt="[]", closeout_stdout=commit_output, cwd=caller,
        )
        assert result.returncode == 0 and result.stdout == commit_output
        assert not calls and not commit_target.exists()
        assert closeout_calls() == [
            {"argv": ["sample-1", "--commit", commit_sha, commit_branch], "cwd": str(caller)}
        ]

        for args in (
            ("close", "sample-1", "--pr"),
            ("close", "sample-1", "--pr", pr_url, "extra"),
            ("close", "sample-1", "--commit", commit_sha),
            ("close", "sample-1", "--commit", commit_sha, commit_branch, "extra"),
            ("close", "sample-1", "--reason", "done", "--pr", pr_url),
            ("close", "sample-1", "--reason", "done", "--commit", commit_sha, commit_branch),
            ("close", "sample-1", "--pr", "--commit"),
            ("close", "sample-1", "--pr", "--reason"),
            ("close", "sample-1", "--pr", "--reason=done"),
            ("close", "sample-1", "--commit", commit_sha, "--pr"),
            ("close", "sample-1", "--commit", commit_sha, "--reason"),
            ("close", "sample-1", "--commit", commit_sha, "--reason=done"),
            ("close", "sample-1", "--pr=" + pr_url),
        ):
            target = make_receipt("1" * 64)
            result, calls = invoke(*args, receipt='[{"id":"sample-1","status":"closed"}]')
            assert result.returncode != 0 and not calls and not closeout_calls(), args
            assert target.exists()

        target = make_receipt("2" * 64)
        result, calls = invoke(
            "close", "sample-1", "--reason", "done",
            receipt='[{"id":"sample-1","status":"closed"}]', status="1",
            diagnostic="provider failure\n",
        )
        assert result.returncode != 0 and "provider failure" in result.stderr
        assert len(calls) == 1 and not closeout_calls() and target.exists()
        result, calls = invoke(
            "close", "sample-1", "--reason", "done",
            receipt='[{"id":"sample-1","status":"open"}]',
        )
        assert result.returncode != 0 and len(calls) == 1 and target.exists()
        for output, status in (
            ("not confirmed\n", "0"),
            (
                "closeout complete: merge " + "d" * 40
                + " on base branch main; item closed.\n",
                "1",
            ),
        ):
            result, calls = invoke(
                "close", "sample-1", "--pr", pr_url, receipt="[]",
                closeout_stdout=output, closeout_status=status,
            )
            assert result.returncode != 0 and not calls and target.exists()
            assert len(closeout_calls()) == 1
        result, calls = invoke(
            "close", "sample-1", "--commit", commit_sha, commit_branch,
            receipt="[]",
            closeout_stdout=(
                "closeout complete: commit " + "c" * 40
                + " on reference branch integration; item closed.\n"
            ),
        )
        assert result.returncode != 0 and not calls and target.exists()
        assert len(closeout_calls()) == 1

        unsafe_link_session = "3" * 64
        unsafe_link = state_root / unsafe_link_session
        unsafe_link.mkdir(mode=0o700)
        outside = root / "outside.json"
        outside.write_text("untouched")
        os.symlink(outside, unsafe_link / record_hash)
        nonregular_session = "4" * 64
        nonregular = state_root / nonregular_session
        nonregular.mkdir(mode=0o700)
        (nonregular / record_hash).mkdir(mode=0o700)
        loose_session = "5" * 64
        loose = make_receipt(loose_session)
        loose.chmod(0o644)
        safe = make_receipt("6" * 64)
        result, calls = invoke(
            "close", "sample-1", "--pr", pr_url, receipt="[]",
            closeout_stdout=pr_output, closeout_diagnostic="",
        )
        assert result.returncode == 0 and result.stderr
        assert outside.read_text() == "untouched" and (unsafe_link / record_hash).is_symlink()
        assert (nonregular / record_hash).is_dir() and loose.exists() and not safe.exists()
        assert calls == [] and len(closeout_calls()) == 1
        assert unsafe_link_session not in result.stderr and "sample-1" not in result.stderr

        rmdir_state = root / "rmdir-state"
        rmdir_root = rmdir_state / "opencode/bead-reads"
        rmdir_root.mkdir(parents=True)
        rmdir_root.chmod(0o700)
        rmdir_session = "7" * 64
        rmdir_session_path = rmdir_root / rmdir_session
        rmdir_session_path.mkdir(mode=0o700)
        rmdir_target = rmdir_session_path / record_hash
        rmdir_target.write_text("receipt")
        rmdir_target.chmod(0o600)
        rmdir_root.chmod(0o500)
        rmdir_log = root / "rmdir-calls.jsonl"
        rmdir_log.touch()
        rmdir_cwd_log = root / "rmdir-cwd.txt"
        rmdir_cwd_log.touch()
        env = os.environ.copy()
        env.update(
            PATH=f"{stub_dir}:{env['PATH']}", WBD_LOG=str(rmdir_log),
            WBD_CWD_LOG=str(rmdir_cwd_log), RECEIPT='[{"id":"sample-1","status":"closed"}]',
            STATUS="0", DIAGNOSTIC="", HOME=str(home), XDG_STATE_HOME=str(rmdir_state),
            CLOSEOUT_LOG=str(closeout_log),
        )
        child_options = {}
        if os.geteuid() == 0:
            nonprivileged_uid = 65534
            nonprivileged_gid = 65534
            os.chmod(root, 0o755)
            for path in (
                rmdir_state, rmdir_state / "opencode", rmdir_root,
                rmdir_session_path, rmdir_target, rmdir_log, rmdir_cwd_log,
            ):
                os.chown(path, nonprivileged_uid, nonprivileged_gid)
            os.chown(stub, nonprivileged_uid, nonprivileged_gid)
            child_options["preexec_fn"] = lambda: (
                os.setgid(nonprivileged_gid), os.setuid(nonprivileged_uid)
            )
        result = subprocess.run(
            [str(HELPER), "close", "sample-1", "--reason", "done"],
            cwd=caller, env=env, text=True, capture_output=True, **child_options,
        )
        assert result.returncode == 0 and result.stdout == "Confirmed close sample-1\n"
        assert result.stderr and not rmdir_target.exists()
        assert rmdir_session_path.is_dir()
        rmdir_root.chmod(0o700)

    print("mutate-bead isolated receipt checks: PASS")


if __name__ == "__main__":
    main()
