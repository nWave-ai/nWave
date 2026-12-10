"""The default name-status adapter: the operating system's status of the entry itself, never of its target."""

from __future__ import annotations

import os


class OsNameStatus:
    def lstat(self, path: str | os.PathLike[str]) -> os.stat_result:
        return os.lstat(path)
