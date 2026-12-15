"""The text kind: a value stripped of its surrounding space, with at least the declared minimum of characters, one at least."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.kinds.field_refusal import FieldRefusal
from nwcore.kinds.refusal_reason import RefusalReason


if TYPE_CHECKING:
    from nwcore.kinds.kind_spec import KindSpec


def accept_text(spec: KindSpec, raw: str) -> str | FieldRefusal:
    value = raw.strip()
    needed = max(spec.min_chars, 1)
    if len(value) < needed:
        return FieldRefusal(
            reason=RefusalReason.TOO_SHORT, limit=needed, count=len(value)
        )
    return value
