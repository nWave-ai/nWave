"""The reads a citation and a reuse reference need from the repository: what lies at a citation's file under the root, and the text
of a file under the root for a reference to be checked against.

Both confine the path to the root by its normalised form, so a path that leaves the root is never read. The caller decides what the
observation or the text means.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.domain.citation.observation import (
    Absent,
    FolderAt,
    NotText,
    OutsideRoot,
    TextFile,
)


if TYPE_CHECKING:
    from nwcore.domain.citation.observation import Observation


def observe_citation(root: str, test_path: str) -> Observation:
    """What lies at test_path under root: read as text, or the reason it is not text."""
    base = Path(os.path.normpath(Path(root).absolute()))
    location = Path(os.path.normpath(base / test_path))
    if not location.is_relative_to(base):
        return OutsideRoot()
    if location.is_dir():
        return FolderAt()
    if not location.exists():
        return Absent()
    try:
        return TextFile(location.read_text(encoding="utf-8"))
    except (OSError, UnicodeError):
        return NotText()


def reference_text(root: str, path: str) -> str | None:
    """The text of the file at path under root, or None when it lies outside the root or is not readable as UTF-8 text."""
    base = Path(os.path.normpath(Path(root).absolute()))
    location = Path(os.path.normpath(base / path))
    if not location.is_relative_to(base):
        return None
    try:
        return location.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None
