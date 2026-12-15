"""The path entries of a folder: the folder and every folder above it up to the file system root, each as its owner's user id
and its mode. The domain rule (path_reach.could_reach) decides from them whether a process of a given user can reach the folder.

Only stat is read, and no link is followed.
"""

from __future__ import annotations

import stat
from typing import TYPE_CHECKING

from nwcore.domain.arguments.checks import refused_by_value
from nwcore.domain.arguments.path_check import exact_path
from nwcore.domain.lane.path_reach import PathEntry


if TYPE_CHECKING:
    from pathlib import Path


@refused_by_value
def path_entries(folder: Path) -> tuple[PathEntry, ...]:
    """The entry of the folder and of each folder above it, the folder first."""
    named = exact_path(folder, "path_entries", "folder")
    return tuple(_entry(directory) for directory in (named, *named.parents))


def _entry(directory: Path) -> PathEntry:
    status = directory.stat()
    return PathEntry(owner=status.st_uid, mode=stat.S_IMODE(status.st_mode))
