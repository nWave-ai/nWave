"""One grammar variant: a switch on the word a named value holds, each word running its own steps.

A variant reads one named text value, finds the word it equals among its declared words and runs that word's steps over
the state. A word whose steps end the run with an accept step ends the item; any other word lets the outer grammar go on.
A missing value refuses under the detail with the suffix /missing; a value that is none of the words refuses under the
variant's detail, and the refusal shows the value through the diagnostic-subject helper.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.diagnostic_subject import diagnostic_subject
from nwcore.checks.kinds.grammar_part import is_law_step, run_program
from nwcore.checks.kinds.total_entry import total_entry


if TYPE_CHECKING:
    from nwcore.checks.kinds.decision import Decision


@dataclass(frozen=True)
class GrammarVariant:
    field: str
    words: tuple[tuple[str, tuple], ...]
    detail: str

    def __post_init__(self) -> None:
        refused = _refusal(self.field, self.words, self.detail)
        if refused is not None:
            raise ValueError(":".join((refused.subject, refused.details)))

    @classmethod
    @total_entry("item_grammar", "GrammarVariant.build")
    def build(
        cls, field: object, words: object, detail: object
    ) -> GrammarVariant | Finding:
        refused = _refusal(field, words, detail)
        if refused is not None:
            return refused
        return cls(field, words, detail)

    def run(self, state: dict) -> Decision | Finding:
        return decide_variant(self, state)


@total_entry("item_grammar", "decide_variant")
def decide_variant(variant: GrammarVariant, state: dict) -> Decision | Finding:
    if type(variant) is not GrammarVariant:
        return Finding("item_grammar", "variant", "not-variant")
    if type(state) is not dict:
        return Finding("item_grammar", "state", "not-state")
    value = state.get(variant.field)
    if value is None:
        return Finding("item_grammar", variant.field, variant.detail + "/missing")
    if type(value) is not str:
        return Finding("item_grammar", variant.field, "not-text")
    for word, program in variant.words:
        if word == value:
            return run_program(program, state)
    return Finding("item_grammar", diagnostic_subject(value), variant.detail)


def _refusal(field: object, words: object, detail: object) -> Finding | None:
    if type(field) is not str or not field:
        return Finding("item_grammar", diagnostic_subject(field), "field")
    if type(detail) is not str or not detail:
        return Finding("item_grammar", diagnostic_subject(detail), "detail")
    if type(words) is not tuple or not words:
        return Finding("item_grammar", diagnostic_subject(words), "words")
    for pair in words:
        if type(pair) is not tuple or len(pair) != 2:
            return Finding("item_grammar", diagnostic_subject(pair), "words")
        word, program = pair
        if type(word) is not str or not word:
            return Finding("item_grammar", diagnostic_subject(word), "words")
        if type(program) is not tuple or not all(is_law_step(step) for step in program):
            return Finding("item_grammar", diagnostic_subject(program), "program")
    return None
