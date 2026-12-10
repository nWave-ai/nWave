"""The lane temporary folders under the lane folders root of a cache folder, read without following links.

A project folder (a name with the digest ProjectFolder.of gives) holds one folder per lane; each lane folder is a site with
its project's name. Any other folder directly under the root is a folder of an earlier release, named by its lane with no
project above it; it is a site with no project name. Files and links are never sites. Nothing under the root is named
by a pattern: every site is a folder the scan found by its directory entry.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.arguments.checks import refused_by_value
from nwcore.domain.arguments.path_check import exact_path
from nwcore.domain.storage.lane_layout import LANE_FOLDERS_PARTS
from nwcore.domain.storage.project_folder import is_project_folder_name


if TYPE_CHECKING:
    from pathlib import Path


@refused_by_value
def scan_lane_folders(cache: Path) -> tuple[tuple[str | None, Path], ...]:
    """Each lane temporary folder under the cache folder as (project name, folder), the project name being None for a folder
    of an earlier release. The order is the order of the names."""
    root = exact_path(cache, "scan_lane_folders", "cache").joinpath(*LANE_FOLDERS_PARTS)
    if not root.is_dir():
        return ()
    sites: list[tuple[str | None, Path]] = []
    for top in sorted(root.iterdir()):
        if not _is_plain_folder(top):
            continue
        if not is_project_folder_name(top.name):
            sites.append((None, top))
            continue
        try:
            lanes = sorted(top.iterdir())
        except FileNotFoundError:
            continue  # the project folder vanished after it was seen: nothing of it is left to list
        sites.extend((top.name, lane) for lane in lanes if _is_plain_folder(lane))
    return tuple(sites)


def _is_plain_folder(path: Path) -> bool:
    return path.is_dir() and not path.is_symlink()
