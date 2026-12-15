"""One grammar escape: a marked form recognised before the shape check, whose marker is removed once.

An escape reads one named value. It applies when the value is text starting with its marker, or, with a count, when the
value is a tuple of that count whose element at the index starts with the marker. An applicable escape hands the text
after the marker, once, to its own steps under the output name, and returns their outcome: an accept ends the item.
A value the escape does not apply to leaves the state as it was, and the outer grammar goes on.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.diagnostic_subject import diagnostic_subject
from nwcore.checks.kinds.grammar_part import is_law_step, run_program
from nwcore.checks.kinds.total_entry import total_entry


@dataclass(frozen=True)
class GrammarEscape:
    field: str
    marker: str
    out: str
    program: tuple
    index: int | None
    count: int | None

    def __post_init__(self) -> None:
        refused = _refusal(
            self.field, self.marker, self.out, self.program, self.index, self.count
        )
        if refused is not None:
            raise ValueError(":".join((refused.subject, refused.details)))

    @classmethod
    @total_entry("item_grammar", "GrammarEscape.build")
    def build(  # noqa: PLR0913, PLR0917 - the escape declares six fixed fields
        cls,
        field: object,
        marker: object,
        out: object,
        program: object,
        index: object,
        count: object,
    ) -> GrammarEscape | Finding:
        refused = _refusal(field, marker, out, program, index, count)
        if refused is not None:
            return refused
        return cls(field, marker, out, program, index, count)

    def run(self, state: dict) -> Decision | Finding:
        return decide_escape(self, state)


@total_entry("item_grammar", "decide_escape")
def decide_escape(escape: GrammarEscape, state: dict) -> Decision | Finding:
    if type(escape) is not GrammarEscape:
        return Finding("item_grammar", "escape", "not-escape")
    if type(state) is not dict:
        return Finding("item_grammar", "state", "not-state")
    text = _marked_text(escape, state.get(escape.field))
    if text is None or not text.startswith(escape.marker):
        return Decision((state, False))
    remainder = text[len(escape.marker) :]
    return run_program(escape.program, {**state, escape.out: remainder})


def _marked_text(escape: GrammarEscape, value: object) -> str | None:
    if escape.count is None:
        return value if type(value) is str else None
    if type(value) is not tuple or len(value) != escape.count:
        return None
    element = value[escape.index]
    return element if type(element) is str else None


def _refusal(  # noqa: PLR0913, PLR0917 - the same six fixed fields as the constructor
    field: object,
    marker: object,
    out: object,
    program: object,
    index: object,
    count: object,
) -> Finding | None:
    if type(field) is not str or not field:
        return Finding("item_grammar", diagnostic_subject(field), "field")
    if type(marker) is not str or not marker:
        return Finding("item_grammar", diagnostic_subject(marker), "marker")
    if type(out) is not str or not out:
        return Finding("item_grammar", diagnostic_subject(out), "out")
    if type(program) is not tuple or not all(is_law_step(step) for step in program):
        return Finding("item_grammar", diagnostic_subject(program), "program")
    if count is None:
        return (
            None
            if index is None
            else Finding("item_grammar", diagnostic_subject(index), "index")
        )
    if type(count) is not int or count < 1:
        return Finding("item_grammar", diagnostic_subject(count), "count")
    if type(index) is not int or not 0 <= index < count:
        return Finding("item_grammar", diagnostic_subject(index), "index")
    return None
