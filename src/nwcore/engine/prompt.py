"""The prompt verb of the engine: the bound text of a template the mode declares, as a pure function of its inputs.

The output is a function of: the mode, the id of one template the mode declares, the text of that template (read by the
composition root), the handoff view, the declared inputs, the appendix texts, the facts (the handoff's values, read and
validated by the composition root), and the field block of each step (the lines the step help prints, given by the caller,
which reads the same parameter declaration the help reads).

A parameter tag {{NAME|text}} or {{NAME|file}} in the template of a step renders as the CLI contract of that parameter: the
option and the placeholder its field declares, the same text the corrected HOW shows. The step's field block follows the body.
A bare hole {{NAME}} that names a fact renders the recorded value. A hole that nothing supplies is refused by the template
engine with its undeclared words; a template of a legacy mode never reaches this function.

No clock, environment variable, directory listing or file is read here.
"""

from __future__ import annotations

import re
import shlex
from typing import TYPE_CHECKING

from nwcore.binding import Syntax
from nwcore.mode.parameter_tag import replace_parameter_tags
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused
from nwcore.template import Hole, HoleClass, declare, render


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from nwcore.handoff.handoff_view import HandoffView
    from nwcore.mode import Mode, StepSpec


SYNTAXES = {"double-brace": Syntax.DOUBLE_BRACE}
HANDOFF_SECTIONS = ("next", "closed")
NONE = "none"
_BARE_HOLE = re.compile(r"\{\{\s*([A-Za-z_]\w*)\s*\}\}")


def prompt(  # noqa: PLR0913, PLR0917 - each argument is a separate declared input
    mode: Mode,
    template_id: str,
    template_text: str,
    handoff: HandoffView,
    inputs: Mapping[str, str],
    appendices: Mapping[str, str],
    facts: Mapping[str, object] | None = None,
    field_block: Callable[[str], tuple[str, ...]] | None = None,
) -> Built[str] | Refused:
    declared = next(
        (template for template in mode.api.templates if template.id == template_id),
        None,
    )
    if declared is None:
        return refuse(
            f"the mode declares no template named {template_id!r}",
            "a prompt is bound from a template the mode declares, and no other text",
            "name one of the mode's [[template]] ids",
        )
    if declared.syntax not in SYNTAXES:
        return refuse(
            f"template {template_id!r} names the syntax {declared.syntax!r}",
            "the engine binds only the syntaxes it knows",
            f"use one of {', '.join(SYNTAXES)} in the template's syntax key",
        )
    overlap = sorted(set(inputs) & set(HANDOFF_SECTIONS))
    if overlap:
        return refuse(
            f"the inputs name the handoff fields {', '.join(overlap)}",
            "a handoff field is supplied by the handoff view, and an input of the same name would hide it",
            "rename the input",
        )
    facts = {} if facts is None else facts
    step = _step_of(mode, template_id)
    tagged: list[str] = []

    def contract(name: str, _kind: object) -> str | None:
        kind = None if step is None else mode.kind_of(step.id, name)
        if kind is None:
            return None
        tagged.append(name)
        return shlex.join([f"--{name}", kind.placeholder])

    body = replace_parameter_tags(template_text, contract)
    fact_names = _fact_holes(body, inputs, facts)
    holes = (
        *(Hole(name, HoleClass.INPUT) for name in inputs),
        *(Hole(name, HoleClass.INPUT) for name in fact_names),
        *(Hole(name, HoleClass.SECTION) for name in HANDOFF_SECTIONS),
    )
    decl = declare(template_id, SYNTAXES[declared.syntax], holes, declared.appendices)
    if isinstance(decl, Refused):
        return decl
    values = {
        **inputs,
        **{name: _fact_value(facts[name]) for name in fact_names},
        "next": handoff.next() or NONE,
        "closed": ", ".join(_closed(mode, handoff)) or NONE,
    }
    rendered = render(decl.value, body, values, appendices)
    if isinstance(rendered, Refused) or step is None or not tagged:
        return rendered
    lines = () if field_block is None else field_block(step.id)
    text = rendered.value if rendered.value.endswith("\n") else rendered.value + "\n"
    return Built(text + "".join(f"{line}\n" for line in lines))


def _step_of(mode: Mode, template_id: str) -> StepSpec | None:
    return next(
        (
            step
            for step in mode.steps
            if mode.api.form_of(step.id).template == template_id
        ),
        None,
    )


def _fact_holes(
    body: str, inputs: Mapping[str, str], facts: Mapping[str, object]
) -> tuple[str, ...]:
    names = dict.fromkeys(_BARE_HOLE.findall(body))
    return tuple(
        name
        for name in names
        if name in facts and name not in inputs and name not in HANDOFF_SECTIONS
    )


def _fact_value(value: object) -> object:
    return tuple(value) if isinstance(value, list) else value


def _closed(mode: Mode, handoff: HandoffView) -> tuple[str, ...]:
    return tuple(step.id for step in mode.steps if handoff.counts.get(step.id, 0) > 0)
