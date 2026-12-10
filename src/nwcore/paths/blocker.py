"""The component of a path that blocks a write: its location and the kind of obstacle, as a value.

The kinds are the reasons a copy of a file into a folder can be blocked; the words that say them to a person belong to the
caller that prints the refusal.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path


SYMLINK = "a symbolic link"
FILE_IN_PLACE_OF_FOLDER = "a file where a folder is needed"
FOLDER_IN_PLACE_OF_FILE = "a folder where a file is needed"


@dataclass(frozen=True)
class Blocker:
    path: Path
    reason: str
