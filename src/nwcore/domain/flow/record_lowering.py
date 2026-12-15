"""Lowers a checked [[record]] declaration to the frozen schema Spec it names. Total on a declaration the reader accepted.

A 'record' node is the Spec of the declared record it names, looked up through spec_of, so a record shared by two members is one
Spec value. The reader has already refused every dangling and cyclic reference, so the lookup always finds a record.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nwcore.domain.schema.spec import Spec
from nwcore.domain.schema.spec_builders import array, enum, mapping, table


SpecOf = Callable[[str], Spec]


def lower_root(entry: dict[str, Any], spec_of: SpecOf) -> Spec:
    kind = entry["kind"]
    if kind == "record":
        members = tuple(
            (name, lower_node(node, spec_of)) for name, node in entry["members"].items()
        )
        return Spec(
            "record",
            members,
            tuple(entry.get("required", ())),
            entry.get("identity", ""),
            exclusive=tuple(entry.get("exclusive", ())),
        )
    if kind == "enum":
        return enum(*entry["values"])
    if kind == "array":
        return array(
            lower_node(entry["item"], spec_of), minimum=entry.get("minimum", 0)
        )
    return table(
        lower_node(entry["item"], spec_of),
        key=entry["key"],
        total=entry.get("total", False),
    )


def lower_node(node: dict[str, Any], spec_of: SpecOf) -> Spec:
    kind = node["kind"]
    if kind == "text":
        return Spec("text")
    if kind == "enum":
        return enum(*node["values"])
    if kind == "array":
        return array(lower_node(node["item"], spec_of), minimum=node.get("minimum", 0))
    if kind == "table":
        return table(
            lower_node(node["item"], spec_of),
            key=node["key"],
            total=node.get("total", False),
        )
    if kind == "map":
        return mapping(lower_node(node["value"], spec_of))
    return spec_of(node["of"])
