"""The first component of a path under a root that blocks a write: a symbolic link, a file where a folder is needed, or a folder
where a file is needed.

By default each component is read with lstat, so a link is seen as a link and never followed. A caller that owns the file
system observations passes observe: a function from the path of one component to its kind, one of "absent", "link", "file",
"folder" or "other", with the link reported for the entry itself (no follow). The walk then decides from the observed kinds
and reads nothing else, so a fake observer governs the answer.

Only what exists is read: a component that does not exist ends the walk, because nothing below it can be a link.

The caller passes one name per part. A part holding a separator, an empty name, or a dot segment would walk a different path
from the one written, so it is a programming error and raises. A caller that holds a relative path string passes it to
destination(), which splits it and walks every component.
"""

from __future__ import annotations

import os
import stat
from typing import TYPE_CHECKING

from nwcore.paths.blocker import (
    FILE_IN_PLACE_OF_FOLDER,
    FOLDER_IN_PLACE_OF_FILE,
    SYMLINK,
    Blocker,
)


if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def first_blocker(
    root: Path,
    parts: tuple[str, ...],
    *,
    leaf_folder: bool = False,
    observe: Callable[[str], str] | None = None,
) -> Blocker | None:
    """The first component of root/parts, from the top, that is a symbolic link or has the wrong kind, or None when every
    component that exists is a plain folder above the leaf and the leaf is absent, or a plain file (or a plain folder when
    leaf_folder is set)."""
    for part in parts:
        if part in ("", ".", "..") or "/" in part or "\\" in part:
            raise ValueError(
                f"WHAT: the path part {part!r} is not one name. WHY: first_blocker checks one component per part, "
                "so a part with a separator or a dot segment would check a different path from the one written. "
                "HOW: pass the relative path to destination(), which splits it, or split it on '/' before calling first_blocker."
            )
    current = root
    last = len(parts) - 1
    for index, part in enumerate(parts):
        current = current / part
        kind = _kind_of(current, observe)
        if kind is None:
            return None
        if kind == "link":
            return Blocker(current, SYMLINK)
        is_folder = kind == "folder"
        if index < last and not is_folder:
            return Blocker(current, FILE_IN_PLACE_OF_FOLDER)
        if index == last and leaf_folder and not is_folder:
            return Blocker(current, FILE_IN_PLACE_OF_FOLDER)
        if index == last and not leaf_folder and is_folder:
            return Blocker(current, FOLDER_IN_PLACE_OF_FILE)
    return None


def _kind_of(path: Path, observe: Callable[[str], str] | None) -> str | None:
    """The kind of one component as a string, or None when it is absent. Without an observer it is read with lstat."""
    if observe is not None:
        kind = observe(str(path))
        return None if kind == "absent" else kind
    try:
        mode = os.lstat(path).st_mode
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(mode):
        return "link"
    if stat.S_ISDIR(mode):
        return "folder"
    return "file"
