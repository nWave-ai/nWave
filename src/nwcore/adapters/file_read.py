"""Read one file's bytes, decode bytes as UTF-8, and read a file through the read-file port.

The byte read is the operating system's: a missing file and any other unreadable file are two different failures, each
named by the path and the operating system's text. The caller supplies the values those failures become, so this module
names no failure word of its own. The port read takes the port itself, so no entry point type enters this module.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, TypeVar

from nwcore.result.outcome import Built


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.ports.file_content import FileContent
    from nwcore.ports.file_unavailable import FileUnavailable
    from nwcore.ports.read_file_port import ReadFilePort


Missing = TypeVar("Missing")
Unreadable = TypeVar("Unreadable")
Undecodable = TypeVar("Undecodable")


def read_bytes(
    path: str | Path,
    missing: Callable[[str, str], Missing],
    unreadable: Callable[[str, str], Unreadable],
) -> bytes | Missing | Unreadable:
    try:
        return Path(path).read_bytes()
    except FileNotFoundError as error:
        return missing(str(path), str(error))
    except OSError as error:
        return unreadable(str(path), str(error))


def decode_utf8(
    raw: bytes,
    path: str,
    undecodable: Callable[[str, str], Undecodable],
) -> Built[str] | Undecodable:
    try:
        return Built(raw.decode("utf-8"))
    except UnicodeDecodeError as error:
        return undecodable(path, str(error))


def read_content(port: ReadFilePort, path: Path) -> FileContent | FileUnavailable:
    return port.read(str(path))


def reason_of(unavailable: FileUnavailable, path: Path) -> str:
    """The operating system's reason, with the path the port put in front of it removed."""
    prefix = f"{path}: "
    reason = unavailable.reason
    return reason[len(prefix) :] if reason.startswith(prefix) else reason
