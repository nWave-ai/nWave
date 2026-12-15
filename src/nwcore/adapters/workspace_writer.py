"""The default workspace writer: the six operations of the workspace-write port, each confined to its root.

Every operating-system error is translated, never raised as OSError: a failure to read the journal for its digest, to open it,
to write, sync or close the line is JournalNotWritten; a failure of any other document operation is FileAccessFailed. A
journal line that started to be written and failed is removed again (the file is truncated to the length it had before the
append); when the removal fails too, the refusal says the journal may end with a partial line.

write hands one document to the engine document writer (marker, temporary file, rename). append adds one journal line only when
the journal file's bytes, read here under the journal lock the engine holds, have the digest the record was decided on (the
empty journal's digest for an absent or empty file). Otherwise it raises JournalChanged before any write. It also refuses a file
that does not end with a newline. write_plain and replace_plain write bytes as they are; replace_plain writes a temporary file
and renames it over the target, and a failure removes that temporary file when it can. create_folder and touch make a folder or
an empty file. A relative path that leaves the root, by '..', an absolute path or a symbolic link that points outside, is refused
with a ValueError naming the path before anything is written. Not confined: a race in which a link is changed between the check
and the write.
"""

from __future__ import annotations

import contextlib
import errno
import os
from pathlib import Path

from nwcore.adapters.documents.document_writer import DocumentWriter
from nwcore.domain.journal.journal_changed import JournalChanged
from nwcore.domain.journal.journal_digest import digest_of, short
from nwcore.domain.journal.journal_not_written import JournalNotWritten
from nwcore.domain.journal.journal_without_final_newline import (
    JournalWithoutFinalNewline,
)
from nwcore.domain.journal.lacks_final_newline import lacks_final_newline
from nwcore.ports.file_access_failed import FileAccessFailed, os_reason


class WorkspaceWriter:
    def write(self, root: str, relative: str, body: bytes) -> None:
        target = _confined(root, relative)
        try:
            DocumentWriter().write(Path(root), relative, body)
        except OSError as error:
            raise FileAccessFailed("write", str(target), os_reason(error)) from None

    def append(self, root: str, relative: str, body: bytes, digest: str) -> None:
        target = _confined(root, relative)
        try:
            current = target.read_bytes() if target.is_file() else b""
        except OSError as error:
            raise JournalNotWritten(
                str(target),
                f"its content cannot be read to check it ({os_reason(error)})",
            ) from None
        found = digest_of(current)
        if found != digest:
            raise JournalChanged(str(target), short(digest), short(found))
        if lacks_final_newline(current):
            raise JournalWithoutFinalNewline(target)
        _append_line(target, len(current), body)

    def write_plain(self, root: str, relative: str, body: bytes) -> None:
        target = _confined(root, relative)
        try:
            target.write_bytes(body)
        except OSError as error:
            raise FileAccessFailed("write", str(target), os_reason(error)) from None

    def replace_plain(self, root: str, relative: str, body: bytes) -> None:
        target = _confined(root, relative)
        temporary = target.with_name(f"{target.name}.tmp")
        try:
            temporary.write_bytes(body)
            temporary.replace(target)
        except OSError as error:
            _discard(temporary)
            raise FileAccessFailed("write", str(target), os_reason(error)) from None

    def create_folder(self, root: str, relative: str) -> None:
        target = _confined(root, relative)
        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise FileAccessFailed(
                "folder creation", str(target), os_reason(error)
            ) from None

    def touch(self, root: str, relative: str) -> None:
        target = _confined(root, relative)
        try:
            target.touch(exist_ok=True)
        except OSError as error:
            raise FileAccessFailed("write", str(target), os_reason(error)) from None


def _append_line(target: Path, length: int, body: bytes) -> None:
    """Append body to the file, which holds length bytes now. A failure that starts a write removes the partial line again."""
    try:
        descriptor = os.open(target, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    except OSError as error:
        raise JournalNotWritten(
            str(target), f"it cannot be opened for appending ({os_reason(error)})"
        ) from None
    try:
        _write_all(descriptor, body)
        os.fsync(descriptor)
    except OSError as error:
        note = _restore(descriptor, length)
        _close_quietly(descriptor)
        raise JournalNotWritten(
            str(target),
            f"the line cannot be written and synced ({os_reason(error)}){note}",
        ) from None
    try:
        os.close(descriptor)
    except OSError as error:
        raise JournalNotWritten(
            str(target),
            f"the line was synced but the journal cannot be closed ({os_reason(error)})",
        ) from None


def _write_all(descriptor: int, body: bytes) -> None:
    view = memoryview(body)
    while view:
        written = os.write(descriptor, view)
        if written == 0:
            raise OSError(errno.EIO, "no bytes were written")
        view = view[written:]


def _restore(descriptor: int, length: int) -> str:
    """Truncate the journal back to its length before the append; the words say whether that worked."""
    try:
        os.ftruncate(descriptor, length)
    except OSError as error:
        return (
            f"; the partial line could not be removed ({os_reason(error)}), "
            "so the journal may end with a partial line"
        )
    return "; the journal is restored to the length it had before the append"


def _close_quietly(descriptor: int) -> None:
    """Close after a failure already reported; a second failure to close adds nothing to the refusal that is raised."""
    with contextlib.suppress(OSError):
        os.close(descriptor)


def _discard(path: Path) -> None:
    """Remove a temporary file left by a failed write; the target was not touched, so a failure to remove it is not reported."""
    with contextlib.suppress(OSError):
        path.unlink()


def _confined(root: str, relative: str) -> Path:
    try:
        base = Path(root).resolve()
        target = (base / relative).resolve()
    except OSError as error:
        raise FileAccessFailed(
            "path resolution", str(Path(root) / relative), os_reason(error)
        ) from None
    if target == base or not target.is_relative_to(base):
        raise ValueError(
            f"WHAT: the document path '{relative}' resolves to {target}, outside the root {base}. WHY: a document "
            "is written only under its workspace root. HOW: give a relative path inside the root, without '..', "
            "an absolute path or a symbolic link that leaves the root."
        )
    return target
