"""Reads a command catalog document into a Catalog value. Pure: the decoded document and the placeholder bindings are passed in.

A document holds named [argument] tables {flag, meaning}, named [refusal] arrays [name, condition] and named [group]
arrays of items. An item is "@NAME" (a named argument, refusal or group, spliced in order), an inline argument table, or
an inline refusal array. [[command]] and [[examination]] arrays give the records in file order. ${NAME} in a meaning or a
help text is replaced by the binding NAME. Every malformed part is returned as a refusal, never raised. The host names
its program and catalog file through CatalogLabels; the refusals print those names.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from nwcore.domain.command_catalog.argument import Argument
from nwcore.domain.command_catalog.catalog import Catalog
from nwcore.domain.command_catalog.command import Command
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from nwcore.domain.command_catalog.catalog_labels import CatalogLabels


_SECTIONS = ("argument", "refusal", "group")
_RECORDS = ("command", "examination")
# An array is a list read from TOML or a tuple of the frozen grammar data; both are read the same way.
_ARRAY = (list, tuple)


def read_catalog(
    document: Mapping, labels: CatalogLabels, bindings: Mapping[str, str]
) -> Built[Catalog] | Refused:
    def fill(text: str) -> str:
        for key, value in bindings.items():
            text = text.replace("${" + key + "}", value)
        return text

    tables = _section_tables(document, labels, fill)
    if isinstance(tables, Refused):
        return tables
    arguments, refusals, groups = tables

    def expand_item(item) -> Built[tuple] | Refused:
        if isinstance(item, str):
            return expand_reference(item)
        if isinstance(item, Mapping):
            argument = _argument(item, labels, fill)
            return (
                argument if isinstance(argument, Refused) else Built((argument.value,))
            )
        if isinstance(item, _ARRAY):
            pair = _refusal(item, labels)
            return pair if isinstance(pair, Refused) else Built((pair.value,))
        return _malformed(
            labels,
            "a catalog item",
            repr(item),
            "an @NAME, an argument table or a refusal array",
        )

    def expand_reference(
        item: str, trail: tuple[str, ...] = ()
    ) -> Built[tuple] | Refused:
        if not item.startswith("@"):
            return _malformed(
                labels, "a catalog reference", item, "a reference is written @NAME"
            )
        name = item[1:]
        if name in trail:
            return refuse(
                f"InconsistentFacts: catalog group {name} refers to itself",
                f"the group chain {' -> '.join((*trail, name))} never ends",
                f"remove the self reference from the group {name} in {labels.file_name}",
            )
        if name in arguments:
            return Built((arguments[name],))
        if name in refusals:
            return Built((refusals[name],))
        if name in groups:
            return expand_items(groups[name], (*trail, name))
        return refuse(
            f"InconsistentFacts: unknown catalog name {name}",
            "a reference names no argument, refusal or group of the catalog",
            f"declare {name} in an [argument], [refusal] or [group] table of {labels.file_name}, or fix the reference",
        )

    def expand_items(items, trail: tuple[str, ...] = ()) -> Built[tuple] | Refused:
        flat: list = []
        for item in items:
            part = (
                expand_reference(item, trail)
                if isinstance(item, str)
                else expand_item(item)
            )
            if isinstance(part, Refused):
                return part
            flat.extend(part.value)
        return Built(tuple(flat))

    def command(record) -> Built[Command] | Refused:
        if not isinstance(record, Mapping):
            return _malformed(
                labels,
                "a catalog command record",
                repr(record),
                "a command record is a table",
            )
        verb = _text(record, labels, "verb")
        action = _optional_text(record, labels, "action")
        synopsis = _text(record, labels, "help")
        example = _text(record, labels, "example")
        earlier = _text_list(record, labels, "earlier_examples", required=False)
        reads = _text_list(record, labels, "reads", required=False)
        listed = _items(record, labels, "arguments")
        refusal_items = _items(record, labels, "refusals")
        for part in (
            verb,
            action,
            synopsis,
            example,
            earlier,
            reads,
            listed,
            refusal_items,
        ):
            if isinstance(part, Refused):
                return part
        arguments_built = expand_items(listed.value)
        refusals_built = expand_items(refusal_items.value)
        for part in (arguments_built, refusals_built):
            if isinstance(part, Refused):
                return part
        if not all(isinstance(item, Argument) for item in arguments_built.value):
            return _malformed(
                labels,
                "a command argument",
                verb.value,
                "every item of arguments is an argument",
            )
        if not all(isinstance(item, tuple) for item in refusals_built.value):
            return _malformed(
                labels,
                "a command refusal",
                verb.value,
                "every item of refusals is a [name, condition] pair",
            )
        return Built(
            Command(
                program=labels.program,
                verb=verb.value,
                action=action.value,
                synopsis=fill(synopsis.value),
                arguments=arguments_built.value,
                refusals=refusals_built.value,
                example=example.value,
                earlier_examples=earlier.value,
                reads=reads.value,
            )
        )

    records: dict[str, list[Command]] = {name: [] for name in _RECORDS}
    for table in _RECORDS:
        listed = document.get(table, [])
        if not isinstance(listed, _ARRAY):
            return _malformed(
                labels,
                f"the [[{table}]] table",
                repr(listed),
                f"[[{table}]] is an array of tables",
            )
        for raw in listed:
            built = command(raw)
            if isinstance(built, Refused):
                return built
            records[table].append(built.value)

    group_values: dict[str, tuple] = {}
    for name in groups:
        built = expand_items(groups[name], (name,))
        if isinstance(built, Refused):
            return built
        group_values[name] = built.value

    return Built(
        Catalog(
            arguments=arguments,
            refusals=refusals,
            groups=group_values,
            commands=tuple(records["command"]),
            examinations=tuple(records["examination"]),
        )
    )


def _section_tables(document: Mapping, labels: CatalogLabels, fill):
    names: dict[str, str] = {}
    for section in _SECTIONS:
        table = document.get(section, {})
        if not isinstance(table, Mapping):
            return _malformed(
                labels,
                f"the [{section}] table",
                repr(table),
                f"[{section}] holds named entries",
            )
        for name in table:
            if name in names:
                return refuse(
                    f"InconsistentFacts: catalog name {name} is declared twice",
                    f"[{names[name]}] and [{section}] both declare {name}, so references cannot be resolved",
                    f"keep one declaration of {name} in {labels.file_name}",
                )
            names[name] = section
    arguments = {
        name: _argument(raw, labels, fill)
        for name, raw in document.get("argument", {}).items()
    }
    refusals = {
        name: _refusal(raw, labels) for name, raw in document.get("refusal", {}).items()
    }
    for mapping in (arguments, refusals):
        for _name, built in mapping.items():
            if isinstance(built, Refused):
                return built
    for name, items in document.get("group", {}).items():
        if not isinstance(items, _ARRAY):
            return _malformed(
                labels,
                f"the [group] {name}",
                repr(items),
                "a group is an array of items",
            )
    return (
        {name: built.value for name, built in arguments.items()},
        {name: built.value for name, built in refusals.items()},
        dict(document.get("group", {})),
    )


def _argument(raw, labels: CatalogLabels, fill) -> Argument | Refused:
    if not isinstance(raw, Mapping):
        return _malformed(
            labels,
            "a named argument",
            repr(raw),
            "an argument is a table with flag and meaning",
        )
    flag = _text(raw, labels, "flag")
    meaning = _text(raw, labels, "meaning")
    for part in (flag, meaning):
        if isinstance(part, Refused):
            return part
    return Built(Argument(flag=flag.value, meaning=fill(meaning.value)))


def _refusal(raw, labels: CatalogLabels) -> tuple | Refused:
    if not (
        isinstance(raw, _ARRAY)
        and len(raw) == 2
        and all(isinstance(text, str) for text in raw)
    ):
        return _malformed(
            labels,
            "a refusal",
            repr(raw),
            "a refusal is the array [name, condition] of two strings",
        )
    return Built((raw[0], raw[1]))


def _text(record: Mapping, labels: CatalogLabels, key: str) -> Built[str] | Refused:
    value = record.get(key)
    if isinstance(value, str):
        return Built(value)
    return _malformed(
        labels, f"the {key} of a catalog record", repr(value), f"{key} is a string"
    )


def _optional_text(
    record: Mapping, labels: CatalogLabels, key: str
) -> Built[str | None] | Refused:
    if key not in record:
        return Built(None)
    return _text(record, labels, key)


def _text_list(
    record: Mapping, labels: CatalogLabels, key: str, required: bool
) -> Built[tuple[str, ...]] | Refused:
    if key not in record:
        return (
            Built(())
            if not required
            else _malformed(
                labels, f"the {key}", "absent", f"{key} is an array of strings"
            )
        )
    value = record[key]
    if isinstance(value, _ARRAY) and all(isinstance(text, str) for text in value):
        return Built(tuple(value))
    return _malformed(
        labels,
        f"the {key} of a catalog record",
        repr(value),
        f"{key} is an array of strings",
    )


def _items(record: Mapping, labels: CatalogLabels, key: str) -> Built[list] | Refused:
    value = record.get(key)
    if isinstance(value, _ARRAY):
        return Built(value)
    return _malformed(
        labels, f"the {key} of a catalog record", repr(value), f"{key} is an array"
    )


def _malformed(labels: CatalogLabels, what: str, found: str, expected: str) -> Refused:
    return refuse(
        f"ConfigurationMalformed: {what} is malformed",
        f"the catalog holds {found} where {expected}",
        f"correct the entry in {labels.file_path} and run {labels.program} --help to check it",
    )
