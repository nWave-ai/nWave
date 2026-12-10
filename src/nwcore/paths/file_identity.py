"""The identity of a declared file: what makes it the same file across two reads of its status."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FileIdentity:
    """What makes a declared file the same file: its device, inode, size and modification time."""

    device: int
    inode: int
    size: int
    mtime_ns: int


def file_identity(status) -> FileIdentity:
    return FileIdentity(
        status.st_dev, status.st_ino, status.st_size, status.st_mtime_ns
    )


def same_file(first: FileIdentity, second: FileIdentity) -> bool:
    """A path start is allowed only when every identity field agrees with the verified file."""
    return first == second
