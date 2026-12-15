"""One file that differs between two commits, as the decision over a change reads it: its path, its mode on each side and
its bytes on each side. A side the file does not exist on has no mode and no bytes. The shell reads these from git; the
decision never touches git or the file system."""

from __future__ import annotations

from dataclasses import dataclass


# The modes of a regular file git tracks; every other mode (a link, a submodule) carries no bytes of its own.
REGULAR_MODES = frozenset({"100644", "100755"})


@dataclass(frozen=True)
class FileChange:
    path: str
    old_mode: str | None
    new_mode: str | None
    old: bytes | None
    new: bytes | None
