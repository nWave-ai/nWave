"""Whether a command's program resolves: a path that names a file under the root, or a bare name found on the search path.

The file test and the search are the effects; the caller states the root and the search path, and decides what the answer
means. A relative path names a program under the root when its text lies under the root. A link inside the root that
points outside it is admitted: a virtual-environment interpreter is laid out that way.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path


def program_resolves(root: str, program: str | None, path: str | None) -> bool:
    if program is None:
        return False
    return (
        _program_file(root, program)
        if any(separator in program for separator in (os.sep, os.altsep) if separator)
        else shutil.which(program, path=path) is not None
    )


def _program_file(root: str, program: str) -> bool:
    location = Path(program)
    try:
        if not location.is_absolute():
            root_path = Path(os.path.normpath(Path(root).absolute()))
            location = root_path / location
            if not Path(os.path.normpath(location)).is_relative_to(root_path):
                return False
        return location.is_file()
    except (OSError, RuntimeError):
        return False
