"""What 'the same object' means for each resource a lane open creates, in one place.

A resource is fingerprinted right after the call that creates it returns success. Undo asks one question before it removes or
restores anything: still_ours(resource, fingerprint). The answer is False for any difference from what the open recorded: a
different type (a link, a directory, a file where a folder was), a different device, inode, mode or size, different bytes, a
different commit, or a read that raises. Reads never follow a link: they use lstat and O_NOFOLLOW.

A resource with nothing at its place is absent, and absent is not a mismatch: undo skips it, as the base does.

Declared limit: a branch is identified by the commit it points to. A branch that another actor deletes and recreates at the same
commit is removed by undo, since git cannot tell the two apart and the base removes it too.
"""

from __future__ import annotations

import hashlib
import os
import stat
from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.adapters.lane import hook_git, worktree_git
from nwcore.domain.lane.hook_state import GENERATED_MARKER
from nwcore.lane.open.records import exact_bool, exact_path_or, exact_value


if TYPE_CHECKING:
    from pathlib import Path


# The kind of each resource the write ledger can hold, and the family that decides its identity.
FAMILY = {
    "folder": "folder",
    "worktree": "folder",
    "branch": "branch",
    "hooks": "file",
    "guard": "file",
}
READ_CHUNK = 1 << 16


@dataclass(frozen=True)
class Resource:
    """One resource the open may own: its kind, its place (a file, a folder, or the checkout for a branch), and the branch
    name for a branch."""

    kind: str
    path: Path
    name: str = ""


def _lstat(path: Path) -> os.stat_result:
    return exact_value(os.lstat(path), os.stat_result)


def _type_tag(status: os.stat_result) -> str:
    if stat.S_ISLNK(status.st_mode):
        return "link"
    if stat.S_ISDIR(status.st_mode):
        return "folder"
    if stat.S_ISREG(status.st_mode):
        return "file"
    return "other"


def _read_no_follow(path: Path) -> tuple[os.stat_result, bytes]:
    """The stat and the bytes of a regular file, opened without following a link."""
    descriptor = exact_value(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), int)
    try:
        opened = exact_value(os.fstat(descriptor), os.stat_result)
        if not stat.S_ISREG(opened.st_mode):
            raise OSError("not a regular file: " + _type_tag(opened))
        chunks: list[bytes] = []
        while True:
            chunk = exact_value(os.read(descriptor, READ_CHUNK), bytes)
            if not chunk:
                break
            chunks.append(chunk)
    finally:
        exact_value(os.close(descriptor), type(None))
    return opened, b"".join(chunks)


def _file_state(path: Path) -> tuple[tuple[object, ...], bytes | None]:
    """The state of a file place, and its bytes when it is a regular file. A non-file has no bytes."""
    status = _lstat(path)
    if not stat.S_ISREG(status.st_mode):
        return (_type_tag(status), status.st_dev, status.st_ino), None
    opened, data = _read_no_follow(path)
    state = (
        "file",
        opened.st_dev,
        opened.st_ino,
        stat.S_IMODE(opened.st_mode),
        opened.st_size,
        hashlib.sha256(data).hexdigest(),
    )
    return state, data


def _folder_state(path: Path) -> tuple[object, ...]:
    status = _lstat(path)
    return (_type_tag(status), status.st_dev, status.st_ino)


def _worktree_state(resource: Resource) -> tuple[object, ...]:
    state = _folder_state(resource.path)
    if state[0] != "folder":
        return state
    head = exact_value(
        worktree_git.resolve_commit(resource.path, "HEAD"), str, type(None)
    )
    return (*state, head)


def _branch_state(resource: Resource) -> tuple[object, ...]:
    commit = exact_value(
        worktree_git.resolve_commit(resource.path, "refs/heads/" + resource.name),
        str,
        type(None),
    )
    return ("branch", commit)


def _state(resource: Resource) -> tuple[object, ...] | None:
    """The current state of a resource, in the shape its kind records. None for a branch that does not exist."""
    family = FAMILY[resource.kind]
    if family == "branch":
        return _branch_state(resource) if present(resource) else None
    if family == "folder":
        if resource.kind == "worktree":
            return _worktree_state(resource)
        return _folder_state(resource.path)
    return _file_state(resource.path)[0]


def present(resource: Resource) -> bool:
    """True when something is at the resource's place. A link counts, dangling or not. A place that cannot be read counts as
    present, so that the question is then asked of it and answered False."""
    try:
        if FAMILY[resource.kind] == "branch":
            return (
                exact_value(
                    worktree_git.resolve_commit(
                        resource.path, "refs/heads/" + resource.name
                    ),
                    str,
                    type(None),
                )
                is not None
            )
        return exact_bool(os.path.lexists(resource.path), "presence answer")
    except Exception:
        return True


def capture(resource: Resource) -> tuple[object, ...] | None:
    """The fingerprint of a resource right after its creating call returned success. None when it cannot be read: the open
    then owns the resource with no way to prove it, so undo keeps it and names it."""
    try:
        return _state(resource)
    except Exception:
        return None


def still_ours(resource: Resource, fingerprint: tuple[object, ...] | None) -> bool:
    """True only when the resource is the one that was fingerprinted. False for every difference, for a missing fingerprint,
    and for a read that raises. The caller handles absence before asking."""
    if fingerprint is None:
        return False
    try:
        return _state(resource) == fingerprint
    except Exception:
        return False


def hook_fingerprint(path: Path) -> tuple[object, ...] | None:
    """The fingerprint of a commit-hook file the installer wrote: a regular file carrying the generated marker. A file without
    the marker was not written by the installer, and is never recorded, so rollback never removes it."""
    try:
        state, data = _file_state(path)
        if data is None or GENERATED_MARKER not in data:
            return None
        return state
    except Exception:
        return None


def hook_path(checkout: Path, name: str) -> Path:
    """The place of one commit-hook file of a checkout."""
    return exact_path_or(hook_git.hooks_directory(checkout)) / name


def legacy_of(place: Path) -> Path:
    """The sibling the installer gives a user's hook it moves: <name>.legacy, in the same directory."""
    return place.with_name(place.name + ".legacy")


def legacy_bytes(place: Path) -> bytes | None:
    """The bytes of the legacy sibling of a hook when it is a regular file; None when it is absent or is not a regular file."""
    legacy = legacy_of(place)
    if not exact_bool(legacy.is_file(), "legacy answer"):
        return None
    return exact_value(legacy.read_bytes(), bytes)
