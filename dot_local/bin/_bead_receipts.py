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


def receipt_root():
    state_home = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    return state_home / "opencode/bead-reads"


def state_path(record_id):
    session = os.environ.get("OPENCODE_SESSION_ID")
    if not session:
        return None, None
    return session, receipt_root() / digest(session) / f"{digest(record_id)}.json"


def private_directory(path):
    info = path.lstat()
    return (
        stat.S_ISDIR(info.st_mode)
        and info.st_uid == os.geteuid()
        and info.st_mode & 0o077 == 0
    )


def private_file(path):
    info = path.lstat()
    return (
        stat.S_ISREG(info.st_mode)
        and info.st_uid == os.geteuid()
        and info.st_mode & 0o077 == 0
    )


def check_private(path, create=False):
    for directory in (path.parent.parent, path.parent):
        try:
            safe = private_directory(directory)
        except NotADirectoryError:
            return False
        except FileNotFoundError:
            if not create:
                return False
            try:
                directory.mkdir(mode=0o700, parents=True, exist_ok=True)
                safe = private_directory(directory)
            except NotADirectoryError:
                return False
        if not safe:
            raise OSError("receipt directory is not private")
    try:
        safe = private_file(path)
    except NotADirectoryError:
        return False
    except FileNotFoundError:
        return create
    if not safe:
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


def success_state(description=None, *, description_hash=None):
    if description_hash is None:
        description_hash = digest(description)
    return {"sha256": description_hash}


def save_success(record_id, description=None, *, description_hash=None):
    _, path = state_path(record_id)
    return save_state(path, success_state(description, description_hash=description_hash))


def cleanup_receipts(record_id):
    root = receipt_root()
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
                safe = private_file(receipt)
            except FileNotFoundError:
                continue
            if not safe:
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
