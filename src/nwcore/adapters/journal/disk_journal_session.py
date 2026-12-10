"""Reads and appends the journal file on disk, while the caller holds the lock the store takes.

A missing journal reads as empty. A read the operating system refuses, or content that is not records, is
JournalUnreadable. An append reads the journal's bytes under the same lock and refuses with JournalChanged, before it
writes anything, when their digest is not the digest the record was decided on. It also refuses a journal whose last byte
is not LF, before it writes anything.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from nwcore.domain.journal.journal import Journal
from nwcore.domain.journal.journal_changed import JournalChanged
from nwcore.domain.journal.journal_digest import digest_of, short
from nwcore.domain.journal.journal_records import parse_records
from nwcore.domain.journal.journal_unreadable import JournalUnreadable
from nwcore.domain.journal.journal_without_final_newline import (
    JournalWithoutFinalNewline,
)
from nwcore.domain.journal.lacks_final_newline import lacks_final_newline
from nwcore.domain.journal.malformed_journal import MalformedJournal
from nwcore.domain.journal.record_line import record_line
from nwcore.ports.file_access_failed import os_reason


if TYPE_CHECKING:
    from pathlib import Path
    from typing import BinaryIO

    from nwcore.domain.journal.record import Record


class DiskJournalSession:
    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> tuple[Journal, str]:
        """The journal's records and the digest of the bytes they were parsed from."""
        content = self._bytes()
        return _journal_of(content, self._path), digest_of(content)

    def snapshot(self) -> Journal:
        return self.read()[0]

    def append(self, record: Record, digest: str) -> None:
        found = digest_of(self._bytes())
        if found != digest:
            raise JournalChanged(str(self._path), short(digest), short(found))
        with self._path.open("a+b") as handle:
            if _ends_without_newline(handle):
                raise JournalWithoutFinalNewline(self._path)
            handle.write(record_line(record))
            handle.flush()
            os.fsync(handle.fileno())

    def _bytes(self) -> bytes:
        """The journal's bytes; an absent journal is empty. A read the operating system refuses is JournalUnreadable."""
        try:
            return self._path.read_bytes() if self._path.exists() else b""
        except OSError as error:
            raise JournalUnreadable(
                str(self._path), f"it cannot be read ({os_reason(error)})"
            ) from None


def _journal_of(content: bytes, path: Path) -> Journal:
    parsed = parse_records(content)
    if isinstance(parsed, MalformedJournal):
        raise JournalUnreadable(
            str(path),
            f"its content is not records (line {parsed.line}: {parsed.reason})",
        )
    return Journal(parsed.value)


def _ends_without_newline(handle: BinaryIO) -> bool:
    """True when the file holds bytes and its last byte is not a newline. It reads through the handle that appends."""
    handle.seek(0, os.SEEK_END)
    if handle.tell() == 0:
        return False
    handle.seek(-1, os.SEEK_END)
    return lacks_final_newline(handle.read(1))
