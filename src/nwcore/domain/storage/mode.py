"""The storage view: the keys of the repository and global tiers that the storage policy reads.

Each key is read as the policy reads it: the value as given, checked by the policy; a storage section that is not an
object is ignored, and a file that is not a JSON object is refused by the reader in settings. The storage section is
closed, so an unlisted key under it is refused with the accepted keys. The retired names are the old spellings a caller
names; a file that still holds one is refused with the key that replaces it.
"""

from __future__ import annotations

from nwcore.configuration import ConfigKey, ConfigurationMode
from nwcore.configuration.config_key import IGNORE_PARENT
from nwcore.configuration.tiers import REPOSITORY_TIERS
from nwcore.domain.storage.keys import (
    STORAGE_FORBIDDEN_FILESYSTEMS,
    STORAGE_FORBIDDEN_SOURCES,
    STORAGE_MIN_FREE,
)
from nwcore.result.outcome import Built


def accept_any(value: object) -> Built:
    return Built(value)


def storage_mode(retired: tuple[tuple[str, str], ...] = ()) -> ConfigurationMode:
    """The storage view, with the old spellings the caller retired; no caller retires a name in nwcore itself."""
    return ConfigurationMode(
        name="storage",
        keys=(
            ConfigKey(
                STORAGE_MIN_FREE,
                accept_any,
                None,
                tiers=REPOSITORY_TIERS,
                non_object_parent=IGNORE_PARENT,
            ),
            ConfigKey(
                STORAGE_FORBIDDEN_FILESYSTEMS,
                accept_any,
                None,
                tiers=REPOSITORY_TIERS,
                non_object_parent=IGNORE_PARENT,
            ),
            ConfigKey(
                STORAGE_FORBIDDEN_SOURCES,
                accept_any,
                None,
                tiers=REPOSITORY_TIERS,
                non_object_parent=IGNORE_PARENT,
            ),
        ),
        closed=("storage",),
        retired=retired,
    )
