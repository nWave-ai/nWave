"""Whether the file system of a path may hold scratch under the storage policy."""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.storage.mount import Mount
    from nwcore.domain.storage.policy import StoragePolicy


class FileSystemVerdict(Enum):
    ALLOWED = "allowed"
    RAM_BACKED = "ram-backed"
    UNVERIFIED = "unverified"


def filesystem_verdict(mount: Mount | None, policy: StoragePolicy) -> FileSystemVerdict:
    """RAM_BACKED when the mount's type or source is forbidden by the policy; UNVERIFIED when no mount is known."""
    if mount is None:
        return FileSystemVerdict.UNVERIFIED
    if mount.fstype in policy.forbidden_filesystems or any(
        mount.source.startswith(prefix) for prefix in policy.forbidden_sources
    ):
        return FileSystemVerdict.RAM_BACKED
    return FileSystemVerdict.ALLOWED
