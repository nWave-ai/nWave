"""A promise whose sentence has an open CONFLICT is not recorded until a decision for that sentence is given."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from nwcore.kinds.prefixed_item import PrefixedItem
from nwexpress.domain.conflict_line import ConflictLine
from nwexpress.domain.fault import Fault
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.sentence_coverage import SentenceCoverage


if TYPE_CHECKING:
    from nwexpress.domain.field import Field

_SEPARATOR = re.compile(r":|=>")


class ConflictDecisions:
    def __init__(
        self,
        field: Field,
        conflict_lines: list[str],
        sentence_map: list[str],
        decisions: list[str],
        minimum: int,
    ) -> None:
        self._field = field
        self._conflict_lines = conflict_lines
        self._sentence_map = sentence_map
        self._decisions = decisions
        self._minimum = minimum

    def check(self) -> None:
        open_ids = self._open_ids()
        decided = self._decided_ids()
        missing = [identifier for identifier in open_ids if identifier not in decided]
        if not missing:
            return
        raise self._field.refuse(
            RefusalId.CHECK_FAILED,
            f"the oracle would record promises whose sentence has an open CONFLICT: {', '.join(missing)}; "
            f"give each a decisions item that opens with its sentence id, then its decision",
            missing=tuple(missing),
            fault=Fault.COVERAGE,
        )

    def _open_ids(self) -> list[str]:
        promises = {
            identifier: item.partition("=>")[2].strip()
            for item in self._sentence_map
            if (identifier := PrefixedItem(item).identifier) is not None
        }
        open_ids: list[str] = []
        for text in self._conflict_lines:
            line = ConflictLine.parse(text, self._minimum)
            if line.is_conflict and self._names_promise(promises.get(line.identifier)):
                open_ids.append(line.identifier)
        return open_ids

    @staticmethod
    def _names_promise(body: str | None) -> bool:
        return bool(body) and not body.startswith(SentenceCoverage.NOT_TESTABLE)

    def _decided_ids(self) -> set[str]:
        """The sentence ids a decision settles: an item that names the id, gives decision text after its separator, and is at least the floor long."""
        decided: set[str] = set()
        for item in self._decisions:
            identifier = PrefixedItem(item).identifier
            separator = _SEPARATOR.search(item)
            if identifier is None or separator is None:
                continue
            decision = item[separator.end() :].strip()
            if decision and len(item.strip()) >= self._minimum:
                decided.add(identifier)
        return decided
