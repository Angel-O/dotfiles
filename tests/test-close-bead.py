#!/usr/bin/env python3
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
HELPER = SOURCE / "dot_local/bin/executable_close-bead"
RECORD_ID = "sample-1"
RECORD_HASH = hashlib.sha256(RECORD_ID.encode()).hexdigest() + ".json"


def receipt(session, name=RECORD_HASH, content="receipt"):
    session.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = session / name
    path.write_text(content)
    path.chmod(0o600)
    return path


def main():
    assert HELPER.stat().st_mode & 0o111
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        home = root / "home"
        bin_dir = root / "bin"
        cwd = root / "caller"
        home.mkdir()
        bin_dir.mkdir()
        cwd.mkdir()
        cwd = cwd.resolve()
        calls = root / "calls.jsonl"
        mutate = bin_dir / "mutate-bead"
        mutate.write_text("""#!/usr/bin/env python3
import json, os, sys
with open(os.environ["CLOSE_CALLS"], "a") as output:
    output.write(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd()}) + "\\n")
sys.stdout.write(os.environ.get("CLOSE_STDOUT", ""))
sys.stderr.write(os.environ.get("CLOSE_STDERR", ""))
raise SystemExit(int(os.environ.get("CLOSE_STATUS", "0")))
""")
        mutate.chmod(0o755)
        closeout = home / ".config/opencode/skills/beads-hub-closeout/closeout.sh"
        closeout.parent.mkdir(parents=True)
        closeout.write_text(mutate.read_text())
        closeout.chmod(0o755)
        state = root / "state"
        state_root = state / "opencode/bead-reads"
        state_root.mkdir(parents=True)
        state_root.chmod(0o700)
        env_base = os.environ.copy()
        env_base.update(HOME=str(home), XDG_STATE_HOME=str(state), PATH=f"{bin_dir}:{env_base['PATH']}",
                        CLOSE_CALLS=str(calls))

        def invoke(*args, stdout, stderr="", status="0"):
            calls.unlink(missing_ok=True)
            env = env_base | {"CLOSE_STDOUT": stdout, "CLOSE_STDERR": stderr, "CLOSE_STATUS": status}
            result = subprocess.run([str(HELPER), *args], cwd=cwd, env=env, text=True, capture_output=True)
            entries = [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []
            return result, entries

        first = state_root / ("a" * 64)
        second = state_root / ("b" * 64)
        target_a = receipt(first, content="completed")
        target_b = receipt(second, content="interrupted")
        other_id = receipt(first, "c" * 64 + ".json")
        unrelated = receipt(first, "unrelated.json")
        (state_root / "not-a-session").mkdir(mode=0o700)
        result, entries = invoke(RECORD_ID, "--reason", " literal reason ",
                                 stdout=f"Confirmed close {RECORD_ID}\n", stderr="provider note\n")
        assert result.returncode == 0 and result.stdout == f"Confirmed close {RECORD_ID}\n"
        assert result.stderr == "provider note\n"
        assert entries == [{"argv": ["close", RECORD_ID, "--reason", " literal reason "], "cwd": str(cwd)}], entries
        assert not target_a.exists() and not target_b.exists()
        assert first.is_dir() and other_id.exists() and unrelated.exists()
        assert not second.exists()
        assert (state_root / "not-a-session").is_dir()

        for mode, args, output, expected in (
            ("pr", (RECORD_ID, "https://example.invalid/pull/1"),
             "closeout complete: merge " + "a" * 40 + " on base branch main; item closed.\n",
             [RECORD_ID, "https://example.invalid/pull/1"]),
            ("commit", (RECORD_ID, "--commit", "B" * 40, "integration"),
             "closeout complete: commit " + "b" * 40 + " on reference branch integration; item already closed.\n",
             [RECORD_ID, "--commit", "B" * 40, "integration"]),
        ):
            target = receipt(state_root / (("d" if mode == "pr" else "e") * 64))
            result, entries = invoke(*args, stdout=output)
            assert result.returncode == 0 and result.stdout == output, (mode, result.stderr)
            assert entries == [{"argv": expected, "cwd": str(cwd)}], entries
            assert not target.exists()

        for output in ("", f"Confirmed close {RECORD_ID}\nextra\n", "not confirmed"):
            target = receipt(state_root / ("f" * 64))
            result, entries = invoke(RECORD_ID, "--reason", "done", stdout=output)
            assert result.returncode != 0 and len(entries) == 1
            assert target.exists()

        target = receipt(state_root / ("1" * 64))
        result, entries = invoke(RECORD_ID, "--reason", "done", stdout="", status="1",
                                 stderr="backend failed\n")
        assert result.returncode == 1 and result.stderr == "backend failed\n"
        assert target.exists() and len(entries) == 1
        for output, status in (
            ("closeout complete: merge not-a-sha on base branch main; item closed.\n", "0"),
            ("closeout complete: merge " + "e" * 40 + " on base branch main; item closed.\n", "1"),
        ):
            result, entries = invoke(RECORD_ID, "https://example.invalid/pull/3",
                                     stdout=output, status=status)
            assert result.returncode != 0 and target.exists() and len(entries) == 1
        result, entries = invoke(
            RECORD_ID, "--commit", "B" * 40, "integration",
            stdout="closeout complete: commit " + "c" * 40
            + " on reference branch integration; item closed.\n",
        )
        assert result.returncode != 0 and target.exists() and len(entries) == 1

        for args in (
            (RECORD_ID,),
            ("-bad", "--reason", "done"),
            (RECORD_ID, "--reason"),
            (RECORD_ID, "--commit", "sha"),
            (RECORD_ID, "--unknown"),
            (RECORD_ID, "url", "extra"),
        ):
            result, entries = invoke(*args, stdout=f"Confirmed close {RECORD_ID}\n")
            assert result.returncode == 2 and not entries, (args, result.stderr, entries)

        symlink_session = state_root / ("2" * 64)
        symlink_session.mkdir(mode=0o700)
        outside = root / "outside.json"
        outside.write_text("untouched")
        os.symlink(outside, symlink_session / RECORD_HASH)
        directory_session = state_root / ("5" * 64)
        directory_session.mkdir(mode=0o700)
        (directory_session / RECORD_HASH).mkdir(mode=0o700)
        loose_session = state_root / ("3" * 64)
        loose_session.mkdir(mode=0o700)
        loose_target = receipt(loose_session)
        loose_target.chmod(0o644)
        safe_target = receipt(state_root / ("4" * 64))
        correlated = "closeout complete: merge " + "d" * 40 + " on base branch main; item closed.\n"
        result, entries = invoke(
            RECORD_ID, "https://example.invalid/pull/2", stdout=correlated, stderr=""
        )
        assert result.returncode == 0 and result.stderr
        assert outside.read_text() == "untouched" and (symlink_session / RECORD_HASH).is_symlink()
        assert (directory_session / RECORD_HASH).is_dir()
        assert loose_target.exists() and not safe_target.exists()
        assert len(entries) == 1

        rmdir_state = root / "rmdir-state"
        rmdir_state_root = rmdir_state / "opencode/bead-reads"
        rmdir_state_root.mkdir(parents=True)
        rmdir_state_root.chmod(0o700)
        rmdir_session = rmdir_state_root / ("6" * 64)
        rmdir_target = receipt(rmdir_session)
        rmdir_state_root.chmod(0o500)
        rmdir_calls = root / "rmdir-calls.jsonl"
        rmdir_calls.touch()
        env = env_base | {
            "XDG_STATE_HOME": str(rmdir_state),
            "CLOSE_CALLS": str(rmdir_calls),
            "CLOSE_STDERR": "",
            "CLOSE_STDOUT": f"Confirmed close {RECORD_ID}\n",
            "CLOSE_STATUS": "0",
        }
        child_options = {}
        if os.geteuid() == 0:
            nonprivileged_uid = 65534
            nonprivileged_gid = 65534
            os.chmod(root, 0o755)
            for path in (
                rmdir_state,
                rmdir_state / "opencode",
                rmdir_state_root,
                rmdir_session,
                rmdir_target,
                rmdir_calls,
            ):
                os.chown(path, nonprivileged_uid, nonprivileged_gid)
            os.chown(bin_dir / "mutate-bead", nonprivileged_uid, nonprivileged_gid)
            child_options["preexec_fn"] = lambda: (
                os.setgid(nonprivileged_gid), os.setuid(nonprivileged_uid)
            )
        result = subprocess.run(
            [str(HELPER), RECORD_ID, "--reason", "done"],
            cwd=cwd,
            env=env,
            text=True,
            capture_output=True,
            **child_options,
        )
        assert result.returncode == 0 and result.stdout == f"Confirmed close {RECORD_ID}\n"
        assert result.stderr and not rmdir_target.exists() and rmdir_session.is_dir()
        rmdir_state_root.chmod(0o700)

        absent_state = root / "absent"
        env_base["XDG_STATE_HOME"] = str(absent_state)
        result, entries = invoke(RECORD_ID, "--reason", "done", stdout=f"Confirmed close {RECORD_ID}\n")
        assert result.returncode == 0 and len(entries) == 1
        result, entries = invoke(RECORD_ID, "--reason", "done", stdout=f"Confirmed close {RECORD_ID}\n")
        assert result.returncode == 0 and len(entries) == 1
        env_base["XDG_STATE_HOME"] = str(state)
        result, entries = invoke(RECORD_ID, "--reason", "done", stdout=f"Confirmed close {RECORD_ID}\n")
        assert result.returncode == 0 and len(entries) == 1

    print("close-bead isolated closure and receipt checks: PASS")


if __name__ == "__main__":
    main()
