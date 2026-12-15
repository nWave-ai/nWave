"""The HOW line of a refused record, and the labelled example of a refusal whose repair needs content the tool cannot know.

A refusal whose fault has a mechanical repair (wrong flag form, duplicate scalar, unknown field, absent path with another
path still given, a shell line in a command field) yields a command that runs verbatim. Content the tool cannot know (a
missing text, a bad choice, a failing command, an uncovered id, a GIVEN or THEN that is not concrete, a message line
that is not in its form) is marked with <placeholders>; inventing it would be a fabricated value. Such a refusal also
prints one labelled example of the accepted form in its WHY. The example is text for the executor to read and is never
a value of the printed command.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.admission.submission import Submission
from nwcore.kinds.command_line import CommandLine
from nwcore.mode import FieldKind
from nwexpress.application.how_line import HowLine
from nwexpress.domain.fault import Fault
from nwexpress.domain.field import Field
from nwexpress.domain.length_floors import LengthFloors
from nwexpress.domain.refusal import Refusal


if TYPE_CHECKING:
    from nwcore.mode import StepSpec


class RecordHow:
    REPAIRED_ITEM_FAULTS = (Fault.NOT_CONCRETE, Fault.NOT_IN_FORM)

    def __init__(
        self, how: HowLine, workspace: Path, root: Path, floors: LengthFloors
    ) -> None:
        self._how = how
        self._workspace = workspace
        self._root = root
        self._floors = floors

    def for_refusal(
        self, step: StepSpec, submission: Submission, refusal: Refusal
    ) -> str:
        args = [
            "record",
            step.id,
            *self._how.run_args(),
        ]
        for field in map(Field.of, step.fields):
            if field.kind.is_multi:
                args += self._item_args(field, submission, refusal)
            else:
                args += self._scalar_args(field, submission, refusal)
        return self._how.command(*args)

    def example_for(
        self, step: StepSpec, submission: Submission, refusal: Refusal
    ) -> str | None:
        """The one labelled example a refusal prints in its WHY, or None when its repair needs no example."""
        spec = None if refusal.field is None else step.field(refusal.field)
        if spec is None:
            return None
        field = Field.of(spec)
        if refusal.fault in self.REPAIRED_ITEM_FAULTS:
            return field.worked_example()
        return None

    def _scalar_args(
        self, field: Field, submission: Submission, refusal: Refusal
    ) -> list[str]:
        raw = submission.scalar(field.name)
        if field.name == refusal.field:
            if refusal.fault is Fault.WRONG_FORM:
                raw = submission.items_of(field.name)[0]
                if field.kind is FieldKind.COMMAND and raw is not None:
                    raw = self._one_invocation(raw)
            elif refusal.fault is Fault.SHELL_OPERATOR and raw is not None:
                raw = CommandLine.first_invocation(raw)
            elif refusal.fault not in (Fault.DUPLICATE, Fault.AS_WRITTEN):
                return [f"--{field.name}", field.placeholder()]
        if raw is None:
            return [f"--{field.name}", field.placeholder()] if field.required else []
        return [f"--{field.name}", raw]

    def _item_args(
        self, field: Field, submission: Submission, refusal: Refusal
    ) -> list[str]:
        failing = field.name == refusal.field
        if failing and refusal.fault is Fault.WRONG_FORM:
            values = submission.scalars_of(field.name)
        else:
            values = submission.items_of(field.name)
        if failing:
            values = self._refused_items(field, values, refusal)
        minimum = field.min_items if field.required else 0
        values += [field.placeholder()] * max(0, minimum - len(values))
        args: list[str] = []
        for value in values:
            args += ["--item", f"{field.name}={value}"]
        return args

    def _refused_items(
        self, field: Field, values: list[str], refusal: Refusal
    ) -> list[str]:
        if refusal.fault in self.REPAIRED_ITEM_FAULTS:
            return [
                field.repaired_item(value, self._floors.scenario_data)
                if value in refusal.rejected
                else value
                for value in values
            ]
        kept = [value for value in values if value not in refusal.rejected]
        return kept + [field.template_for(identifier) for identifier in refusal.missing]

    @staticmethod
    def _one_invocation(raw: str) -> str | None:
        """The value as written when no shell operator stands outside quotes, else the words before the first operator."""
        try:
            CommandLine.parse(raw)
        except ValueError:
            return CommandLine.first_invocation(raw)
        return raw
