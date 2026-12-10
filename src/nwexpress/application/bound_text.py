"""Binds an nwexpress template through the nwcore binder; a refusal becomes the nwexpress Refusal, one per call.

The binder decides every placeholder. This module only names the template and hands the binder's defects to the shared
refusal rule, which keeps every defect's WHAT, WHY and HOW.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.binding import Syntax, Template, bind
from nwcore.result.outcome import Built
from nwexpress.application.template_refusal import refusal_from
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping


def bound_text(
    name: str,
    text: str,
    syntax: Syntax,
    declared: Iterable[str],
    values: Mapping[str, str | tuple[str, ...] | None],
) -> str:
    result = bind(Template(name, text, syntax), declared, values)
    if isinstance(result, Built):
        return result.value
    raise refusal_from(result.defects, RefusalId.PART_INVALID)
