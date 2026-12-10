"""Questions for the owner: each CONFLICT line of the request, and the decision that answers it when one is recorded.

A question is ANSWERED when a decision of the same record names its identifier; the decision text is shown under the
question. Otherwise it stays open. The record does not say who decided: a decision is written by the owner or the
oracle, and the brief shows the text, not the author.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.conflict_line import ConflictLine
from nwexpress.domain.length_floors import LengthFloors


if TYPE_CHECKING:
    from nwcore.domain.documents.document_inputs import DocumentInputs
    from nwcore.mode import Mode
    from nwexpress.domain.field import Field


class OwnerQuestions:
    HEADING = "## Questions for the owner"
    ANSWERED = "ANSWERED"
    OPEN = "open"

    def __init__(self, schema: Mode, inputs: DocumentInputs) -> None:
        self._schema = schema
        self._journal = inputs.journal

    def lines(self) -> list[str]:
        conflict_lists = self._conflict_lists()
        if not conflict_lists:
            return []
        answers = self._answers(conflict_lists)
        lines = [self.HEADING, ""]
        asked = 0
        for step_id, field in conflict_lists:
            for text in self._journal.latest_value(step_id, field.name) or []:
                line = ConflictLine.parse(str(text), LengthFloors.NONE.conflict_text)
                if not line.is_conflict:
                    continue
                asked += 1
                answer = answers.get(line.identifier)
                lines += [
                    f"- {line.identifier}: {line.question}",
                    f"  - existing behaviour: {line.reason}",
                    f"  - status: {self.ANSWERED if answer is not None else self.OPEN}",
                ]
                if answer is not None:
                    lines.append(f"  - answer: {answer}")
        if asked == 0:
            lines.append("- none")
        lines.append("")
        return lines

    def _conflict_lists(self) -> list[tuple[str, Field]]:
        from nwcore.mode import FieldKind

        return [
            (step.id, field)
            for step in self._schema.steps
            for field in step.fields
            if field.kind is FieldKind.CONFLICTS
        ]

    def _answers(self, conflict_lists: list[tuple[str, Field]]) -> dict[str, str]:
        """The decision text that answers each question identifier; the first decision named for an identifier wins."""
        from nwcore.kinds.prefixed_item import PrefixedItem

        answers: dict[str, str] = {}
        for step_id, conflicts in conflict_lists:
            for step in self._schema.steps:
                for field in step.fields:
                    if field.decides != (step_id, conflicts.name):
                        continue
                    for text in self._journal.latest_value(step.id, field.name) or []:
                        decision = str(text)
                        identifier = PrefixedItem(decision).identifier
                        if identifier is None or identifier in answers:
                            continue
                        answers[identifier] = decision.split(":", 1)[-1].strip()
        return answers
