"""The entry checks of the lane's public functions: each argument is checked by its exact type before any use.

A check reads the exact type of a value and of its elements, and the name of that type through type_name; it calls no
method of a value it refuses, nor of its metaclass, so a hostile value never runs its own code. A refused argument raises
ArgumentRefusedError inside the function. refused_by_value returns that refusal's value as the result of a function whose
normal result is a value; a function whose normal result is None lets the error propagate. Pure: no file, process, clock
or environment is read here.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterable
from typing import Any, NoReturn, ParamSpec, TypeVar, cast

from nwcore.domain.arguments.argument_refused import ArgumentRefused
from nwcore.domain.arguments.argument_refused_error import ArgumentRefusedError
from nwcore.domain.arguments.type_name import type_name
from nwcore.text.text_refusal import TextRefusal


P = ParamSpec("P")
R = TypeVar("R")
T = TypeVar("T")

EXACT_TEXT = "an exact str"


def refuse(function: str, parameter: str, rejected: str, expected: str) -> NoReturn:
    raise ArgumentRefusedError(ArgumentRefused(function, parameter, rejected, expected))


def _is_exact_text(item: object) -> bool:
    # Local import: nwcore.text.exact_text re-exports this module's helpers, so a top-level import would be a cycle.
    from nwcore.text.exact_text import ExactText

    return type(ExactText.admit(item)) is ExactText


def exact_text(value: object, function: str, parameter: str) -> str:
    # Local import: see _is_exact_text.
    from nwcore.text.exact_text import ExactText

    admitted = ExactText.admit(value)
    if type(admitted) is TextRefusal:
        refuse(function, parameter, admitted.type_name, EXACT_TEXT)
    return cast("ExactText", admitted).value


def exact(value: object, kind: type[T], function: str, parameter: str) -> T:
    if type(value) is kind:
        return cast("T", value)
    refuse(function, parameter, type_name(value), f"a {kind.__name__}")


def optional_exact(
    value: object, kind: type[T], function: str, parameter: str
) -> T | None:
    if value is None or type(value) is kind:
        return cast("T | None", value)
    refuse(function, parameter, type_name(value), f"None or a {kind.__name__}")


def items_of(  # noqa: PLR0913, PLR0917 - the container, its refusal words and the item rule are six fixed fields
    value: object,
    container: type,
    function: str,
    parameter: str,
    expected: str,
    accepts: Callable[[object], bool],
) -> tuple[Any, ...]:
    """The items of an exact container, each accepted by its exact type; the container and every item are checked
    before the result is returned."""
    words = f"a {container.__name__} of {expected}"
    if type(value) is not container:
        refuse(function, parameter, type_name(value), words)
    items = tuple(cast("Iterable[object]", value))
    for item in items:
        if not accepts(item):
            refuse(function, parameter, type_name(item), words)
    return items


def exact_texts(
    value: object, container: type, function: str, parameter: str
) -> tuple[str, ...]:
    return cast(
        "tuple[str, ...]",
        items_of(value, container, function, parameter, EXACT_TEXT, _is_exact_text),
    )


def iterable_texts(value: object, function: str, parameter: str) -> tuple[str, ...]:
    """The exact texts of an iterable that is not itself text: a str or bytes value is refused, not iterated."""
    # Local import: see _is_exact_text.
    from nwcore.text.exact_text import is_str_or_bytes

    expected = "an iterable of exact str"
    if is_str_or_bytes(value) or not isinstance(value, Iterable):
        refuse(function, parameter, type_name(value), expected)
    items = tuple(cast("Iterable[object]", value))
    for item in items:
        if not _is_exact_text(item):
            refuse(function, parameter, type_name(item), expected)
    return cast("tuple[str, ...]", items)


def exact_snapshot(value: object, function: str, parameter: str) -> dict[str, bytes]:
    """A dict whose keys are exact texts and whose values are exact bytes; the dict itself is returned unchanged."""
    expected = "a dict of exact str to bytes"
    if type(value) is not dict:
        refuse(function, parameter, type_name(value), expected)
    for key, content in cast("dict[object, object]", value).items():
        if not _is_exact_text(key):
            refuse(function, parameter, type_name(key), expected)
        if type(content) is not bytes:
            refuse(function, parameter, type_name(content), expected)
    return cast("dict[str, bytes]", value)


def refused_by_value(function: Callable[P, R]) -> Callable[P, R | ArgumentRefused]:
    """Returns the refusal a public function raises at its entry as the value of the call.

    Only for a function whose normal result is a value. A hostile argument is answered by a value and no call of a
    hostile method runs. Internal calls pass values the entry checks already admitted, so none receives a refusal.
    """

    @functools.wraps(function)
    def returns_refusal(*args: P.args, **kwargs: P.kwargs) -> R | ArgumentRefused:
        try:
            return function(*args, **kwargs)
        except ArgumentRefusedError as error:
            return error.refusal

    return returns_refusal
