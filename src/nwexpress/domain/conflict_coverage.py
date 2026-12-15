"""Every request sentence has one conflict line; a malformed or unknown line is refused with the rest.

The conflict line grammar stays here (ConflictLine); the nwcore conflict-lines kind decides the coverage; this module holds
the words of the refusal.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.checks.kinds.conflict_lines import ConflictSpec, decide_conflict_lines
from nwexpress.domain.conflict_line import ConflictLine
from nwexpress.domain.fault import Fault
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from nwexpress.domain.field import Field
    from nwexpress.domain.request_sentences import RequestSentences


class ConflictCoverage:
    def __init__(
        self,
        field: Field,
        sentences: RequestSentences,
        items: list[str],
        minimum: int,
    ) -> None:
        self._field = field
        self._sentences = sentences
        self._items = items
        self._minimum = minimum

    def check(self) -> None:
        parsed = [self._parse(item) for item in self._items]
        spec = ConflictSpec(self._sentences.identifiers())
        refused, rejected, uncovered = decide_conflict_lines(
            spec, tuple(identifier for identifier, _error in parsed)
        ).value
        if refused:
            raise self._field.refuse(
                RefusalId.CHECK_FAILED,
                self._what(parsed, rejected, uncovered),
                rejected=tuple(self._items[position] for position, _code in rejected),
                missing=tuple(uncovered),
                fault=Fault.COVERAGE,
            )

    def _parse(self, item: str) -> tuple[str | None, str]:
        try:
            return ConflictLine.parse(item, self._minimum).identifier, ""
        except ValueError as error:
            return None, str(error)

    def _what(self, parsed: list, rejected: tuple, uncovered: tuple) -> str:
        invalid = "the conflict lines are invalid: " + "; ".join(
            (
                f"'{self._items[position]}': {parsed[position][1]}"
                if code == "malformed"
                else f"'{self._items[position]}' does not open with a sentence id of the request"
            )
            for position, code in rejected
        )
        lacking = "request sentences lack a conflict line: " + "; ".join(
            f"{sentence.identifier} '{sentence.text}'"
            for sentence in (
                self._sentences.find(identifier) for identifier in uncovered
            )
        )
        return " | ".join(
            text
            for text in (invalid if rejected else "", lacking if uncovered else "")
            if text
        )
