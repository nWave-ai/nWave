"""The template file names of an `api = 1` workflow: a name is a relative path of plain parts, read from the folder of the
workflow file and copied into the workspace templates folder.

Pure: a name in, its parts or a refusal out. The filesystem walk that decides whether a copy may follow those parts is the
application's, so that every path of a template copy is checked by one rule (see the init command).
"""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from pathlib import Path


def relative_parts(name: str) -> tuple[str, ...] | None:
    """The parts of the template file name, or None when it is empty, absolute, or has a `.` or `..` part."""
    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts:
        return None
    if any(part in (".", "..") for part in path.parts):
        return None
    return path.parts


def escape_refusal(name: str, root: Path, how: str) -> Refusal:
    """The refusal for a template file name that leaves `root`; the caller gives the HOW that names the fix."""
    return Refusal(
        refusal_id=RefusalId.PART_INVALID,
        what=f"the template file {name!r} leaves the folder {root}",
        why="a template file is read from the folder of the workflow file and copied into the workspace templates folder; "
        "a name that leaves one of them would read or write a file outside it",
        how=how,
    )


def blocked_refusal(name: str, blocker: Path, reason: str, how: str) -> Refusal:
    """The refusal for a template copy whose path has a component that is a symbolic link or has the wrong kind; the caller
    gives the HOW that names the fix, and nothing is written before this refusal."""
    return Refusal(
        refusal_id=RefusalId.POLICY_REFUSED,
        what=f"the template file {name!r} cannot be copied: {blocker} is {reason}",
        why="a template file is copied through each folder of its path, and a symbolic link or a file on that path can send "
        "the copy outside the workspace or fail after the workspace is published, so init refuses before it writes anything",
        how=how,
    )
