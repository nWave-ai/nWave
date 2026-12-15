"""The checked constructor of a TemplateDecl: refuses a hole named in more than one place and an appendix id named twice.

Every defect of the declaration is reported in one refusal, each with what, why and how. A hole named under two classes
gets one defect per class; a hole named twice in one class gets one defect, since the two are the same occurrence.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.template.template_decl import TemplateDecl


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.binding.syntax import Syntax
    from nwcore.result.outcome import Built, Refused
    from nwcore.template.hole import Hole


def declare(
    template_id: str,
    syntax: Syntax,
    holes: Iterable[Hole],
    appendices: Iterable[str],
) -> Built[TemplateDecl] | Refused:
    hole_list = tuple(holes)
    appendix_list = tuple(appendices)
    defects = [
        *_hole_defects(template_id, hole_list),
        *_appendix_defects(template_id, appendix_list),
    ]
    return checked(TemplateDecl(template_id, syntax, hole_list, appendix_list), defects)


def _hole_defects(template_id: str, holes: tuple[Hole, ...]) -> list[Defect]:
    occurrences: dict[str, list[Hole]] = {}
    for hole in holes:
        occurrences.setdefault(hole.name, []).append(hole)
    return [
        Defect(
            what=f"hole '{hole.name}' is declared as {hole.hole_class.value} in template '{template_id}' and named in more than one place",
            why="a hole has one class, which says where its value comes from; a name in two places has two meanings, and the engine cannot tell which value to insert",
            how=f"keep '{hole.name}' in one class of template '{template_id}' and remove the other declaration",
            origin=f"hole-class:{hole.name}:{hole.hole_class.value}",
        )
        for group in occurrences.values()
        if len(group) > 1
        for hole in group
    ]


def _appendix_defects(template_id: str, appendices: tuple[str, ...]) -> list[Defect]:
    seen: set[str] = set()
    repeated: list[str] = []
    for name in appendices:
        if name in seen:
            repeated.append(name)
        seen.add(name)
    return [
        Defect(
            what=f"appendix '{name}' is declared twice in template '{template_id}'",
            why="an appendix has one declared place in the prompt, so a repeated id has no single place to be appended",
            how=f"declare '{name}' once among the appendices of template '{template_id}'",
            origin=f"appendix:{name}",
        )
        for name in repeated
    ]
