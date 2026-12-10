"""The boolean kind: exactly the words true and false, read as their truth value."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.kinds.field_refusal import FieldRefusal
from nwcore.kinds.refusal_reason import RefusalReason


if TYPE_CHECKING:
    from nwcore.kinds.kind_spec import KindSpec


def accept_boolean(spec: KindSpec, raw: str) -> bool | FieldRefusal:
    if raw not in ("true", "false"):
        return FieldRefusal(reason=RefusalReason.NOT_A_BOOLEAN, value=raw)
    return raw == "true"
