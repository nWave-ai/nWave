"""The cache folder that holds the lane temporary folders: the global cache.directory, or the default under the home folder.

The default is the home folder's .cache/nwave, read from the location table. The caller computes it once at its composition
root and passes it in with the configured value (ADR-CORE-003 A2 row 7, D1.5), so no function here reads the environment.
"""

from __future__ import annotations

from pathlib import Path

from nwcore.domain.location.common_locations import COMMON_LOCATIONS


def default_cache_folder(home: Path) -> Path:
    """The cache folder when no tier sets cache.directory: home, then the folders the location table names for it."""
    return home.joinpath(*COMMON_LOCATIONS.segments("home.cache.nwave"))


def cache_folder(configured: object, default: Path) -> Path:
    """The configured folder when a tier set cache.directory (an absolute path the reader has checked), else the default."""
    if configured is None:
        return default
    if not isinstance(configured, str):
        raise ValueError("the cache folder is a configured path of text or absent")
    return Path(configured)
