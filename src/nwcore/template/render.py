"""The bound prompt text of a declared template: its body bound once, then the appendices it declares, in declared order.

The body goes through the nwcore binder once, so a value is inserted as data and never rescanned. An appendix is
appended as it is. Only the appendices the template declares can be appended; the order of the prompt is the order of
the declaration, whatever order the caller's mapping holds them in. A declared appendix the caller omits is skipped.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.binding.bind import bind
from nwcore.binding.template import Template
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Refused


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.binding.bind import Value
    from nwcore.result.outcome import Built
    from nwcore.template.template_decl import TemplateDecl


def render(
    decl: TemplateDecl,
    template_text: str,
    values: Mapping[str, Value],
    appendices: Mapping[str, str],
) -> Built[str] | Refused:
    body = bind(Template(decl.id, template_text, decl.syntax), decl.names, values)
    undeclared = _undeclared_appendices(decl, appendices)
    if isinstance(body, Refused):
        return checked("", [*body.defects, *undeclared])
    appended = "".join(
        appendices[name] for name in decl.appendices if name in appendices
    )
    return checked(body.value + appended, undeclared)


def _undeclared_appendices(
    decl: TemplateDecl, appendices: Mapping[str, str]
) -> list[Defect]:
    declared = frozenset(decl.appendices)
    return [
        Defect(
            what=f"appendix '{name}' is not declared for template '{decl.id}'",
            why="an appendix with no declared place has no order in the prompt, so the engine refuses it rather than guess where it goes",
            how=f"declare '{name}' among the appendices of template '{decl.id}', or remove it from the appendices the caller passes",
            origin=f"undeclared-appendix:{name}",
        )
        for name in sorted(set(appendices) - declared)
    ]
