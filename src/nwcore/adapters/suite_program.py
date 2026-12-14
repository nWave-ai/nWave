"""The effect that looks for the program a suite starts, without starting it.

A bare word is searched on the caller's PATH, as the system would: shutil.which honours the execute permission on POSIX and
PATHEXT on Windows. A word with a separator names a file by its path from the repository root: it must be a regular file whose
real path, after every link is followed, lies inside the root and, where the system has execute permission, executable. A link
that leaves the root is not admitted. Nothing here launches anything.
"""

import os
import shutil
from pathlib import Path

from nwcore.examine.suites.program_lookup import ProgramLookup


def _inside(root: Path, location: Path) -> bool:
    return location.resolve().is_relative_to(root.resolve())


def look_for(root: str, word: str, search_path: str) -> ProgramLookup:
    """Where the program of a suite is, or why it cannot be started."""
    if not ProgramLookup.is_path(word):
        found = shutil.which(word, path=search_path)
        return (
            ProgramLookup(word, ProgramLookup.FOUND, found)
            if found
            else ProgramLookup(word, ProgramLookup.MISSING, word)
        )
    location = Path(root) / word
    try:
        if not location.is_file():
            return ProgramLookup(word, ProgramLookup.MISSING, str(location))
        if not _inside(Path(root), location):
            return ProgramLookup(
                word, ProgramLookup.ESCAPES_ROOT, str(location.resolve())
            )
        if os.name != "nt" and not os.access(location, os.X_OK):
            return ProgramLookup(word, ProgramLookup.NOT_EXECUTABLE, str(location))
    except (OSError, RuntimeError):
        return ProgramLookup(word, ProgramLookup.NOT_A_FILE, str(location))
    return ProgramLookup(word, ProgramLookup.FOUND, str(location))
