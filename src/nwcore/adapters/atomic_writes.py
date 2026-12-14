"""The one atomic write of a whole file: a unique temporary file beside it, synced, then one rename over the file.

The rename is the only step that changes the file, so a reader sees the old bytes or the new bytes and never a part. The temporary
file is created with exclusive creation under a name nobody else holds, and a failure removes only the temporary file this call
created. The bytes are written as they are, so no newline is translated on any host.

Where the host holds a folder as a descriptor (POSIX), every name is resolved relative to the parent directory's descriptor, so the
rename cannot follow a path that changed between the write and the rename. Where the host holds a folder as a handle (Windows), the
temporary file is created and renamed relative to the handle of the parent folder through nwcore.adapters.windows_nt, so the rename
binds to the folder the handle opened. A host with neither refuses the write before it starts, with an OSError that names the cause.

Not claimed: a crash of the machine after the rename but before the directory reaches the disk (no fsync of the directory).
"""

from __future__ import annotations

import os
import secrets
from typing import TYPE_CHECKING

from nwcore.adapters import windows_nt as nt
from nwcore.adapters.host_platform import host_capability
from nwcore.domain.platform.folder_kind import FolderKind


if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


ATTEMPTS = 8
_NO_FOLDER_KIND = (
    "this host can neither hold a folder as a descriptor nor as a handle, so the atomic write cannot keep its folder-relative rename; "
    "nothing was written. HOW: write the file on Linux, macOS or Windows."
)


def write_atomic(path: Path, data: bytes, *, mode: int = 0o600) -> None:
    """Write data as the whole content of path, creating its parent folders; raises OSError on failure.

    mode is the permission of the temporary file, which becomes the file's permission at the rename. A Windows file takes its
    permission from the folder, so mode has no effect there.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    kind = host_capability().folder
    if kind is FolderKind.DESCRIPTORS:
        _write_by_descriptor(path, data, mode)
    elif kind is FolderKind.HANDLES:
        _write_by_handle(path, data)
    else:
        raise OSError(_NO_FOLDER_KIND)


def _write_by_descriptor(path: Path, data: bytes, mode: int) -> None:
    directory_fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    temporary: str | None = None
    try:
        temporary, descriptor = _create_temporary(
            path.name,
            lambda name: os.open(
                name,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                mode,
                dir_fd=directory_fd,
            ),
        )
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
            _discard(lambda: os.unlink(temporary, dir_fd=directory_fd))
        os.close(directory_fd)


def _write_by_handle(path: Path, data: bytes) -> None:
    folder = nt.open_root(str(path.parent))
    handle: int | None = None
    try:
        _, handle = _create_temporary(
            path.name, lambda name: nt.create_file(folder, name)
        )
        nt.write_all(handle, data)
        nt.flush(handle)
        nt.publish(folder, handle, path.name, replace=True)
    except BaseException:
        if handle is not None:
            _discard(lambda: nt.discard(handle))
        raise
    finally:
        if handle is not None:
            nt.close(handle)
        nt.close(folder)


def _create_temporary(name: str, open_named: Callable[[str], int]) -> tuple[str, int]:
    """A new temporary file of an unused name, created by this call; another name is tried on a collision."""
    for _ in range(ATTEMPTS):
        temporary = f".{name}.{secrets.token_hex(8)}.tmp"
        try:
            descriptor = open_named(temporary)
        except FileExistsError:
            continue
        return temporary, descriptor
    raise FileExistsError(
        f"no unused temporary name for {name} after {ATTEMPTS} attempts"
    )


def _discard(remove: Callable[[], None]) -> None:
    """Removes the temporary file this call created, if it is still there."""
    try:
        remove()
    except FileNotFoundError:
        pass
