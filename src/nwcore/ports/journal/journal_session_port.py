"""The journal session port: reads and appends of one journal while the caller holds its lock.

read returns the records and the digest of the exact bytes they were parsed from. append adds one record only when the journal
still has that digest, as the contract of the journal io and the disk store state.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from nwcore.domain.journal.journal import Journal
    from nwcore.domain.journal.record import Record


class JournalSessionPort(Protocol):
    def read(self) -> tuple[Journal, str]: ...

    def snapshot(self) -> Journal: ...

    def append(self, record: Record, digest: str) -> None: ...
