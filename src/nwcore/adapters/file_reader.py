"""The default file reader: the bytes of one file, or the reason it cannot be read.

A missing path, a directory and a permission refusal are all FileUnavailable with the operating system's reason and the
path. Nothing is raised to the caller for them.
"""

from __future__ import annotations

from pathlib import Path

from nwcore.ports.file_content import FileContent
from nwcore.ports.file_unavailable import FileUnavailable


class FileReader:
    def read(self, path: str) -> FileContent | FileUnavailable:
        try:
            return FileContent(Path(path).read_bytes())
        except OSError as error:
            return FileUnavailable(f"{path}: {error.strerror or error}")
