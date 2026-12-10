"""The answer of the `nwexpress next` decision: the lines it prints, or, when a step is ready, the ready step whose text the shell
prints after its reads."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.domain.ready_step import ReadyStep


@dataclass(frozen=True)
class NextDecision:
    lines: tuple[str, ...]
    ready: ReadyStep | None
