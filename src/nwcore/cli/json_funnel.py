"""The one funnel for every JSON the entry point reads: a repeated key, a constant JSON does not have, a number past the parser's
limit, nesting too deep and a lone surrogate are each refused with the subject, the WHY of the read and the restore command.

The parser's own failures are ValueError and RecursionError; the hooks make a repeated key and NaN, Infinity or -Infinity into
ValueError. A value that parses but cannot be written as UTF-8 is refused after the parse."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from nwcore.cli.workspace_shape import restore_how
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from pathlib import Path


class ParseDefect(ValueError):
    """A JSON key given twice, or a constant JSON does not have: the parser reads both without complaint, the entry point does not."""


def no_repeated_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    document: dict[str, Any] = {}
    for key, value in pairs:
        if key in document:
            raise ParseDefect(f"the key '{key}' is given twice")
        document[key] = value
    return document


def no_constant(name: str) -> Any:
    raise ParseDefect(f"'{name}' is not a JSON value")


def parse_json(
    text: str, subject: str, why: str, rerun: str, path: Path
) -> Built[Any] | Refused:
    """The JSON value of a text, or the refusal that names subject, gives the WHY of the read, and restores the file."""
    try:
        value = json.loads(
            text, object_pairs_hook=no_repeated_keys, parse_constant=no_constant
        )
    except (ValueError, RecursionError) as error:
        return refuse(
            f"{subject} is not valid JSON: {_parse_reason(error)}",
            why,
            restore_how(path, rerun),
        )
    if not writable(value):
        return refuse(
            f"{subject} holds text that is not valid Unicode (a lone surrogate)",
            why,
            restore_how(path, rerun),
        )
    return Built(value)


def _parse_reason(error: BaseException) -> str:
    if isinstance(error, json.JSONDecodeError):
        return error.msg
    if isinstance(error, RecursionError):
        return "the nesting is deeper than the parser reads"
    if isinstance(error, ParseDefect):
        return str(error)
    if "integer string conversion" in str(error):
        return "a number has more digits than the parser reads"
    return "the parser cannot read the text"


def writable(value: object) -> bool:
    """Every string of the parsed value, keys included, encodes as UTF-8. Iterative, so the depth of the value does not matter."""
    pending: list[object] = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            try:
                item.encode("utf-8")
            except UnicodeEncodeError:
                return False
        elif isinstance(item, dict):
            pending.extend(item.keys())
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
    return True
