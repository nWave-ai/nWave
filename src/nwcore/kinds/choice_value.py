"""The choice kind: a value taken exactly as written, when it is one of the declared choices."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.kinds.field_refusal import FieldRefusal
from nwcore.kinds.refusal_reason import RefusalReason


if TYPE_CHECKING:
    from nwcore.kinds.kind_spec import KindSpec


def accept_choice(spec: KindSpec, raw: str) -> str | FieldRefusal:
    if raw not in spec.choices:
        return FieldRefusal(
            reason=RefusalReason.NOT_IN_CHOICES, value=raw, choices=tuple(spec.choices)
        )
    return raw
