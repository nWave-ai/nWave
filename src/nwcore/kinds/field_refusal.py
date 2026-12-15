"""Why a generic kind refused a value: its reason and the parts a caller needs to word the refusal. It carries no words."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.kinds.refusal_reason import RefusalReason
    from nwcore.kinds.shell_operator import ShellOperator


@dataclass(frozen=True)
class FieldRefusal:
    reason: RefusalReason
    value: str = ""
    limit: int = 0
    count: int = 0
    choices: tuple[str, ...] = ()
    rejected: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()
    operator: ShellOperator | None = None
    detail: str = ""
