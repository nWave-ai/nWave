"""The command-line kind: a raw value read as the one invocation it holds, refused when a shell would act on it or it is empty."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.kinds.command_line import CommandLine
from nwcore.kinds.field_refusal import FieldRefusal
from nwcore.kinds.refusal_reason import RefusalReason
from nwcore.kinds.unquoted_operator import UnquotedOperator


if TYPE_CHECKING:
    from nwcore.kinds.kind_spec import KindSpec


def accept_command_line(spec: KindSpec, raw: str) -> tuple[str, ...] | FieldRefusal:
    try:
        argv = CommandLine.parse(raw).argv
    except UnquotedOperator as error:
        return FieldRefusal(
            reason=RefusalReason.SHELL_OPERATOR, operator=error.operator
        )
    except ValueError as error:
        return FieldRefusal(
            reason=RefusalReason.INVALID_COMMAND_LINE, detail=str(error)
        )
    if not argv:
        return FieldRefusal(reason=RefusalReason.EMPTY_COMMAND)
    return argv
