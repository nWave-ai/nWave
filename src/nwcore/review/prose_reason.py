"""Why a bullet of a producer template is not a question row: how to work (method, owned by a skill), a fact of the run
(context), a line the engine fills (placeholder), or a bullet that moves into the rows when its obligation row lands
(obligation-pending)."""

from __future__ import annotations

from enum import StrEnum


class ProseReason(StrEnum):
    METHOD = "method"
    CONTEXT = "context"
    PLACEHOLDER = "placeholder"
    OBLIGATION_PENDING = "obligation-pending"
