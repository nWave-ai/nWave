"""The append-only journal store. Each transaction holds the lock for its whole duration.

Without a JournalIO the lock is the one disk lock of nwcore.adapters.file_lock.FileLock, taken here, and the reads and appends go
to the disk: this is the path nwexpress uses. With one, the lock, the reads and the appends all go through the io the caller
passes. A default lock that cannot be opened or taken raises OSError, as it always did; the one lock adapter reports it as
FileAccessFailed, which is translated here so the journal's error type does not change.
"""

from __future__ import annotations

from contextlib import ExitStack, contextmanager
from typing import TYPE_CHECKING

from nwcore.adapters.file_lock import FileLock
from nwcore.adapters.journal.disk_journal_session import DiskJournalSession
from nwcore.application.journal.journal_session import JournalSession
from nwcore.ports.file_access_failed import FileAccessFailed
from nwcore.ports.lock_release_failed import LockReleaseFailed


if TYPE_CHECKING:
    from collections.abc import Iterator

    from nwcore.domain.journal.journal import Journal
    from nwcore.domain.journal.journal_files import JournalFiles
    from nwcore.ports.journal.journal_io import JournalIO
    from nwcore.ports.journal.journal_session_port import JournalSessionPort


class JsonlJournal:
    def __init__(self, files: JournalFiles, io: JournalIO | None = None) -> None:
        self._files = files
        self._io = io

    @contextmanager
    def exclusive(self) -> Iterator[JournalSessionPort]:
        with self._held(exclusive=True):
            yield self._session()

    def snapshot(self) -> Journal:
        with self._held(exclusive=False):
            return self._session().snapshot()

    def _session(self) -> JournalSessionPort:
        if self._io is None:
            return DiskJournalSession(self._files.journal)
        return JournalSession(self._files.journal, self._io)

    @contextmanager
    def _held(self, *, exclusive: bool) -> Iterator[None]:
        if self._io is not None:
            held = self._io.lock.exclusive if exclusive else self._io.lock.shared
            with held(str(self._files.lock)):
                yield
            return
        disk = FileLock().exclusive if exclusive else FileLock().shared
        try:
            with ExitStack() as stack:
                try:
                    stack.enter_context(disk(str(self._files.lock)))
                except FileAccessFailed as failure:
                    raise _operating_system_error(failure) from None
                yield
        except LockReleaseFailed as failure:
            raise _operating_system_error(failure) from None


def _operating_system_error(failure: FileAccessFailed) -> BaseException:
    """The error the operating system raised, which the lock adapter kept as the cause; the failure itself when it kept none.

    Only the lock's acquire and release are translated: a FileAccessFailed raised by the work inside the block passes through
    unchanged. A LockReleaseFailed raised inside the block would be translated too; the block takes no other lock, so none is raised.
    """
    cause = failure.__cause__
    return cause if isinstance(cause, OSError) else failure
