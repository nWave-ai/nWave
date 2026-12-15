"""The journal strategy of the state store: each admitted record is appended to the journal as one record of the store's step,
and the state is folded from the records of that step.

apply appends under the journal's exclusive session, after reading the journal and its digest, so a record is written only
on the journal it was decided on. read takes the journal's shared snapshot. Records of other steps are not read here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Generic, TypeVar

from nwcore.domain.journal.record import Record


if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from typing import Any

    from nwcore.ports.journal.journal_store_port import JournalStorePort


S = TypeVar("S")
R = TypeVar("R")


class JournalStateStore(Generic[S, R]):
    def __init__(  # noqa: PLR0913 - each value is one declared part of the store: the journal, the step its records carry, the empty state, the fold, the two record codecs and the clock
        self,
        journal: JournalStorePort,
        *,
        step: str,
        empty: S,
        fold: Callable[[S, R], S],
        decode_record: Callable[[dict[str, Any]], R],
        encode_record: Callable[[R], dict[str, Any]],
        clock: Callable[[], str],
    ) -> None:
        self._journal = journal
        self._step = step
        self._empty = empty
        self._fold = fold
        self._decode_record = decode_record
        self._encode_record = encode_record
        self._clock = clock

    def read(self) -> S:
        return self._state_of(self._journal.snapshot().records)

    def apply(self, record: R) -> S:
        with self._journal.exclusive() as session:
            journal, digest = session.read()
            state = self._fold(self._state_of(journal.records), record)
            session.append(self._record_of(journal.records, record), digest)
        return state

    def _state_of(self, records: Iterable[Record]) -> S:
        state = self._empty
        for entry in records:
            if entry.step == self._step:
                state = self._fold(state, self._decode_record(entry.values))
        return state

    def _record_of(self, records: tuple[Record, ...], admitted: R) -> Record:
        revisions = sum(1 for entry in records if entry.step == self._step)
        return Record(
            seq=len(records) + 1,
            step=self._step,
            revision=revisions + 1,
            recorded_at=self._clock(),
            values=self._encode_record(admitted),
        )
