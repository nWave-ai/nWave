"""Fills a template's declared placeholders, each value once; refuses every defect of the template in one pass.

A value is data: it is appended to the text as it is and is never scanned for placeholders again.
A refusal names every undeclared placeholder, every declared placeholder that is unused or has no value,
and every malformed delimiter, each once, whatever order they appear in. Each defect's origin is its kind
and its name, "<kind>:<name>", so a caller can tell the defects apart without reading the words.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.result.checks import checked
from nwcore.result.defect import Defect


if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping

    from nwcore.binding.syntax import Syntax
    from nwcore.binding.template import Template
    from nwcore.result.outcome import Built, Refused


@dataclass(frozen=True)
class Dual:
    """A value with a text form and a list form: a placeholder takes the list form only when it names a list filter."""

    text: str
    items: tuple[str, ...] = ()


Value = str | tuple[str, ...] | Dual | None
CSV = "csv"
BULLETS = "bullets"
_SEPARATORS = {CSV: ", ", BULLETS: "\n"}
_HOLE = re.compile(r"\s*([A-Za-z_]\w*)\s*(?:\|\s*([A-Za-z_]\w*)\s*)?")
_SINGLE = re.compile(r"\{\{|\}\}|\{([^{}]*)\}|[{}]")


def bind(
    template: Template, declared: Iterable[str], values: Mapping[str, Value]
) -> Built[str] | Refused:
    """The bound text, or every defect that refuses the template. A missing value is None."""
    names = frozenset(declared)
    texts: list[str] = []
    defects: list[Defect] = []
    used: set[str] = set()
    for piece in _pieces(template):
        if piece[0] == "text":
            texts.append(piece[1])
        elif piece[0] == "bad":
            defects.append(_malformed(template, piece[1]))
        else:
            _, name, filter_name = piece
            if name not in names:
                defects.append(_undeclared(template, name))
                continue
            used.add(name)
            if values.get(name) is None:
                continue
            text, defect = _render(template, name, filter_name, values[name])
            if defect is None:
                texts.append(text)
            else:
                defects.append(defect)
    defects.extend(_unused(template, name) for name in sorted(names - used))
    defects.extend(
        _unvalued(template, name) for name in sorted(names) if values.get(name) is None
    )
    return checked("".join(texts), defects)


def _pieces(template: Template) -> Iterator[tuple[str, ...]]:
    """The literal text, the placeholders and the malformed delimiters of a template, in order."""
    if template.syntax.escapes:
        yield from _single_pieces(template.text)
    elif template.syntax.lenient:
        yield from _lenient_pieces(template.text, template.syntax)
    else:
        yield from _delimited_pieces(template.text, template.syntax)


def _lenient_pieces(text: str, syntax: Syntax) -> Iterator[tuple[str, ...]]:
    """Only a well-formed placeholder with a declared filter is a hole; any other text stays literal."""
    filters = "|".join(re.escape(name) for name in syntax.filters)
    tail = f"(?:\\|({filters}))?" if filters else ""
    pattern = re.compile(
        re.escape(syntax.opening)
        + r"([A-Za-z_][A-Za-z0-9_]*)"
        + tail
        + re.escape(syntax.closing)
    )
    position = 0
    for match in pattern.finditer(text):
        if match.start() > position:
            yield ("text", text[position : match.start()])
        yield ("hole", match.group(1), match.group(2))
        position = match.end()
    if position < len(text):
        yield ("text", text[position:])


def _single_pieces(text: str) -> Iterator[tuple[str, ...]]:
    position = 0
    for match in _SINGLE.finditer(text):
        if match.start() > position:
            yield ("text", text[position : match.start()])
        token = match.group(0)
        if token == "{{":
            yield ("text", "{")
        elif token == "}}":
            yield ("text", "}")
        elif match.group(1) is not None:
            yield _hole(token, match.group(1))
        else:
            yield ("bad", token)
        position = match.end()
    if position < len(text):
        yield ("text", text[position:])


def _delimited_pieces(text: str, syntax: Syntax) -> Iterator[tuple[str, ...]]:
    pattern = re.compile(
        re.escape(syntax.opening) + r"(.*?)" + re.escape(syntax.closing), re.DOTALL
    )
    position = 0
    for match in pattern.finditer(text):
        yield from _literal(text[position : match.start()], syntax)
        yield _hole(match.group(0), match.group(1))
        position = match.end()
    yield from _literal(text[position:], syntax)


def _literal(text: str, syntax: Syntax) -> Iterator[tuple[str, ...]]:
    for delimiter in (syntax.closing, syntax.opening):
        if delimiter in text:
            yield ("bad", delimiter)
    yield ("text", text)


def _hole(token: str, inner: str) -> tuple[str, ...]:
    found = _HOLE.fullmatch(inner)
    if found is None:
        return ("bad", token)
    return ("hole", found.group(1), found.group(2))


def _render(
    template: Template,
    name: str,
    filter_name: str | None,
    value: str | tuple[str, ...] | Dual,
) -> tuple[str, Defect | None]:
    if filter_name is not None and filter_name not in template.syntax.filters:
        return "", _unknown_filter(template, name, filter_name)
    if isinstance(value, Dual):
        value = value.items if filter_name in _SEPARATORS else value.text
    absent = template.syntax.absent
    if isinstance(value, tuple):
        if filter_name not in _SEPARATORS:
            return "", _unfiltered_list(template, name)
        if not value and absent is not None:
            return absent, None
        return _SEPARATORS[filter_name].join(value), None
    if filter_name in _SEPARATORS:
        return "", _text_with_list_filter(template, name, filter_name)
    if value == "" and absent is not None:
        return absent, None
    return value, None


def _defect(origin: str, what: str, why: str, how: str) -> Defect:
    return Defect(what, why, how, origin=origin)


def _malformed(template: Template, raw: str) -> Defect:
    return _defect(
        f"malformed:{raw}",
        f"template '{template.name}' holds the malformed text '{raw}'",
        "a delimiter without its partner, or a placeholder that is not one declared name with an optional "
        "filter, would be printed as text",
        f"fix '{raw}' in template '{template.name}': write each placeholder as one declared name, and "
        "escape literal braces the way the template's syntax says",
    )


def _undeclared(template: Template, name: str) -> Defect:
    return _defect(
        f"undeclared:{name}",
        f"placeholder '{name}' is undeclared in template '{template.name}'",
        "only the placeholders the template declares can be filled, and an undeclared name has no value to insert",
        f"declare '{name}' for template '{template.name}' or remove it from the template",
    )


def _unvalued(template: Template, name: str) -> Defect:
    return _defect(
        f"unvalued:{name}",
        f"placeholder '{name}' is declared but has no value in template '{template.name}'",
        "every declared placeholder is filled from a value the caller passes before the template is bound",
        f"pass a value for '{name}' or remove it from template '{template.name}'",
    )


def _unused(template: Template, name: str) -> Defect:
    return _defect(
        f"unused:{name}",
        f"placeholder '{name}' is declared but unused in template '{template.name}'",
        "a declared placeholder the template never writes is a promise the template does not keep",
        f"write '{name}' in template '{template.name}' or remove it from the declared names",
    )


def _unknown_filter(template: Template, name: str, filter_name: str) -> Defect:
    allowed = ", ".join(template.syntax.filters) or "none"
    return _defect(
        f"unknown-filter:{name}",
        f"filter '{filter_name}' on '{name}' is unknown in template '{template.name}'",
        f"the filters this template may name are: {allowed}",
        f"remove the filter from '{name}' in template '{template.name}'",
    )


def _unfiltered_list(template: Template, name: str) -> Defect:
    return _defect(
        f"unfiltered-list:{name}",
        f"'{name}' is a list and template '{template.name}' names no filter for it",
        "a list has no single text form, so its placeholder must name the filter that turns it into text",
        f"name a filter the syntax allows for '{name}' in template '{template.name}', for example {CSV}",
    )


def _text_with_list_filter(template: Template, name: str, filter_name: str) -> Defect:
    return _defect(
        f"text-filter:{name}",
        f"filter '{filter_name}' applies to a list, and '{name}' in template '{template.name}' is text",
        f"{filter_name} turns a list of items into text, and text has no items",
        f"remove the filter from '{name}' in template '{template.name}'",
    )
