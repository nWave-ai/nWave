"""The view a record reads: the size and the interactive flag it is decided with, and the pause answers and the review log
that the caller reads while the journal lock is held. The reopened step names are declared by the caller: they come from
the review log, which only the caller can read."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.domain.journal.journal import Journal
    from nwcore.handoff.pause_answer import PauseAnswer
    from nwcore.mode import Size


class RecordView(Protocol):
    @property
    def size(self) -> Size | None: ...

    @property
    def interactive(self) -> bool: ...

    def answers(self) -> Iterable[PauseAnswer]: ...

    def review(self) -> object: ...

    def reopened(self, after: Journal, log: object) -> frozenset[str]: ...
