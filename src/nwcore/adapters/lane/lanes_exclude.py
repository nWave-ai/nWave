"""The exclude entry of the lanes folder: .git/info/exclude names the folder that holds the lane worktrees, so no lane shows
as untracked in the main checkout. One rule for nwdes lane open and nwexpress lane open (ADR-CORE-003 Amendment 1, row 4).
nwdes writes the entry before it adds the worktree; nwexpress writes it as the last write of its open, so a failure rolls back.
"""

import os
from pathlib import Path

from nwcore.adapters.atomic_writes import write_atomic
from nwcore.domain.arguments.checks import exact_text, refused_by_value
from nwcore.domain.arguments.path_check import exact_path


EXCLUDE_FILE = ".git/info/exclude"


@refused_by_value
def ensure_info_folder(root: Path) -> str | None:
    """Creates the info folder of the git directory of root, where the exclude file lives. Git creates it at init, so this
    makes it only for a checkout made without it. Returns None, or the operating system's error text."""
    checkout = exact_path(root, "ensure_info_folder", "root")
    try:
        (checkout / ".git" / "info").mkdir(parents=True, exist_ok=True)
    except OSError as error:
        return str(error)
    return None


@refused_by_value
def ensure_lanes_excluded(root: Path, lane_path: str) -> str | None:
    """Adds the folder of lane_path, a root-relative POSIX path such as lanes/F, to the exclude file of root. Returns None
    when the entry is present afterwards, or the reason it cannot be: another writer holds the lock, or the file cannot be
    read or replaced. The write follows git's lock-file protocol: an exclusive create of exclude.lock, then one atomic rename
    over exclude, so a failure part way through leaves the file as it was and never a truncated one."""
    checkout = exact_path(root, "ensure_lanes_excluded", "root")
    text = exact_text(lane_path, "ensure_lanes_excluded", "lane_path")
    entry = text.rsplit("/", 1)[0].encode("utf-8") + b"/"
    path = checkout / EXCLUDE_FILE
    lock = path.with_name(path.name + ".lock")
    try:
        descriptor = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    except FileExistsError:
        return (
            f"{lock} exists: another writer holds the exclude file, or an interrupted run left the lock; "
            "remove the lock after checking that no git command is running"
        )
    except OSError as error:
        return str(error)
    os.close(descriptor)
    try:
        original = path.read_bytes() if path.exists() else b""
        if entry not in original.splitlines():
            write_atomic(
                path,
                original
                + (b"\n" if original and not original.endswith(b"\n") else b"")
                + entry
                + b"\n",
            )
    except OSError as error:
        return str(error)
    finally:
        lock.unlink(missing_ok=True)
    return None
