"""One grammar transform: a total function of a text value, written to an output name.

The operations are strip (the text without its surrounding whitespace), lower (the text folded to lower case) and
after_last (the text after the last occurrence of its separator, or the whole text when the separator is absent). A
transform never refuses a text; a value that is not text is refused as not-text. Its output is the input of the next step.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.diagnostic_subject import diagnostic_subject
from nwcore.checks.kinds.total_entry import total_entry


@dataclass(frozen=True)
class GrammarTransform:
    OPERATIONS: ClassVar[tuple[str, ...]] = ("strip", "lower", "after_last")

    field: str
    operation: str
    out: str
    argument: str | None

    def __post_init__(self) -> None:
        refused = _refusal(self.field, self.operation, self.out, self.argument)
        if refused is not None:
            raise ValueError(":".join((refused.subject, refused.details)))

    @classmethod
    @total_entry("item_grammar", "GrammarTransform.build")
    def build(
        cls, field: object, operation: object, out: object, argument: object
    ) -> GrammarTransform | Finding:
        refused = _refusal(field, operation, out, argument)
        if refused is not None:
            return refused
        return cls(field, operation, out, argument)

    def run(self, state: dict) -> Decision | Finding:
        return decide_transform(self, state)


@total_entry("item_grammar", "decide_transform")
def decide_transform(transform: GrammarTransform, state: dict) -> Decision | Finding:
    if type(transform) is not GrammarTransform:
        return Finding("item_grammar", "transform", "not-transform")
    if type(state) is not dict:
        return Finding("item_grammar", "state", "not-state")
    value = state.get(transform.field)
    if type(value) is not str:
        return Finding("item_grammar", transform.field, "not-text")
    applied = _apply(transform.operation, transform.argument, value)
    return Decision(({**state, transform.out: applied}, False))


def _apply(operation: str, argument: str | None, value: str) -> str:
    if operation == "strip":
        return value.strip()
    if operation == "lower":
        return value.lower()
    return value.rsplit(argument, 1)[-1]


def _refusal(
    field: object, operation: object, out: object, argument: object
) -> Finding | None:
    if type(field) is not str or not field:
        return Finding("item_grammar", diagnostic_subject(field), "field")
    if type(out) is not str or not out:
        return Finding("item_grammar", diagnostic_subject(out), "out")
    if type(operation) is not str or operation not in GrammarTransform.OPERATIONS:
        return Finding("item_grammar", diagnostic_subject(operation), "operation")
    if operation == "after_last":
        if type(argument) is not str or not argument:
            return Finding("item_grammar", diagnostic_subject(argument), "argument")
    elif argument is not None:
        return Finding("item_grammar", diagnostic_subject(argument), "argument")
    return None
