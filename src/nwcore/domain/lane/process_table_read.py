"""What one read of the process table found: the working directories it could read, the count of entries it could not read
of the listing's own user or of root, and the user id of each entry it could not read of another user.

A process whose working directory cannot be read may still hold a folder. Whether a foreign one can is decided by the caller
from the folder's permissions and the user id of that process (see path_reach); the processes of the listing's own user and of
root (unknown) are counted whatever the permissions say.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True)
class ProcessTableRead:
    holders: tuple[Path, ...]
    unknown: int
    foreign: tuple[int, ...]
