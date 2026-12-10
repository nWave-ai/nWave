"""Renders one bound projection from a view: each section's core prints its member, and the printed form assembles them.

The default core of a section prints its member with the shared field printer. A projection is a function of its view, its
context and its level: nothing here reads a file, a clock or the environment.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nwcore.domain.documents.field_render import render_field
from nwcore.domain.flow.projection import assemble


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.flow.bound_projection import BoundProjection
    from nwcore.domain.flow.render_context import RenderContext


FIELD_CORE = "field"


def print_field(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    """The default core: the member printed with the shared field printer, its text slots read from the context's facts."""
    return render_field(context.wording, spec, view[pick], context.facts)


def print_sections(
    projection: BoundProjection,
    view: Mapping[str, Any],
    context: RenderContext,
) -> tuple[tuple[str | None, str], ...]:
    """Each section of the projection as its heading and its printed body, in order."""
    return tuple(
        (section.heading, section.core(view, section.pick, section.spec, context))
        for section in projection.sections
    )


def render(
    projection: BoundProjection,
    view: Mapping[str, Any],
    context: RenderContext,
    *,
    level: int = 3,
) -> str:
    return assemble(
        projection.form,
        projection.label,
        context.identity or "",
        print_sections(projection, view, context),
        level,
    )
