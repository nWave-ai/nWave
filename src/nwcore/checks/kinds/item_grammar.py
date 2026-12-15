"""The item_grammar check kind: an item table declared as ordered steps decides one item text.

An item grammar is a name, the steps that read and check the text in order, and the names of the values the decision
carries. The steps are the four laws: a part checks one named value, a variant switches on a word, an escape recognises a
marked form, and a transform rewrites a value. An item is accepted when an accept step ends the run; its decision carries
the declared record. Any refusal is a Finding with the grammar's name as subject and the refusing check's detail code;
no refusal sentence is built here.

A grammar is validated when it is built, recursively through escapes and variants, so decide_item never runs a step it
does not know. A direct construction with an invalid step raises ValueError, because a grammar built by hand that way is
a programming error.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.diagnostic_subject import diagnostic_subject
from nwcore.checks.kinds.grammar_escape import GrammarEscape
from nwcore.checks.kinds.grammar_part import GrammarPart, run_program
from nwcore.checks.kinds.grammar_transform import GrammarTransform
from nwcore.checks.kinds.grammar_variant import GrammarVariant
from nwcore.checks.kinds.total_entry import total_entry


STEP_TYPES = (GrammarPart, GrammarVariant, GrammarEscape, GrammarTransform)


@dataclass(frozen=True)
class ItemGrammar:
    name: str
    steps: tuple
    record: tuple[str, ...]

    def __post_init__(self) -> None:
        refused = _refusal(self.name, self.steps, self.record)
        if refused is not None:
            raise ValueError(":".join((refused.subject, refused.details)))

    @classmethod
    @total_entry("item_grammar", "ItemGrammar.build")
    def build(
        cls, name: object, steps: object, record: object
    ) -> ItemGrammar | Finding:
        refused = _refusal(name, steps, record)
        if refused is not None:
            return refused
        return cls(name, steps, record)


@total_entry("item_grammar", "decide_item")
def decide_item(grammar: ItemGrammar, text: str) -> Decision | Finding:
    if type(grammar) is not ItemGrammar:
        return Finding("item_grammar", "grammar", "not-grammar")
    if type(text) is not str:
        return Finding("item_grammar", "text", "not-text")
    outcome = run_program(grammar.steps, {"text": text})
    if isinstance(outcome, Finding):
        return outcome
    state, accepted = outcome.value
    if not accepted:
        return Finding("item_grammar", grammar.name, "no-accept")
    return Decision(tuple((name, state.get(name)) for name in grammar.record))


def _refusal(name: object, steps: object, record: object) -> Finding | None:
    if type(name) is not str or not name:
        return Finding("item_grammar", diagnostic_subject(name), "name")
    refused = _steps_refusal(steps)
    if refused is not None:
        return refused
    if type(record) is not tuple or not all(
        type(item) is str and item for item in record
    ):
        return Finding("item_grammar", diagnostic_subject(record), "record")
    return None


def _steps_refusal(steps: object) -> Finding | None:
    if type(steps) is not tuple:
        return Finding("item_grammar", diagnostic_subject(steps), "steps")
    for step in steps:
        if type(step) not in STEP_TYPES:
            return Finding("item_grammar", diagnostic_subject(step), "step")
        nested = _nested_refusal(step)
        if nested is not None:
            return nested
    return None


def _nested_refusal(step: object) -> Finding | None:
    if type(step) is GrammarEscape:
        return _steps_refusal(step.program)
    if type(step) is GrammarVariant:
        for _word, program in step.words:
            refused = _steps_refusal(program)
            if refused is not None:
                return refused
    return None
