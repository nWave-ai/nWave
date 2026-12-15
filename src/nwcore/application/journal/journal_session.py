"""Reads and appends records through a JournalIO, while the caller holds the journal lock.

read() returns the journal's records and the digest of the exact bytes they were parsed from, so the engine decides on one read.
The read goes through the io's read; append goes through its append with the digest, and the io's writer checks the digest under
the lock (see JournalIO). A read that cannot be done, or content that is not records, raises JournalUnreadable.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.journal.journal import Journal
from nwcore.domain.journal.journal_digest import digest_of
from nwcore.domain.journal.journal_records import parse_records
from nwcore.domain.journal.journal_unreadable import JournalUnreadable
from nwcore.domain.journal.malformed_journal import MalformedJournal
from nwcore.domain.journal.record_line import record_line
from nwcore.ports.file_access_failed import FileAccessFailed
from nwcore.ports.file_content import FileContent
from nwcore.ports.path_kind import PathKind


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.journal.record import Record
    from nwcore.ports.journal.journal_io import JournalIO


class JournalSession:
    def __init__(self, path: Path, io: JournalIO) -> None:
        self._path = path
        self._io = io

    def read(self) -> tuple[Journal, str]:
        """The journal's records and the digest of the bytes they were parsed from."""
        content = self._content_through() or b""
        return _records_of(content, str(self._path)), digest_of(content)

    def snapshot(self) -> Journal:
        return self.read()[0]

    def append(self, record: Record, digest: str) -> None:
        self._io.append(str(self._path), record_line(record), digest)

    def _content_through(self) -> bytes | None:
        """The bytes of the journal read through the io, or None when the io's kind says the journal is absent or a link to
        nothing (then nothing is read). A journal the kind says is present must be read; a read that fails is JournalUnreadable."""
        path = str(self._path)
        try:
            kind = self._io.kind(path)
        except FileAccessFailed as error:
            raise JournalUnreadable(
                path, f"it cannot be observed ({error.reason})"
            ) from None
        if kind in (PathKind.ABSENT, PathKind.LINK):
            return None
        read = self._io.read(path)
        if isinstance(read, FileContent):
            return read.data
        raise JournalUnreadable(path, read.reason)


def _records_of(content: bytes, path: str) -> Journal:
    parsed = parse_records(content)
    if isinstance(parsed, MalformedJournal):
        raise JournalUnreadable(
            path, f"its content is not records (line {parsed.line}: {parsed.reason})"
        )
    return Journal(parsed.value)
