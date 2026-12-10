"""The default path checker: whether a path names an existing file or folder when it is asked, and which kind it is.

kind follows a link to its target for a read; a link to nothing is LINK. kind_no_follow reads the entry itself with lstat: any
symbolic link is LINK, so the write-admission funnel refuses a link without following it. An operating-system error while
observing a path (a permission refusal on a folder that holds it, for example) is FileAccessFailed, never an OSError."""

from __future__ import annotations

import os
import stat
from pathlib import Path

from nwcore.ports.file_access_failed import FileAccessFailed, os_reason
from nwcore.ports.path_kind import PathKind


class PathChecker:
    def exists(self, path: str) -> bool:
        try:
            return Path(path).exists()
        except OSError as error:
            raise FileAccessFailed("observation", path, os_reason(error)) from None

    def kind(self, path: str) -> PathKind:
        target = Path(path)
        try:
            if target.is_file():
                return PathKind.FILE
            if target.is_dir():
                return PathKind.FOLDER
            if target.exists():
                return PathKind.OTHER
            if target.is_symlink():
                return PathKind.LINK
        except OSError as error:
            raise FileAccessFailed("observation", path, os_reason(error)) from None
        return PathKind.ABSENT

    def kind_no_follow(self, path: str) -> PathKind:
        try:
            mode = os.lstat(path).st_mode
        except FileNotFoundError:
            return PathKind.ABSENT
        except OSError as error:
            raise FileAccessFailed("observation", path, os_reason(error)) from None
        if stat.S_ISLNK(mode):
            return PathKind.LINK
        if stat.S_ISDIR(mode):
            return PathKind.FOLDER
        if stat.S_ISREG(mode):
            return PathKind.FILE
        return PathKind.OTHER
