"""The pure decisions over the storage settings a command reads: the policy from its tiers, and the refusals of unusable ones.

The tiers are read by nwcore.adapters.storage.settings_reader; this module receives their values and decides.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.storage.keys import (
    STORAGE_FORBIDDEN_FILESYSTEMS,
    STORAGE_FORBIDDEN_SOURCES,
    STORAGE_MIN_FREE,
)
from nwcore.domain.storage.policy import StoragePolicy, resolve_policy
from nwcore.domain.storage.refusal import StorageSettingsRefused


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.configuration import TierReading
    from nwcore.domain.rigor.storage_limit import StorageLimit


_STORAGE_SHORT_NAMES = {
    STORAGE_MIN_FREE: "min_free_gib",
    STORAGE_FORBIDDEN_FILESYSTEMS: "forbidden_filesystems",
    STORAGE_FORBIDDEN_SOURCES: "forbidden_sources",
}


def decide_policy(
    project: Mapping[str, object],
    global_: Mapping[str, object],
    storage: StorageLimit,
    command_min_free_gib: int | None = None,
) -> StoragePolicy:
    """The policy from the command's flag, the two tiers' storage sections and the catalog's storage limit; an unusable
    value is a refusal."""
    try:
        return resolve_policy(project, global_, storage, command_min_free_gib)
    except ValueError as error:
        raise StorageSettingsRefused(
            what=f"the storage settings cannot be decided: {error}",
            why="the threshold and the forbidden types decide whether a command may start, so a value that is not usable cannot be applied",
            how=f"set {STORAGE_MIN_FREE} to a whole number of GiB in the repository or global configuration, then run the command again",
        ) from None


def unusable_settings(reading: TierReading) -> StorageSettingsRefused:
    """The refusal of a settings file that is not a JSON object, or cannot be read as one."""
    path = reading.source
    why = reading.defects[0].why
    if why == "Expected an object.":
        return StorageSettingsRefused(
            what=f"the configuration file {path} is not a JSON object",
            why="its storage keys decide whether a command may start, so a file of another shape cannot be read",
            how=f"make {path} a JSON object with a storage section, or remove it, then run the command again",
        )
    return StorageSettingsRefused(
        what=f"the configuration file {path} cannot be read as JSON: {why}",
        why="its storage keys decide whether a command may start, so a file that cannot be read cannot be ignored",
        how=f"make {path} a readable JSON object, or remove it, then run the command again; if a file stands where its folder must be, remove that file first",
    )


def storage_document(reading: TierReading) -> dict[str, object]:
    """The storage keys one tier sets, by their short names, in the shape the storage policy resolves."""
    return {
        short: reading.values[name]
        for name, short in _STORAGE_SHORT_NAMES.items()
        if name in reading.values
    }
