"""Private session-local receipt persistence shared by Bead helpers."""

import errno
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

SESSION_DIRECTORY = re.compile(r"[0-9a-f]{64}")


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def state_path(record_id):
    session = os.environ.get("OPENCODE_SESSION_ID")
    if not session:
        return None, None
    state_home = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    return session, state_home / "opencode/bead-reads" / digest(session) / f"{digest(record_id)}.json"


def check_private(path, create=False):
    for directory in (path.parent.parent, path.parent):
        try:
            info = directory.lstat()
        except NotADirectoryError:
            return False
        except FileNotFoundError:
            if not create:
                return False
            try:
                directory.mkdir(mode=0o700, parents=True, exist_ok=True)
                info = directory.lstat()
            except NotADirectoryError:
                return False
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise OSError("receipt directory is not private")
    try:
        info = path.lstat()
    except NotADirectoryError:
        return False
    except FileNotFoundError:
        return create
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise OSError("receipt is not private")
    return True


def load_state(path):
    if path is None or not check_private(path):
        return None
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError, ValueError, UnicodeError):
        return None
    except OSError:
        raise OSError("receipt cannot be verified") from None
    if not isinstance(state, dict):
        raise OSError("receipt cannot be verified")
    return state


def save_state(path, state):
    if path is None:
        return False
    temporary = None
    try:
        if not check_private(path, create=True):
            return False
        fd, temporary = tempfile.mkstemp(dir=path.parent)
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            json.dump(state, output, separators=(",", ":"))
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
        return True
    except OSError:
        return False
    finally:
        if temporary and os.path.exists(temporary):
            try:
                os.unlink(temporary)
            except OSError:
                pass


def clear_state(path):
    if path is None or not check_private(path):
        return
    path.unlink()


def private_directory(path):
    info = path.lstat()
    return (
        stat.S_ISDIR(info.st_mode)
        and info.st_uid == os.geteuid()
        and info.st_mode & 0o077 == 0
    )


def save_success(record_id, description):
    _, path = state_path(record_id)
    return save_state(path, {"sha256": digest(description)})


def cleanup_receipts(record_id):
    state_home = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    root = state_home / "opencode/bead-reads"
    receipt_name = digest(record_id) + ".json"
    incomplete = False
    try:
        if not private_directory(root):
            return True
    except FileNotFoundError:
        return False
    except OSError:
        return True
    try:
        sessions = list(root.iterdir())
    except OSError:
        return True
    for session in sessions:
        if SESSION_DIRECTORY.fullmatch(session.name) is None:
            continue
        try:
            if not private_directory(session):
                incomplete = True
                continue
            receipt = session / receipt_name
            try:
                info = receipt.lstat()
            except FileNotFoundError:
                continue
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
                incomplete = True
                continue
            receipt.unlink()
            try:
                session.rmdir()
            except FileNotFoundError:
                pass
            except OSError as error:
                if error.errno not in (errno.ENOTEMPTY, errno.EEXIST):
                    incomplete = True
        except OSError:
            incomplete = True
    return incomplete
