"""The closed registry of standard functions: the only path from a name to a function.

A name outside the tuple is refused by lookup, and the refusal lists every registered name, so a numeric kind never
reaches a decide function with an unknown function.
"""

from __future__ import annotations

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.diagnostic_subject import diagnostic_subject
from nwcore.checks.kinds.total_entry import total_entry
from nwcore.checks.standard_functions.count import count
from nwcore.checks.standard_functions.count_equal import count_equal
from nwcore.checks.standard_functions.days_between import days_between
from nwcore.checks.standard_functions.length import length
from nwcore.checks.standard_functions.ratio import ratio
from nwcore.checks.standard_functions.round_digits import round_digits
from nwcore.checks.standard_functions.split_sentences import split_sentences
from nwcore.checks.standard_functions.standard_function import StandardFunction


_FUNCTIONS = (
    StandardFunction("length", ("text",), length),
    StandardFunction("count", ("text", "text"), count),
    StandardFunction("count_equal", ("text", "text"), count_equal),
    StandardFunction("ratio", ("int", "int"), ratio),
    StandardFunction("round_digits", ("number", "int"), round_digits),
    StandardFunction("split_sentences", ("text",), split_sentences),
    StandardFunction("days_between", ("text", "text"), days_between),
)


def registered_names() -> tuple[str, ...]:
    return tuple(function.name for function in _FUNCTIONS)


@total_entry("standard_function", "lookup")
def lookup(name: object) -> StandardFunction | Finding:
    for function in _FUNCTIONS:
        if type(name) is str and function.name == name:
            return function
    return Finding(
        "standard_function",
        diagnostic_subject(name),
        "not registered: " + ", ".join(registered_names()),
    )
