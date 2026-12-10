"""The one atomic write of a whole file: a unique temporary file beside it, synced, then one rename over the file.

The rename is the only step that changes the file, so a reader sees the old bytes or the new bytes and never a part. Every
name is resolved relative to the parent directory's file descriptor, so the rename cannot follow a path that changed between
the write and the rename. The temporary file is created with exclusive creation under a name nobody else holds, and a failure
removes only the temporary file this call created.

Not claimed: a crash of the machine after the rename but before the directory reaches the disk (no fsync of the directory),
and any platform without directory file descriptors (os.open with dir_fd is required).
"""

from __future__ import annotations

import os
import secrets
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path


ATTEMPTS = 8


def write_atomic(path: Path, data: bytes, *, mode: int = 0o600) -> None:
    """Write data as the whole content of path, creating its parent folders; raises OSError on failure.

    mode is the permission of the temporary file, which becomes the file's permission at the rename.
    """
    directory = path.parent
    directory.mkdir(parents=True, exist_ok=True)
    directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    temporary: str | None = None
    try:
        temporary, descriptor = _create_temporary(path.name, directory_fd, mode)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(
            temporary, path.name, src_dir_fd=directory_fd, dst_dir_fd=directory_fd
        )
        temporary = None
    finally:
        if temporary is not None:
            _discard(temporary, directory_fd)
        os.close(directory_fd)


def _create_temporary(name: str, directory_fd: int, mode: int) -> tuple[str, int]:
    """A new temporary file of an unused name, created by this call; another name is tried on a collision."""
    for _ in range(ATTEMPTS):
        temporary = f".{name}.{secrets.token_hex(8)}.tmp"
        try:
            descriptor = os.open(
                temporary,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                mode,
                dir_fd=directory_fd,
            )
        except FileExistsError:
            continue
        return temporary, descriptor
    raise FileExistsError(
        f"no unused temporary name for {name} after {ATTEMPTS} attempts"
    )


def _discard(temporary: str, directory_fd: int) -> None:
    """Removes the temporary file this call created, if it is still there."""
    try:
        os.unlink(temporary, dir_fd=directory_fd)
    except FileNotFoundError:
        pass
