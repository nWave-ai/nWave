"""Whether a path is a link: a symbolic link, or on Windows a reparse point (a junction or a mount point).

A path that does not exist is not a link. On POSIX the reparse attribute does not exist, so only symbolic links count there.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from nwcore.adapters.windows_nt import FILE_ATTRIBUTE_REPARSE_POINT


if TYPE_CHECKING:
    from pathlib import Path


def is_link(path: Path) -> bool:
    if path.is_symlink():
        return True
    try:
        status = os.lstat(path)
    except OSError:
        return False
    return bool(getattr(status, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT)
