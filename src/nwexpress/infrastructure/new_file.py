"""Writes a file under a name that must not exist yet: the file is published with a hard link, so a name taken is refused, not replaced.

The bytes go to a temporary file in the same folder, which is flushed to disk, linked to the destination and then removed. Only a
temporary file this call created is removed: the exclusive create fails with FileExistsError when the temporary name is someone else's
file, and that file is left alone. A file system that refuses hard links (EPERM, EOPNOTSUPP) raises LinkUnsupported, which names the
cause the shell repairs differently from a permission failure.
"""

from __future__ import annotations

import errno
import os
import secrets
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path


_LINK_UNSUPPORTED = frozenset({errno.EPERM, errno.EOPNOTSUPP, errno.ENOTSUP})


class LinkUnsupported(OSError):
    """The file system refused the hard link that publishes the packet: no file was written at the destination."""


def _fresh_temporary_name(path: Path) -> Path:
    return path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")


def write_new_file(path: Path, data: bytes) -> None:
    """Writes data as the content of a path that must not exist.

    Raises FileExistsError when the destination is taken (or the temporary name is), LinkUnsupported when the file system refuses the
    hard link, and OSError for any other failure. No temporary file this call created is left behind.
    """
    temporary = _fresh_temporary_name(path)
    handle = temporary.open(
        "xb"
    )  # not ours when it fails: the file already there is never removed
    try:
        with handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temporary, path)
        except OSError as error:
            if error.errno in _LINK_UNSUPPORTED:
                raise LinkUnsupported(error.errno, error.strerror) from error
            raise
    finally:
        temporary.unlink(missing_ok=True)
