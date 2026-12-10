"""The size and the age of a lane temporary folder, read from the folder itself.

The size is the sum of the bytes of its regular files. The age is taken from the newest modification time of the folder or
of anything in it, so a folder a test run wrote into an hour ago is one hour old, whatever its own directory time says.
Symbolic links are never followed: a link is measured as the link, not as its target.

Nothing is skipped in silence. A directory that cannot be listed, an entry that cannot be measured, and an entry that vanishes
while it is read are all named in the result; the total is published only when there are none of them (see FolderFactsRead).
A file that vanishes during the read is not a permission error, but it means the folder changed under the read, so it is treated
the same way: no total is published for that read.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

from nwcore.domain.arguments.checks import refused_by_value
from nwcore.domain.arguments.path_check import exact_path
from nwcore.domain.lane.folder_facts_read import FolderFactsRead


def _missed(path: Path, error: OSError) -> str:
    if isinstance(error, FileNotFoundError):
        return f"{path} changed while it was read"
    return f"{path} could not be read ({error.strerror or error})"


@refused_by_value
def folder_facts(folder: Path) -> FolderFactsRead:
    """The bytes of the regular files under folder and the newest modification time (seconds since the epoch) of the folder
    and of every entry in it, when every entry could be read; otherwise the names of the entries that could not."""
    root = exact_path(folder, "folder_facts", "folder")
    try:
        root_status = os.lstat(root)
    except OSError as error:
        return FolderFactsRead(None, None, (_missed(root, error),))
    missed: list[str] = []
    size = 0
    newest = root_status.st_mtime

    def note(error: OSError) -> None:
        missed.append(_missed(Path(error.filename or root), error))

    for directory, names, files in os.walk(root, followlinks=False, onerror=note):
        for name in (*names, *files):
            path = os.path.join(directory, name)
            try:
                info = os.lstat(path)
            except OSError as error:
                missed.append(_missed(Path(path), error))
                continue
            newest = max(newest, info.st_mtime)
            if stat.S_ISREG(info.st_mode):
                size += info.st_size
    if missed:
        return FolderFactsRead(None, None, tuple(missed))
    return FolderFactsRead(size, newest, ())
