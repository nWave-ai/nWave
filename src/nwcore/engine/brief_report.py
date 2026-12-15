"""The brief verb of the engine: the sections of a mode's declared document, as plain data.

The composition root reads the document's steps from the mode and passes them in, in the document's order, with the facts'
values and revision counts. The report marks each section as recorded or not, and carries the values its parameters hold
under their tag names. It imports no mode and no handoff module: it is pure over the values it is given, and the shell
renders the sections.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.engine.brief_document import BriefReport
from nwcore.engine.brief_section import BriefSection


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from typing import Any


def brief_report(
    document_id: str,
    steps: Sequence[tuple[str, str, tuple[str, ...]]],
    values: Mapping[str, Any],
    revisions: Mapping[str, int],
) -> BriefReport:
    """The brief of a document: each step as (id, title, parameter names), in the order the document consumes them."""
    sections = tuple(
        BriefSection(
            step_id=step_id,
            title=title,
            recorded=step_id in revisions,
            parameters=tuple((name, values.get(name)) for name in names),
        )
        for step_id, title, names in steps
    )
    return BriefReport(document_id=document_id, sections=sections)
