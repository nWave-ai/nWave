"""The one reader of the marker a test run writes into its RAM temporary folder.

Effects only: it reads files. The marker's name and shape are nwcore's (nwcore.domain.storage.ram_test_root_marker); the
decision that uses the marker is nwcore's (nwcore.domain.storage.ram_test_root). Every caller that needs a marker, the runner
for a nested run and nwexpress for a workspace, reads it through this module, so the search and its unreadable-file rule
exist once.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path

from nwcore.domain.storage.ram_test_root_marker import (
    MARKER_FILE_NAME,
    RamTestRootMarker,
)


def marker_in(folder: Path) -> RamTestRootMarker | None:
    """The marker a folder holds itself, or None when it holds no marker file, the file is not one this schema writes, or the
    folder cannot be read: a folder another account made is no marker of this run."""
    if not _holds_marker_file(folder):
        return None
    try:
        document = json.loads((folder / MARKER_FILE_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return RamTestRootMarker.from_document(document)


def nearest_marker(folder: Path) -> RamTestRootMarker | None:
    """The marker of the nearest folder at or above folder that holds a marker file; None when no folder above holds one.

    The search stops at the first marker file it finds, even when that file is unreadable: a damaged marker is no marker.
    A folder the caller cannot read holds no marker file it can see, so the search goes on past it like past a missing one.
    """
    for candidate in (folder, *folder.parents):
        if _holds_marker_file(candidate):
            return marker_in(candidate)
    return None


def _holds_marker_file(folder: Path) -> bool:
    """Whether folder holds a marker file; False when the folder cannot be read, because Path.is_file raises on Python 3.12
    for a file inside a folder the caller cannot enter, and 3.14 returns False for it."""
    try:
        return (folder / MARKER_FILE_NAME).is_file()
    except OSError:
        return False
