"""The one resolver of the cache folder a checkout's lane temporary folders live under (ADR-CORE-003 A2 row 7, D1.5, P10).

Every tool that names a lane temporary folder calls this function with the checkout it works in and the home folder: the
global cache.directory decides, the default under home applies when no file sets it, and a repository file that sets it is
refused by the reader. The result is the folder itself; no caller joins the default to the home folder on its own.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.adapters.configuration.common_table import common_key_table
from nwcore.configuration import (
    ConfigurationLocations,
    ConfigurationMode,
    read_configuration_at,
)
from nwcore.domain.configuration.common_keys import CACHE_DIRECTORY
from nwcore.domain.storage.cache_folder import cache_folder, default_cache_folder
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from pathlib import Path


CACHE_MODE = ConfigurationMode(
    name="cache",
    keys=(common_key_table().key(CACHE_DIRECTORY),),
)


def cache_folder_of(project_root: Path, home: Path) -> Built[Path] | Refused:
    """The cache folder in effect for a run in project_root, or the refusal of the configuration files that decide it."""
    return cache_folder_at(ConfigurationLocations.of(project_root, home=home), home)


def cache_folder_at(
    locations: ConfigurationLocations, home: Path
) -> Built[Path] | Refused:
    """The cache folder in effect for locations already built: the caller that built them walks the repository once."""
    result = read_configuration_at(CACHE_MODE, locations)
    if isinstance(result, Refused):
        return result
    return Built(
        cache_folder(result.value.value(CACHE_DIRECTORY), default_cache_folder(home))
    )
