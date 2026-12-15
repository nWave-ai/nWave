"""The read-file port: the bytes of one file, or the reason it cannot be read. A missing file is a returned value."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from nwcore.ports.file_content import FileContent
    from nwcore.ports.file_unavailable import FileUnavailable


class ReadFilePort(Protocol):
    def read(self, path: str) -> FileContent | FileUnavailable: ...
