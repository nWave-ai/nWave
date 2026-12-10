"""Resolves a path the lane reads, reporting a symbolic link loop as the OSError the system reports for it.

Path.resolve raises RuntimeError on a symbolic link loop, while every other location that cannot be read raises OSError.
The lane's callers handle OSError (a refusal, or an UNDECIDED reason), so a loop becomes OSError with errno ELOOP, the errno
the system itself gives a loop. Nothing else changes: a missing path under strict=True still raises FileNotFoundError.
"""

from __future__ import annotations

import errno
from typing import TYPE_CHECKING

from nwcore.domain.arguments.checks import exact, refused_by_value
from nwcore.domain.arguments.path_check import exact_path


if TYPE_CHECKING:
    from pathlib import Path


@refused_by_value
def resolve_location(path: Path, *, strict: bool = False) -> Path:
    """path resolved with its links followed. A symbolic link loop raises OSError with errno ELOOP and the loop named."""
    named = exact_path(path, "resolve_location", "path")
    checked = exact(strict, bool, "resolve_location", "strict")
    try:
        return named.resolve(strict=checked)
    except RuntimeError as error:
        raise OSError(errno.ELOOP, str(error), str(path)) from error
