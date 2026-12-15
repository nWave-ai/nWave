"""The integer kind: a value read as a decimal integer, refused when it is not one."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.kinds.field_refusal import FieldRefusal
from nwcore.kinds.refusal_reason import RefusalReason


if TYPE_CHECKING:
    from nwcore.kinds.kind_spec import KindSpec


def accept_integer(spec: KindSpec, raw: str) -> int | FieldRefusal:
    try:
        return int(raw)
    except ValueError:
        return FieldRefusal(reason=RefusalReason.NOT_AN_INTEGER, value=raw)
