"""One grammar part: a check of one named value of an item, decided in order by an item grammar.

A part reads one named value of the item state, checks it under its check name and writes the values the check produces
under the names it declares. The checks are the laws the parsers use: splitting on a separator, counting and emptiness,
a fixed pattern with its groups, keyed options and clauses, minimum lengths, suffixes, integers, equal or same values,
the presence or absence of an option, a refusal, and the accept step that ends a grammar.

A refusal is a Finding whose details is the part's detail code and whose subject is the diagnostic text of the value it
refused. The words of the refusal stay with the caller. The options check reports its three defects under the detail
with the suffixes /lead, /duplicate and /empty. A partition or an item with an empty detail never refuses on its own.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.diagnostic_subject import diagnostic_subject
from nwcore.checks.kinds.total_entry import total_entry


LAW_PACKAGE = __package__
ARITY = {
    "accept": (0, 0),
    "clause": (1, 1),
    "count": (0, 0),
    "ends_with": (0, 0),
    "equal": (0, 0),
    "integer": (0, 1),
    "item": (0, 1),
    "forbid": (0, 0),
    "keyed": (0, 1),
    "match": (0, 2),
    "minimum": (0, 0),
    "nonempty": (0, 0),
    "option": (1, 1),
    "options": (1, 1),
    "partition": (2, 2),
    "refuse": (0, 0),
    "require": (0, 0),
    "same": (0, 0),
    "split": (1, 1),
    "value": (1, 1),
}
REFUSING = frozenset(
    (
        "clause",
        "count",
        "ends_with",
        "equal",
        "forbid",
        "integer",
        "keyed",
        "match",
        "minimum",
        "nonempty",
        "options",
        "refuse",
        "require",
        "same",
    )
)
OPTIONAL_DETAIL = frozenset(("item", "partition"))
ACCEPTED = object()


def is_law_step(step: object) -> bool:
    """Whether the object is one of the four law steps, decided by its class's module: no attribute of the object is read."""
    module = type(step).__module__
    return module.rpartition(".")[0] == LAW_PACKAGE and callable(
        getattr(type(step), "run", None)
    )


@dataclass(frozen=True)
class GrammarPart:
    check: str
    field: str | None
    out: tuple[str, ...]
    argument: object
    detail: str

    def __post_init__(self) -> None:
        refused = _refusal(self.check, self.field, self.out, self.argument, self.detail)
        if refused is not None:
            raise ValueError(":".join((refused.subject, refused.details)))

    @classmethod
    @total_entry("item_grammar", "GrammarPart.build")
    def build(
        cls, check: object, field: object, out: object, argument: object, detail: object
    ) -> GrammarPart | Finding:
        refused = _refusal(check, field, out, argument, detail)
        if refused is not None:
            return refused
        return cls(check, field, out, argument, detail)

    def run(self, state: dict) -> Decision | Finding:
        return decide_part(self, state)


@total_entry("item_grammar", "decide_part")
def decide_part(part: GrammarPart, state: dict) -> Decision | Finding:
    if type(part) is not GrammarPart:
        return Finding("item_grammar", "part", "not-part")
    if type(state) is not dict:
        return Finding("item_grammar", "state", "not-state")
    outcome = _CHECKS[part.check](part, state)
    if isinstance(outcome, Finding):
        return outcome
    if outcome is ACCEPTED:
        return Decision((state, True))
    return Decision((outcome, False))


@total_entry("item_grammar", "run_program")
def run_program(program: object, state: object) -> Decision | Finding:
    """Run the steps in order over the state; the value is the state and whether an accept step ended the run."""
    if type(program) is not tuple or not all(is_law_step(step) for step in program):
        return Finding("item_grammar", "program", "not-program")
    if type(state) is not dict:
        return Finding("item_grammar", "state", "not-state")
    current = state
    for step in program:
        outcome = step.run(current)
        if isinstance(outcome, Finding):
            return outcome
        current, done = outcome.value
        if done:
            return Decision((current, True))
    return Decision((current, False))


def _refuse(value: object, detail: str) -> Finding:
    return Finding("item_grammar", diagnostic_subject(value), detail)


def _fetch(part: GrammarPart, state: dict, kinds: tuple[type, ...]) -> object:
    value = state.get(part.field)
    if type(value) in kinds:
        return value
    return Finding("item_grammar", str(part.field), "state")


def _with(state: dict, names: tuple[str, ...], values: tuple[object, ...]) -> dict:
    return {**state, **dict(zip(names, values, strict=False))}


def _split(part: GrammarPart, state: dict) -> dict | Finding:
    text = _fetch(part, state, (str,))
    if isinstance(text, Finding):
        return text
    pieces = tuple(piece.strip() for piece in text.split(part.argument))
    return _with(state, part.out, (pieces,))


def _item(part: GrammarPart, state: dict) -> dict | Finding:
    parts = _fetch(part, state, (tuple,))
    if isinstance(parts, Finding):
        return parts
    if part.argument >= len(parts):
        return _refuse(part.argument, part.detail or "item-missing")
    return _with(state, part.out, (parts[part.argument],))


def _count(part: GrammarPart, state: dict) -> dict | Finding:
    parts = _fetch(part, state, (tuple,))
    if isinstance(parts, Finding):
        return parts
    mode, number = part.argument
    size = len(parts)
    if (mode == "exact" and size != number) or (mode == "least" and size < number):
        return _refuse(size, part.detail)
    return state


def _nonempty(part: GrammarPart, state: dict) -> dict | Finding:
    parts = _fetch(part, state, (tuple,))
    if isinstance(parts, Finding):
        return parts
    if not all(parts):
        return _refuse(parts, part.detail)
    return state


def _partition(part: GrammarPart, state: dict) -> dict | Finding:
    text = _fetch(part, state, (str,))
    if isinstance(text, Finding):
        return text
    head, separator, rest = text.partition(part.argument)
    if not separator and part.detail:
        return _refuse(text, part.detail)
    return _with(state, part.out, (head, rest))


def _match(part: GrammarPart, state: dict) -> dict | Finding:
    text = _fetch(part, state, (str,))
    if isinstance(text, Finding):
        return text
    found = re.fullmatch(part.argument, text)
    if found is None:
        return _refuse(text, part.detail)
    return _with(state, part.out, found.groups()[: len(part.out)])


def _keyed(part: GrammarPart, state: dict) -> dict | Finding:
    text = _fetch(part, state, (str,))
    if isinstance(text, Finding):
        return text
    key, must_have_value = part.argument
    name, separator, raw = text.partition("=")
    if name.strip() != key or not separator or (must_have_value and not raw.strip()):
        return _refuse(text, part.detail)
    return _with(state, part.out, (raw.strip(),))


def _clause(part: GrammarPart, state: dict) -> dict | Finding:
    text = _fetch(part, state, (str,))
    if isinstance(text, Finding):
        return text
    head, _separator, content = text.partition(" ")
    if head != part.argument or not content.strip():
        return _refuse(text, part.detail)
    return _with(state, part.out, (content.strip(),))


def _options(part: GrammarPart, state: dict) -> dict | Finding:
    text = _fetch(part, state, (str,))
    if isinstance(text, Finding):
        return text
    lead, keys = part.argument
    if not text.startswith(lead + "="):
        return _refuse(text, part.detail + "/lead")
    pattern = re.compile("," + "(" + "|".join(re.escape(key) for key in keys) + ")=")
    heads = [(lead, 0, len(lead) + 1)] + [
        (found.group(1), found.start(), found.end()) for found in pattern.finditer(text)
    ]
    options: dict[str, str] = {}
    for index, (key, _start, end) in enumerate(heads):
        if key in options:
            return _refuse(key, part.detail + "/duplicate")
        stop = heads[index + 1][1] if index + 1 < len(heads) else len(text)
        options[key] = text[end:stop]
    for key, value in options.items():
        if key != lead and value == "":
            return _refuse(key, part.detail + "/empty")
    return _with(state, part.out, (options,))


def _option(part: GrammarPart, state: dict) -> dict | Finding:
    options = _fetch(part, state, (dict,))
    if isinstance(options, Finding):
        return options
    return _with(state, part.out, (options.get(part.argument),))


def _require(part: GrammarPart, state: dict) -> dict | Finding:
    options = _fetch(part, state, (dict,))
    if isinstance(options, Finding):
        return options
    if part.argument not in options:
        return _refuse(part.argument, part.detail)
    return state


def _forbid(part: GrammarPart, state: dict) -> dict | Finding:
    options = _fetch(part, state, (dict,))
    if isinstance(options, Finding):
        return options
    if part.argument in options:
        return _refuse(part.argument, part.detail)
    return state


def _minimum(part: GrammarPart, state: dict) -> dict | Finding:
    text = _fetch(part, state, (str,))
    if isinstance(text, Finding):
        return text
    if len(text) < part.argument:
        return _refuse(len(text), part.detail)
    return state


def _ends_with(part: GrammarPart, state: dict) -> dict | Finding:
    text = _fetch(part, state, (str,))
    if isinstance(text, Finding):
        return text
    if not text.endswith(part.argument):
        return _refuse(text, part.detail)
    return state


def _integer(part: GrammarPart, state: dict) -> dict | Finding:
    text = _fetch(part, state, (str,))
    if isinstance(text, Finding):
        return text
    try:
        number = int(text)
    except ValueError:
        return _refuse(text, part.detail)
    return _with(state, part.out, (number,))


def _equal(part: GrammarPart, state: dict) -> dict | Finding:
    text = _fetch(part, state, (str,))
    if isinstance(text, Finding):
        return text
    if text != part.argument:
        return _refuse(text, part.detail)
    return state


def _same(part: GrammarPart, state: dict) -> dict | Finding:
    text = _fetch(part, state, (str,))
    if isinstance(text, Finding):
        return text
    other = state.get(part.argument)
    if type(other) is not str or other != text:
        return _refuse(text, part.detail)
    return state


def _value(part: GrammarPart, state: dict) -> dict:
    return _with(state, part.out, (part.argument,))


def _refused_word(part: GrammarPart, state: dict) -> Finding:
    return _refuse(state.get(part.field), part.detail)


def _accept(part: GrammarPart, state: dict) -> object:
    return ACCEPTED


_CHECKS = {
    "accept": _accept,
    "clause": _clause,
    "count": _count,
    "ends_with": _ends_with,
    "equal": _equal,
    "forbid": _forbid,
    "integer": _integer,
    "item": _item,
    "keyed": _keyed,
    "match": _match,
    "minimum": _minimum,
    "nonempty": _nonempty,
    "option": _option,
    "options": _options,
    "partition": _partition,
    "refuse": _refused_word,
    "require": _require,
    "same": _same,
    "split": _split,
    "value": _value,
}


def _refusal(
    check: object, field: object, out: object, argument: object, detail: object
) -> Finding | None:
    if type(check) is not str or check not in ARITY:
        return _refuse(check, "check")
    if check in ("accept", "value"):
        if field is not None and type(field) is not str:
            return _refuse(field, "field")
    elif type(field) is not str or not field:
        return _refuse(field, "field")
    if type(out) is not tuple or not all(type(name) is str and name for name in out):
        return _refuse(out, "out")
    low, high = ARITY[check]
    if not low <= len(out) <= high:
        return _refuse(out, "out")
    if type(detail) is not str:
        return _refuse(detail, "detail")
    if check in REFUSING and not detail:
        return _refuse(detail, "detail")
    return _argument_refusal(check, argument, out)


def _argument_refusal(
    check: str, argument: object, out: tuple[str, ...]
) -> Finding | None:
    if check in ("accept", "nonempty", "refuse", "integer"):
        return None if argument is None else _refuse(argument, "argument")
    if check == "value":
        return (
            None
            if argument is None or type(argument) is str
            else _refuse(argument, "argument")
        )
    if check in {"item", "minimum"}:
        ok = type(argument) is int and argument >= 0
        return None if ok else _refuse(argument, "argument")
    if check == "count":
        ok = (
            type(argument) is tuple
            and len(argument) == 2
            and argument[0] in ("exact", "least")
        )
        ok = ok and type(argument[1]) is int and argument[1] >= 0
        return None if ok else _refuse(argument, "argument")
    if check == "keyed":
        ok = type(argument) is tuple and len(argument) == 2 and type(argument[0]) is str
        ok = ok and type(argument[1]) is bool
        return None if ok else _refuse(argument, "argument")
    if check == "options":
        ok = type(argument) is tuple and len(argument) == 2 and type(argument[0]) is str
        ok = (
            ok
            and type(argument[1]) is tuple
            and all(type(key) is str for key in argument[1])
        )
        return None if ok else _refuse(argument, "argument")
    if check == "match":
        return _pattern_refusal(argument, out)
    if check in (
        "equal",
        "same",
        "split",
        "partition",
        "clause",
        "option",
        "require",
        "forbid",
        "ends_with",
    ):
        if type(argument) is not str:
            return _refuse(argument, "argument")
        if check not in ("equal", "ends_with") and not argument:
            return _refuse(argument, "argument")
    return None


def _pattern_refusal(argument: object, out: tuple[str, ...]) -> Finding | None:
    if type(argument) is not str:
        return _refuse(argument, "argument")
    try:
        groups = re.compile(argument).groups
    except (re.error, RecursionError, OverflowError):
        return _refuse(argument, "argument")
    return None if len(out) <= groups else _refuse(argument, "out")
