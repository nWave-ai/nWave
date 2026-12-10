"""Printed fields: a schema value as Markdown, the same way for briefs and role projections.

The schema decides the shape. The wording a caller owns (identity order, specs that print a governed-slices line,
heading labels) comes in as a FieldWording, so this module names no record of its own.
"""

from __future__ import annotations

from collections.abc import Mapping

from nwcore.record.empty import EMPTY
from nwcore.text.escaping import escaped
from nwcore.text.fence import fenced
from nwcore.text.inline_code import inline


def render_field(  # noqa: PLR0913 - wording, spec, value, facts and level are the caller's declared inputs
    wording, spec, value, facts, level=3, *, compact=False
):
    """Print a value whose text slots name facts; the facts map each identity to its authored text."""
    return _render_field(
        wording,
        lambda identity: fenced(facts[identity], language="" if compact else "text"),
        spec,
        value,
        level,
        compact,
    )


def render_resolved_field(wording, spec, value, level=3, *, compact=False):
    """Print a projected schema value whose TEXT slots already hold authored text."""
    return _render_field(
        wording,
        lambda text: fenced(text, language="" if compact else "text"),
        spec,
        value,
        level,
        compact,
    )


def render_with(  # noqa: PLR0913 - the caller's own text printer joins the field inputs
    wording, print_text, spec, value, level=3, *, compact=False
):
    """Print a value with the caller's own text printer; the same rule as render_field."""
    return _render_field(wording, print_text, spec, value, level, compact)


def _field_heading(label, level, compact):
    return (
        escaped(label) + ":\n"
        if compact
        else "#" * level + " " + escaped(label) + "\n\n"
    )


def _render_field(  # noqa: PLR0913, PLR0917 - the field print recurses with the same six inputs
    wording, print_text, spec, value, level, compact
):
    if value in (None, (), EMPTY):
        return "None.\n"
    if spec.kind == "text":
        return print_text(value)
    if spec.kind == "command":
        return fenced(value, language="" if compact else "text")
    if compact and spec.kind == "line":
        return inline(value) + "\n"
    if spec.kind in ("line", "string", "reference"):
        return escaped(value) + "\n"
    if spec.kind in ("enum", "adr_status"):
        return value + "\n"
    if any(spec is governed for governed in wording.governed):
        slices = value.get("slices", ())
        return print_text(value["text"]) + (
            ("Slices: " if compact else "Governed slices: ")
            + ", ".join(map(escaped, slices))
            + "\n"
            if slices
            else ""
        )
    if spec.kind == "choice":
        return (
            value[spec.discriminator]
            + ("\n" if compact else "\n\n")
            + _render_field(
                wording,
                print_text,
                spec.index[value[spec.discriminator]],
                value,
                level,
                compact,
            )
        )
    if spec.kind == "array":
        if spec.members[0].kind == "command":
            return fenced(
                "\n".join(dict.fromkeys(value)), language="" if compact else "text"
            )
        return ("" if compact else "\n").join(
            (
                _field_heading(child["id"], level, compact)
                if isinstance(child, Mapping) and "id" in child
                else ""
            )
            + _render_field(
                wording, print_text, spec.members[0], child, level + 1, compact
            )
            for child in value
        )
    if spec.kind == "table":
        return ("" if compact else "\n").join(
            _field_heading(identity, level, compact)
            + _render_field(
                wording,
                print_text,
                spec.members[0],
                value[identity],
                level + 1,
                compact,
            )
            for identity in sorted(value, key=wording.order)
        )
    return ("" if compact else "\n").join(
        (
            _field_heading(
                wording.labels.get(field, field.replace("_", " ").capitalize()),
                min(level, 6),
                compact,
            )
            if child_spec.kind in ("array", "record", "table", "choice")
            else ""
        )
        + _render_field(
            wording,
            print_text,
            child_spec,
            value.get(field),
            level + 1,
            compact,
        )
        for field, child_spec in spec.members
        if not compact or value.get(field) not in (None, (), EMPTY)
    )
