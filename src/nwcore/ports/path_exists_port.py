"""The path-facts port: whether a path names an existing file or folder, and which kind it is, when it is asked.

kind follows a link to its target, as the file system does for a read. A link to nothing is LINK, which is not absent: a
caller that creates a missing entry must not create through a dangling link, so it tells the two apart.

kind_no_follow answers for the path itself: any symbolic link is LINK, whatever it points to. The write-admission funnel uses
it, so a link is refused as a link and never followed into a write.
"""

from __future__ import annotations

from typing import Protocol

from nwcore.ports.path_kind import PathKind


class PathExistsPort(Protocol):
    def exists(self, path: str) -> bool: ...

    def kind(self, path: str) -> PathKind: ...

    def kind_no_follow(self, path: str) -> PathKind: ...


__all__ = ["PathExistsPort", "PathKind"]
