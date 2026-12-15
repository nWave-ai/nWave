"""The name-status port: the status of one path's own entry, read without following a link."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    import os


class NameStatusPort(Protocol):
    def lstat(self, path: str | os.PathLike[str]) -> os.stat_result:
        """The status of the entry itself; raises OSError when the entry cannot be read."""
        ...
