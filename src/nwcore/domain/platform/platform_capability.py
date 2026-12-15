"""What a host allows the adapters to do: how a folder is held, and which file lock it offers. Pure: facts in, values out."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.domain.platform.folder_kind import FolderKind
from nwcore.domain.platform.lock_family import LockFamily


if TYPE_CHECKING:
    from nwcore.domain.platform.platform_facts import PlatformFacts


@dataclass(frozen=True)
class PlatformCapability:
    folder: FolderKind
    lock: LockFamily

    @classmethod
    def of(cls, facts: PlatformFacts) -> PlatformCapability:
        return cls(folder=_folder_of(facts), lock=_lock_of(facts))


def _folder_of(facts: PlatformFacts) -> FolderKind:
    if facts.directory_flag and facts.no_follow_flag and facts.descriptor_relative:
        return FolderKind.DESCRIPTORS
    if facts.handle_calls:
        return FolderKind.HANDLES
    return FolderKind.NONE


def _lock_of(facts: PlatformFacts) -> LockFamily:
    if facts.flock_available:
        return LockFamily.ADVISORY
    if facts.byte_range_available:
        return LockFamily.BYTE_RANGE
    return LockFamily.NONE
