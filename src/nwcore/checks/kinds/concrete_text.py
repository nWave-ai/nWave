"""The concrete-text kind: whether a text is long enough and holds a digit, a quote or a literal word, so it names data.

The minimum length, the quote characters and the literal words are the spec's arguments: the kind holds none of them. A text
shorter than the minimum is not concrete whatever it holds. Otherwise one of three marks makes it concrete: a digit (the
regular expression for a digit, any match), a quote character as written, or a literal word as a whole word, the case of the
text ignored. The decision is a boolean; a refused spec or text is a Finding.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.scan import ScanSpec, decide_scan
from nwcore.checks.kinds.total_entry import total_entry


_DIGIT = r"\d"


@dataclass(frozen=True)
class ConcreteSpec:
    min_chars: int
    quotes: tuple
    literals: tuple


def _has_digit(text: str) -> bool:
    return not isinstance(
        decide_scan(ScanSpec.build((_DIGIT,), "pattern", "any"), text), Finding
    )


def _has_literal(text: str, literals: tuple) -> bool:
    literal = decide_scan(ScanSpec.build(literals, "folded_word", "found"), text)
    return isinstance(literal, Decision) and bool(literal.value)


@total_entry("concrete_text", "decide_concrete")
def decide_concrete(spec: object, text: object) -> Decision[bool] | Finding:
    if type(spec) is not ConcreteSpec or type(spec.min_chars) is not int:
        return Finding("concrete_text", "spec", "not a concrete spec")
    if type(spec.quotes) is not tuple or type(spec.literals) is not tuple:
        return Finding("concrete_text", "spec", "not a tuple of text")
    if type(text) is not str:
        return Finding("concrete_text", "text", "not text")
    if len(text) < spec.min_chars:
        return Decision(False)
    if any(quote in text for quote in spec.quotes):
        return Decision(True)
    return Decision(_has_digit(text) or _has_literal(text, spec.literals))
