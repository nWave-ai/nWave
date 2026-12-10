"""Spec projections: a schema narrowed to named members, and a value projected onto such a schema.

A projection keeps the members it names, in the schema's own order, and drops every other member of the value.
"""

from __future__ import annotations

from dataclasses import replace

from nwcore.record.record import Record


def only(spec, names, **overrides):
    wanted = frozenset(names)
    return replace(
        spec,
        members=tuple(
            (name, overrides.get(name, child))
            for name, child in spec.members
            if name in wanted
        ),
        required=tuple(name for name in spec.required if name in wanted),
    )


def project(spec, value):
    if value is None:
        return None
    if spec.kind == "array":
        child = spec.members[0]
        kind = child.index.get("kind")
        return tuple(
            project(child, row)
            for row in value
            if kind is None or kind.kind != "enum" or row.get("kind") in kind.members
        )
    if spec.kind == "record":
        return Record(
            (
                *((("id", value["id"]),) if spec.identity and "id" in value else ()),
                *(
                    (name, project(child, value[name]))
                    for name, child in spec.members
                    if name in value
                ),
            )
        )
    return value
