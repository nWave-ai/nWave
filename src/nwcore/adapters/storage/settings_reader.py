"""Reads the storage tiers of one command: the repository tier, then the global tier, from the file system.

Only the storage keys are read here, as declared by the storage view; the other keys of those files belong to other
owners and are left alone. A file that cannot be read or parsed is a refusal that names the file, never an empty policy.
The default threshold is the limits catalog's; a missing or damaged catalog is a refusal too, never a default.
The decision over the values read is nwcore.domain.storage.storage_settings. The caller names the retired spellings of
its own storage keys; a file that still holds one is refused with the key that replaces it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.adapters.rigor.limits_catalog import LimitsCatalog
from nwcore.configuration.tiers import GLOBAL, REPOSITORY
from nwcore.domain.storage.refusal import StorageSettingsRefused
from nwcore.domain.storage.storage_settings import (
    decide_policy,
    storage_document,
    unusable_settings,
)
from nwcore.result.outcome import Refused


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.configuration import TierReading
    from nwcore.domain.storage.policy import StoragePolicy


def read_storage_policy(
    root: Path | None,
    home: Path,
    retired: tuple[tuple[str, str], ...],
    command_min_free_gib: int | None = None,
) -> StoragePolicy:
    """The policy for a command run in root: the command's threshold when its flag gives one, else the repository tier,
    then the global tier, then the catalog's default. Both files are read even when the flag decides the threshold, so a
    damaged file still refuses the command."""
    project = (
        storage_document(_read_tier(REPOSITORY, root, home, retired))
        if root is not None
        else {}
    )
    global_ = storage_document(_read_tier(GLOBAL, home, home, retired))
    loaded = LimitsCatalog.read()
    if isinstance(loaded, Refused):
        defect = loaded.defects[0]
        raise StorageSettingsRefused(what=defect.what, why=defect.why, how=defect.how)
    return decide_policy(project, global_, loaded.value.storage, command_min_free_gib)


def _read_tier(
    tier: str,
    project_root: Path,
    home: Path,
    retired: tuple[tuple[str, str], ...],
) -> TierReading:
    # Loaded here, not at module level: the configuration reader must not load when a command that reads no tier imports
    # this adapter (the import-structure law), because only the commands that read a tier need it.
    from nwcore.configuration import ConfigurationLocations, read_tier
    from nwcore.domain.storage.mode import storage_mode

    reading = read_tier(
        storage_mode(retired),
        tier,
        ConfigurationLocations.of(project_root, home=home),
    )
    if reading.unknown:
        raise unusable_settings(reading)
    if reading.defects:
        first = reading.defects[0]
        raise StorageSettingsRefused(
            what="; ".join(defect.what for defect in reading.defects),
            why=first.why,
            how=first.how,
        )
    return reading
