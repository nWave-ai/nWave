"""The facts of a RAM temporary folder that the shell reads and the placement decision judges: values only."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RamFacts:
    """The folder, whether it exists, the file system type of its mount (None when unknown), the memory available to new
    work, the free space of its mount, and the free space the per-user quota leaves on that mount (None when no user
    quota applies); all but the file system type are in mebibytes."""

    folder: str
    present: bool
    fstype: str | None
    memory_available_mib: int
    mount_free_mib: int
    user_quota_free_mib: int | None = None
