"""The journal store port: a shared snapshot or an exclusive session of one journal, held for the length of a with-block."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from contextlib import AbstractContextManager

    from nwcore.domain.journal.journal import Journal
    from nwcore.ports.journal.journal_session_port import JournalSessionPort


class JournalStorePort(Protocol):
    def exclusive(self) -> AbstractContextManager[JournalSessionPort]: ...

    def snapshot(self) -> Journal: ...
