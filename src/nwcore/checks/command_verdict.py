"""A judge's verdict as parts: its kind, and the seconds, exit code or reason the kind needs. It holds no message text."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.checks.command_verdict_kind import CommandVerdictKind


@dataclass(frozen=True)
class CommandVerdict:
    kind: CommandVerdictKind
    seconds: int | None = None
    exit_code: int | None = None
    reason: str = ""
