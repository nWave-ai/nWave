"""The prompt route of an api = 1 mode: the bound text of the template that the next step names, with the request, the handoff
fields, the facts the template names, and the step's field block bound.

The template named is the step's own `template` key (ApiTables.form_of). When every step is recorded there is no next
step, and the last declared step's template is used. named_template_id is the one rule that names it; the shell reads
only that template's text and the facts it holds. Pure: the template texts, the request, the facts and the field block are
passed in by the shell, which reads the workspace; the bound text comes from the engine prompt, which refuses a hole it
cannot bind.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.engine.prompt import prompt


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from nwcore.handoff.handoff_view import HandoffView
    from nwcore.mode import Mode
    from nwcore.result.outcome import Built, Refused


def named_template_id(mode: Mode, handoff: HandoffView) -> str | None:
    """The id of the template the next step names, or None when the mode has no step to name one."""
    named = handoff.next() or (mode.steps[-1].id if mode.steps else None)
    return mode.api.form_of(named).template if named is not None else None


def prompt_route(  # noqa: PLR0913, PLR0917 - the mode, the handoff, the texts, the request, the facts and the field block are each input
    mode: Mode,
    handoff: HandoffView,
    template_texts: Mapping[str, str],
    request: str,
    facts: Mapping[str, object] | None = None,
    field_block: Callable[[str], tuple[str, ...]] | None = None,
) -> Built[str] | Refused:
    template_id = named_template_id(mode, handoff)
    return prompt(
        mode,
        template_id or "",
        template_texts.get(template_id or "", ""),
        handoff,
        {"request": request},
        {},
        facts,
        field_block,
    )
